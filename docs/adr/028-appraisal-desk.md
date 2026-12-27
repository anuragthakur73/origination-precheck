# ADR-028: The Appraisal desk, the copilot as a page a bank can try

Date: 25 Dec 2026 · Status: **accepted** by Anurag, 28 Dec 2026 ("Accept the four design records") · Builds on ADR-024 (the Appraisal copilot)

## Context
The copilot needs a server, a key and a prepared run before anyone can see it work. A buyer should be able to open a link.

## Decision
1. **One page, ten synthetic cases** (`desk/`): documents beside the figures read, the officer's confirmation, disagreements,
   arithmetic, recommendation on request, one blind case, a decision with the service's own limits, a second officer on declines.
2. **The page holds results, not rules.** `python -m desk.build` computes every state with the service's code. What a user can
   change is limited to states computed in advance (D01 a cleared gap, D03 a fresh valuation, D06 a longer title search).
3. **Recorded explanations only where they still hold.** The live runs predate the change to DB-HL-041 on 25 Dec 2026, so the
   words for self-employed cases are not shown. A new live run is needed to bring them back.
4. It calls no model, sends nothing, and keeps decisions in the visitor's browser.

## Limits
The page repeats the service's decision checks in JavaScript for the demo; the service stays the authority. The blind case is
chosen, not drawn. It takes no new files: real files need intake, PDF reading (separate work) and the bank's sign-in.
