export interface PasswordGroupOption {
  lock_id: string;
  name: string;
}

export function protectWizardHtml(): string {
  return `
    <div id="protectWizard" class="protect-wizard hidden" aria-label="Protect resources">
      <div class="wizard-head">
        <h3>Protect resources</h3>
        <p class="muted">Permissions apply after the password is successfully verified.</p>
      </div>
      <div class="wizard-selected">
        <span class="field-label">Selected</span>
        <ul id="protectTargets" class="wizard-targets"></ul>
      </div>
      <fieldset class="mode-fieldset">
        <legend>Protection</legend>
        <label><input type="radio" name="protectMode" value="password" checked /> Password protect</label>
        <label><input type="radio" name="protectMode" value="block" /> Block completely</label>
      </fieldset>
      <div id="passwordFields" class="password-fields">
        <label class="field-label" for="protectPass">Password</label>
        <input id="protectPass" type="password" placeholder="Password" autocomplete="new-password" />
        <label class="field-label" for="protectConfirm">Confirm password</label>
        <input id="protectConfirm" type="password" placeholder="Confirm password" autocomplete="new-password" />
        <span class="field-label">Password group</span>
        <label><input type="radio" name="groupMode" value="new" checked /> Create new group</label>
        <input id="groupNameNew" type="text" placeholder="Group name (e.g. Production)" />
        <label><input type="radio" name="groupMode" value="existing" /> Use existing group</label>
        <select id="groupExisting" disabled></select>
      </div>
      <fieldset class="perm-fieldset">
        <legend>Permissions</legend>
        <div class="perm-grid">
          <label><input type="checkbox" id="permView" checked /> View</label>
          <label><input type="checkbox" id="permEdit" checked /> Edit</label>
          <label><input type="checkbox" id="permRename" checked /> Rename</label>
          <label><input type="checkbox" id="permDelete" checked /> Delete</label>
        </div>
      </fieldset>
      <div class="toolbar wizard-actions">
        <button type="button" class="primary" id="applyProtect">Protect</button>
        <button type="button" class="btn" id="cancelProtect">Cancel</button>
      </div>
    </div>`;
}

export function protectWizardScript(): string {
  return `
    const wizard = document.getElementById('protectWizard');
    let wizardPaths = [];
    let passwordGroups = [];
    function currentMode() {
      const picked = document.querySelector('input[name="protectMode"]:checked');
      return picked ? picked.value : 'password';
    }
    function togglePasswordFields() {
      const show = currentMode() === 'password';
      document.getElementById('passwordFields').classList.toggle('hidden', !show);
    }
    function toggleGroupFields() {
      const useExisting = document.querySelector('input[name="groupMode"]:checked')?.value === 'existing';
      document.getElementById('groupNameNew').disabled = useExisting;
      document.getElementById('groupExisting').disabled = !useExisting;
    }
    function setPasswordGroups(groups) {
      passwordGroups = groups || [];
      const select = document.getElementById('groupExisting');
      select.innerHTML = passwordGroups.map(g =>
        '<option value="' + g.lock_id + '">' + escapeHtml(g.name) + '</option>'
      ).join('');
      document.querySelector('input[name="groupMode"][value="existing"]').disabled = passwordGroups.length === 0;
    }
    function readPermissions() {
      const actions = [];
      if (document.getElementById('permView').checked) actions.push('read');
      if (document.getElementById('permEdit').checked) actions.push('edit');
      if (document.getElementById('permRename').checked) actions.push('rename');
      if (document.getElementById('permDelete').checked) actions.push('delete');
      return actions;
    }
    function openProtectWizard(paths) {
      wizardPaths = paths || [];
      if (!wizardPaths.length) { setStatus(false, 'Select files or folders first.'); return; }
      const list = document.getElementById('protectTargets');
      list.innerHTML = wizardPaths.map(p => '<li>' + escapeHtml(p) + '</li>').join('');
      document.querySelector('input[name="protectMode"][value="password"]').checked = true;
      document.querySelector('input[name="groupMode"][value="new"]').checked = true;
      document.getElementById('protectPass').value = '';
      document.getElementById('protectConfirm').value = '';
      document.getElementById('groupNameNew').value = '';
      document.getElementById('permView').checked = true;
      document.getElementById('permEdit').checked = true;
      document.getElementById('permRename').checked = true;
      document.getElementById('permDelete').checked = true;
      togglePasswordFields();
      toggleGroupFields();
      wizard.classList.remove('hidden');
      wizard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    function closeProtectWizard() {
      wizard.classList.add('hidden');
      wizardPaths = [];
    }
    document.querySelectorAll('input[name="protectMode"]').forEach(el => el.addEventListener('change', togglePasswordFields));
    document.querySelectorAll('input[name="groupMode"]').forEach(el => el.addEventListener('change', toggleGroupFields));
    document.getElementById('cancelProtect')?.addEventListener('click', closeProtectWizard);
    document.getElementById('applyProtect')?.addEventListener('click', () => {
      const mode = currentMode();
      const actions = readPermissions();
      if (!actions.length) { setStatus(false, 'Select at least one permission.'); return; }
      let password;
      let groupName;
      let lockId;
      if (mode === 'password') {
        password = document.getElementById('protectPass').value;
        const confirm = document.getElementById('protectConfirm').value;
        if (!password) { setStatus(false, 'Password is required.'); return; }
        if (password !== confirm) { setStatus(false, 'Passwords do not match.'); return; }
        const useExisting = document.querySelector('input[name="groupMode"]:checked')?.value === 'existing';
        if (useExisting) {
          lockId = document.getElementById('groupExisting').value;
          const group = passwordGroups.find(g => g.lock_id === lockId);
          groupName = group ? group.name : '';
        } else {
          groupName = document.getElementById('groupNameNew').value.trim();
          if (!groupName) { setStatus(false, 'Enter a name for the new password group.'); return; }
        }
      }
      vscode.postMessage({
        type: 'protectApply',
        paths: wizardPaths,
        mode,
        actions,
        password: password || undefined,
        groupName,
        lockId,
      });
      closeProtectWizard();
    });
    window.addEventListener('message', e => {
      if (e.data?.type === 'openProtectWizard' && Array.isArray(e.data.paths)) {
        if (e.data.groups) setPasswordGroups(e.data.groups);
        openProtectWizard(e.data.paths);
        showTab('locks');
      }
      if (e.data?.type === 'passwordGroups' && Array.isArray(e.data.groups)) {
        setPasswordGroups(e.data.groups);
      }
    });
    function escapeHtml(value) {
      return String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
  `;
}
