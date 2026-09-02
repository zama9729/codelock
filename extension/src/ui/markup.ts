export function shellStyles(): string {
  return `
    :root {
      --bg: var(--vscode-editor-background);
      --fg: var(--vscode-editor-foreground, var(--vscode-foreground));
      --muted: var(--vscode-descriptionForeground);
      --border: var(--vscode-widget-border, var(--vscode-panel-border, rgba(127,127,127,0.35)));
      --accent: var(--vscode-button-background);
      --accent-fg: var(--vscode-button-foreground);
      --input: var(--vscode-input-background);
      --input-fg: var(--vscode-input-foreground);
      --input-border: var(--vscode-input-border, var(--border));
      --link: var(--vscode-textLink-foreground);
      --danger: var(--vscode-errorForeground);
      --warn: var(--vscode-list-warningForeground, var(--vscode-charts-orange));
      --select: var(--vscode-list-activeSelectionBackground);
    }
    html, body {
      margin: 0;
      background: var(--bg);
      color: var(--fg);
      font-family: var(--vscode-font-family);
      font-size: var(--vscode-font-size, 14px);
      line-height: 1.6;
    }
    .doc {
      max-width: 860px;
      margin: 0 auto;
      padding: 28px 40px 72px;
      box-sizing: border-box;
    }
    h1 {
      font-size: 2em;
      font-weight: 600;
      margin: 0 0 8px;
      padding-bottom: 0.3em;
      border-bottom: 1px solid var(--border);
    }
    h2 {
      font-size: 1.35em;
      font-weight: 600;
      margin: 2em 0 10px;
      padding-bottom: 0.25em;
      border-bottom: 1px solid var(--border);
    }
    p { margin: 0 0 12px; }
    .muted, .sub { color: var(--muted); }
    .note {
      border-left: 4px solid var(--link);
      padding: 8px 12px;
      margin: 0 0 16px;
      background: color-mix(in srgb, var(--link) 8%, transparent);
    }
    .meta { color: var(--muted); margin-bottom: 20px; }
    input[type="search"], input[type="password"], input[type="text"], select {
      width: 100%;
      box-sizing: border-box;
      border: 1px solid var(--input-border);
      background: var(--input);
      color: var(--input-fg);
      border-radius: 2px;
      padding: 6px 10px;
      outline: none;
      font: inherit;
    }
    input:focus, select:focus { outline: 1px solid var(--vscode-focusBorder); }
    .row-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      margin: 10px 0;
    }
    button {
      border: 0;
      border-radius: 2px;
      padding: 5px 12px;
      cursor: pointer;
      font: inherit;
    }
    .btn { background: var(--vscode-button-secondaryBackground, color-mix(in srgb, var(--accent) 18%, var(--bg))); color: var(--vscode-button-secondaryForeground, var(--fg)); }
    .primary { background: var(--accent); color: var(--accent-fg); }
    .ghost { background: transparent; color: var(--link); padding: 4px 8px; }
    .danger { background: transparent; color: var(--danger); border: 1px solid color-mix(in srgb, var(--danger) 45%, var(--border)); }
    .twist {
      width: 22px;
      height: 22px;
      padding: 0;
      background: transparent;
      color: var(--muted);
      font-size: 11px;
      flex: 0 0 22px;
    }
    .twist.leaf { visibility: hidden; pointer-events: none; }
    .sel-count { margin-left: auto; font-size: 12px; }
    .row .icon { flex: 0 0 auto; width: 1.2em; text-align: center; }
    .row input[type="checkbox"] { flex: 0 0 auto; cursor: pointer; }
    .empty-row { color: var(--muted); cursor: default; padding: 12px; }
    .tree {
      margin: 8px 0 12px;
      border: 1px solid var(--border);
      max-height: 420px;
      overflow: auto;
      background: var(--bg);
    }
    .row {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 3px 8px;
      cursor: pointer;
      min-height: 24px;
    }
    .row:hover { background: var(--vscode-list-hoverBackground); }
    .row.selected { background: var(--select); }
    .row.locked {
      background: color-mix(in srgb, var(--warn) 22%, transparent);
    }
    .row.covered:not(.locked) {
      background: color-mix(in srgb, var(--warn) 12%, transparent);
    }
    .row .name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .badge {
      font-size: 11px;
      color: var(--warn);
      white-space: nowrap;
    }
    .badge.open { color: var(--vscode-testing-iconPassed, #3d9a50); }
    .row.unlocked {
      background: color-mix(in srgb, var(--vscode-testing-iconPassed, #3d9a50) 14%, transparent);
    }
    .act { flex: 0 0 auto; }
    .inline {
      display: none;
      gap: 8px;
      padding: 8px 12px 12px 40px;
      border-bottom: 1px solid var(--border);
      background: color-mix(in srgb, var(--link) 6%, var(--bg));
    }
    .inline.show { display: grid; }
    .presets { display: grid; gap: 8px; margin: 12px 0; }
    .preset {
      text-align: left;
      background: transparent;
      border: 1px solid var(--border);
      padding: 10px 12px;
      color: inherit;
    }
    .preset:hover { border-color: var(--link); }
    .preset b { display: block; margin-bottom: 2px; }
    .preset span { color: var(--muted); font-size: 12px; }
    .rules { margin: 8px 0 16px; }
    .rule {
      display: flex;
      gap: 10px;
      padding: 4px 0;
      border-bottom: 1px solid color-mix(in srgb, var(--border) 60%, transparent);
    }
    pre.out {
      white-space: pre-wrap;
      font-family: var(--vscode-editor-font-family);
      font-size: 12px;
      line-height: 1.45;
      background: var(--input);
      border: 1px solid var(--border);
      padding: 10px 12px;
      min-height: 48px;
    }
    .status { min-height: 18px; color: var(--muted); margin: 8px 0; }
    .status.ok { color: var(--fg); }
    .status.err { color: var(--danger); }
    .footer { display: flex; gap: 10px; margin-top: 28px; }
    .brand {
      display: flex;
      align-items: center;
      gap: 14px;
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
    }
    .brand img { width: 48px; height: 48px; border-radius: 8px; }
    .brand h1 { border: 0; margin: 0; padding: 0; font-size: 1.75em; }
    .tabs {
      display: flex;
      gap: 4px;
      margin: 0 0 20px;
      border-bottom: 1px solid var(--border);
    }
    .tab {
      background: transparent;
      color: var(--muted);
      border: 0;
      border-bottom: 2px solid transparent;
      border-radius: 0;
      padding: 8px 14px;
      margin-bottom: -1px;
    }
    .tab.active { color: var(--fg); border-bottom-color: var(--link); }
    .panel { display: none; }
    .panel.active { display: block; }
    .mode-pill {
      font-size: 11px;
      padding: 1px 6px;
      border-radius: 3px;
      background: color-mix(in srgb, var(--link) 12%, transparent);
      text-transform: uppercase;
    }
    .audit {
      font-family: var(--vscode-editor-font-family);
      font-size: 12px;
      max-height: 360px;
      overflow: auto;
      border: 1px solid var(--border);
      padding: 8px 10px;
    }
    .audit .line { padding: 4px 0; border-bottom: 1px solid color-mix(in srgb, var(--border) 50%, transparent); }
    .vault-out { margin-top: 8px; }
    .vault-row { display: flex; gap: 12px; padding: 6px 0; border-bottom: 1px solid color-mix(in srgb, var(--border) 40%, transparent); }
    .vault-row code { font-family: var(--vscode-editor-font-family); }
    .policy-header { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; margin-bottom:20px; }
    .policy-section { margin: 0 0 28px; }
    .section-title { margin: 0 0 12px; font-size: 1.1em; font-weight: 600; }
    .section-lead { margin: -6px 0 14px; }
    .policy-grid { display:grid; gap:14px; margin: 0 0 8px; }
    .pcard {
      border:1px solid var(--border);
      border-left:4px solid var(--policy-accent, var(--link));
      padding:16px 18px;
      border-radius:6px;
      background: color-mix(in srgb, var(--policy-accent, var(--link)) 4%, var(--bg));
      box-shadow: 0 1px 2px color-mix(in srgb, var(--border) 40%, transparent);
    }
    .pcard-top { display:flex; gap:12px; align-items:flex-start; margin-bottom:10px; }
    .pcard-icon { font-size:1.5em; line-height:1; flex:0 0 auto; }
    .pcard-info { flex:1; min-width:0; }
    .pcard-title { margin:0 0 4px; font-size:1.05em; font-weight:600; }
    .pcard-desc { margin:0; font-size:13px; color:var(--muted); line-height:1.45; }
    .pcard-meta { display:flex; gap:10px; align-items:center; margin:0 0 14px; font-size:12px; flex-wrap:wrap; }
    .resource-count { color:var(--muted); }
    .pcard-actions { display:flex; flex-wrap:wrap; gap:8px; }
    .btn.sm { padding:4px 12px; font-size:12px; }
    .btn.danger-outline {
      background: transparent;
      color: var(--danger);
      border: 1px solid color-mix(in srgb, var(--danger) 50%, var(--border));
    }
    .btn.danger-outline:hover { background: color-mix(in srgb, var(--danger) 10%, transparent); }
    .mode-pill.mode-password { background: color-mix(in srgb, #4A90D9 18%, transparent); }
    .mode-pill.mode-block { background: color-mix(in srgb, #E74C3C 18%, transparent); }
    .mode-pill.mode-warn { background: color-mix(in srgb, #F39C12 20%, transparent); }
    .policy-legend { display:flex; flex-wrap:wrap; gap:8px; margin:8px 0 12px; }
    .legend-chip {
      font-size:12px;
      padding:3px 10px;
      border-radius:12px;
      border:2px solid;
      white-space:nowrap;
    }
    .policy-chip {
      font-size:11px;
      padding:1px 8px;
      border-radius:10px;
      border:1px solid;
      white-space:nowrap;
      flex:0 0 auto;
    }
    .policy-pick-label { font-size:12px; color:var(--muted); margin:0; }
    #policyPick { width:auto; min-width:160px; flex:0 1 auto; }
    .row.has-policy { border-bottom:1px solid color-mix(in srgb, var(--border) 70%, transparent); }
    .templates { display:grid; gap:10px; margin: 0; }
    .template-card {
      display:flex;
      justify-content:space-between;
      gap:16px;
      align-items:center;
      border:1px solid var(--border);
      padding:14px 16px;
      border-radius:6px;
      background: color-mix(in srgb, var(--bg) 96%, var(--link));
    }
    .template-body { flex:1; min-width:0; }
    .template-title { font-weight:600; margin-bottom:4px; }
    .template-summary { margin:0; font-size:13px; line-height:1.45; }
    .template-btn { flex:0 0 auto; white-space:nowrap; }
    .empty-state {
      border:1px dashed var(--border);
      padding:28px 24px;
      text-align:center;
      margin: 0 0 8px;
      border-radius:6px;
      background: color-mix(in srgb, var(--link) 4%, var(--bg));
    }
    .empty-state h3 { margin:0 0 8px; }
    .empty-actions { display:flex; gap:10px; justify-content:center; flex-wrap:wrap; margin-top:16px; }
    .empty { border:1px dashed var(--border); padding:24px; text-align:center; margin:12px 0; }
    .advanced { margin-top:20px; padding:12px; border:1px solid var(--border); }
    .policy-detail {
      margin-top:12px;
      padding:14px 16px;
      border:1px solid var(--border);
      border-radius:6px;
      background: color-mix(in srgb, var(--link) 5%, var(--bg));
    }
    .sec-status { border:1px solid var(--border); padding:12px 14px; margin:12px 0 16px; border-radius:4px; }
    .sec-row { display:flex; gap:10px; align-items:center; padding:4px 0; font-size:13px; }
    .sec-row.ok .sec-icon { color: var(--vscode-testing-iconPassed, #3d9a50); }
    .sec-row.warn .sec-icon { color: var(--warn); }
    .sec-card { border:1px solid var(--border); padding:14px 16px; margin:12px 0; border-radius:4px; }
    .sec-card h3 { margin:0 0 8px; font-size:1.05em; }
    .field-label { display:block; font-size:12px; color:var(--muted); margin:8px 0 4px; }
    .recovery-box { margin-top:12px; padding:12px; border:1px dashed var(--border); }
    .recovery-box.hidden { display:none; }
    .recovery-key { font-size:15px; letter-spacing:0.05em; text-align:center; }
    .ack { display:flex; gap:8px; align-items:center; margin:10px 0; font-size:13px; }
    .warn-box { border-left:4px solid var(--warn); padding:10px 12px; margin:12px 0; }
    .perm-summary { font-size:12px; margin: 8px 0 0; letter-spacing: 0.02em; }
    .protect-wizard {
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px 18px;
      margin: 0 0 16px;
      background: color-mix(in srgb, var(--link) 6%, var(--bg));
    }
    .protect-wizard.hidden { display: none; }
    .wizard-head h3 { margin: 0 0 4px; font-size: 1.1em; }
    .wizard-targets { font-size: 13px; margin-bottom: 10px; word-break: break-all; }
    .preset-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 14px; }
    .perm-fieldset { border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px 12px; margin: 12px 0; }
    .perm-fieldset legend { padding: 0 6px; font-size: 12px; color: var(--muted); }
    .perm-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; font-size: 13px; }
    .perm-hint { margin: 8px 0 0; font-size: 12px; }
    .password-fields.hidden { display: none; }
    .password-fields input { margin-bottom: 8px; }
    .policy-save-details { margin: 12px 0; font-size: 13px; }
    .policy-save-details input { margin-top: 8px; }
    .wizard-actions { margin-top: 12px; }
    .integrity-banner {
      display:flex;
      justify-content:space-between;
      align-items:center;
      gap:16px;
      border:1px solid color-mix(in srgb, var(--warn) 55%, var(--border));
      border-left:4px solid var(--warn);
      background: color-mix(in srgb, var(--warn) 10%, var(--bg));
      padding:12px 14px;
      margin:0 0 14px;
      border-radius:4px;
    }
    .integrity-banner p { margin:4px 0 0; font-size:13px; }
  `;
}

export function htmlPage(title: string, body: string, script: string, cspSource = ""): string {
  const imgSrc = cspSource ? ` img-src ${cspSource};` : "";
  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';${imgSrc}" />
  <title>${title}</title>
  <style>${shellStyles()}</style>
</head>
<body>
  ${body}
  <script>
    const vscode = acquireVsCodeApi();
    ${script}
  </script>
</body>
</html>`;
}
