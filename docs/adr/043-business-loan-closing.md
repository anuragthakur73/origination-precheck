# ADR-043: A business loan from its sanction to the mock payout

Date: 28 Dec 2026 · Status: **accepted** by Anurag, 28 Dec 2026 ("Confirm and merge", which also confirmed the bank rules it uses, DB-BL-018 to 028) ·
Extends ADR-036 (closing a home loan) · 1A ADR-028 (the rules and where each number comes from)

## Context
A sanctioned business loan stopped at the authority's decision, because the policy had no rate, fee, letter or security rule. Policy v0.2.0 now has them.

## Decision
1. **The same steps, the same gate, the same people.** `closing.py` keeps the order, the record and `blocks()`. `closing_business.py` holds only what differs: terms, statement, letter, conditions and
   the extra checks. One gate means one place that can open a payout.
2. **Two facilities in one loan.** A term loan for new machinery, a cash credit limit, or both. The term loan gets RBI's Key Facts Statement with its APR and schedule. The limit gets its terms in writing
   and no APR: what is used changes from day to day.
3. **The authority decides on the terms and sees them first.** The officer types the months and the machinery's cost before the case goes up. The note shows the rate above repo, the borrower's own share,
   and any reason why the loan could not be closed here. If the authority sanctions another amount and both parts were asked for, they say how much of it is the limit.
4. **The first year's instalments may not be above what the DSCR counted.** If they are, no statement is issued and the loan goes back for a new appraisal.
5. **The stock statement is figures, not words.** The officer types stock, trade creditors and debtors; code works out the drawing power (DB-BL-013). A statement that is too old or gives a drawing power of
   nil keeps the payout shut. The mock loan system is told the limit and what may be used now.
6. **What is closed by hand:** more than Rs 20 lakh in total, an enterprise that is not micro or small, more than 75% of the machinery's cost, more than 84 months.
7. **The policy version is kept with the loan.** Policy 0.2.0 repeats 0.1.0 (rules 001 to 017) word for word and adds the closing rules, so a loan is appraised the same under either. An appraisal uses the
   latest approved version; a closing keeps the version it started with. If a later version is still a draft, the note, the statement, the letter and the page say so.
8. **The closing agent stays off for business loans.** It was tested on home loans only.

## What was tested
All 221 combinations of open conditions (term loan with limit, term loan only, limit only), and 21 ways of changing the record behind the steps: no handover opened. Seven whole business loans from their
PDFs through the service's own routes ([results](../full-test.md)): four handed over, two declined, and one sanctioned outside the closing rules and refused a closing. The live demo's business loan now goes to the payout. Offline
only: no paid run was needed, because no agent takes part after the sanction.

## Limits
- Synthetic cases only. The rules were proposed by Claude and confirmed by the owner, whose experience is in retail lending. No MSME lender has looked at them, the statement or the letter.
- The policy is chosen by its number, not by date: the synthetic loans are dated before v0.2.0 would start (1 July 2027, a placeholder).
- RBI asks for a Key Facts Statement for an MSME term loan. That a limit needs none is Claude's reading of the rule, not RBI's words.
- One statement covers both parts, with stamp duty counted once, in the term loan. A bank may stamp the two agreements separately.
- Not covered: guarantee cover (CGTMSE), collateral, a start-up period without instalments, second-hand machinery, the yearly renewal, and the monthly statements after the payout.
- The insurance premium is not a charge in the statement: the borrower buys it from any insurer.
