# GitHub App — Issue Creation Listener (Local Dev PoC)

This PoC helps you **prove** an end-to-end flow:

1) **Create a test repo** (with your PAT)
2) **Create the GitHub App** via the **Manifest** flow and **install** it
3) **Create a test issue** to trigger the app’s webhook, which:
   - Reads the issue
   - Prefixes the title with `[triage] `
   - Posts a summary comment (first 200 chars of the body)

> ✅ The UI is at **`http://localhost:3000/manifest/start`** and now guides you through these three steps in order.

---

## Prerequisites

- **Python 3.10+**
- **ngrok** (v3+ recommended)
- A **GitHub Personal Access Token (PAT)** placed in `.env` as `GH_PAT`
  - **Classic PAT**: add the `repo` scope (and `read:org` if you create org repos)
  - **Fine-grained PAT**:
    - **Resource owner** = the user/org where you’ll create the repo
    - **Repository permissions**:
      - **Administration: Read and write** (to create repositories)
      - **Issues: Read and write** (to open the test issue)
    - If your org enforces **SAML SSO**, you must authorize the token once.

> A starter `.env.example` is included. **Do not commit** your `.env`.

---

## Setup

```bash
python -m venv .venv
# Windows:
#   .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
````

Start a tunnel:

```bash
ngrok http 3000
# Copy the https URL, e.g. https://<your-id>.ngrok-free.app
```

Create `.env` (copy from `.env.example`) and fill:

```ini
PORT=3000
EXTERNAL_BASE_URL=https://<your-ngrok-id>.ngrok-free.app
DEFAULT_APP_NAME=Local Dev App
GH_PAT=<your-personal-access-token>
```

Run the server:

```bash
uvicorn main:app --host 0.0.0.0 --port 3000
```

Open the UI:

```
http://localhost:3000/manifest/start
```

---

## The Flow (exactly as implemented)

### Step 1 — Create a test repository

* The UI checks your PAT via `GET /dev/whoami` and shows who you are.
* Fill **Repo name** (default `issue-sandbox`) and optional **Org**.
* Click **Create test repo** → server calls:

  * Personal: `POST /user/repos`
  * Org:      `POST /orgs/{org}/repos`

**Idempotent behavior:** if the repo **already exists**, the server returns success with `existed: true` and the repo URL (no error).

**CLI alternatives:**

Personal:

```bash
curl -i -X POST https://api.github.com/user/repos \
  -H "Authorization: Bearer $GH_PAT" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  -d '{"name":"issue-sandbox","private":true,"description":"Local issues webhook demo"}'
```

Org:

```bash
ORG="your-org"
curl -i -X POST https://api.github.com/orgs/$ORG/repos \
  -H "Authorization: Bearer $GH_PAT" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  -d '{"name":"issue-sandbox","private":true,"description":"Local issues webhook demo"}'
```

---

### Step 2 — Create the GitHub App (Manifest) & Install

* In the left pane, review the **manifest JSON** (events: `issues`, `issue_comment`; permissions: `issues:write`, `metadata:read`).
* Click **Create GitHub App** → you’re redirected to GitHub to confirm.
* GitHub redirects to `/manifest/callback`; the server immediately calls:

  * `POST /app-manifests/{code}/conversions` to obtain:

    * `APP_ID`, `APP_SLUG`, `WEBHOOK_SECRET`, `PRIVATE_KEY_BASE64`
  * Writes them to **`.env`** and updates in-process env vars.
  * `PATCH /app/hook/config` to set your webhook to `${EXTERNAL_BASE_URL}/webhook`
* Click **Install the App**:

  * Choose **All repositories** or **Only select repositories** (include your test repo if you choose Selected).

> If your ngrok URL changes later, run:
> `POST /dev/sync-webhook` to re-patch the webhook URL.

---

### Step 3 — Prove it: Create a test issue

* Enter **Owner** and **Repo**; click **Check app installation**.

  * If the app is installed on the account but the repo isn’t authorized (Selected-repos mode), click **Add repo to installation**.
* Click **Create test issue** (uses your PAT).

  * This triggers the app’s **`issues.opened`** webhook.
  * The app:

    * Reads the issue
    * **Prefixes title** with `[triage] `
    * **Comments** a 200-char summary

**CLI equivalents:**

Check install/authorization:

```bash
curl "http://localhost:3000/dev/check-installation?owner=<owner>&repo=<repo>"
```

Add repo to installation (Selected-repos mode):

```bash
curl -X POST "http://localhost:3000/dev/add-repo-to-installation?owner=<owner>&repo=<repo>"
```

Create the test issue:

```bash
curl -X POST http://localhost:3000/dev/create-issue \
  -H "Content-Type: application/json" \
  -d '{
        "owner":"<owner>",
        "repo":"<repo>",
        "title":"Policy check: quick smoke test",
        "body":"This is a smoke-test issue created from Step 3."
      }'
```

---

## What the Webhook Does (code-accurate)

`POST /webhook` verifies the signature (HMAC SHA-256 using `WEBHOOK_SECRET`).
On `issues.opened` it:

1. Fetches the issue with an **installation token**
2. **Prefixes** the title with `[triage] ` (if missing)
3. Posts a **comment** with a 200-char summary of the body

> Files: `main.py` (FastAPI app), `manifest_ui.py` (the one-page UI)

---

## Endpoints Reference (implemented)

**UI**

* `GET /manifest/start` — Step 1 + Step 2 + Step 3 page
* `GET /manifest/callback?code=...&state=...` — Completes manifest conversion

**Dev helpers**

* `GET /dev/install` — Redirects to the App’s install page
* `POST /dev/sync-webhook` — Re-patches webhook URL to `${EXTERNAL_BASE_URL}/webhook`
* `GET /dev/app` — App metadata (uses App JWT)

**Step 1: repo**

* `GET /dev/whoami` — Validates `GH_PAT`, returns `{ login, scopes }`
* `POST /dev/create-test-repo` — Creates repo **or** returns existing (`{ ok, existed, repo_url }`)

**Step 3: install/authorize/issue**

* `GET /dev/check-installation?owner=&repo=` — Checks account install + repo authorization
* `POST /dev/add-repo-to-installation?owner=&repo=` — Authorizes repo for the installation (Selected-repos mode)
* `POST /dev/create-issue` — Opens an issue (triggers the webhook)

**Webhook ops (optional)**

* `GET /dev/app-webhook-deliveries` — List deliveries (App JWT)
* `POST /dev/redeliver` — Redeliver a specific delivery id

**Webhook receiver**

* `POST /webhook` — Verifies signature and handles events

---

## Troubleshooting

### 1) Step-1 returns **422 Unprocessable Entity**

* Usually **duplicate repo name**: the repo already exists. The server now treats that as **success** and returns `existed: true`. If you still see a 422, check the UI error banner; it should display the upstream GitHub message.

### 2) Step-1 returns **403 Forbidden**

* **Fine-grained PAT** missing **Administration: write** for the chosen owner → can’t create repos.
* **Org token** used against `/user/repos` → fill the **Org** field so we call `/orgs/{org}/repos`.
* **SAML SSO enforced** on org → authorize the token once (GitHub returns a header with a link).

### 3) Step-3 **create issue** returns **403 Forbidden**

* The **App isn’t installed** on the owner account → use **Step-2 Install**.
* The repo isn’t **authorized** (Selected-repos mode) → **Step-3 “Add repo to installation”**.
* `GH_PAT` lacks **Issues: write** (fine-grained) or **repo** scope (classic).
* Repo has **issues disabled** (rare) → enable issues in repo settings.
* Org with **SAML SSO** and token not authorized → authorize token and retry.

### 4) Webhook shows **401 invalid signature**

* `WEBHOOK_SECRET` must match what GitHub has. Re-run the manifest flow or ensure `.env` has the latest values written by `/manifest/callback`.

### 5) Webhook not firing after tunnel change

* Run:

  ```bash
  curl -X POST http://localhost:3000/dev/sync-webhook
  ```

  to update the webhook URL to the current `${EXTERNAL_BASE_URL}`.

---

## Security & Notes

* Do **not** commit `.env` or any real secrets.
* This is a **local dev** app; the manifest sets the app to **private** and subscribes only to `issues` and `issue_comment`.
* The UI suggests a **unique app name** by adding a suffix from your ngrok subdomain (to avoid global name collisions).

---

## Visual: the whole dance

```
Your Browser        GitHub          Your Server
│                     │                 │
│  Step 1             │                 │
│  (Create repo)      │                 │
│ ───────────────────>│                 │  POST /user|orgs/.../repos
│                     │<────────────────┤  201 or "exists" → ok
│                     │                 │
│  Step 2             │                 │
│  (Create App) ─────>│                 │
│     confirm          └─redirect with code─> POST /app-manifests/{code}/conversions
│                     │                 │  + PATCH /app/hook/config
│  Install App ───────>│                 │
│                     │                 │
│  Step 3             │                 │
│  (Create issue) ────>│                 │  POST /repos/{owner}/{repo}/issues
│                     │─────────────────┤  webhook: issues.opened
│                     │                 └─ prefix title + comment
```

---

## Files

* `main.py` — FastAPI app + GitHub API helpers + webhook handler
* `manifest_ui.py` — Single-page UI for Step-1/2/3
* `.env.example` — Template for local config
* `requirements.txt` — Python deps
