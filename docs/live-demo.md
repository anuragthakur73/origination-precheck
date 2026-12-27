# The private live demo: putting it on Fly.io (ADR-040)

> On hold since 27 Dec 2026: [how to start it again](fly-on-hold.md).

A second Fly app, **`loan-agents-demo`**, beside `origination-precheck`. Invited guests sign in with a key and work four made-up loans with the live
agents. Demo loans only: never a real customer's paper or name. It does not need `bank-policy-qa`.

Commands are PowerShell, in this repo's folder with its virtual environment on. **You type the secrets in your own terminal**, never in a chat.

## 1. Once
```powershell
git fetch origin
git switch main
git pull
fly auth login
fly apps create loan-agents-demo        # name taken? pick another, and change it in fly.demo.toml and in the commands below
fly volumes create demo_data -r sin -s 1 -a loan-agents-demo -y
```
Make a separate API key for the demo in the Claude Console, in a workspace with a spend limit of its own, so that it can be stopped without touching anything
else. Then store it; what you type does not show:
```powershell
$k = [Net.NetworkCredential]::new('', (Read-Host "Claude API key" -AsSecureString)).Password
"ANTHROPIC_API_KEY=$k" | fly secrets import -a loan-agents-demo --stage
Remove-Variable k
```

## 2. A key for each guest
```powershell
python -m hosted_demo.keys new anurag --days 90       # shown ONCE: keep it in your password manager
python -m hosted_demo.keys new guest1 --days 14       # one for each interviewer
python -m hosted_demo.keys secret | fly secrets import -a loan-agents-demo --stage
fly secrets list -a loan-agents-demo                  # two names: ANTHROPIC_API_KEY, DEMO_GUESTS
```
`demo-guests.json` holds fingerprints and end dates, no key, and stays on your machine. Send a guest their key and the address separately.

## 3. Go live
```powershell
fly deploy -c fly.demo.toml --ha=false                # one machine: the loans are on one volume
```

## 4. Check it before you send anyone a key
```powershell
$u = "https://loan-agents-demo.fly.dev"
curl.exe -s "$u/health"                                       # {"ok":true}
curl.exe -s -o NUL -w "%{http_code}`n" "$u/cases"             # 401
```
Then open `$u` in a browser, sign in with your own key and take the business loan and the home loan through: press Start and follow the guide on top. **This is the first time the agents run here with
the real model, and it costs money**: my estimate is under USD 0.50 for both. The start page shows the amount spent.
- The step box shows an agent's steps as it works, and each loan reaches the authority with a note.
- A PDF of your own is refused.
- "Reset my loans" puts the four loans back.

## Running it
| To | Do |
|---|---|
| add a guest later | `keys new`, then `keys secret` into `fly secrets import -a loan-agents-demo` (no `--stage`: it restarts with the new list) |
| remove a guest | `keys remove guest1`, then the same import. Their loans are deleted at the restart |
| stop the agents, keep the demo | `fly secrets unset ANTHROPIC_API_KEY -a loan-agents-demo` |
| change a spending limit | `DEMO_..._USD` in `fly.demo.toml`, then deploy |
| see what happened | `fly logs -a loan-agents-demo` |
| end it | `fly apps destroy loan-agents-demo`: the app, its volume and every demo loan go for good. Then delete the API key in the Console |

Reset before an interview, and open the page a minute early: the machine stops when nobody uses it and starts again on the first visit.

## What it costs a month
| | USD | From |
|---|---|---|
| Machine, 512 MB, Singapore | under 8.50 if it ran all month; it stops when idle, so far less | Fly's list has 1 GB in Singapore at 8.50 |
| Volume, 1 GB | 0.15 | 0.15 per GB |
| Stopped machine's disk | about 0.10 | 0.15 per GB, image 0.67 GB |
| The agents | 10 at most | the app's own limit: 2 a day for all, 1 a day for a guest, 10 a month |

Fly prices: [fly.io pricing](https://docs.fly.io/about/pricing), read 27 Dec 2026. Traffic out is extra, at 0.12 a GB to India, which is cents here. The hosting
rows are arithmetic from the price list, not a bill. The two apps already running are extra ([USD 6.24 of use from 18 to 27 December](cost-and-speed.md), all apps): see
`fly dashboard`, Billing.
