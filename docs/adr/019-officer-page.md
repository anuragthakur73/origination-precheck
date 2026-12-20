# ADR-019: An officer page in front of the hosted service (Project 2)

Date: 20 Dec 2026 · Status: proposed (Week 18 S1; Anurag to accept) · Builds on ADR-008 (application record), ADR-017 (hosting, a key per user)

## Context
Since 18 Dec the service is live at `https://origination-precheck.fly.dev`, but only as an API: using it means
PowerShell commands or `scripts/live_walkthrough.py`. An officer, a hiring manager or a buyer can't try the live system
in a browser; the open demo on GitHub Pages replays recorded answers and calls no model. Anurag asked (20 Dec 2026) for
a simple form page in front of the API.

## Decision
1. **Served by the service itself** at `GET /ui` (page) and `GET /ui/app.js` (script): same origin, so no CORS and no
   second host. Nothing is loaded from elsewhere (no CDN, fonts or analytics); a strict Content-Security-Policy
   (`script-src 'self'`, `frame-ancestors 'none'`, `form-action 'none'`), `no-store`, `nosniff`, no referrer.
2. **The page and script are the only new open routes.** They hold no data. Everything they show comes from routes that
   need a key, as before: `/me`, `/applications...`, and two new ones, `GET /ui/examples[/{golden_id}]` (the reviewed
   golden files to start from) and `GET /applications/{id}/report.html` (the last pre-check, rendered by the same
   `report.view` + `to_html` the CLI uses).
3. **The key stays in the page's memory.** Typed into a password field, kept in a variable, sent only as the
   `X-API-Key` header; never stored (no local or session storage, no cookie), never in a URL. Reloading the page signs
   the officer out. A 401 signs out at once.
4. **Text from the service is written as text** (`textContent`), never as HTML. The report alone is HTML, shown in a
   sandboxed frame that runs no scripts; its links open in a new tab.
5. **What the page does:** sign in; list applications; create one (empty, or from a golden file); change the main
   figures, the officer's notes or the whole loan file (JSON); run the pre-check; answer its questions (a value, or "not
   available yet"); read the report; send back to edit; mark ready to submit; close; see the audit view. Each step is
   the API call the walkthrough script makes, so every change is recorded under the signed-in user.
6. **Not on the page (yet):** uploading a salary slip or ITR and confirming its fields, the mock bureau pull and its
   confirmation, and kill switches. They stay available through the API (`/docs` lists them).

## Consequences
- Anyone with a key can try the live system in a browser; there is still no public login (ADR-017): keys are given out
  one per named person.
- Officer's notes typed on the page reach the model only after 1A masks them, as for any API call; a name typed in
  lowercase or without a verb can still slip through (README limits). The page says to type no names or identifiers.
- A browser test (Playwright, run on Claude's machine 20 Dec 2026, not in CI) drove the page against a local copy of the
  service: wrong key refused; F36 created, Not Eligible, then Eligible at Rs 46 lakh; F07 asked for the credit score,
  690 → Eligible – Deviation Approval Required; audit view; close; an empty car-loan file asked 9 questions. It found a
  bug fixed before release: after a wrong key the Sign in button stayed disabled.
- **Fix, 20 Dec 2026 (after Anurag's first live try):** F17 (with notes) made no report when 1A did not answer: the
  service stopped safely with a 503 ("the notes were not processed"), as designed, but the page kept showing the previous
  file's report and an out-of-date state. Now the page clears the report when another application opens, reloads the
  application after a failed pre-check, and explains a 503 from 1A (masking comes first; check `fly status -a
  bank-policy-qa`; a file without notes does not need 1A). Reproduced on a local copy configured like Fly (on-disk
  database, factory start, 1A unreachable); with 1A answering, F17 gives its expected Not Eligible.
  The report is also cleared when the same application no longer has a pre-check (sent back to edit), so a failed
  second pre-check cannot leave the first report on screen.
