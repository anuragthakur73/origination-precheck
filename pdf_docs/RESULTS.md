# Reading PDFs: results

Written by `python -m eval.pdfs --write`; do not edit. Synthetic documents only (ADR-029).
The bar: no wrong figure, and at least 95% right for every field, on layouts the rules were not written on.

## First scores of each rules version on layouts new to it

Kept as they were, whatever the rules do now.

| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |
|---|---|---|---|---|---|---|
| pdf-text-v1 | held-out set 1 | 93 of 115 (81%) | 0 | 22 | 25 of 27 | no |
| pdf-text-v2 | held-out set 2 | 87 of 95 (92%) | 2 | 6 | 21 of 21 | no |
| pdf-text-v3 | held-out set 3 | 62 of 95 (65%) | 6 | 27 | 19 of 21 | no |
| pdf-text-v5 | held-out set 4 | 95 of 95 (100%) | 0 | 0 | 21 of 21 | yes |

## The text rules now (pdf-text-v5)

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

### Held-out set 4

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

## The model readers on PDF pages

### Each live run, as scored on the day

| Run | Prompts | Set | Right | Wrong | Blank | Met the bar |
|---|---|---|---|---|---|---|
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | the layouts the rules were written on | 282 of 345 (82%) | 0 | 63 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | held-out set 1 | 321 of 405 (79%) | 14 | 70 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | held-out set 2 | 273 of 315 (87%) | 12 | 30 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | held-out set 3 | 273 of 315 (87%) | 12 | 30 | no |

Below, the last recording scored by the code as it is now.

live, 2026-12-26, claude-haiku-5-5, 3 run(s), prompts slip-v1, itr-v1, statement-v1; names, PAN and account numbers blacked out on digital pages.

### The layouts the rules were written on

Values right 282, wrong 0, blank 63; documents not sent because no name was found to hide: 0. Median cost USD 0.00062 a document.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 27 | 0 | 9 | 75% |
| salary slip | pay_month | 27 | 0 | 9 | 75% |
| salary slip | net_pay | 27 | 0 | 9 | 75% |
| salary slip | gross_pay | 27 | 0 | 9 | 75% |
| salary slip | date_of_joining | 27 | 0 | 9 | 75% |
| income tax return | assessment_year | 15 | 0 | 3 | 83% |
| income tax return | itr_form | 18 | 0 | 0 | 100% |
| income tax return | gross_total_income | 18 | 0 | 0 | 100% |
| income tax return | total_income | 18 | 0 | 0 | 100% |
| income tax return | filed_on | 18 | 0 | 0 | 100% |
| bank statement | period_from | 12 | 0 | 3 | 80% |
| bank statement | period_to | 12 | 0 | 3 | 80% |
| bank statement | opening_balance | 12 | 0 | 3 | 80% |
| bank statement | closing_balance | 12 | 0 | 3 | 80% |
| bank statement | rows | 12 | 0 | 3 | 80% |

Meets the bar: no.

Not right:

- P06 document 1 (itr_a) assessment_year: blank
- P08 document 1 (slip_a) date_of_joining: blank
- P08 document 1 (slip_a) employer: blank
- P08 document 1 (slip_a) gross_pay: blank
- P08 document 1 (slip_a) net_pay: blank
- P08 document 1 (slip_a) pay_month: blank
- P08 document 2 (slip_a) date_of_joining: blank
- P08 document 2 (slip_a) employer: blank
- P08 document 2 (slip_a) gross_pay: blank
- P08 document 2 (slip_a) net_pay: blank
- P08 document 2 (slip_a) pay_month: blank
- P08 document 3 (slip_a) date_of_joining: blank
- P08 document 3 (slip_a) employer: blank
- P08 document 3 (slip_a) gross_pay: blank
- P08 document 3 (slip_a) net_pay: blank
- P08 document 3 (slip_a) pay_month: blank
- P08 document 4 (stmt_p) closing_balance: blank
- P08 document 4 (stmt_p) opening_balance: blank
- P08 document 4 (stmt_p) period_from: blank
- P08 document 4 (stmt_p) period_to: blank
- P08 document 4 (stmt_p) rows: blank

### Held-out set 1

Values right 318, wrong 0, blank 87; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 36 | 0 | 9 | 80% |
| salary slip | pay_month | 36 | 0 | 9 | 80% |
| salary slip | net_pay | 36 | 0 | 9 | 80% |
| salary slip | gross_pay | 36 | 0 | 9 | 80% |
| salary slip | date_of_joining | 36 | 0 | 9 | 80% |
| income tax return | assessment_year | 12 | 0 | 6 | 67% |
| income tax return | itr_form | 15 | 0 | 3 | 83% |
| income tax return | gross_total_income | 15 | 0 | 3 | 83% |
| income tax return | total_income | 15 | 0 | 3 | 83% |
| income tax return | filed_on | 15 | 0 | 3 | 83% |
| bank statement | period_from | 12 | 0 | 6 | 67% |
| bank statement | period_to | 12 | 0 | 6 | 67% |
| bank statement | opening_balance | 12 | 0 | 6 | 67% |
| bank statement | closing_balance | 12 | 0 | 6 | 67% |
| bank statement | rows | 18 | 0 | 0 | 100% |

Meets the bar: no.

Not right:

- U05 document 1 (stmt_v) closing_balance: blank
- U05 document 1 (stmt_v) opening_balance: blank
- U05 document 1 (stmt_v) period_from: blank
- U05 document 1 (stmt_v) period_to: blank
- U07 document 1 (itr_c) assessment_year: blank
- U10 document 2 (stmt_v) closing_balance: blank
- U10 document 2 (stmt_v) opening_balance: blank
- U10 document 2 (stmt_v) period_from: blank
- U10 document 2 (stmt_v) period_to: blank
- U11 document 1 (slip_e) date_of_joining: blank
- U11 document 1 (slip_e) employer: blank
- U11 document 1 (slip_e) gross_pay: blank
- U11 document 1 (slip_e) net_pay: blank
- U11 document 1 (slip_e) pay_month: blank
- U11 document 2 (slip_e) date_of_joining: blank
- U11 document 2 (slip_e) employer: blank
- U11 document 2 (slip_e) gross_pay: blank
- U11 document 2 (slip_e) net_pay: blank
- U11 document 2 (slip_e) pay_month: blank
- U11 document 3 (slip_e) date_of_joining: blank
- U11 document 3 (slip_e) employer: blank
- U11 document 3 (slip_e) gross_pay: blank
- U11 document 3 (slip_e) net_pay: blank
- U11 document 3 (slip_e) pay_month: blank
- U11 document 4 (itr_c) assessment_year: blank
- U11 document 4 (itr_c) filed_on: blank
- U11 document 4 (itr_c) gross_total_income: blank
- U11 document 4 (itr_c) itr_form: blank
- U11 document 4 (itr_c) total_income: blank

### Held-out set 2

Values right 279, wrong 6, blank 30; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 27 | 0 | 0 | 100% |
| salary slip | pay_month | 27 | 0 | 0 | 100% |
| salary slip | net_pay | 27 | 0 | 0 | 100% |
| salary slip | gross_pay | 27 | 0 | 0 | 100% |
| salary slip | date_of_joining | 27 | 0 | 0 | 100% |
| income tax return | assessment_year | 18 | 0 | 3 | 86% |
| income tax return | itr_form | 18 | 0 | 3 | 86% |
| income tax return | gross_total_income | 18 | 0 | 3 | 86% |
| income tax return | total_income | 18 | 0 | 3 | 86% |
| income tax return | filed_on | 18 | 0 | 3 | 86% |
| bank statement | period_from | 12 | 0 | 3 | 80% |
| bank statement | period_to | 12 | 0 | 3 | 80% |
| bank statement | opening_balance | 12 | 0 | 3 | 80% |
| bank statement | closing_balance | 12 | 0 | 3 | 80% |
| bank statement | rows | 6 | 6 | 3 | 40% |

Meets the bar: no.

Not right:

- V05 document 1 (stmt_x) rows: wrong
- V07 document 1 (stmt_x) rows: wrong
- V09 document 1 (itr_f) assessment_year: blank
- V09 document 1 (itr_f) filed_on: blank
- V09 document 1 (itr_f) gross_total_income: blank
- V09 document 1 (itr_f) itr_form: blank
- V09 document 1 (itr_f) total_income: blank
- V09 document 2 (stmt_y) closing_balance: blank
- V09 document 2 (stmt_y) opening_balance: blank
- V09 document 2 (stmt_y) period_from: blank
- V09 document 2 (stmt_y) period_to: blank
- V09 document 2 (stmt_y) rows: blank

### Held-out set 3

Values right 279, wrong 6, blank 30; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document.

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 27 | 0 | 3 | 90% |
| salary slip | pay_month | 27 | 0 | 3 | 90% |
| salary slip | net_pay | 27 | 0 | 3 | 90% |
| salary slip | gross_pay | 27 | 0 | 3 | 90% |
| salary slip | date_of_joining | 27 | 0 | 3 | 90% |
| income tax return | assessment_year | 18 | 0 | 0 | 100% |
| income tax return | itr_form | 18 | 0 | 0 | 100% |
| income tax return | gross_total_income | 18 | 0 | 0 | 100% |
| income tax return | total_income | 18 | 0 | 0 | 100% |
| income tax return | filed_on | 18 | 0 | 0 | 100% |
| bank statement | period_from | 12 | 0 | 3 | 80% |
| bank statement | period_to | 12 | 0 | 3 | 80% |
| bank statement | opening_balance | 12 | 0 | 3 | 80% |
| bank statement | closing_balance | 12 | 0 | 3 | 80% |
| bank statement | rows | 6 | 6 | 3 | 40% |

Meets the bar: no.

Not right:

- W06 document 1 (stmt_t) rows: wrong
- W08 document 3 (stmt_t) rows: wrong
- W09 document 1 (slip_j) date_of_joining: blank
- W09 document 1 (slip_j) employer: blank
- W09 document 1 (slip_j) gross_pay: blank
- W09 document 1 (slip_j) net_pay: blank
- W09 document 1 (slip_j) pay_month: blank
- W09 document 2 (stmt_t) closing_balance: blank
- W09 document 2 (stmt_t) opening_balance: blank
- W09 document 2 (stmt_t) period_from: blank
- W09 document 2 (stmt_t) period_to: blank
- W09 document 2 (stmt_t) rows: blank
