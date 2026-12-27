# ADR-027: Sanction review, a check of loans already sanctioned

Date: 25 Dec 2026 · Status: **accepted** by Anurag, 28 Dec 2026 ("Accept the four design records") · Builds on ADR-002 (the checks), ADR-010 in 1A (the version by date)

## Context
Anurag asked for a product a bank would pay for and chose two, in order: the Appraisal copilot, then this one. In the first
discovery round (Nov 2026), 3 of 7 people named costly incidents, among them a changed LTV rule that was not followed and an
audit point after a guideline change. The engine already picks the policy version by date, so it can also look back.

## Decision
1. **Input: one CSV row per sanctioned home loan** (`review/book.py`). No customer identifiers: an identity column refuses the
   export. A row that cannot be read is listed with the reason, never dropped.
2. **Each loan runs through the pre-check engine on its sanction date** and is set against the deviations and approver recorded
   then. Outcomes: outside policy, deviation not recorded, wrong approver, cannot be verified, record and figures differ, in order.
3. **Earlier-policy flag.** An exception is also checked on the version that had just ended. If it passes there, the report
   says so: a sign the change was not followed, not proof of why.
4. **No model is called.** Fixed rules only.
5. **What the export cannot test is named on every report** (title opinion, valuation age, repayment track, write-offs, salary
   credit). Silence is not a pass, and a loan with a gap is never "in order".
6. Output: one HTML file that opens offline, and `exceptions.csv`.

## Tests
Golden home-loan files without notes go through the CSV and back and give the reviewed result. In five made-up books of 300
loans, all 29 planted exceptions are found and nothing else is; the key is worked out without the engine, by the same author.
Blanking any one cell of an exception never turns it into "in order".

## Limits
Home loans only. Officer's notes and a third applicant have no column. No real book has been run, so how often such
exceptions occur, and how clean a real export is, are not known.
