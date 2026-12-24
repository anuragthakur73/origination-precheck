# Reading PDFs: results

Written by `python -m eval.pdfs --write`; do not edit. Synthetic documents only (ADR-027).
The bar: no wrong figure, and at least 95% right for every field, on layouts the rules were not written on.

## First scores of each rules version on layouts new to it

Kept as they were, whatever the rules do now.

| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |
|---|---|---|---|---|---|---|
| pdf-text-v1 | held-out set 1 | 93 of 115 (81%) | 0 | 22 | 25 of 27 | no |

## The text rules now (pdf-text-v1)

### The layouts the rules were written on

Documents put together right: 23 of 23 (scans included). Digital documents read: 19. Values right 95, wrong 0, blank 0. Statements whose every balance adds up: 4 of 4. Business figures of a return (shown only): right 30, wrong 0, blank 0.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 9 | 0 | 0 | 100% |
| salary slip | pay_month | 9 | 0 | 0 | 100% |
| salary slip | net_pay | 9 | 0 | 0 | 100% |
| salary slip | gross_pay | 9 | 0 | 0 | 100% |
| salary slip | date_of_joining | 9 | 0 | 0 | 100% |
| income tax return | assessment_year | 6 | 0 | 0 | 100% |
| income tax return | itr_form | 6 | 0 | 0 | 100% |
| income tax return | gross_total_income | 6 | 0 | 0 | 100% |
| income tax return | total_income | 6 | 0 | 0 | 100% |
| income tax return | filed_on | 6 | 0 | 0 | 100% |
| bank statement | period_from | 4 | 0 | 0 | 100% |
| bank statement | period_to | 4 | 0 | 0 | 100% |
| bank statement | opening_balance | 4 | 0 | 0 | 100% |
| bank statement | closing_balance | 4 | 0 | 0 | 100% |
| bank statement | rows | 4 | 0 | 0 | 100% |

Meets the bar: yes.

### Held-out set 1

Documents put together right: 25 of 27 (scans included). Digital documents read: 23. Values right 93, wrong 0, blank 22. Statements whose every balance adds up: 1 of 6. Business figures of a return (shown only): right 17, wrong 0, blank 8.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 9 | 0 | 3 | 75% |
| salary slip | pay_month | 12 | 0 | 0 | 100% |
| salary slip | net_pay | 12 | 0 | 0 | 100% |
| salary slip | gross_pay | 12 | 0 | 0 | 100% |
| salary slip | date_of_joining | 12 | 0 | 0 | 100% |
| income tax return | assessment_year | 5 | 0 | 0 | 100% |
| income tax return | itr_form | 5 | 0 | 0 | 100% |
| income tax return | gross_total_income | 5 | 0 | 0 | 100% |
| income tax return | total_income | 5 | 0 | 0 | 100% |
| income tax return | filed_on | 2 | 0 | 3 | 40% |
| bank statement | period_from | 3 | 0 | 3 | 50% |
| bank statement | period_to | 3 | 0 | 3 | 50% |
| bank statement | opening_balance | 3 | 0 | 3 | 50% |
| bank statement | closing_balance | 4 | 0 | 2 | 67% |
| bank statement | rows | 1 | 0 | 5 | 17% |

Meets the bar: no.

## The model readers on PDF pages

Not measured yet: this needs a live run with an API key (`python -m eval.pdfs --record --repeat 3 --env ..\bank-policy-qa\.env`).
