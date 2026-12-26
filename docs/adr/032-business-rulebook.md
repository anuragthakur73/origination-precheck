# ADR-032: The business-loan rulebook: ratios and outcome in code

Date: 26 Dec 2026 · Status: **proposed** · Builds on ADR-024 (the Appraisal copilot), ADR-025 (draft rules and hand-worked borrowers), ADR-031
(business documents) · Phase 3 of the multi-agent plan, first part

## Context
Phase 3 adds the credit memo assistant for business loans. As with home loans, code settles every figure and the outcome before any model writes
a word. Three borrowers were worked by hand before this code existed (ADR-025).

## Decision
1. **One module, no model**: `appraisal/business_rulebook.py` takes figures an officer has confirmed and gives eight ratios (DB-BL-005 to 012), a
   suggested working capital limit (DB-BL-013) and one recommendation: sanction, refer or decline.
2. **Every limit comes from the policy file.** A changed limit in 1A changes the result with no change here. The bands are judged on exact
   fractions, so 1.25 meets a limit of 1.25; rounding is for reading only.
3. **The order is DB-BL-015's**: a hard stop or a ratio in its decline band; then missing evidence; then a refer band or documents that disagree;
   otherwise sanction. All reasons are listed, not only the first.
4. **Not known is never zero.** A figure nobody could read refers the case for missing evidence. "Does not apply" (no term loan, no interest) is said
   as such and does not refer.
5. **A disagreement between documents refers until an officer writes a reason.** A missing document cannot be cleared that way.
6. **The policy is read while still a draft, and the result says so** (`draft`). Nothing calls the module yet.

## Limits
- The limits are not confirmed by Anurag, and no banker has checked the hand-worked cases.
- A balance sheet does not show how old the debtors are, so the working capital suggestion waits for that figure.
- EBITDA should leave out one-off income (DB-BL-007). The accounts reader doesn't know which income is one-off: an officer must say.
- Term loan principal due next year is taken from the balance sheet's "due within 12 months" line; the existing loans' schedules are not read.
