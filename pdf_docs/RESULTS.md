# Reading PDFs: results

Written by `python -m eval.pdfs --write`; do not edit. Synthetic documents only (ADR-029).
The bar: no wrong figure, and at least 95% right for every field, on layouts the rules were not written on.
A statement's rows are right only if every date, debit, credit and balance is. Narrations are scored apart and are not part of the bar (Anurag, 26 Dec 2026).
Scores kept from before that day's change, in the two tables of past scores, counted a wrong narration as a wrong table.

## First scores of each rules version on layouts new to it

Kept as they were, whatever the rules do now.

| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |
|---|---|---|---|---|---|---|
| pdf-text-v1 | held-out set 1 | 93 of 115 (81%) | 0 | 22 | 25 of 27 | no |
| pdf-text-v2 | held-out set 2 | 87 of 95 (92%) | 2 | 6 | 21 of 21 | no |
| pdf-text-v3 | held-out set 3 | 62 of 95 (65%) | 6 | 27 | 19 of 21 | no |
| pdf-text-v5 | held-out set 4 | 95 of 95 (100%) | 0 | 0 | 21 of 21 | yes |
| pdf-text-v5 | held-out set 5 | 88 of 95 (93%) | 0 | 7 | 21 of 21 | no |

## The text rules now (pdf-text-v5)

### The layouts the rules were written on

Documents put together right: 23 of 23 (scans included). Digital documents read: 19. Values right 95, wrong 0, blank 0. Statements whose every balance adds up: 4 of 4. Business figures of a return (shown only): right 30, wrong 0, blank 0. Narrations exactly as printed (not part of the bar): 330 of 330 (100.0%).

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

Documents put together right: 27 of 27 (scans included). Digital documents read: 23. Values right 115, wrong 0, blank 0. Statements whose every balance adds up: 6 of 6. Business figures of a return (shown only): right 22, wrong 0, blank 3. Narrations exactly as printed (not part of the bar): 456 of 456 (100.0%).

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

Documents put together right: 21 of 21 (scans included). Digital documents read: 19. Values right 95, wrong 0, blank 0. Statements whose every balance adds up: 4 of 4. Business figures of a return (shown only): right 21, wrong 0, blank 9. Narrations exactly as printed (not part of the bar): 288 of 288 (100.0%).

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

Documents put together right: 21 of 21 (scans included). Digital documents read: 19. Values right 85, wrong 0, blank 10. Statements whose every balance adds up: 2 of 4. Business figures of a return (shown only): right 27, wrong 0, blank 3. Narrations exactly as printed (not part of the bar): 132 of 288 (45.8%).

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

Documents put together right: 21 of 21 (scans included). Digital documents read: 19. Values right 95, wrong 0, blank 0. Statements whose every balance adds up: 4 of 4. Business figures of a return (shown only): right 21, wrong 0, blank 9. Narrations exactly as printed (not part of the bar): 300 of 300 (100.0%).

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

### Held-out set 5

Documents put together right: 21 of 21 (scans included). Digital documents read: 19. Values right 88, wrong 0, blank 7. Statements whose every balance adds up: 5 of 5. Business figures of a return (shown only): right 14, wrong 0, blank 11. Narrations exactly as printed (not part of the bar): 366 of 366 (100.0%).

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 9 | 0 | 0 | 100% |
| salary slip | pay_month | 6 | 0 | 3 | 67% |
| salary slip | net_pay | 9 | 0 | 0 | 100% |
| salary slip | gross_pay | 9 | 0 | 0 | 100% |
| salary slip | date_of_joining | 9 | 0 | 0 | 100% |
| income tax return | assessment_year | 5 | 0 | 0 | 100% |
| income tax return | itr_form | 5 | 0 | 0 | 100% |
| income tax return | gross_total_income | 3 | 0 | 2 | 60% |
| income tax return | total_income | 3 | 0 | 2 | 60% |
| income tax return | filed_on | 5 | 0 | 0 | 100% |
| bank statement | period_from | 5 | 0 | 0 | 100% |
| bank statement | period_to | 5 | 0 | 0 | 100% |
| bank statement | opening_balance | 5 | 0 | 0 | 100% |
| bank statement | closing_balance | 5 | 0 | 0 | 100% |
| bank statement | rows | 5 | 0 | 0 | 100% |

Meets the bar: no.

## Both readers together

The bar is judged on this (Anurag, 26 Dec 2026, after the model alone had missed it on set 5). It is what the officer is shown: the fixed rules' value and
the model's, from the last recording. Where the two differ nothing is settled, and it counts as blank here.
**A scan has only the model's reading**, so there the model stands alone: a value it misses is left for the officer to type.

| Set | Model alone | Both together: right | Wrong | Blank | Of the blank, readings differ | Digital pages | Scans (model only) | Model alone met the bar | Both met the bar |
|---|---|---|---|---|---|---|---|---|---|
| held-out set 1 | 405 of 405 | 405 of 405 | 0 | 0 | 0 | 345 of 345 | 60 of 60 | yes | yes |
| held-out set 2 | 315 of 315 | 315 of 315 | 0 | 0 | 0 | 285 of 285 | 30 of 30 | yes | yes |
| held-out set 4 | 311 of 315 | 315 of 315 | 0 | 0 | 0 | 285 of 285 | 30 of 30 | no | yes |
| held-out set 5 | 309 of 315 | 315 of 315 | 0 | 0 | 0 | 285 of 285 | 30 of 30 | no | yes |

## The model readers on PDF pages, alone

### Each live run, as scored on the day

| Run | Prompts | Set | Right | Wrong | Blank | Met the bar |
|---|---|---|---|---|---|---|
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | the layouts the rules were written on | 282 of 345 (82%) | 0 | 63 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | held-out set 1 | 321 of 405 (79%) | 14 | 70 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | held-out set 2 | 273 of 315 (87%) | 12 | 30 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-v1 | held-out set 3 | 273 of 315 (87%) | 12 | 30 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v1 | the layouts the rules were written on | 333 of 345 (97%) | 12 | 0 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v1 | held-out set 1 | 393 of 405 (97%) | 6 | 6 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v1 | held-out set 2 | 304 of 315 (97%) | 11 | 0 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v1 | held-out set 3 | 306 of 315 (97%) | 9 | 0 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v1 | held-out set 4 | 305 of 315 (97%) | 8 | 2 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v2 | held-out set 1 | 405 of 405 (100%) | 0 | 0 | yes |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v2 | held-out set 2 | 315 of 315 (100%) | 0 | 0 | yes |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v2 | held-out set 4 | 311 of 315 (99%) | 0 | 4 | no |
| live, 2026-12-26 | slip-v1, itr-v1, statement-page-v2 | held-out set 5 | 309 of 315 (98%) | 0 | 6 | no |

Below, the last recording scored by the code as it is now.

live, 2026-12-26, claude-haiku-5-5, 3 run(s), prompts slip-v1, itr-v1, statement-page-v2; names, PAN and account numbers blacked out on digital pages.

### Held-out set 1

Values right 405, wrong 0, blank 0; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document. Narrations exactly as printed (not part of the bar): 1327 of 1368 (97.0%).

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 45 | 0 | 0 | 100% |
| salary slip | pay_month | 45 | 0 | 0 | 100% |
| salary slip | net_pay | 45 | 0 | 0 | 100% |
| salary slip | gross_pay | 45 | 0 | 0 | 100% |
| salary slip | date_of_joining | 45 | 0 | 0 | 100% |
| income tax return | assessment_year | 18 | 0 | 0 | 100% |
| income tax return | itr_form | 18 | 0 | 0 | 100% |
| income tax return | gross_total_income | 18 | 0 | 0 | 100% |
| income tax return | total_income | 18 | 0 | 0 | 100% |
| income tax return | filed_on | 18 | 0 | 0 | 100% |
| bank statement | period_from | 18 | 0 | 0 | 100% |
| bank statement | period_to | 18 | 0 | 0 | 100% |
| bank statement | opening_balance | 18 | 0 | 0 | 100% |
| bank statement | closing_balance | 18 | 0 | 0 | 100% |
| bank statement | rows | 18 | 0 | 0 | 100% |

Meets the bar: yes.

### Held-out set 2

Values right 315, wrong 0, blank 0; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document. Narrations exactly as printed (not part of the bar): 869 of 1080 (80.5%).

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 27 | 0 | 0 | 100% |
| salary slip | pay_month | 27 | 0 | 0 | 100% |
| salary slip | net_pay | 27 | 0 | 0 | 100% |
| salary slip | gross_pay | 27 | 0 | 0 | 100% |
| salary slip | date_of_joining | 27 | 0 | 0 | 100% |
| income tax return | assessment_year | 21 | 0 | 0 | 100% |
| income tax return | itr_form | 21 | 0 | 0 | 100% |
| income tax return | gross_total_income | 21 | 0 | 0 | 100% |
| income tax return | total_income | 21 | 0 | 0 | 100% |
| income tax return | filed_on | 21 | 0 | 0 | 100% |
| bank statement | period_from | 15 | 0 | 0 | 100% |
| bank statement | period_to | 15 | 0 | 0 | 100% |
| bank statement | opening_balance | 15 | 0 | 0 | 100% |
| bank statement | closing_balance | 15 | 0 | 0 | 100% |
| bank statement | rows | 15 | 0 | 0 | 100% |

Meets the bar: yes.

### Held-out set 4

Values right 311, wrong 0, blank 4; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document. Narrations exactly as printed (not part of the bar): 1098 of 1098 (100.0%).

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 30 | 0 | 0 | 100% |
| salary slip | pay_month | 30 | 0 | 0 | 100% |
| salary slip | net_pay | 30 | 0 | 0 | 100% |
| salary slip | gross_pay | 30 | 0 | 0 | 100% |
| salary slip | date_of_joining | 30 | 0 | 0 | 100% |
| income tax return | assessment_year | 18 | 0 | 0 | 100% |
| income tax return | itr_form | 18 | 0 | 0 | 100% |
| income tax return | gross_total_income | 18 | 0 | 0 | 100% |
| income tax return | total_income | 18 | 0 | 0 | 100% |
| income tax return | filed_on | 18 | 0 | 0 | 100% |
| bank statement | period_from | 15 | 0 | 0 | 100% |
| bank statement | period_to | 15 | 0 | 0 | 100% |
| bank statement | opening_balance | 11 | 0 | 4 | 73% |
| bank statement | closing_balance | 15 | 0 | 0 | 100% |
| bank statement | rows | 15 | 0 | 0 | 100% |

Meets the bar: no.

Not right:

- X06 document 1 (stmt_n) opening_balance: blank
- X08 document 3 (stmt_n) opening_balance: blank

### Held-out set 5

Values right 309, wrong 0, blank 6; documents not sent because no name was found to hide: 0. Median cost USD 0.00032 a document. Narrations exactly as printed (not part of the bar): 1040 of 1296 (80.2%).

| Document | Field | Right | Wrong | Blank | Right % |
|---|---|---|---|---|---|
| salary slip | employer | 30 | 0 | 0 | 100% |
| salary slip | pay_month | 30 | 0 | 0 | 100% |
| salary slip | net_pay | 30 | 0 | 0 | 100% |
| salary slip | gross_pay | 30 | 0 | 0 | 100% |
| salary slip | date_of_joining | 30 | 0 | 0 | 100% |
| income tax return | assessment_year | 15 | 0 | 0 | 100% |
| income tax return | itr_form | 15 | 0 | 0 | 100% |
| income tax return | gross_total_income | 15 | 0 | 0 | 100% |
| income tax return | total_income | 15 | 0 | 0 | 100% |
| income tax return | filed_on | 15 | 0 | 0 | 100% |
| bank statement | period_from | 18 | 0 | 0 | 100% |
| bank statement | period_to | 18 | 0 | 0 | 100% |
| bank statement | opening_balance | 12 | 0 | 6 | 67% |
| bank statement | closing_balance | 18 | 0 | 0 | 100% |
| bank statement | rows | 18 | 0 | 0 | 100% |

Meets the bar: no.

Not right:

- Y06 document 1 (stmt_j) opening_balance: blank
- Y09 document 2 (stmt_j) opening_balance: blank
