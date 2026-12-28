# The Fly.io apps on hold, and starting them again

All three apps have been on hold since the night of 27 December 2026 (India time), to save hosting cost. Each app's machine is stopped and automatic
start is off, so a visit cannot wake it. The apps, volumes, secrets and data are kept. While on hold the addresses do not answer, and the daily
retention job and hourly incident check of `origination-precheck` do not run.

Commands are PowerShell, from any folder, after `fly auth login`. **Starting again has not been tried yet**; the hold commands have been run.

## Start the loan agents demo (works on its own)
```powershell
fly machine update 7817215cd7e628 -a loan-agents-demo --autostart=true --skip-start --yes
fly machine start 7817215cd7e628 -a loan-agents-demo
curl.exe -s https://loan-agents-demo.fly.dev/health               # {"ok":true}
```
It stops by itself when idle, and the next visit starts it, as before.

## Start the pre-check service (needs two apps, in this order)
```powershell
fly machine update 857239df453258 -a bank-policy-qa --autostart=true --skip-start --yes
fly machine start 857239df453258 -a bank-policy-qa
fly status -a bank-policy-qa                                      # wait until its check passes: it loads a model, a few minutes
fly machine update 7845393f167e28 -a origination-precheck --autostart=true --skip-start --yes
fly machine start 7845393f167e28 -a origination-precheck
curl.exe -s https://origination-precheck.fly.dev/health           # {"ok":true,"auth":"on"}
```
These two run, and cost, all the time until they are put on hold again.

## Put an app on hold again
```powershell
fly machine update <machine id> -a <app> --autostart=false --skip-start --yes
fly machine stop <machine id> -a <app>
fly machine list -a <app>                                         # stopped
```
A `fly deploy` applies the app's `fly.toml` again, which has automatic start on, and may start the app: put it on hold again after one. If a machine id
no longer exists, `fly machine list -a <app>` shows the current one.

## What still costs while on hold
Fly charges USD 0.15 per GB a month for volumes and for the disk of a stopped machine ([price list](https://docs.fly.io/about/pricing)). Three volumes of
1 GB: USD 0.45 a month. The demo's disk (image 0.67 GB): about 0.10. The other two disks are extra; Fly did not show their size.
