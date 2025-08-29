# main.py
import base64
import hmac
import hashlib
import json
import os
import secrets
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx
import jwt
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse
from pydantic import BaseModel

# Pretty UI helpers
from manifest_ui import render_manifest_start_page, render_manifest_created_page

# --------------------------------------------------------------------------------------
# Load .env if it exists; the manifest flow will write to it
# --------------------------------------------------------------------------------------
load_dotenv()

PORT = int(os.getenv("PORT", "3000"))

# Public URL for your tunnel (ngrok / CF tunnel). Example: https://abcd1234.ngrok-free.app
EXTERNAL_BASE_URL = os.getenv("EXTERNAL_BASE_URL")

# Default app display name shown on GitHub's "Create GitHub App" page
DEFAULT_APP_NAME = os.getenv("DEFAULT_APP_NAME", "Local Dev App")

# These are populated after manifest conversion (and persisted in .env)
APP_ID = os.getenv("APP_ID")                 # numeric string
APP_SLUG = os.getenv("APP_SLUG")             # e.g., local-dev-app
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET") # plain secret
PRIVATE_KEY_BASE64 = os.getenv("PRIVATE_KEY_BASE64")  # base64-encoded PEM

# A user token (PAT classic or fine-grained with proper repo scopes) for user/org level actions
GH_PAT = os.getenv("GH_PAT")

GITHUB_API = "https://api.github.com"
API_VERSION = "2022-11-28"

# An in-memory CSRF state for the manifest-start UI
STATE = secrets.token_urlsafe(24)

app = FastAPI(title="One-Server GitHub App (Local Dev)")

# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------

async def _user_login() -> str:
    """Return the login for the authenticated GH_PAT owner."""
    me = await _github_user_request("GET", "/user")
    return me.get("login") or ""

async def _get_repo_if_exists(owner: str, name: str):
    """Return repo JSON if it exists, else None."""
    try:
        return await _github_user_request("GET", f"/repos/{owner}/{name}")
    except HTTPException as e:
        if e.status_code == 404:
            return None
        raise

def _require_external_url():
    if not EXTERNAL_BASE_URL:
        # Modern ngrok hostnames: ngrok-free.app / ngrok.app
        raise HTTPException(
            500,
            "EXTERNAL_BASE_URL not set. Example: export EXTERNAL_BASE_URL=https://<your-id>.ngrok-free.app",
        )

def _pem_from_env() -> str:
    if not PRIVATE_KEY_BASE64:
        raise HTTPException(500, "PRIVATE_KEY_BASE64 missing; run the manifest flow first.")
    try:
        return base64.b64decode(PRIVATE_KEY_BASE64.encode("utf-8")).decode("utf-8")
    except Exception as e:
        raise HTTPException(500, f"Invalid PRIVATE_KEY_BASE64: {e}")

def _create_app_jwt() -> str:
    if not APP_ID or not PRIVATE_KEY_BASE64:
        raise HTTPException(500, "APP_ID/PRIVATE_KEY_BASE64 missing; complete manifest setup first.")
    now = int(time.time())
    payload = {"iat": now - 60, "exp": now + 10 * 60, "iss": APP_ID}
    return jwt.encode(payload, _pem_from_env(), algorithm="RS256")

async def _github_request(method: str, path: str, *, token: Optional[str] = None, body: Optional[dict] = None):
    """
    Minimal REST client for GitHub. `token` can be App JWT or installation token.
    """
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "local-dev-gh-app",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"{GITHUB_API}{path}"
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.request(method, url, headers=headers, json=body)
        if r.status_code >= 400:
            raise HTTPException(r.status_code, f"{method} {path} -> {r.status_code}: {r.text}")
        return None if r.status_code == 204 else r.json()

async def _github_user_request(method: str, path: str, *, body: Optional[dict] = None):
    """
    For user/org actions (create repo, open issue, add repo to installation) that require a PAT.
    """
    if not GH_PAT:
        raise HTTPException(500, "GH_PAT is not set; export GH_PAT=<your PAT with repo scopes>.")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "local-dev-gh-app",
        "Authorization": f"Bearer {GH_PAT}",
    }
    url = f"{GITHUB_API}{path}"
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.request(method, url, headers=headers, json=body)
        if r.status_code >= 400:
            raise HTTPException(r.status_code, f"{method} {path} -> {r.status_code}: {r.text}")
        return None if r.status_code == 204 else r.json()

async def _github_user_request_raw(method: str, path: str, *, body: Optional[dict] = None) -> httpx.Response:
    """
    Same as _github_user_request but returns the raw response (for headers like scopes).
    """
    if not GH_PAT:
        raise HTTPException(500, "GH_PAT is not set; export GH_PAT=<your PAT with repo scopes>.")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "local-dev-gh-app",
        "Authorization": f"Bearer {GH_PAT}",
    }
    url = f"{GITHUB_API}{path}"
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.request(method, url, headers=headers, json=body)
        return r  # caller will validate status_code

def _write_env(new_entries: dict):
    """
    Merge/append to .env for local dev convenience.
    """
    env_path = Path(".env")
    current = {}
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                current[k] = v
    current.update(new_entries)
    env_path.write_text("\n".join([f"{k}={v}" for k, v in current.items()]) + "\n")

def _verify_signature(raw: bytes, header_sig: Optional[str]) -> bool:
    """
    Validate X-Hub-Signature-256 (HMAC SHA-256) per docs.
    """
    if not (WEBHOOK_SECRET and header_sig):
        return False
    mac = hmac.new(WEBHOOK_SECRET.encode("utf-8"), msg=raw, digestmod=hashlib.sha256)
    expected = "sha256=" + mac.hexdigest()
    return hmac.compare_digest(header_sig, expected)

async def _installation_token(installation_id: int) -> str:
    """
    POST /app/installations/{installation_id}/access_tokens (requires App JWT)
    """
    app_jwt = _create_app_jwt()
    data = await _github_request("POST", f"/app/installations/{installation_id}/access_tokens", token=app_jwt)
    return data["token"]

# ---------- Unique app-name suffix (helps avoid collisions globally) ----------
def _first_label_from_host(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
        return host.split(".")[0]
    except Exception:
        return ""

def _unique_suffix(external_url: str) -> str:
    label = _first_label_from_host(external_url)
    if label and label != "localhost":
        return label[:12]
    return secrets.token_hex(2)  # 4 hex chars

def _suggest_app_name(base_name: str, external_url: str) -> str:
    if base_name.strip().lower() == "local dev app":
        return f"{base_name} - {_unique_suffix(external_url)}"
    return base_name
# -----------------------------------------------------------------------------

# --------------------------------------------------------------------------------------
# Models (for JSON endpoints)
# --------------------------------------------------------------------------------------
class CreateTestRepoIn(BaseModel):
    name: str = "issue-sandbox"
    org: Optional[str] = None
    private: bool = True
    description: str = "Local issues webhook demo"

class CreateIssueIn(BaseModel):
    owner: str
    repo: str
    title: str = "Policy check: quick smoke test"
    body: Optional[str] = None

# --------------------------------------------------------------------------------------
# 1) Manifest flow UI (Step 1: repo only; Step 2: App; Step 3: issue)
# --------------------------------------------------------------------------------------
@app.get("/", response_class=PlainTextResponse)
def index():
    return (
        "Endpoints: /manifest/start → /manifest/callback → /dev/install → /webhook | "
        "extras: /dev/sync-webhook, /dev/whoami, /dev/create-test-repo, /dev/check-installation, /dev/add-repo-to-installation, /dev/create-issue"
    )

@app.get("/manifest/start", response_class=HTMLResponse)
def manifest_start():
    """
    Presents a page with:
    - Step 1: Create a test repo (no issue)
    - Step 2: Create the GitHub App via Manifest
    - Step 3: Create a test issue to trigger the webhook
    """
    _require_external_url()

    # Use a unique suggestion if the default is still "Local Dev App"
    app_name = _suggest_app_name(DEFAULT_APP_NAME, EXTERNAL_BASE_URL)

    manifest = {
        "name": app_name,
        "url": EXTERNAL_BASE_URL,
        "hook_attributes": {"url": f"{EXTERNAL_BASE_URL}/webhook", "active": True},
        "redirect_url": f"{EXTERNAL_BASE_URL}/manifest/callback",
        "public": False,
        "default_permissions": {"issues": "write", "metadata": "read"},
        "default_events": ["issues", "issue_comment"],
        "request_oauth_on_install": False,
    }
    action_url = f"https://github.com/settings/apps/new?state={STATE}"

    html = render_manifest_start_page(
        manifest=manifest,
        action_url=action_url,
        external_base_url=EXTERNAL_BASE_URL,
        default_app_name=app_name,
    )
    return HTMLResponse(html)

@app.get("/manifest/callback", response_class=HTMLResponse)
async def manifest_callback(code: str, state: Optional[str] = None):
    """
    Complete the manifest flow via: POST /app-manifests/{code}/conversions
    Returns id, slug, pem (private key), webhook_secret, etc.
    """
    if state != STATE:
        raise HTTPException(400, "state mismatch")

    data = await _github_request("POST", f"/app-manifests/{code}/conversions")

    app_id = str(data["id"])
    slug = data["slug"]
    webhook_secret = data["webhook_secret"]
    pem = data["pem"]

    # Persist for local dev
    private_key_b64 = base64.b64encode(pem.encode("utf-8")).decode("utf-8")
    _write_env(
        {
            "APP_ID": app_id,
            "APP_SLUG": slug,
            "WEBHOOK_SECRET": webhook_secret,
            "PRIVATE_KEY_BASE64": private_key_b64,
            "EXTERNAL_BASE_URL": EXTERNAL_BASE_URL or "",
        }
    )

    # Update process env AND module-level globals so the app can immediately work
    global APP_ID, APP_SLUG, WEBHOOK_SECRET, PRIVATE_KEY_BASE64
    os.environ["APP_ID"] = app_id
    os.environ["APP_SLUG"] = slug
    os.environ["WEBHOOK_SECRET"] = webhook_secret
    os.environ["PRIVATE_KEY_BASE64"] = private_key_b64
    APP_ID = app_id
    APP_SLUG = slug
    WEBHOOK_SECRET = webhook_secret
    PRIVATE_KEY_BASE64 = private_key_b64

    # Keep webhook URL synced (if tunnel changes)
    try:
        app_jwt = _create_app_jwt()
        await _github_request(
            "PATCH",
            "/app/hook/config",
            token=app_jwt,
            body={"url": f"{EXTERNAL_BASE_URL}/webhook", "content_type": "json"},
        )
    except Exception as e:
        print(f"Webhook config update warning: {e}")

    install_url = f"https://github.com/apps/{slug}/installations/new"
    html = render_manifest_created_page(
        app_id=app_id,
        slug=slug,
        external_base_url=EXTERNAL_BASE_URL,
        install_url=install_url,
    )
    return HTMLResponse(html)

# --------------------------------------------------------------------------------------
# 2) Dev helpers: install link, sync webhook, app info, repo/issue creation, repo→installation
# --------------------------------------------------------------------------------------
@app.get("/dev/install")
def dev_install():
    if not APP_SLUG:
        return PlainTextResponse("Run /manifest/start first.", 400)
    return RedirectResponse(url=f"https://github.com/apps/{APP_SLUG}/installations/new")

@app.post("/dev/sync-webhook")
async def dev_sync_webhook():
    _require_external_url()
    app_jwt = _create_app_jwt()
    await _github_request(
        "PATCH",
        "/app/hook/config",
        token=app_jwt,
        body={"url": f"{EXTERNAL_BASE_URL}/webhook", "content_type": "json"},
    )
    return {"ok": True, "url": f"{EXTERNAL_BASE_URL}/webhook"}

@app.get("/dev/app")
async def dev_get_app():
    app_jwt = _create_app_jwt()
    return await _github_request("GET", "/app", token=app_jwt)

@app.get("/dev/whoami")
async def dev_whoami():
    """
    Sanity-check that GH_PAT is present and valid, and show its scopes.
    UI uses this to enable/disable Step 1 button.
    """
    if not GH_PAT:
        return {"ok": False, "error": "GH_PAT not set in environment (.env)", "has_pat": False}

    r = await _github_user_request_raw("GET", "/user")
    if r.status_code >= 400:
        return {"ok": False, "error": f"/user returned {r.status_code}", "has_pat": True}

    try:
        data = r.json()
    except Exception:
        data = {}
    scopes = r.headers.get("x-oauth-scopes") or r.headers.get("X-OAuth-Scopes") or ""
    return {
        "ok": True,
        "has_pat": True,
        "login": data.get("login"),
        "id": data.get("id"),
        "scopes": scopes,
    }

@app.post("/dev/create-test-repo")
async def dev_create_test_repo(payload: CreateTestRepoIn):
    """
    Step 1 helper: create a repo (no issue). Idempotent:
      - If the repo already exists, return it as success.
    """
    # Determine owner (user vs org)
    if payload.org:
        owner_login = payload.org
    else:
        owner_login = await _user_login()
        if not owner_login:
            raise HTTPException(500, "Could not determine authenticated user login from /user")

    # 1) If it already exists, return success
    existing = await _get_repo_if_exists(owner_login, payload.name)
    if existing:
        return {
            "ok": True,
            "existed": True,
            "owner": owner_login,
            "repo": payload.name,
            "repo_id": existing.get("id"),
            "repo_url": existing.get("html_url"),
        }

    # 2) Create it now
    if payload.org:
        created = await _github_user_request(
            "POST",
            f"/orgs/{payload.org}/repos",
            body={"name": payload.name, "private": payload.private, "description": payload.description},
        )
    else:
        created = await _github_user_request(
            "POST",
            "/user/repos",
            body={"name": payload.name, "private": payload.private, "description": payload.description},
        )

    return {
        "ok": True,
        "existed": False,
        "owner": owner_login,
        "repo": payload.name,
        "repo_id": created.get("id"),
        "repo_url": created.get("html_url"),
    }

@app.get("/dev/check-installation")
async def dev_check_installation(owner: str, repo: str):
    """
    Check whether:
      - the App is installed on the owner account (user or org), and
      - the repo is authorized for the installation (selected repos mode).
    """
    try:
        app_jwt = _create_app_jwt()
    except HTTPException as e:
        raise HTTPException(400, "App credentials missing; complete Step 2 (manifest) first.") from e

    installation_id = None
    target_type = None
    app_installed_on_account = False

    # 1) Find account-level installation (org, then user)
    try:
        data = await _github_request("GET", f"/orgs/{owner}/installation", token=app_jwt)
        installation_id = data["id"]
        target_type = "Organization"
        app_installed_on_account = True
    except HTTPException as e:
        if e.status_code != 404:
            raise
        try:
            data = await _github_request("GET", f"/users/{owner}/installation", token=app_jwt)
            installation_id = data["id"]
            target_type = "User"
            app_installed_on_account = True
        except HTTPException as e2:
            if e2.status_code != 404:
                raise

    # 2) Is this specific repo already authorized?
    repo_authorized = False
    if app_installed_on_account:
        try:
            _ = await _github_request("GET", f"/repos/{owner}/{repo}/installation", token=app_jwt)
            repo_authorized = True
        except HTTPException as e:
            if e.status_code != 404:
                raise

    return {
        "ok": True,
        "app_installed_on_account": app_installed_on_account,
        "installation_id": installation_id,
        "target_type": target_type,
        "repo_authorized": repo_authorized,
    }

@app.post("/dev/add-repo-to-installation")
async def dev_add_repo_to_installation(owner: str, repo: str):
    """
    Add a specific repository to an installation (when installation is 'selected repos').
    1) Find installation for the owner account (org or user) using App JWT
    2) Get repository id
    3) PUT /user/installations/{installation_id}/repositories/{repository_id} (requires PAT)
    """
    app_jwt = _create_app_jwt()

    # 1) Find account installation
    installation_id = None
    try:
        data = await _github_request("GET", f"/orgs/{owner}/installation", token=app_jwt)
        installation_id = data["id"]
    except HTTPException as e:
        if e.status_code != 404:
            raise
        try:
            data = await _github_request("GET", f"/users/{owner}/installation", token=app_jwt)
            installation_id = data["id"]
        except HTTPException as e2:
            if e2.status_code == 404:
                raise HTTPException(404, f"App is not installed on account '{owner}'. Use /dev/install to install it.")
            else:
                raise

    # 2) Repo id
    repo_info = await _github_user_request("GET", f"/repos/{owner}/{repo}")
    repo_id = repo_info["id"]

    # 3) Add repo to installation
    path = f"/user/installations/{installation_id}/repositories/{repo_id}"
    await _github_user_request("PUT", path)
    return {"ok": True, "installation_id": installation_id, "repository_id": repo_id}

@app.post("/dev/create-issue")
async def dev_create_issue(payload: CreateIssueIn):
    """
    Step 3 helper: create an issue (triggers issues.opened for your App if installed/authorized).
    """
    body = payload.body or (
        "This is a smoke-test issue created from Step 3.\n\n"
        "- Expect the App to prefix the title with `[triage]` and post a summary comment.\n"
        "- If nothing happens, verify the App is installed on this repo (Step 3 helper can add it)."
    )

    issue = await _github_user_request(
        "POST",
        f"/repos/{payload.owner}/{payload.repo}/issues",
        body={"title": payload.title, "body": body},
    )
    return {
        "ok": True,
        "issue_url": issue.get("html_url"),
        "issue_number": issue.get("number"),
    }

# Optional debugging: list/redeliver app webhook deliveries
@app.get("/dev/app-webhook-deliveries")
async def dev_app_webhook_deliveries(per_page: int = 20, cursor: Optional[str] = None):
    app_jwt = _create_app_jwt()
    query = f"?per_page={per_page}"
    if cursor:
        query += f"&cursor={cursor}"
    return await _github_request("GET", f"/app/hook/deliveries{query}", token=app_jwt)

@app.post("/dev/redeliver")
async def dev_redeliver(delivery_id: int):
    app_jwt = _create_app_jwt()
    return await _github_request("POST", f"/app/hook/deliveries/{delivery_id}/attempts", token=app_jwt)

# --------------------------------------------------------------------------------------
# 3) Webhook: verify signature and handle issues.opened
# --------------------------------------------------------------------------------------
@app.post("/webhook")
async def webhook(request: Request):
    delivery = request.headers.get("X-GitHub-Delivery", "-")
    event = request.headers.get("X-GitHub-Event", "-")
    sig = request.headers.get("X-Hub-Signature-256")

    raw = await request.body()

    if not _verify_signature(raw, sig):
        raise HTTPException(401, "invalid signature")

    payload = json.loads(raw.decode("utf-8"))

    if event == "ping":
        return Response("pong", 200)

    if event == "issues" and payload.get("action") == "opened":
        try:
            await handle_issue_opened(payload)
        except Exception as e:
            print(f"[{delivery}] error: {e}")
        return Response("ok", 200)

    return Response(f"ignored {event}", 200)

async def handle_issue_opened(payload: dict):
    installation_id = payload["installation"]["id"]
    owner = payload["repository"]["owner"]["login"]
    repo = payload["repository"]["name"]
    issue_number = payload["issue"]["number"]

    token = await _installation_token(installation_id)

    # Read latest issue
    issue = await _github_request("GET", f"/repos/{owner}/{repo}/issues/{issue_number}", token=token)

    # Example A: prefix title
    title = issue.get("title") or ""
    if not title.startswith("[triage] "):
        await _github_request(
            "PATCH",
            f"/repos/{owner}/{repo}/issues/{issue_number}",
            token=token,
            body={"title": f"[triage] {title}"},
        )

    # Example B: comment back
    body = (issue.get("body") or "")
    summary = (body[:200] + "…") if len(body) > 200 else body
    message = (
        "👋 Thanks for opening this issue!\n\n"
        "**Automated summary (first 200 chars):**\n"
        f"```\n{summary}\n```\n"
        "_Local dev GitHub App: updated title and posted this comment._"
    )
    await _github_request(
        "POST",
        f"/repos/{owner}/{repo}/issues/{issue_number}/comments",
        token=token,
        body={"body": message},
    )
