import * as path from "path";
import * as vscode from "vscode";
import { PolicyRule } from "./types";
import { coveringRule, isDirectRule } from "./matching";
import { colorForPolicyId, PolicyColor, syntheticPolicyId } from "./policyColors";
import { relativeToRoot } from "./workspace";

const EXCLUDE_SEGMENTS = new Set([
  "node_modules",
  ".git",
  "out",
  "dist",
  ".venv",
  "venv",
  "__pycache__",
  ".codelock",
  ".vscode-test",
]);

const EXCLUDE_GLOB =
  "**/{node_modules,.git,out,dist,.venv,venv,__pycache__,.codelock,.vscode-test}/**";

export interface TreeNode {
  name: string;
  path: string;
  kind: "file" | "folder";
  locked: boolean;
  covered: boolean;
  unlocked: boolean;
  policyId?: string;
  policyName?: string;
  policyColor?: PolicyColor;
  inheritedPolicy?: boolean;
  mode?: string;
  children: TreeNode[];
}

export async function indexWorkspace(rules: PolicyRule[]): Promise<TreeNode[]> {
  const folders = vscode.workspace.workspaceFolders;
  if (!folders?.length) {
    return [];
  }
  if (folders.length === 1) {
    return indexWorkspaceRoot(folders[0].uri.fsPath, rules);
  }
  const merged: TreeNode[] = [];
  for (const folder of folders) {
    const children = await indexWorkspaceRoot(folder.uri.fsPath, rules);
    merged.push({
      name: folder.name,
      path: folder.name,
      kind: "folder",
      locked: false,
      covered: false,
      unlocked: false,
      children,
    });
  }
  sortTree(merged);
  return merged;
}

async function indexWorkspaceRoot(root: string, rules: PolicyRule[]): Promise<TreeNode[]> {
  let uris = await vscode.workspace.findFiles(
    new vscode.RelativePattern(root, "**/*"),
    new vscode.RelativePattern(root, EXCLUDE_GLOB),
    8000
  );
  if (!uris.length) {
    uris = await fallbackScan(root);
  }
  const folders = new Map<string, TreeNode>();
  const result: TreeNode[] = [];

  const ensureFolder = (relative: string): TreeNode | undefined => {
    if (!relative || relative === ".") {
      return undefined;
    }
    const existing = folders.get(relative);
    if (existing) {
      return existing;
    }
    const parentPath = relative.includes("/") ? relative.slice(0, relative.lastIndexOf("/")) : "";
    const node: TreeNode = {
      name: relative.split("/").pop() || relative,
      path: relative,
      kind: "folder",
      ...lockFlags(relative, rules),
      children: [],
    };
    folders.set(relative, node);
    const parent = parentPath ? ensureFolder(parentPath) : undefined;
    if (parent) {
      parent.children.push(node);
    } else {
      result.push(node);
    }
    return node;
  };

  for (const uri of uris.sort((a, b) => a.fsPath.localeCompare(b.fsPath))) {
    const relative = relativeToRoot(root, uri.fsPath);
    if (!relative || relative.startsWith("..") || shouldSkipPath(relative)) {
      continue;
    }
    const parts = relative.split("/");
    const fileName = parts.pop();
    if (!fileName) {
      continue;
    }
    const folder = parts.length ? ensureFolder(parts.join("/")) : undefined;
    const file: TreeNode = {
      name: fileName,
      path: relative,
      kind: "file",
      ...lockFlags(relative, rules),
      children: [],
    };
    if (folder) {
      folder.children.push(file);
    } else {
      result.push(file);
    }
  }
  sortTree(result);
  bubblePolicyColors(result);
  return result;
}

function shouldSkipPath(relative: string): boolean {
  return relative.split("/").some((segment) => EXCLUDE_SEGMENTS.has(segment));
}

async function fallbackScan(root: string): Promise<vscode.Uri[]> {
  const out: vscode.Uri[] = [];
  const rootUri = vscode.Uri.file(root);

  async function walk(dirUri: vscode.Uri, depth: number): Promise<void> {
    if (depth > 12) {
      return;
    }
    let entries: [string, vscode.FileType][];
    try {
      entries = await vscode.workspace.fs.readDirectory(dirUri);
    } catch {
      return;
    }
    for (const [name, type] of entries) {
      if (EXCLUDE_SEGMENTS.has(name)) {
        continue;
      }
      const child = vscode.Uri.joinPath(dirUri, name);
      if (type === vscode.FileType.Directory) {
        await walk(child, depth + 1);
      } else if (type === vscode.FileType.File) {
        out.push(child);
        if (out.length >= 8000) {
          return;
        }
      }
    }
  }

  await walk(rootUri, 0);
  return out;
}

function lockFlags(
  relative: string,
  rules: PolicyRule[]
): Pick<
  TreeNode,
  "locked" | "covered" | "unlocked" | "policyId" | "policyName" | "policyColor" | "mode"
> {
  const rule = coveringRule(rules, relative);
  if (!rule) {
    return { locked: false, covered: false, unlocked: false };
  }
  const direct = isDirectRule(rule, relative);
  const policyId = rule.policy_id || syntheticPolicyId(rule.path, rule.mode);
  return {
    locked: direct,
    covered: true,
    unlocked: Boolean(rule.unlocked),
    policyId,
    policyName: rule.policy_name,
    policyColor: colorForPolicyId(policyId),
    mode: rule.mode,
  };
}

function bubblePolicyColors(nodes: TreeNode[]): void {
  for (const node of nodes) {
    bubblePolicyColors(node.children);
    if (node.kind !== "folder" || node.policyId || !node.children.length) {
      continue;
    }
    const childPolicies = new Map<string, TreeNode>();
    for (const child of node.children) {
      if (child.policyId) {
        childPolicies.set(child.policyId, child);
      }
    }
    if (childPolicies.size !== 1) {
      continue;
    }
    const ref = [...childPolicies.values()][0];
    node.policyId = ref.policyId;
    node.policyName = ref.policyName;
    node.policyColor = ref.policyColor;
    node.mode = ref.mode;
    node.inheritedPolicy = true;
    node.covered = true;
  }
}

function sortTree(nodes: TreeNode[]): void {
  nodes.sort((a, b) => {
    if (a.kind !== b.kind) {
      return a.kind === "folder" ? -1 : 1;
    }
    return a.name.localeCompare(b.name);
  });
  for (const node of nodes) {
    sortTree(node.children);
  }
}
