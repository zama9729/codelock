"use strict";

const fs = require("fs");
const path = require("path");

const extensionRoot = path.join(__dirname, "..");
const sourceRoot = path.join(extensionRoot, "..", "core", "codelock");
const targetRoot = path.join(extensionRoot, "python", "codelock");

function copyDir(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    if (entry.name === "__pycache__" || entry.name.endsWith(".pyc")) {
      continue;
    }
    const from = path.join(src, entry.name);
    const to = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDir(from, to);
    } else {
      fs.copyFileSync(from, to);
    }
  }
}

function removeDir(dir) {
  if (!fs.existsSync(dir)) {
    return;
  }
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const target = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      removeDir(target);
    } else {
      fs.unlinkSync(target);
    }
  }
  fs.rmdirSync(dir);
}

if (!fs.existsSync(sourceRoot)) {
  console.error(`Engine source not found: ${sourceRoot}`);
  process.exit(1);
}

removeDir(path.join(extensionRoot, "python"));
copyDir(sourceRoot, targetRoot);
console.log(`Bundled engine to ${targetRoot}`);
