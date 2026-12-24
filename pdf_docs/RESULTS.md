# Reading PDFs: results

Written by `python -m eval.pdfs --write`; do not edit. Synthetic documents only (ADR-027).
The bar: no wrong figure, and at least 95% right for every field, on layouts the rules were not written on.

## First scores of each rules version on layouts new to it

Kept as they were, whatever the rules do now.

| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |
|---|---|---|---|---|---|---|
| pdf-text-v1 | held-out set 1 | 93 of 115 (81%) | 0 | 22 | 25 of 27 | no |
| pdf-text-v2 | held-out set 2 | 87 of 95 (92%) | 2 | 6 | 21 of 21 | no |
| pdf-text-v3 | held-out set 3 | 62 of 95 (65%) | 6 | 27 | 19 of 21 | no |

## The text rules now (pdf-text-v4)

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

Documents put together right: 27 of 27 (scans included). Digital documents read: 23. Values right 115, wrong 0, blank 0. Statements whose every balance adds up: 6 of 6. Business figures of a return (shown only): right 22, wrong 0, blank 3.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 12 | 0 | 0 | 100% |
| salary slip | pay_month | 12 | 0 | 0 | 100% |
| salary slip | net_pay | 12 | 0 | 0 | 100% |
| salary slip | gross_pay | 12 | 0 | 0 | 100% |
| salary slip | date_of_joining | 12 | 0 | 0 | 100% |
| income tax return | assessment_year | 5 | 0 | 0 | 100% |
| income tax return | itr_form | 5 | 0 | 0 | 100% |
| income tax return | gross_total_income | 5 | 0 | 0 | 100% |
| income tax return | total_income | 5 | 0 | 0 | 100% |
| income tax return | filed_on | 5 | 0 | 0 | 100% |
| bank statement | period_from | 6 | 0 | 0 | 100% |
| bank statement | period_to | 6 | 0 | 0 | 100% |
| bank statement | opening_balance | 6 | 0 | 0 | 100% |
| bank statement | closing_balance | 6 | 0 | 0 | 100% |
| bank statement | rows | 6 | 0 | 0 | 100% |

Meets the bar: yes.

### Held-out set 2

Documents put together right: 21 of 21 (scans included). Digital documents read: 19. Values right 95, wrong 0, blank 0. Statements whose every balance adds up: 4 of 4. Business figures of a return (shown only): right 21, wrong 0, blank 9.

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

### Held-out set 3

Documents put together right: 21 of 21 (scans included). Digital documents read: 19. Values right 85, wrong 0, blank 10. Statements whose every balance adds up: 2 of 4. Business figures of a return (shown only): right 27, wrong 0, blank 3.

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
| bank statement | period_from | 2 | 0 | 2 | 50% |
| bank statement | period_to | 2 | 0 | 2 | 50% |
| bank statement | opening_balance | 2 | 0 | 2 | 50% |
| bank statement | closing_balance | 2 | 0 | 2 | 50% |
| bank statement | rows | 2 | 0 | 2 | 50% |

Meets the bar: no.

## The model readers on PDF pages

Not measured yet: this needs a live run with an API key (`python -m eval.pdfs --record --repeat 3 --env ..\bank-policy-qa\.env`).
