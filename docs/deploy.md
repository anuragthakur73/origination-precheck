# Deploying to Fly.io (Week 17, ADR-017)

> On hold since 27 Dec 2026: [how to start it again](fly-on-hold.md).

Two apps in Singapore (Fly has no Indian region): **`origination-precheck`** (this service, public, API key per user) and
**`bank-policy-qa`** (1A, private: no public IP, reached only from inside the Fly organisation, and only with a service
token). Synthetic data only.
Commands are PowerShell (Windows). Fly app names are global: if one is taken, pick another and change `app =` in that
repo's `fly.toml` (and `LOANPRECHECK_1A` here if it is 1A's name).

**Secrets are typed by you in your own terminal**, never pasted into a chat or committed. The users list holds only key
hashes; the keys themselves go to the people they are for.

## 0. Once
1. Fly dashboard → Billing: add a card (a 2 GB machine needs one).
2. Install flyctl and log in (opens the browser):
   ```powershell
   pwsh -Command "iwr https://fly.io/install.ps1 -useb | iex"
   fly auth login
   ```

## 1. 1A, private (in the `bank-policy-qa` folder)
Keep **one PowerShell window** for sections 1 and 2: the service token `$t` made here is set on both apps. If the window
closes, make a new `$t` and set it on both.
```powershell
fly apps create bank-policy-qa
fly volumes create onea_logs -r sin -s 1 -a bank-policy-qa -y
# the four keys from your local .env, without showing them:
Get-Content .env | Select-String '^(ANTHROPIC_API_KEY|OPENAI_API_KEY|QDRANT_URL|QDRANT_API_KEY)=' | % Line | fly secrets import -a bank-policy-qa --stage
$t = python -c "import secrets; print(secrets.token_urlsafe(32))"
fly secrets set "ONEA_SERVICE_TOKEN=$t" -a bank-policy-qa --stage
fly secrets list -a bank-policy-qa      # five names, digests only
fly deploy --flycast --no-public-ips
fly ips list -a bank-policy-qa          # must show ONLY one address, type private; release any other: fly ips release <ip>
fly logs -a bank-policy-qa --no-tail | Select-String "masking ready"     # the model's load time on this machine
```
1A is always on and loads its masking model before it opens its port (decided 18 Dec 2026: when it stopped while idle,
the first masking call after a wake outlasted this service's 30 s wait). A deploy can take a few minutes to pass its
health check while the model loads (grace period 180 s).

## 2. This service (in this repo's folder: `loan-precheck` or `origination-precheck`, whichever your copy is called)
```powershell
fly apps create origination-precheck
fly volumes create precheck_data -r sin -s 1 -a origination-precheck -y
python -m precheck.auth new anurag --role admin       # prints the key ONCE: keep it in your password manager
```
It also prints an entry line, `"<hash>": {"user": "anurag", "role": "admin"}`: only a fingerprint of the key, safe to
paste. With several users, put their entry lines in `$entry` separated by commas.
```powershell
$entry = '<paste the entry line here>'
"LOANPRECHECK_USERS='{$entry}'" | fly secrets import -a origination-precheck --stage
fly secrets set "LOANPRECHECK_1A_TOKEN=$t" -a origination-precheck --stage      # same $t as 1A
fly secrets list -a origination-precheck      # two names
fly deploy
```
To add a user later: `python -m precheck.auth new <user>`, then import the list again with every user's entry (the
machine restarts with the new list). To remove one: import the list without them.

## 3. Check it (each must hold before the URL goes in the README)
`curl.exe` works in Windows PowerShell 5.1 and in PowerShell 7.
```powershell
$u = "https://origination-precheck.fly.dev"
curl.exe -s "$u/health"                                          # {"ok":true,"auth":"on"}
curl.exe -s -o NUL -w "%{http_code}`n" "$u/applications"         # 401
curl.exe -s -H "X-API-Key: <your key>" "$u/me"                   # {"user":"anurag","role":"admin","auth":"on"}
curl.exe -s -m 10 "https://bank-policy-qa.fly.dev/v1/health"     # must FAIL (host not found): 1A is not public
fly logs -a origination-precheck --no-tail | Select-String retention   # "retention: 0 application(s) done on <today>"
```
Then one application end to end, F01 with notes, so 1A's masking runs over the private network: create, move to
documents_pending, upload the file, move to ready_for_precheck, run the pre-check. It must come back 200 with a report
(a 503 naming /v1/mask means 1A was not reached or not ready: see 1A's log).

## Using it in a browser

Open `https://origination-precheck.fly.dev/ui` and sign in with your key (it stays in the page's memory; reloading signs
you out). Create an application, empty or from a golden file, change the figures or notes, run the pre-check, answer
its questions and read the report (ADR-019). Give each officer their own key (section 2), so every change names them.

## Running the completeness agent on an application (ADR-020 decision 36)
The agent runs only when a person starts it, from their own machine, on one application at a time. It calls the
Claude API from that machine, and the service through its `/agent/` routes with its own key. Synthetic files only, as
everything on this service.

Once, on the service:
```powershell
python -m precheck.auth new agent-completeness-v1 --role agent     # prints its key ONCE: keep it in your password manager
```
Add its entry line to `$entry` beside the others (comma-separated), then import the list again as in section 2.

Each run, on your machine:
```powershell
$env:LOANPRECHECK_AGENT_KEY = "<the agent's key>"     # never on the command line: it would stay in the shell history
$env:ANTHROPIC_API_KEY = "<your Claude API key>"
python -m precheck.agent_loop --url https://origination-precheck.fly.dev --application A-1234abcd
```
It prints how the run ended and what it cost (at most $0.50). Its suggestions show on the officer page under "The
completeness agent's suggestions"; every call it made is in the application's audit view. To stop the agent:
`KILL_SWITCH_COMPLETENESS_AGENT` (a run already going stops at its next step).

## Operating
- **Kill switch (normal way, ADR-018):** `POST /governance/switches/KILL_SWITCH_MODEL_READER` with
  `{"on": true, "reason": "..."}` and your key: no restart, recorded with who and why. Anyone signed in can turn one on;
  only an admin can turn it back off (`"on": false`). History: `GET /governance/switches/log`.
- **Kill switch (operator's way, also when the service is unreachable):**
  `fly secrets set KILL_SWITCH_MODEL_READER=1 -a origination-precheck` (or `KILL_SWITCH=1` for all); the
  machine restarts with it. Off: `fly secrets unset ...`. `GET /governance/switches` shows the state. Fly's activity log
  shows who set it; this service shows the switch as set by "environment", and cannot undo it.
- **Rotating the 1A token:** make a new `$t`, set it on 1A, then on this service (calls fail closed in between).
- **Logs:** `fly logs -a <app>`. 1A's audit logs are on its volume (`/data/logs`).
- **Cost:** `fly dashboard` → Billing → usage. Both machines are always on (1A since 18 Dec 2026; see section 1).
- **Updating:** `git pull`, then `fly deploy` in this folder, or `fly deploy --flycast --no-public-ips` in 1A's.
- **Limits:** 120 requests a minute per user, 10 costly a minute, 200 costly a day (`LOANPRECHECK_RATE_PER_MIN`,
  `LOANPRECHECK_COSTLY_PER_MIN`, `LOANPRECHECK_COSTLY_PER_DAY` in `fly.toml` `[env]` to change).
