import { NamedPolicy } from "../policyService";
import { colorForPolicyId } from "../policyColors";
import { SecurityStatus } from "../types";
import { ProjectStatus } from "../types";
import { TreeNode } from "../workspaceIndex";
import { PRESETS } from "./presets";
import { htmlPage } from "./markup";
import { protectWizardHtml, protectWizardScript } from "./protectWizard";
import { UNLOCK_DURATIONS } from "../unlockDuration";
import { formatActionsSummary, modeLabel } from "../labels";

export interface StudioOptions {
  logoUri: string;
  cspSource: string;
  vaultConfigured: boolean;
  policies: NamedPolicy[];
  passwordGroups: Array<{ lock_id: string; name: string }>;
  initialTab?: string;
  security: SecurityStatus;
  defaultUnlockDuration: string;
  protectedCount: number;
}

const MODE_ICON: Record<string, string> = {
  password: "🔐",
  warn: "⚠️",
  block: "🚫",
  allow: "✓",
};

const MODE_LABEL: Record<string, string> = {
  password: "PASSWORD",
  warn: "ASK BEFORE CHANGES",
  block: "BLOCK",
  allow: "ALLOW",
};

export function renderStudio(
  status: ProjectStatus,
  tree: TreeNode[],
  options: StudioOptions
): string {
  const templates = PRESETS.map(
    (p) =>
      `<article class="template-card">
        <div class="template-body">
          <div class="template-title">${escapeHtml(p.title)}</div>
          <p class="muted template-summary">${escapeHtml(p.summary)}</p>
        </div>
        <button type="button" class="btn template-btn" data-template="${p.id}">Use template</button>
      </article>`
  ).join("");

  const policyCards = options.policies.length
    ? options.policies
        .map((policy, idx) => {
          const count = policy.resources?.length || 0;
          const icon = MODE_ICON[policy.mode] || "🔒";
          const label = MODE_LABEL[policy.mode] || policy.mode.toUpperCase();
          const desc = policy.description || protectionBlurb(policy.mode);
          const color = colorForPolicyId(policy.policy_id);
          const modeClass = `mode-${policy.mode}`;
          const perms = formatActionsSummary(policy.actions);
          return `<article class="pcard" style="--policy-accent:${color.border}">
            <div class="pcard-top">
              <span class="pcard-icon" aria-hidden="true">${icon}</span>
              <div class="pcard-info">
                <h4 class="pcard-title">${escapeHtml(policy.policy_name)}</h4>
                <p class="pcard-desc">${escapeHtml(desc)}</p>
              </div>
            </div>
            <div class="pcard-meta">
              <span class="mode-pill ${modeClass}">${label}</span>
              <span class="resource-count">${count} resource${count === 1 ? "" : "s"}</span>
            </div>
            <p class="perm-summary muted">${escapeHtml(perms)}</p>
            <div class="pcard-actions">
              <button type="button" class="btn sm" data-policy-idx="${idx}" data-policy-act="view">View</button>
              <button type="button" class="btn sm" data-policy-idx="${idx}" data-policy-act="edit">Edit</button>
              <button type="button" class="btn sm primary" data-policy-idx="${idx}" data-policy-act="apply">Apply</button>
              <button type="button" class="btn sm danger-outline" data-policy-idx="${idx}" data-policy-act="delete">Delete</button>
            </div>
          </article>`;
        })
        .join("")
    : `<div class="empty-state">
        <h3>No policies yet</h3>
        <p class="muted">Create a policy to control how your files can be changed.</p>
        <div class="empty-actions">
          <button type="button" class="primary" id="createPolicy">+ Create Policy</button>
          <button type="button" class="btn" id="gotoLocks">Protect a File</button>
        </div>
      </div>`;

  const initialTab = options.initialTab || "locks";
  const securityHtml = renderSecurityPanel(options.security, options.defaultUnlockDuration);
  const policyLegend = options.policies.length
    ? `<div class="policy-legend">${options.policies
        .map((p) => {
          const c = colorForPolicyId(p.policy_id);
          return `<span class="legend-chip" style="border-color:${c.border};background:${c.bg}">${escapeHtml(p.policy_name)}</span>`;
        })
        .join("")}</div>`
    : "";
  const integrityBanner = !options.security.policy_integrity_verified
    ? `<div class="integrity-banner">
        <div>
          <b>Policy integrity warning</b>
          <p class="muted">The policy file was changed outside CodeLock. Restore trust to continue protecting files, or delete policies you no longer need.</p>
        </div>
        <button type="button" class="primary" id="restoreIntegrityTop">Restore trusted policy</button>
      </div>`
    : "";

  return htmlPage(
    "CodeLock",
    `<article class="doc">
      <div class="brand">
        <img src="${options.logoUri}" alt="CodeLock" />
        <div>
          <h1>CodeLock</h1>
          <p class="muted tagline">Protect important files and folders from accidental or unauthorized access.</p>
        </div>
      </div>
      <p id="status" class="status"></p>
      ${integrityBanner}
      <div class="tabs">
        <button class="tab ${initialTab === "locks" ? "active" : ""}" data-tab="locks">Locks</button>
        <button class="tab ${initialTab === "policy" ? "active" : ""}" data-tab="policy">Advanced Rules</button>
        <button class="tab ${initialTab === "audit" ? "active" : ""}" data-tab="audit">History</button>
        <button class="tab ${initialTab === "settings" ? "active" : ""}" data-tab="settings">Settings</button>
      </div>

      <section class="panel ${initialTab === "locks" ? "active" : ""}" data-panel="locks">
        <div class="locks-status muted">
          <span>🔒 ${options.protectedCount} protected resource${options.protectedCount === 1 ? "" : "s"}</span>
          <span> · ${options.passwordGroups.length} password group${options.passwordGroups.length === 1 ? "" : "s"}</span>
        </div>
        ${protectWizardHtml()}
        ${policyLegend}
        <input id="search" type="search" placeholder="Search files and folders" />
        <div class="toolbar locks-toolbar">
          <button type="button" class="primary" id="lockSelected">Protect selected</button>
          <button type="button" class="btn" id="unlockSelected">Unlock</button>
          <button type="button" class="btn" id="refreshLocks">Refresh</button>
          <button type="button" class="btn" id="expandAll">Expand all</button>
          <button type="button" class="btn" id="collapseAll">Collapse all</button>
          <button type="button" class="btn" id="clearSelection">Clear</button>
          <span id="selCount" class="sel-count muted"></span>
        </div>
        <div id="tree" class="tree"></div>
      </section>

      <section class="panel ${initialTab === "policy" ? "active" : ""}" data-panel="policy">
        <div class="policy-header">
          <div>
            <h2>Advanced Rules</h2>
            <p class="muted">Optional rules that apply protection automatically to matching paths.</p>
            <p class="muted">Create rules that control how your files can be changed.</p>
          </div>
          <button type="button" class="primary" id="createPolicyTop">+ Create advanced rule</button>
        </div>

        <div class="policy-section">
          <h3 class="section-title">Your Rules</h3>
          <div class="policy-grid" id="policyGrid">${policyCards}</div>
          <div id="policyDetail" class="policy-detail"></div>
        </div>

        <div class="policy-section">
          <h3 class="section-title">Policy Templates</h3>
          <p class="muted section-lead">Start from a template, then pick which files or folders it applies to.</p>
          <div class="templates">${templates}</div>
        </div>

        <details class="advanced policy-section">
          <summary>Advanced Settings</summary>
          <p class="muted">Custom path/glob rules for power users. Normal workflows do not need this.</p>
          <div class="row-2">
            <input id="rulePath" type="text" placeholder="Path or glob (advanced)" />
            <select id="ruleMode">
              <option value="password">Password</option>
              <option value="warn">Ask Before Changes</option>
              <option value="block">Block</option>
            </select>
          </div>
          <input id="rulePassword" type="password" placeholder="Password (for password rules)" />
          <div class="toolbar"><button type="button" class="btn" id="addRule">Add advanced rule</button></div>
        </details>
      </section>

      <section class="panel ${initialTab === "audit" ? "active" : ""}" data-panel="audit">
        <h2>History</h2>
        <p class="muted">Local audit log — passwords and file contents are never recorded.</p>
        <div class="toolbar">
          <button class="btn" id="refreshAudit">Refresh</button>
        </div>
        <div class="audit" id="auditOut">Loading…</div>
      </section>

      <section class="panel ${initialTab === "settings" ? "active" : ""}" data-panel="settings">
        ${securityHtml}
        <div class="sec-card">
          <h3>Protection check</h3>
          <p class="muted">Test how CodeLock would respond to an action on a specific path.</p>
          <div class="row-2">
            <input id="simPath" type="text" placeholder="File, e.g. src/secrets/api.ts" />
            <select id="simAction">
              <option value="read">View</option>
              <option value="edit" selected>Edit</option>
              <option value="create">Create</option>
              <option value="delete">Delete</option>
              <option value="rename">Rename</option>
            </select>
          </div>
          <div class="toolbar"><button class="btn" id="runSim">Run check</button></div>
          <pre class="out" id="simOut">Enter a path and action.</pre>
        </div>
      </section>
      <div id="resetForm" class="inline"></div>
    </article>`,
    `${studioScript(tree, options.policies)}${protectWizardScript()}`,
    options.cspSource
  );
}

function renderSecurityPanel(security: SecurityStatus, defaultDuration: string): string {
  const check = (ok: boolean, label: string) =>
    `<div class="sec-row ${ok ? "ok" : "warn"}"><span class="sec-icon">${ok ? "✓" : "⚠"}</span><span>${label}</span></div>`;
  const durationOptions = UNLOCK_DURATIONS.map(
    (d) => `<option value="${d.value}" ${d.value === defaultDuration ? "selected" : ""}>${d.label}</option>`
  ).join("");
  const recoverySetup = security.recovery_configured
    ? `<p class="muted">Recovery is configured. Store your key offline — CodeLock cannot recover it for you.</p>
       <div class="toolbar">
         <button class="btn" id="regenRecovery">Regenerate recovery key</button>
       </div>`
    : `<p class="muted">Generate a recovery key before you need it. This is the only offline way to reset a forgotten password.</p>
       <div class="toolbar"><button class="primary" id="genRecovery">Generate recovery key</button></div>
       <div id="recoveryBox" class="recovery-box hidden">
         <h3>Your CodeLock recovery key</h3>
         <p class="muted">This is the only offline way to recover access if you forget your password.</p>
         <pre class="out recovery-key" id="recoveryKeyDisplay"></pre>
         <div class="toolbar">
           <button class="btn" id="copyRecovery">Copy</button>
           <button class="btn" id="saveRecovery">Save recovery file</button>
         </div>
         <label class="ack"><input type="checkbox" id="recoveryAck" /> I have securely stored this recovery key</label>
         <div class="toolbar"><button class="primary" id="confirmRecovery" disabled>Confirm setup</button></div>
       </div>`;
  const integrityActions = !security.policy_integrity_verified
    ? `<div class="note warn-box"><b>Policy integrity error</b><p class="muted">The policy file was modified outside CodeLock.</p>
       <button class="btn" id="restoreIntegrity">Restore trusted policy</button></div>`
    : "";
  return `<h2>Settings</h2>
    <div class="sec-status">
      <h3>Protection status</h3>
      ${check(security.password_protection_active, "Password protection active")}
      ${check(security.policy_integrity_verified, "Policy integrity verified")}
      ${check(security.recovery_configured, "Recovery configured")}
      ${check(security.authorization_active, "Authorization session active")}
      ${check(security.offline_mode, "Offline mode")}
    </div>
    ${integrityActions}
    <div class="sec-card">
      <h3>Authorization</h3>
      <p class="muted">Default duration when you unlock protected files.</p>
      <label class="field-label">Remember authorization</label>
      <select id="defaultDuration">${durationOptions}</select>
      <div class="toolbar" style="margin-top:12px">
        <button class="danger" id="lockAll">Lock CodeLock now</button>
      </div>
    </div>
    <div class="sec-card">
      <h3>Password</h3>
      <div class="row-2">
        <input id="curPassword" type="password" placeholder="Current password" />
        <input id="newPassword" type="password" placeholder="New password" />
      </div>
      <input id="confirmPassword" type="password" placeholder="Confirm new password" />
      <div class="toolbar"><button class="primary" id="changePassword">Change password</button></div>
    </div>
    <div class="sec-card">
      <h3>Recovery</h3>
      ${recoverySetup}
      <details class="advanced" style="margin-top:12px"><summary>Forgot your password?</summary>
        <p class="muted">Enter your recovery key and a new password.</p>
        <input id="recoverKey" type="text" placeholder="Recovery key (XXXX-XXXX-...)" autocomplete="off" />
        <div class="row-2">
          <input id="recoverNew" type="password" placeholder="New password" />
          <input id="recoverConfirm" type="password" placeholder="Confirm password" />
        </div>
        <div class="toolbar"><button class="btn" id="recoverPassword">Recover using key</button></div>
      </details>
    </div>`;
}

function protectionBlurb(mode: string): string {
  if (mode === "password") return "Require authorization before changes.";
  if (mode === "warn") return "Ask for confirmation before allowing a change.";
  if (mode === "block") return "Never allow protected changes.";
  return "";
}

function escapeHtml(value: string): string {
  return value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function studioScript(tree: TreeNode[], policies: NamedPolicy[]): string {
  return `
    const tree = ${JSON.stringify(tree)};
    const policies = ${JSON.stringify(policies)};
    const collapsed = new Set(), selected = new Set();
    const nodeByPath = new Map();
    let form = null;
    const treeEl = document.getElementById('tree');
    const statusEl = document.getElementById('status');
    const selCountEl = document.getElementById('selCount');
    function esc(s) { return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
    function setStatus(ok, text) { statusEl.textContent = text || ''; statusEl.className = 'status ' + (ok ? 'ok' : 'err'); }
    function showTab(name) {
      document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.tab === name));
      document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.dataset.panel === name));
      if (name === 'audit') vscode.postMessage({ type: 'auditQuery' });
    }
    document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => showTab(t.dataset.tab)));
    function walk(nodes, fn) { for (const n of nodes) { fn(n); if (n.children) walk(n.children, fn); } }
    walk(tree, n => {
      nodeByPath.set(n.path, n);
      if (n.kind === 'folder') collapsed.add(n.path);
    });
    function collectPaths(node) {
      const out = [node.path];
      for (const child of node.children || []) out.push(...collectPaths(child));
      return out;
    }
    function isRowSelected(node) {
      if (selected.has(node.path)) return true;
      const parts = node.path.split('/');
      for (let i = 1; i < parts.length; i++) {
        if (selected.has(parts.slice(0, i).join('/'))) return true;
      }
      return false;
    }
    function minimalPaths(paths) {
      const sorted = [...paths].sort((a, b) => a.length - b.length);
      const out = [];
      for (const p of sorted) {
        if (!out.some(parent => p.startsWith(parent + '/'))) out.push(p);
      }
      return out;
    }
    function updateSelCount() {
      const n = minimalPaths([...selected]).length;
      selCountEl.textContent = n ? n + ' selected' : '';
    }
    function badge(n) {
      if (n.unlocked) return '<span class="badge open">Unlocked</span>';
      if (n.locked) return '<span class="badge">Protected</span>';
      if (n.covered) return '<span class="badge">In policy</span>';
      return '';
    }
    function policyChip(n) {
      if (!n.policyName || !n.policyColor) return '';
      return '<span class="policy-chip" style="border-color:'+n.policyColor.border+';color:'+n.policyColor.border+'">'+esc(n.policyName)+'</span>';
    }
    function actions(n) {
      if (n.unlocked) return '<button type="button" class="ghost act" data-act="relock">Lock Again</button><button type="button" class="ghost act" data-act="remove">Remove</button>';
      if (n.locked) return '<button type="button" class="ghost act" data-act="unlock">Unlock</button>';
      if (n.covered) return '';
      return '<button type="button" class="ghost act" data-act="lock">Protect</button>';
    }
    function formHtml(kind) {
      if (kind === 'unlock' || kind === 'remove') {
        return '<div class="inline show"><p class="muted">Enter your protection password</p><input class="pass" type="password" placeholder="Your password" /><div class="toolbar"><button type="button" class="primary go">Continue</button><button type="button" class="ghost cancel">Cancel</button></div></div>';
      }
      return '<div class="inline show"><p class="muted">Choose your password (stored only on this computer, never in the project)</p><input class="pass" type="password" placeholder="Your password" /><input class="confirm" type="password" placeholder="Confirm password" /><div class="toolbar"><button type="button" class="primary go">Continue</button><button type="button" class="ghost cancel">Cancel</button></div></div>';
    }
    function rowStyle(node, depth) {
      const indent = 8 + depth * 14;
      let style = 'padding-left:' + indent + 'px';
      if (node.policyColor) {
        const mix = node.inheritedPolicy ? '12%' : '20%';
        style += ';border-left:4px solid ' + node.policyColor.border;
        style += ';background:color-mix(in srgb, ' + node.policyColor.border + ' ' + mix + ', transparent)';
      }
      return style;
    }
    function renderNode(node, depth, q) {
      if (q) { const hit = (function v(n){ return n.path.toLowerCase().includes(q)||n.name.toLowerCase().includes(q)||(n.children||[]).some(v);})(node); if (!hit) return ''; collapsed.delete(node.path); }
      const open = node.kind !== 'folder' || !collapsed.has(node.path);
      const checked = isRowSelected(node);
      const cls = ['row', checked?'selected':'', node.unlocked?'unlocked':'', node.locked?'locked':'', node.covered&&!node.locked?'covered':'', node.policyColor?'has-policy':''].filter(Boolean).join(' ');
      const twist = node.kind === 'folder'
        ? '<button type="button" class="twist" data-twist="'+esc(node.path)+'" aria-label="Expand or collapse">'+(open?'▼':'▶')+'</button>'
        : '<span class="twist leaf" aria-hidden="true"></span>';
      let html = '<div class="'+cls+'" data-path="'+esc(node.path)+'" style="'+rowStyle(node, depth)+'">'+twist+'<input type="checkbox" '+(checked?'checked':'')+' /><span class="icon">'+(node.kind==='folder'?'📁':'📄')+'</span><span class="name">'+esc(node.name)+'</span>'+policyChip(node)+badge(node)+actions(node)+'</div>';
      if (form && form.path===node.path) html += formHtml(form.kind);
      if (node.kind==='folder' && open) for (const c of node.children||[]) html += renderNode(c, depth+1, q);
      return html;
    }
    function draw() {
      const q = (document.getElementById('search').value||'').toLowerCase();
      treeEl.innerHTML = tree.map(n => renderNode(n,0,q)).join('') || '<div class="row empty-row">No files found. Open a project folder (File → Open Folder) and click Refresh.</div>';
      updateSelCount();
    }
    treeEl.addEventListener('click', e => {
      const twist = e.target.closest('[data-twist]'); if (twist) { e.stopPropagation(); const p=twist.dataset.twist; collapsed.has(p)?collapsed.delete(p):collapsed.add(p); draw(); return; }
      if (e.target.closest('.cancel')) { form=null; draw(); return; }
      const act = e.target.closest('[data-act]'); const row = e.target.closest('.row');
      if (act && row) {
        e.stopPropagation();
        const kind = act.dataset.act;
        if (kind==='relock') { vscode.postMessage({type:'relock', path:row.dataset.path}); return; }
        if (kind==='remove') { form={path:row.dataset.path, kind:'remove'}; draw(); return; }
        form={path:row.dataset.path, kind: kind==='lock'?'lock':'unlock'}; draw(); return;
      }
      if (e.target.closest('.go') && form) {
        const box = e.target.closest('.inline'); const password = box.querySelector('.pass').value; const confirmEl = box.querySelector('.confirm');
        if (!password) { setStatus(false,'Password required.'); return; }
        if (confirmEl && password !== confirmEl.value) { setStatus(false,'Passwords do not match.'); return; }
        if (form.kind==='unlock') vscode.postMessage({type:'unlock', path:form.path, password});
        else if (form.kind==='remove') vscode.postMessage({type:'unprotect', paths:[form.path], password});
        else if (form.kind==='group') vscode.postMessage({type:'lock', paths:minimalPaths([...selected]), password});
        else vscode.postMessage({type:'lock', path:form.path, password});
        form=null; draw(); return;
      }
      if (!row?.dataset.path) return;
      if (e.target.type==='checkbox') {
        e.stopPropagation();
        const node = nodeByPath.get(row.dataset.path);
        const paths = node ? collectPaths(node) : [row.dataset.path];
        if (e.target.checked) {
          paths.forEach(p => selected.add(p));
        } else {
          const path = row.dataset.path;
          const parts = path.split('/');
          let ancestorHandled = false;
          for (let i = 1; i < parts.length; i++) {
            const ancestor = parts.slice(0, i).join('/');
            if (selected.has(ancestor)) {
              selected.delete(ancestor);
              const ancNode = nodeByPath.get(ancestor);
              if (ancNode) {
                for (const p of collectPaths(ancNode)) {
                  if (p !== path && !p.startsWith(path + '/')) selected.add(p);
                }
              }
              ancestorHandled = true;
              break;
            }
          }
          if (!ancestorHandled) paths.forEach(p => selected.delete(p));
        }
      } else if (!e.target.closest('button')) {
        selected.clear();
        const node = nodeByPath.get(row.dataset.path);
        const paths = node ? collectPaths(node) : [row.dataset.path];
        paths.forEach(p => selected.add(p));
      }
      draw();
    });
    document.getElementById('search').addEventListener('input', draw);
    document.getElementById('expandAll').addEventListener('click', () => { collapsed.clear(); draw(); });
    document.getElementById('collapseAll').addEventListener('click', () => { walk(tree,n=>{if(n.kind==='folder')collapsed.add(n.path);}); draw(); });
    document.getElementById('clearSelection').addEventListener('click', () => { selected.clear(); draw(); });
    document.getElementById('lockSelected').addEventListener('click', () => {
      const paths = minimalPaths([...selected]);
      if (!paths.length) { setStatus(false,'Select files or a folder first.'); return; }
      openProtectWizard(paths);
    });
    document.getElementById('unlockSelected')?.addEventListener('click', () => {
      const paths = minimalPaths([...selected]);
      if (!paths.length) { setStatus(false,'Select protected resources first.'); return; }
      vscode.postMessage({ type:'unlockSelected', paths });
    });
    document.getElementById('refreshLocks')?.addEventListener('click', () => vscode.postMessage({ type:'refresh' }));
    document.getElementById('runSim').addEventListener('click', () => vscode.postMessage({ type:'simulate', path:document.getElementById('simPath').value, action:document.getElementById('simAction').value }));
    document.getElementById('refreshAudit').addEventListener('click', () => vscode.postMessage({ type:'auditQuery' }));
    const create = () => vscode.postMessage({ type:'createPolicy' });
    document.getElementById('createPolicyTop')?.addEventListener('click', create);
    document.getElementById('createPolicy')?.addEventListener('click', create);
    document.getElementById('gotoLocks')?.addEventListener('click', () => showTab('locks'));
    document.querySelectorAll('[data-template]').forEach(btn => btn.addEventListener('click', () => vscode.postMessage({ type:'useTemplate', template: btn.dataset.template })));
    document.addEventListener('click', e => {
      const btn = e.target.closest('[data-policy-act]');
      if (!btn || !btn.closest('#policyGrid')) return;
      e.preventDefault();
      e.stopPropagation();
      const idx = parseInt(btn.dataset.policyIdx, 10);
      const p = policies[idx];
      if (!p) { setStatus(false, 'Policy not found.'); return; }
      const act = btn.dataset.policyAct;
      if (act === 'view') {
        const detail = document.getElementById('policyDetail');
        const permText = (p.actions && p.actions.length)
          ? p.actions.map(a => ({read:'View',edit:'Edit',create:'Create',delete:'Delete',rename:'Rename'}[a]||a)).join(' · ')
          : 'Edit · Create · Delete · Rename';
        detail.innerHTML = '<h3>'+esc(p.policy_name)+'</h3><p class="muted">'+esc(p.description||'')+'</p><p><b>'+esc((p.mode||'').toUpperCase())+'</b></p><p class="perm-summary"><b>Protected actions:</b> '+esc(permText)+'</p><p class="muted">'+(p.resources||[]).length+' resources</p><pre class="out">'+esc((p.resources||[]).join('\\n'))+'</pre><div class="toolbar"><button type="button" class="btn" id="gotoLocksFromPolicy">Apply on Locks tab</button></div>';
        document.getElementById('gotoLocksFromPolicy')?.addEventListener('click', () => showTab('locks'));
        detail.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        setStatus(true, 'Viewing policy "'+p.policy_name+'".');
        return;
      }
      if (act === 'edit') {
        vscode.postMessage({ type:'editPolicy', policyIdx: idx });
        return;
      }
      if (act === 'apply') {
        setStatus(true, 'Choose files in the dialog at the top of the window…');
        vscode.postMessage({ type:'applyPolicy', policyIdx: idx });
        return;
      }
      if (act === 'delete') {
        setStatus(true, 'Confirm delete in the dialog at the top of the window…');
        vscode.postMessage({ type:'deletePolicy', policyIdx: idx, policyId: p.policy_id, policyName: p.policy_name });
        return;
      }
    });
    document.getElementById('addRule')?.addEventListener('click', () => vscode.postMessage({ type:'addRule', path:document.getElementById('rulePath').value, mode:document.getElementById('ruleMode').value, password:document.getElementById('rulePassword').value }));
    let pendingRecoveryKey = '';
    document.getElementById('genRecovery')?.addEventListener('click', () => vscode.postMessage({ type:'securityGenerateRecovery' }));
    document.getElementById('regenRecovery')?.addEventListener('click', () => {
      if (!confirm('Generating a new recovery key will invalidate the previous key. Continue?')) return;
      vscode.postMessage({ type:'securityGenerateRecovery', regenerate: true });
    });
    document.getElementById('copyRecovery')?.addEventListener('click', () => vscode.postMessage({ type:'securityCopyRecovery', key: pendingRecoveryKey }));
    document.getElementById('saveRecovery')?.addEventListener('click', () => vscode.postMessage({ type:'securitySaveRecovery', key: pendingRecoveryKey }));
    document.getElementById('recoveryAck')?.addEventListener('change', e => {
      const btn = document.getElementById('confirmRecovery');
      if (btn) btn.disabled = !e.target.checked || !pendingRecoveryKey;
    });
    document.getElementById('confirmRecovery')?.addEventListener('click', () => {
      if (!pendingRecoveryKey) return;
      vscode.postMessage({ type:'securityConfirmRecovery', recoveryKey: pendingRecoveryKey });
      pendingRecoveryKey = '';
    });
    document.getElementById('changePassword')?.addEventListener('click', () => vscode.postMessage({
      type:'securityChangePassword',
      password: document.getElementById('curPassword').value,
      newPassword: document.getElementById('newPassword').value,
      confirm: document.getElementById('confirmPassword').value,
    }));
    document.getElementById('recoverPassword')?.addEventListener('click', () => vscode.postMessage({
      type:'securityRecover',
      recoveryKey: document.getElementById('recoverKey').value,
      newPassword: document.getElementById('recoverNew').value,
      confirm: document.getElementById('recoverConfirm').value,
    }));
    document.getElementById('lockAll')?.addEventListener('click', () => vscode.postMessage({ type:'securityLockAll' }));
    document.getElementById('restoreIntegrity')?.addEventListener('click', () => vscode.postMessage({ type:'securityRestoreIntegrity' }));
    document.getElementById('restoreIntegrityTop')?.addEventListener('click', () => vscode.postMessage({ type:'securityRestoreIntegrity' }));
    document.getElementById('defaultDuration')?.addEventListener('change', e => vscode.postMessage({ type:'securitySetDuration', duration: e.target.value }));
    window.addEventListener('message', e => {
      const d = e.data||{};
      if (d.type==='status') setStatus(d.ok, d.text);
      if (d.type==='simulateResult') document.getElementById('simOut').textContent = d.text||'';
      if (d.type==='auditResult') document.getElementById('auditOut').innerHTML = (d.events||[]).map(ev=>{
        const prov = ev.provenance_source ? '<br/><span class="muted">Provenance: '+ev.provenance_source.toUpperCase()+'</span>' : '';
        return '<div class="line"><b>'+ev.result+'</b> '+ev.operation+' · '+ev.path+prov+'<br/><span class="muted">'+ev.timestamp+'</span></div>';
      }).join('')||'<div class="muted">No events.</div>';
      if (d.type==='recoveryKey') {
        pendingRecoveryKey = d.key || '';
        const box = document.getElementById('recoveryBox');
        const display = document.getElementById('recoveryKeyDisplay');
        if (box) box.classList.remove('hidden');
        if (display) display.textContent = pendingRecoveryKey;
        const ack = document.getElementById('recoveryAck');
        if (ack) ack.checked = false;
        const btn = document.getElementById('confirmRecovery');
        if (btn) btn.disabled = true;
      }
    });
    draw();
  `;
}
