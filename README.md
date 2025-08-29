# GitHub App Issue Creation Listener Spec

> TLDR; This spec describes the following

1. Create the GitHub App via a `Manifest flow` using the `GitHub API` and capturing the app’s `private key`, `webhook secret`, `app id/slug`.

2. Create a `issue-sandbox-test-repo` (via REST) using the `GitHub API` that contains:
    (a) A sample repo (where we will test and raise an issue - related to a policy)

3. Add `issue-sandbox-test-repo` to the installation (via REST) using the `GitHub API`

4. Create a `github-app-issue-creation-listener-repo` (via REST) using the `GitHub API` that contains:
    (a) A `FastAPI server` that handles the `issues webhook` and responds by `reading` the issue, scoring/verifying it against a `policy`, then can `comment` on the issue with the results of the `policy` check.


The process:
> The process describes the step by step in order to test this PoC (attempted to automate as much as possible)

1. Install & Setup `ngrok`

    If windows:

    ```powershell
    # Use windows store, or..
    winget install ngrok -s msstore
    ```

    If Linux

    ```bash
    sudo snap install ngrok
    ngrok version
    ```

    ```bash
    # ngrok v3+ Goto: https://dashboard.ngrok.com/get-started/setup/windows and copy the authtoken command into bash
    ngrok config add-authtoken <YOUR_AUTHTOKEN>
    ```

2. In Github create a PAT (fine-grained token) to access the necessary repositories and permissions.

3. Then export the PAT as an environment variable:
    ```bash
    export GH_PAT="<your-personal-access-token>"
    ```

4. Boot the Server & Tunnel

    ```bash
    python -m venv .venv && source .venv/bin/activate
    # or python -m venv .venv && source .venv/Scripts/activate if on windows
    pip install -r requirements.txt

    # Start your tunnel in a separate terminal:
    ngrok http 3000

    # Then export your tunnel URL:
    export EXTERNAL_BASE_URL="https://<your-ngrok-id>.ngrok-free.app"

    # If you plan to create repos via API:
    export GH_PAT="<your PAT classic with repo scope>"

    # Start the server
    uvicorn main:app --host 0.0.0.0 --port 3000
    ```

5. Once that is done, we will now create the GitHub App using the API flow

    - Visit http://localhost:3000/manifest/start and click Create GitHub App.
    This is the Manifest UX step; GitHub then redirects back with a one-time code. The server immediately calls
    POST /app-manifests/{code}/conversions to retrieve app_id, pem, webhook_secret, slug, etc., and writes them to .env.

    The server also calls PATCH /app/hook/config to set your ngrok webhook URL. (Requires App JWT.)

    Click Install link shown (or open http://localhost:3000/dev/install).
    Note: The initial installation must be done in the GitHub UI; there is no “create installation” REST endpoint.
    ```

6. Create a test repository (via REST) - Choose either Personal or Org

> Personal

```bash
curl -sL -X POST \
-H "Authorization: Bearer $GH_PAT" \
-H "Accept: application/vnd.github+json" \
-H "X-GitHub-Api-Version: 2022-11-28" \
https://api.github.com/user/repos \
-d '{"name":"issue-sandbox","private":true,"description":"Local issues webhook demo"}' | jq .
```

> Organization

```bash
ORG="your-org"
curl -sL -X POST \
    -H "Authorization: Bearer $GH_PAT" \
    -H "Accept: application/vnd.github+json" \
    -H "X-GitHub-Api-Version: 2022-11-28" \
    https://api.github.com/orgs/$ORG/repos \
    -d '{"name":"issue-sandbox","private":true,"description":"Local issues webhook demo"}' | jq .
```

7. Grant the App access to the repo

    - During the Install UX, choose either `All repositories` or `Only select repositories` and pick `issue-sandbox`.
