# ADR-025: Business loans: draft rules and three hand-worked borrowers, before any calculator

Date: 25 Dec 2026 · Status: **accepted** by Anurag, 28 Dec 2026 ("Accept the four design records"; the limits were agreed on
26 Dec 2026 and the other rules on 28 Dec 2026, so policy v0.1.0 is approved) · Builds on ADR-024 (the Appraisal copilot), 1A ADR-025 (the draft rules)

## Context
The combined plan (Claude Doc, 25 Dec 2026) adds business loans beside home loans in this repo: shared document, evidence
and sign-off steps, separate rulebooks. Step 2 settles the rules and the expected answers before any code computes them,
as the home-loan labels were written before any run.

## Decision
1. **Rules come from 1A**, as for every product: `rules_snapshot/business_loan_0.1.0.json`, DB-BL-001 to 016, `draft`.
   `scripts/snapshot_rules.py` now saves and checks it, so 1A's drift job covers it too.
2. **Three made-up borrowers, worked by hand** in `business/cases_v0_1.json`: BC1 a company (refer), BC2 a sole proprietor
   (sanction), BC3 a sole proprietor (decline), each with all eight ratios, the working and the band, plus three variants
   on missing evidence. `tests/test_business_cases.py` checks the arithmetic, that each working uses only the case's own
   figures, and the bands against the snapshot's limits. Changing a limit in 1A shows which cases must be worked again.
3. **Nothing uses the draft.** The pre-check still accepts home, car and property loans only.

## Limits
- Claude chose the figures and worked the answers; no banker has checked them (`checked_by` is empty). They test that a
  calculator follows the draft rules, not that the rules are right.
- Open for Anurag: the limits, whether one ratio in its decline band declines, loan types and the maximum amount, a
  bureau score rule, and the working capital method (listed in 1A's ADR-025).
