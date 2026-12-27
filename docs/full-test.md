# Whole loans, from the uploaded PDFs to the end: results

Written by `python -m eval.whole_loan --write`; a test fails if it no longer matches the code. No API call. Every person and paper is synthetic. Design: [ADR-038](adr/038-full-test-and-attacks.md).

**17 of 17 loans ended where they should.** The right end of each was written down before any was run.

Each loan goes through the service's own routes. An officer uploads, confirms and closes, an authority decides, and a second person releases the loan or reviews the decline, each with their own key.

| Loan | Kind | What is special | Figures accepted by checks | Steps by the officer / the authorities | Where it ended | As expected |
|---|---|---|---|---|---|---|
| H1 | Home | Papers agree | 20 of 32 | 16 / 3 | handed over, Rs 29,90,000 | yes |
| H2 | Home | One slip is Rs 10,000 above the bank credit; the officer writes why | 10 of 32 | 19 / 3 | handed over, Rs 29,90,000 | yes |
| H3 | Home | One slip is another person's | 0 of 32 | 11 / 0 | stays with the officer | yes |
| H4 | Home | A late payment on the bureau report; the authority declines and a second person agrees | 20 of 32 | 6 / 3 | declined, no closing | yes |
| H5 | Home | The authority sanctions Rs 25,00,000 instead, with a reason | 20 of 32 | 16 / 3 | handed over, Rs 25,00,000 | yes |
| H6 | Home | In the one-in-ten sample: the officer confirms every figure | 0 of 32 | 20 / 3 | handed over, Rs 29,90,000 | yes |
| H7 | Home | Every AI model switched off | 0 of 32 | 20 / 3 | handed over, Rs 29,90,000 | yes |
| H8 | Home | Decided blind, before the recommendation is shown | 20 of 32 | 16 / 2 | handed over, Rs 29,90,000 | yes |
| H9 | Home | A charge changes after the letter, so the Key Facts Statement and the letter are issued again | 20 of 32 | 20 / 3 | handed over, Rs 29,90,000 | yes |
| H10 | Home | The authority adds a condition of their own | 20 of 32 | 17 / 4 | handed over, Rs 29,90,000 | yes |
| B1 | Business | Papers agree: a term loan and a cash credit limit | 50 of 60 | 16 / 3 | handed over, Rs 9,00,000 | yes |
| B2 | Business | In the one-in-ten sample: the officer confirms every figure | 0 of 60 | 22 / 3 | handed over, Rs 9,00,000 | yes |
| B3 | Business | The owner has a loan in default (NPA) | 50 of 60 | 4 / 3 | declined, no closing | yes |
| B4 | Business | The case is sent on with the credit bureau answer missing; the authority declines | 50 of 60 | 5 / 3 | declined, no closing | yes |
| B5 | Business | The authority sanctions the term loan and only half the limit | 50 of 60 | 16 / 3 | handed over, Rs 7,00,000 | yes |
| B6 | Business | Only a cash credit limit is asked for | 50 of 60 | 14 / 3 | handed over, Rs 4,00,000 | yes |
| B7 | Business | The term loan is more than 75% of the machinery's cost; the authority sanctions it all the same | 50 of 60 | 4 / 2 | sanctioned, Rs 9,00,000; closing refused | yes |

For every loan handed over, the test also works out the EMI by the formula and checks that the amount is the same in the decision, the Key Facts Statement, the letter and the handover, that every condition was met, and that three different people acted.

## What the first run found

- **A statement's balance could not always be confirmed.** The page showed the opening and closing balance in rupees while the case kept them in paise. A balance with paise was refused, and any other was counted as an officer's correction. It showed in the four loans where an officer had to confirm the statement (H2, H3, H6, H7). It is fixed. No figure used for a decision was wrong.

## Limits

- One home loan and one business loan, in 17 situations, both made by the author of the code.
- The model's readings are replayed or made up from the printed figures, and no AI agent runs in these loans. The agents have their own tests.
- A business loan is closed under policy v0.2.0, whose rules for rate, fee, letter and security were set against published bank terms; no MSME lender has checked them ([ADR-043](adr/043-business-loan-closing.md)).
- B7 stops on purpose: the authority was shown before deciding that such a loan is closed by hand.
- No money moves. The handover is a record for a mock loan system.
