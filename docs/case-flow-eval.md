# From upload to the sanctioning authority: results

Written by `python -m eval.case_flow --write` (case-manager-v1, accept-by-checks-v1); a test fails if it no longer matches the code. No API call. Every document is synthetic. Design: [ADR-034](adr/034-case-manager.md), [ADR-030](adr/030-confirm-exceptions.md).

## Whole cases

The officer here agrees with every figure put to them and clears nothing. Before phase 4 the officer confirmed every field.

| Case | Fields | Accepted by checks | Confirmed by the officer | Where it ends |
|---|---|---|---|---|
| Home loan | 32 | 20 | 12 | with the authority: sanction recommended, Rs 29,90,000 |
| Business loan | 60 | 50 | 10 | with the authority: sanction recommended, Rs 9,00,000 |
| Home loan, one slip higher than the bank credit | 32 | 10 | 22 | stays with the officer: 2027-03: slip net pay Rs 2,32,000, salary credit Rs 2,22,000 |
| Home loan, one slip of another person | 32 | 0 | 32 | stays with the officer: the documents belong to 2 different people: their PANs differ: bring the right paper, or send the case on as it is |
| Home loan, a late payment on the bureau report | 32 | 20 | 12 | with the authority: decline recommended |
| Business loan, in the one-in-ten sample | 60 | 0 | 60 | with the authority: sanction recommended, Rs 9,00,000 |

## Wrong figures planted

Each figure, date and month of the documents that have two readings is made wrong in several ways, one at a time, and the whole case is checked again.

| Planted | Home loan | Business loan |
|---|---|---|
| Wrong in one reading: accepted without the officer | 0 of 790 | 0 of 430 |
| Wrong the same way in both readings: accepted without the officer | 6 of 395 | 12 of 215 |

**What this shows:** a mistake by one reader reaches the officer. **What gets through:** the same mistake by both readers, in a field that no total or other document checks (gst certificate issued on, gst certificate liability from, gst certificate valid from, salary slip gross pay, udyam certificate commenced on, udyam certificate incorporated on, udyam certificate registered on). The one-in-ten sample is the only guard against that.

## Limits

- The slips and the statement of the home cases have no live reading. Their model readings here are made up from the printed figures, so this tests the flow and the checks, not how well the model reads. The valuation, legal and business documents use readings recorded from the live model, except the two returns, which have none and so go to the officer.
- One home case and one business case, both made by the author of the code. The share accepted by checks is a result on these cases, not a forecast for real files.
- Planted mistakes are counted one at a time. Two different mistakes that cancel out were not tried.
