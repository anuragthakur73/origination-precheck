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
6. **Agreed by Anurag, 26 Dec 2026**: the eight limits; one ratio in its decline band is enough to recommend a decline; sole proprietors only, up to
   Rs 5 crore of term loan and cash credit asked for in total; and the owner's credit score (DB-BL-017): 700 meets, 680 to 699 refers, below 680
   declines, no history refers. Two limits moved from the draft: term debt to net worth declines above 3, not 4, and a fall in sales of up to 5% meets.
7. **The policy is read while still a draft, and the result says so** (`draft`). Nothing calls the module yet.

## Limits
- The policy is still a draft as a whole: DB-BL-002, 003, 004, 013, 014 and 016 are not confirmed. No banker has checked the hand-worked cases.
- DSCR starts from net profit as the rule says, so a one-off gain is left out of EBITDA but not out of DSCR. In case M04 that
  is the difference between a DSCR of 3.25 (sanction) and 0.22 (decline). Open for Anurag.
- Loans from friends or relatives ("other borrowings") count in total outside liabilities and total debt, not in term debt.
- The ratios count the new term loan but not a rise in the cash credit limit.
- A balance sheet does not show how old the debtors are, so the working capital suggestion waits for that figure.
- EBITDA should leave out one-off income (DB-BL-007). The accounts reader doesn't know which income is one-off: an officer must say.
- Term loan principal due next year is taken from the balance sheet's "due within 12 months" line; the existing loans' schedules are not read.
