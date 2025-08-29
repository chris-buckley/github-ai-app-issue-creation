# manifest_ui.py
from __future__ import annotations
import json
from html import escape
from typing import Dict


def _prettify_json(data: Dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


def render_manifest_start_page(
    *,
    manifest: Dict,
    action_url: str,
    external_base_url: str,
    default_app_name: str,
) -> str:
    """
    Returns a self-contained HTML page with:
     - Step 1: Create test repo (no issue)
     - Step 2: Pretty JSON manifest editor (create App)
     - Step 3: Create a test issue to trigger webhook
    """
    pretty = _prettify_json(manifest)
    embedded_json = escape(json.dumps(manifest, ensure_ascii=False))

    webhook_url = f"{external_base_url}/webhook"
    callback_url = f"{external_base_url}/manifest/callback"
    events = ", ".join(manifest.get("default_events", []))
    perms = manifest.get("default_permissions", {})
    perms_str = ", ".join(f"{k}: {v}" for k, v in perms.items())

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Register GitHub App from Manifest</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root {{
    --bg: #0b0f14;
    --panel: #111821;
    --ink: #dbe6f2;
    --muted: #9fb3c8;
    --accent: #6ea8fe;
    --ok: #89d185;
    --warn: #e8c169;
    --err: #ff8787;
    --code-bg: #0d1117;
    --border: #263346;
    --hover-bg: #1a2332;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px;
    font: 14.5px/1.45 system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, Noto Sans, Arial, "Apple Color Emoji", "Segoe UI Emoji";
    background: var(--bg);
    color: var(--ink);
    min-height: 100vh;
  }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}

  .container {{
    max-width: 1280px;
    margin: 0 auto;
    padding: 0 16px;
  }}

  .hdr {{
    margin-bottom: 24px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border);
  }}
  .hdr h1 {{
    margin: 0 0 8px;
    font-size: 28px;
    font-weight: 700;
    background: linear-gradient(135deg, #6ea8fe 0%, #89d185 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }}
  .hdr .sub {{
    color: var(--muted);
    font-size: 15px;
    line-height: 1.6;
  }}

  .grid {{
    display: grid;
    gap: 24px;
    grid-template-columns: 1fr;
  }}

  @media (min-width: 768px) {{
    .grid {{
      grid-template-columns: 1.3fr 1fr;
    }}
  }}

  @media (min-width: 1024px) {{
    .grid {{
      grid-template-columns: 1.5fr 1fr;
    }}
  }}

  .card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  }}

  .card h2 {{
    margin: 0 0 16px;
    font-size: 18px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 8px;
  }}

  .card h2::before {{
    content: '';
    display: inline-block;
    width: 4px;
    height: 20px;
    background: linear-gradient(180deg, var(--accent) 0%, var(--ok) 100%);
    border-radius: 2px;
  }}

  .kv {{
    margin: 12px 0;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  .kv .row {{
    display: grid;
    grid-template-columns: 140px 1fr;
    gap: 12px;
    padding: 10px 8px;
    border-bottom: 1px solid rgba(38, 51, 70, 0.5);
    transition: background 0.2s;
  }}
  .kv .row:hover {{
    background: var(--hover-bg);
    border-radius: 6px;
  }}
  .kv .row:last-child {{ border-bottom: none; }}
  .kv .row > div:first-child {{ color: var(--muted); font-size: 13px; font-weight: 500; }}
  .kv .row > div:last-child {{ word-break: break-all; }}

  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; color: var(--accent); }}

  .pill {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: rgba(110, 168, 254, 0.1);
    color: var(--accent);
    font-size: 12px;
    font-weight: 500;
  }}

  .editor-section {{ display: flex; flex-direction: column; gap: 12px; width: 100%; }}
  .btns {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 0; }}

  button {{
    cursor: pointer;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: #1a2332;
    color: var(--ink);
    padding: 8px 14px;
    font-weight: 500;
    font-size: 13px;
    transition: all 0.2s;
    white-space: nowrap;
  }}
  button:hover:not(:disabled) {{
    background: #243042;
    border-color: var(--accent);
    transform: translateY(-1px);
    box-shadow: 0 2px 8px rgba(110, 168, 254, 0.2);
  }}
  button.primary {{
    background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%);
    border-color: #3b82f6;
    color: white;
    font-weight: 600;
    padding: 10px 20px;
    font-size: 14px;
  }}
  button.primary:hover:not(:disabled) {{
    background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
    box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
  }}
  button:disabled {{ opacity: 0.5; cursor: not-allowed; }}

  .editor-wrapper {{ position: relative; width: 100%; }}
  textarea.manifest {{
    width: 100%;
    min-height: 420px;
    max-height: 600px;
    resize: vertical;
    background: var(--code-bg);
    color: #c9def5;
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px;
    line-height: 1.5;
    font-size: 13px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    white-space: pre;
    overflow-wrap: normal;
    overflow-x: auto;
  }}
  textarea.manifest:focus {{ outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(110, 168, 254, 0.1); }}

  .status {{
    padding: 8px 12px;
    font-size: 13px;
    color: var(--muted);
    background: rgba(15, 23, 34, 0.5);
    border-radius: 8px;
    border: 1px solid var(--border);
    display: flex;
    align-items: center;
    gap: 6px;
  }}
  .status.ok {{ color: var(--ok); background: rgba(137, 209, 133, 0.1); border-color: rgba(137, 209, 133, 0.3); }}
  .status.err {{ color: var(--err); background: rgba(255, 135, 135, 0.1); border-color: rgba(255, 135, 135, 0.3); }}
  .status::before {{ content: '💡'; font-size: 14px; }}
  .status.ok::before {{ content: '✅'; }}
  .status.err::before {{ content: '⚠️'; }}

  pre.ascii {{
    background: #0d1520;
    border: 1px dashed var(--border);
    padding: 14px;
    border-radius: 8px;
    overflow: auto;
    font-size: 12px;
    line-height: 1.4;
    color: var(--muted);
  }}

  code.inline {{
    background: rgba(110, 168, 254, 0.1);
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgba(110, 168, 254, 0.2);
    color: var(--accent);
    font-size: 12px;
  }}

  .footnote {{ color: var(--muted); font-size: 13px; margin-top: 12px; padding: 12px; background: rgba(15, 23, 34, 0.3); border-radius: 8px; border-left: 3px solid var(--accent); }}

  details {{ margin-top: 16px; padding: 12px; background: rgba(15, 23, 34, 0.3); border-radius: 8px; border: 1px solid var(--border); }}
  details summary {{ cursor: pointer; font-weight: 600; color: var(--accent); user-select: none; }}
  details summary:hover {{ text-decoration: underline; }}
  details p {{ margin: 12px 0 0; line-height: 1.6; color: var(--muted); }}
  details ul {{ margin: 8px 0 0; padding-left: 20px; color: var(--muted); }}
  details li {{ margin: 4px 0; }}

  .submit-section {{ margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border); }}

  /* Simple form inputs */
  .form-row {{ display: grid; grid-template-columns: 160px 1fr; gap: 12px; align-items: center; margin-bottom: 10px; }}
  input[type="text"], textarea {{
    width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--border);
    background: #0d1117; color: #c9def5;
  }}
  textarea {{ min-height: 90px; white-space: pre-wrap; }}
  .mini {{ font-size: 12px; color: var(--muted); }}
  .linkish {{ color: var(--accent); word-break: break-all; }}
  .btn-row {{ display: flex; gap: 8px; flex-wrap: wrap; }}
</style>
</head>
<body>
<div class="container">
  <div class="hdr">
    <h1>Register GitHub App from Manifest</h1>
    <div class="sub">Step 1: create a test repo → Step 2: create & install the App → Step 3: open a test issue to trigger the webhook.</div>
  </div>

  <!-- Step 1: Create a test repo -->
  <div class="card" id="step1-card">
    <h2>Step 1 — Create a test repository</h2>
    <div class="status" id="whoami-status">Checking your PAT (GH_PAT)…</div>
    <div class="kv" id="whoami-kv" style="display:none; margin-top:12px;">
      <div class="row"><div>Authenticated as</div><div><span class="mono" id="whoami-login"></span></div></div>
      <div class="row"><div>Scopes</div><div><span class="mono" id="whoami-scopes"></span></div></div>
    </div>

    <div style="margin-top:12px;">
      <div class="form-row">
        <div>Repo name</div>
        <div><input id="repo-name" type="text" value="issue-sandbox" /></div>
      </div>
      <div class="form-row">
        <div>Org (optional)</div>
        <div><input id="repo-org" type="text" placeholder="your-org (leave empty for personal)" /></div>
      </div>
      <div class="form-row">
        <div>Private?</div>
        <div><input id="repo-private" type="checkbox" checked /></div>
      </div>
      <div class="mini">We’ll call GitHub’s REST API using your GH_PAT to create the repository.</div>

      <div style="margin-top:12px;">
        <button class="primary" id="btn-create-repo" disabled>Create test repo →</button>
      </div>

      <div style="margin-top:12px; display:none;" id="create-repo-result" class="status ok"></div>
    </div>

    <details style="margin-top:14px;">
      <summary><strong>What happens here?</strong></summary>
      <p>We verify GH_PAT, then call <code class="inline">POST /user/repos</code> or <code class="inline">POST /orgs/&lt;org&gt;/repos</code> to create the repo.</p>
      <pre class="ascii">Browser           Server                 GitHub
│                 │                      │
├── GET /whoami ──┼─────────────────────>│  validates PAT
│                 │<─────────────────────┤  {{ login, scopes }}
│                 │                      │
├── POST /create-test-repo ─────────────>│  create repo
│                 │<─────────────────────┤  {{ repo_url }}</pre>
    </details>
  </div>

  <div class="grid" style="margin-top:24px;">
    <!-- Left: Editor (Step 2) -->
    <div class="card">
      <h2>Step 2 — Review & Create GitHub App (Manifest)</h2>
      <div class="editor-section">
        <div class="btns">
          <button type="button" onclick="beautify()" title="Format JSON with proper indentation">🎨 Beautify</button>
          <button type="button" onclick="validate()" title="Check if JSON is valid">✓ Validate</button>
          <button type="button" onclick="copyJSON()" title="Copy JSON to clipboard">📋 Copy JSON</button>
          <button type="button" onclick="resetJSON()" title="Reset to default configuration">↺ Reset to defaults</button>
        </div>

        <form id="manifest-form" action="{escape(action_url)}" method="post">
          <div class="editor-wrapper">
            <textarea class="manifest" id="manifest" name="manifest" spellcheck="false" autocomplete="off">{escape(pretty)}</textarea>
          </div>
          <div id="status" class="status">Ready to configure your GitHub App</div>

          <div class="submit-section">
            <button class="primary" type="submit">Create GitHub App →</button>
            <div class="footnote">
              This will POST the manifest JSON to GitHub's app creation endpoint. GitHub will then redirect back to <code class="inline">{escape(callback_url)}</code> with credentials.
            </div>
          </div>
        </form>
      </div>
    </div>

    <!-- Right: Context -->
    <div>
      <div class="card">
        <h2>Configuration Preview</h2>
        <div class="kv">
          <div class="row"><div>App name</div><div><span class="mono">{escape(default_app_name)}</span></div></div>
          <div class="row"><div>Public URL</div><div><span class="mono">{escape(external_base_url)}</span></div></div>
          <div class="row"><div>Webhook URL</div><div><span class="mono">{escape(webhook_url)}</span></div></div>
          <div class="row"><div>Redirect URL</div><div><span class="mono">{escape(callback_url)}</span></div></div>
          <div class="row"><div>Events</div><div><span class="mono">{escape(events)}</span></div></div>
          <div class="row"><div>Permissions</div><div><span class="mono">{escape(perms_str)}</span></div></div>
          <div class="row"><div>Visibility</div><div><span class="pill">Private</span></div></div>
          <div class="row"><div>OAuth on install</div><div><span class="pill">Disabled</span></div></div>
        </div>
      </div>

      <div class="card" style="margin-top: 16px;">
        <h2>How It Works</h2>
        <pre class="ascii">Step 1: Create test repo
Step 2: Create GitHub App via Manifest
Step 2½: Install App on the account (All repos or Selected repos)
Step 3: Create a NEW issue to trigger webhook</pre>

        <details open>
          <summary><strong>What's a manifest?</strong></summary>
          <p>A manifest is a JSON configuration that pre-fills GitHub's App creation form. After you confirm on GitHub,
          they redirect back with a one-time code. Your server exchanges this code for the App's credentials
          (private key, webhook secret, ID, and slug), which are saved to <code class="inline">.env</code>.</p>
        </details>
      </div>
    </div>
  </div>

  <!-- Step 3: Create a test issue to trigger the App -->
  <div class="card" id="step3-card" style="margin-top:24px;">
    <h2>Step 3 — Create a test issue (triggers the App)</h2>
    <div class="status" id="install-status">Waiting for input…</div>

    <div style="margin-top:12px;">
      <div class="form-row">
        <div>Owner (user/org)</div>
        <div><input id="issue-owner" type="text" placeholder="e.g. your-username or your-org" /></div>
      </div>
      <div class="form-row">
        <div>Repo</div>
        <div><input id="issue-repo" type="text" placeholder="e.g. issue-sandbox" /></div>
      </div>
      <div class="btn-row" style="margin: 8px 0 12px;">
        <button id="btn-check-install">Check app installation</button>
        <button id="btn-add-repo" disabled>Add repo to installation</button>
      </div>

      <div class="form-row">
        <div>Issue title</div>
        <div><input id="issue-title" type="text" value="Policy check: quick smoke test" /></div>
      </div>
      <div class="form-row">
        <div>Issue body</div>
        <div><textarea id="issue-body" placeholder="Describe something that should pass/fail your policy…"></textarea></div>
      </div>
      <div class="btn-row" style="margin-top:8px;">
        <button class="primary" id="btn-create-issue" disabled>Create test issue →</button>
      </div>

      <div style="margin-top:12px; display:none;" id="create-issue-result" class="status ok"></div>
    </div>

    <details style="margin-top:14px;">
      <summary><strong>What happens here?</strong></summary>
      <pre class="ascii">Browser           Server                          GitHub
│                 │                               │
├── GET /check-installation ─────────────────────>│  find account install, repo auth?
│                 │<──────────────────────────────┤  {{ app_installed_on_account, repo_authorized }}
│                 │                               │
├── POST /add-repo-to-installation ──────────────>│  authorize repo (selected mode)
│                 │<──────────────────────────────┤  {{ ok }}
│                 │                               │
├── POST /create-issue ──────────────────────────>│  create the issue
│                 │<──────────────────────────────┤  {{ issue_url }}
│                 │                               │
└── webhook: issues.opened  ─────────────────────>│  App reads, applies policy, comments</pre>
    </details>
  </div>
</div>

<!-- Embed canonical manifest for reset -->
<script type="application/json" id="default-manifest">{embedded_json}</script>
<script>
  const textarea = document.getElementById('manifest');
  const statusEl = document.getElementById('status');

  // ---- Step 1 interactivity ----
  const whoamiStatus = document.getElementById('whoami-status');
  const whoamiKV = document.getElementById('whoami-kv');
  const whoamiLogin = document.getElementById('whoami-login');
  const whoamiScopes = document.getElementById('whoami-scopes');

  const btnCreateRepo = document.getElementById('btn-create-repo');
  const repoNameEl = document.getElementById('repo-name');
  const repoOrgEl = document.getElementById('repo-org');
  const repoPrivateEl = document.getElementById('repo-private');
  const createRepoResult = document.getElementById('create-repo-result');

  // ---- Step 3 interactivity ----
  const installStatus = document.getElementById('install-status');
  const issueOwnerEl = document.getElementById('issue-owner');
  const issueRepoEl = document.getElementById('issue-repo');
  const issueTitleEl = document.getElementById('issue-title');
  const issueBodyEl = document.getElementById('issue-body');
  const btnCheckInstall = document.getElementById('btn-check-install');
  const btnAddRepo = document.getElementById('btn-add-repo');
  const btnCreateIssue = document.getElementById('btn-create-issue');
  const createIssueResult = document.getElementById('create-issue-result');

  // state carried from Step 1
  let lastOwner = '';
  let lastRepo = '';

  function setWhoamiStatus(text, ok) {{
    whoamiStatus.textContent = text;
    whoamiStatus.className = 'status ' + (ok === true ? 'ok' : ok === false ? 'err' : '');
  }}

  function setInstallStatus(text, ok) {{
    installStatus.textContent = text;
    installStatus.className = 'status ' + (ok === true ? 'ok' : ok === false ? 'err' : '');
  }}

  async function checkPAT() {{
    try {{
      const res = await fetch('/dev/whoami');
      const data = await res.json();
      if (!data.ok) {{
        setWhoamiStatus(data.error || 'GH_PAT not configured', false);
        btnCreateRepo.disabled = true;
        return;
      }}
      whoamiKV.style.display = 'block';
      whoamiLogin.textContent = data.login || '(unknown)';
      whoamiScopes.textContent = data.scopes || '(not reported)';
      setWhoamiStatus('GH_PAT looks good — you can create a test repo now.', true);
      btnCreateRepo.disabled = false;
    }} catch (e) {{
      setWhoamiStatus('Failed to verify PAT: ' + e.message, false);
      btnCreateRepo.disabled = true;
    }}
  }}

  async function createTestRepo() {{
  // Reset UI state
  createRepoResult.style.display = 'none';
  btnCreateRepo.disabled = true;
  btnCreateRepo.textContent = 'Creating…';

  // Build payload (match server model; include a default description)
  const payload = {{
    name: (repoNameEl.value || 'issue-sandbox').trim(),
    org: (repoOrgEl.value || '').trim() || null,
    private: !!repoPrivateEl.checked,
    description: 'Local issues webhook demo'
  }};

  // Helper: read FastAPI/GitHub error bodies (handles {{detail}}, {{message}}, or raw text)
  async function readError(res) {{
    let msg = `HTTP ${{res.status}}`;
    try {{
      const t = await res.text();
      try {{
        const j = JSON.parse(t);
        msg += j.detail ? `: ${{j.detail}}`
             : j.message ? `: ${{j.message}}`
             : `: ${{t}}`;
      }} catch (_) {{
        msg += `: ${{t}}`;
      }}
    }} catch (_) {{}}
    return msg;
  }}

  try {{
    const res = await fetch('/dev/create-test-repo', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(payload)
    }});

    // If FastAPI propagated a non-2xx from GitHub (e.g., 422), show the real reason
    if (!res.ok) {{
      throw new Error(await readError(res));
    }}

    const data = await res.json();
    if (!data || data.ok !== true) {{
      throw new Error((data && data.error) ? data.error : 'Unexpected response');
    }}

    // Remember owner/repo for Step 3
    lastOwner = data.owner || '';
    lastRepo  = data.repo  || '';

    // Render success message (created vs existed)
    const prefix = data.existed ? 'Repo already exists' : 'Repo created';
    const link = data.repo_url
      ? '<a class="linkish" href="' + data.repo_url + '" target="_blank" rel="noreferrer">' + data.repo_url + '</a>'
      : (lastOwner && lastRepo
          ? '<a class="linkish" href="https://github.com/' + lastOwner + '/' + lastRepo + '" target="_blank" rel="noreferrer">https://github.com/' + lastOwner + '/' + lastRepo + '</a>'
          : '(no link)');

    createRepoResult.innerHTML = prefix + ': ' + link;
    createRepoResult.className = 'status ok';
    createRepoResult.style.display = 'block';

    // Pre-fill Step 3 inputs to streamline the flow
    if (lastOwner) issueOwnerEl.value = lastOwner;
    if (lastRepo)  issueRepoEl.value  = lastRepo;

    setInstallStatus(
      'Enter owner/repo and check installation. If needed, add the repo to the installation, then create the test issue.',
      null
    );
  }} catch (e) {{
    createRepoResult.textContent = 'Error: ' + (e && e.message ? e.message : e);
    createRepoResult.className = 'status err';
    createRepoResult.style.display = 'block';
  }} finally {{
    btnCreateRepo.disabled = false;
    btnCreateRepo.textContent = 'Create test repo →';
  }}
}}


  async function checkInstall() {{
    setInstallStatus('Checking installation…', null);
    btnAddRepo.disabled = true;
    btnCreateIssue.disabled = true;
    createIssueResult.style.display = 'none';

    const owner = (issueOwnerEl.value || '').trim();
    const repo = (issueRepoEl.value || '').trim();
    if (!owner || !repo) {{
      setInstallStatus('Please provide both owner and repo.', false);
      return;
    }}

    try {{
      const res = await fetch(`/dev/check-installation?owner=${{encodeURIComponent(owner)}}&repo=${{encodeURIComponent(repo)}}`);
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || 'Unknown error');

      if (!data.app_installed_on_account) {{
        setInstallStatus('App is not installed on this account. Click "Install the App" in Step 2 and select the account.', false);
        return;
      }}

      if (data.repo_authorized) {{
        setInstallStatus('App is installed and this repo is authorized. You can create the test issue now.', true);
        btnCreateIssue.disabled = false;
        btnAddRepo.disabled = true;
      }} else {{
        setInstallStatus('App installed on account, but repo is not authorized (selected repos mode). Click "Add repo to installation".', false);
        btnAddRepo.disabled = false;
      }}
    }} catch (e) {{
      setInstallStatus('Check failed: ' + e.message, false);
    }}
  }}

  async function addRepoToInstallation() {{
    setInstallStatus('Authorizing repository in installation…', null);
    btnAddRepo.disabled = true;

    const owner = (issueOwnerEl.value || '').trim();
    const repo = (issueRepoEl.value || '').trim();

    try {{
      const res = await fetch(`/dev/add-repo-to-installation?owner=${{encodeURIComponent(owner)}}&repo=${{encodeURIComponent(repo)}}`, {{
        method: 'POST'
      }});
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || 'Unknown error');

      setInstallStatus('Repo authorized. You can create the test issue now.', true);
      btnCreateIssue.disabled = false;
    }} catch (e) {{
      setInstallStatus('Authorize failed: ' + e.message, false);
      btnAddRepo.disabled = false;
    }}
  }}

  async function createIssue() {{
    createIssueResult.style.display = 'none';
    btnCreateIssue.disabled = true;
    btnCreateIssue.textContent = 'Creating…';

    const payload = {{
      owner: (issueOwnerEl.value || '').trim(),
      repo: (issueRepoEl.value || '').trim(),
      title: issueTitleEl.value || 'Policy check: quick smoke test',
      body: issueBodyEl.value || ''
    }};

    try {{
      const res = await fetch('/dev/create-issue', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify(payload)
      }});
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || 'Unknown error');

      const link = data.issue_url
        ? '<a class="linkish" href="' + data.issue_url + '" target="_blank" rel="noreferrer">' + data.issue_url + '</a>'
        : '(no link returned)';
      createIssueResult.innerHTML = 'Issue created: ' + link + ' — watch for the App\\'s comment and title prefix.';
      createIssueResult.className = 'status ok';
      createIssueResult.style.display = 'block';
      setInstallStatus('Issue created. The webhook should fire immediately.', true);
    }} catch (e) {{
      createIssueResult.textContent = 'Error: ' + e.message;
      createIssueResult.className = 'status err';
      createIssueResult.style.display = 'block';
    }} finally {{
      btnCreateIssue.disabled = false;
      btnCreateIssue.textContent = 'Create test issue →';
    }}
  }}

  btnCreateRepo.addEventListener('click', (e) => {{
    e.preventDefault();
    createTestRepo();
  }});
  btnCheckInstall.addEventListener('click', (e) => {{
    e.preventDefault();
    checkInstall();
  }});
  btnAddRepo.addEventListener('click', (e) => {{
    e.preventDefault();
    addRepoToInstallation();
  }});
  btnCreateIssue.addEventListener('click', (e) => {{
    e.preventDefault();
    createIssue();
  }});

  // Initial checks
  checkPAT();

  // ---- Step 2: Manifest editor helpers ----
  function setStatus(text, ok) {{
    statusEl.textContent = text;
    statusEl.className = 'status ' + (ok === true ? 'ok' : ok === false ? 'err' : '');
  }}

  function parseJSON() {{
    try {{ return [JSON.parse(textarea.value), null]; }}
    catch (e) {{ return [null, e]; }}
  }}

  function beautify() {{
    const [obj, err] = parseJSON();
    if (err) {{ setStatus("Invalid JSON: " + err.message, false); return; }}
    textarea.value = JSON.stringify(obj, null, 2);
    setStatus("JSON beautified successfully", true);
  }}

  function validate() {{
    const [, err] = parseJSON();
    if (err) {{ setStatus("Invalid JSON: " + err.message, false); }}
    else {{ setStatus("Valid JSON - ready to submit", true); }}
  }}

  async function copyJSON() {{
    try {{
      await navigator.clipboard.writeText(textarea.value);
      setStatus("Copied to clipboard", true);
    }} catch (e) {{
      textarea.select();
      document.execCommand('copy');
      setStatus("Copied to clipboard", true);
    }}
  }}

  function resetJSON() {{
    try {{
      const raw = document.getElementById('default-manifest').textContent;
      const obj = JSON.parse(raw);
      textarea.value = JSON.stringify(obj, null, 2);
      setStatus("Reset to default configuration", true);
    }} catch (e) {{
      setStatus("Reset failed: " + e.message, false);
    }}
  }}

  document.getElementById('manifest-form').addEventListener('submit', function(evt) {{
    const [, err] = parseJSON();
    if (err) {{
      evt.preventDefault();
      setStatus("Cannot submit: Invalid JSON - " + err.message, false);
      alert("Please fix the JSON errors before submitting:\\n\\n" + err.message);
    }}
  }});

  textarea.addEventListener('blur', validate);
  validate();
</script>
</body>
</html>"""


def render_manifest_created_page(
    *,
    app_id: str,
    slug: str,
    external_base_url: str,
    install_url: str,
) -> str:
    webhook_url = f"{external_base_url}/webhook"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>GitHub App Created Successfully</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root {{
    --bg: #0b0f14;
    --panel: #111821;
    --ink: #dbe6f2;
    --muted: #9fb3c8;
    --accent: #6ea8fe;
    --ok: #89d185;
    --border: #263346;
  }}

  body {{
    margin: 0;
    padding: 40px 24px;
    background: var(--bg);
    color: var(--ink);
    font: 14.5px/1.45 system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, Noto Sans, Arial;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  .success-container {{ max-width: 640px; width: 100%; animation: slideUp 0.5s ease-out; }}
  @keyframes slideUp {{ from {{ opacity: 0; transform: translateY(20px); }} to {{ opacity: 1; transform: translateY(0); }} }}

  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 32px; box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2); }}

  .success-icon {{
    width: 60px; height: 60px; margin: 0 auto 20px; background: linear-gradient(135deg, var(--ok) 0%, #6ea8fe 100%);
    border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 32px; animation: pulse 2s infinite;
  }}
  @keyframes pulse {{ 0%, 100% {{ transform: scale(1); }} 50% {{ transform: scale(1.05); }} }}

  h2 {{
    margin: 0 0 24px; font-size: 24px; text-align: center;
    background: linear-gradient(135deg, var(--ok) 0%, var(--accent) 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text;
  }}

  .kv {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    background: rgba(15, 23, 34, 0.5); border-radius: 8px; padding: 16px; margin: 20px 0;
  }}

  .kv .row {{
    display: grid; grid-template-columns: 120px 1fr; gap: 12px; padding: 8px 0;
    border-bottom: 1px solid rgba(38, 51, 70, 0.3);
  }}
  .kv .row:last-child {{ border-bottom: none; }}
  .kv .row > div:first-child {{ color: var(--muted); font-size: 13px; font-weight: 500; }}
  .kv code {{ color: var(--accent); word-break: break-all; }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}

  .actions {{ margin-top: 24px; display: flex; gap: 12px; flex-wrap: wrap; justify-content: center; }}
  .btn {{
    padding: 12px 24px; border-radius: 8px; border: 1px solid var(--accent);
    background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%);
    color: white; font-weight: 600; font-size: 15px; transition: all 0.2s; cursor: pointer; text-align: center;
  }}
  .btn:hover {{ transform: translateY(-2px); box-shadow: 0 6px 20px rgba(110, 168, 254, 0.3); text-decoration: none; }}
  .btn.secondary {{ background: transparent; border-color: var(--border); color: var(--ink); }}
  .btn.secondary:hover {{ background: rgba(110, 168, 254, 0.1); border-color: var(--accent); }}

  .note {{ color: var(--muted); font-size: 13px; margin-top: 20px; text-align: center; padding: 16px; background: rgba(15, 23, 34, 0.3); border-radius: 8px; border-left: 3px solid var(--accent); }}
  .note code {{ color: var(--accent); background: rgba(110, 168, 254, 0.1); padding: 2px 6px; border-radius: 4px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
</style>
</head>
<body>
<div class="success-container">
  <div class="card">
    <div class="success-icon">✓</div>
    <h2>GitHub App Created Successfully!</h2>

    <div class="kv">
      <div class="row"><div>APP_ID</div><div><code>{escape(app_id)}</code></div></div>
      <div class="row"><div>APP_SLUG</div><div><code>{escape(slug)}</code></div></div>
      <div class="row"><div>Webhook URL</div><div><code>{escape(webhook_url)}</code></div></div>
    </div>

    <div class="actions">
      <a class="btn" href="{escape(install_url)}">Install the App →</a>
      <a class="btn secondary" href="/">Back to Home</a>
    </div>

    <div class="note">
      <strong>Next steps:</strong> Install the app on your test repository (All repos or Selected repos). Then go back and use <em>Step 3</em> to create a test issue and verify the webhook.
    </div>
  </div>
</div>
</body>
</html>"""
