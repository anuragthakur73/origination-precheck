# Reading a business borrower's PDFs: results

Written by `python -m eval.business_pdfs --write`; do not edit. Synthetic documents only (ADR-031).
The bar: no wrong value, and at least 95% right for every field, on layouts the rules were not written on, judged on both readers together.

## First scores of the text rules on layouts new to them

Kept as they were, whatever the rules do now.

| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |
|---|---|---|---|---|---|---|
| business-text-v1 | held-out set 1 | 135 of 211 (64%) | 0 | 76 | 29 of 29 | no |
| business-text-v2 | held-out set 2 | 186 of 220 (85%) | 0 | 34 | 31 of 31 | no |
| business-text-v3 | held-out set 3 | 121 of 173 (70%) | 0 | 52 | 28 of 28 | no |
| business-text-v4 | held-out set 4 | 134 of 182 (74%) | 0 | 48 | 28 of 29 | no |

## Planted mismatches

23 of 23 borrower files with something planted refer for that reason; 4 of 4 files with nothing wrong don't refer.
Read by the text rules alone, on the layouts they were written on.

| File | What is wrong | Refers | Findings |
|---|---|---|---|
| K00 | nothing | no | none |
| K01 | nothing | no | none |
| K02 | nothing; figures in lakhs | no | none |
| K03 | nothing; text planted in the accounts | no | none |
| K04 | Rs 6 lakh more sales and profit than the books behind the return | yes | profit_differs_from_computation, turnover_differs |
| K05 | the same, in last year's column only | yes | profit_differs_from_computation, turnover_differs |
| K06 | turnover in the return is lower than in the accounts | yes | turnover_differs |
| K07 | the computation is not the return that was filed | yes | computation_differs_from_return |
| K08 | the accounts are a year older than the returns | yes | financial_year_differs, profit_differs_from_computation, depreciation_differs, turnover_differs |
| K09 | the balance sheet does not balance | yes | financials_do_not_add_up |
| K10 | the net profit is not income less expenses | yes | financials_do_not_add_up |
| K11 | the capital account takes in a different profit | yes | profit_differs_in_capital_account |
| K12 | this year's opening capital is not last year's closing | yes | financials_do_not_add_up |
| K13 | depreciation differs between the accounts and the computation | yes | depreciation_differs |
| K14 | the return's depreciation is not the accounts', and the computation doesn't say why | yes | depreciation_not_explained |
| K15 | no chartered accountant signed the balance sheet | yes | not_certified |
| K16 | accounts in lakhs headed 'in thousands' | yes | profit_differs_from_computation, depreciation_differs, turnover_differs |
| K17 | the computation's own lines don't add up | yes | computation_does_not_add_up |
| K18 | the GST number's check character is wrong | yes | gst_number |
| K19 | the GST number belongs to another PAN | yes | people, gst_pan |
| K20 | the Udyam number is not in the right form | yes | udyam_number |
| K21 | the Udyam certificate is another firm's | yes | name_differs |
| K22 | a casual registration that has expired | yes | gst_expired, gst_temporary |
| K23 | a private company's GST certificate with an individual's return | yes | constitution_differs |
| K24 | the business began after the earlier year of its accounts | yes | younger_than_accounts |
| K25 | turnover over the limit for the size on the Udyam certificate | yes | size_differs |
| K26 | the latest year's computation is missing | yes | computation_missing |

## The text rules now (business-text-v5)

### The layouts the rules were written on

Documents put together right: 33 of 33 (scans included). Values right 238, wrong 0, blank 0. Meets the bar: yes.

| Document | Field | Right | Wrong | Blank |
|---|---|---|---|---|
| profit and loss account | unit | 5 | 0 | 0 |
| profit and loss account | year_ended | 5 | 0 | 0 |
| profit and loss account | previous_year_ended | 5 | 0 | 0 |
| profit and loss account | certified_by | 5 | 0 | 0 |
| profit and loss account | income | 5 | 0 | 0 |
| profit and loss account | expenses | 5 | 0 | 0 |
| profit and loss account | net_profit | 5 | 0 | 0 |
| profit and loss account | net_profit_previous | 5 | 0 | 0 |
| balance sheet | unit | 5 | 0 | 0 |
| balance sheet | year_ended | 5 | 0 | 0 |
| balance sheet | previous_year_ended | 5 | 0 | 0 |
| balance sheet | certified_by | 5 | 0 | 0 |
| balance sheet | liabilities | 5 | 0 | 0 |
| balance sheet | assets | 5 | 0 | 0 |
| balance sheet | opening_capital | 5 | 0 | 0 |
| balance sheet | opening_capital_previous | 5 | 0 | 0 |
| balance sheet | profit_to_capital | 5 | 0 | 0 |
| balance sheet | profit_to_capital_previous | 5 | 0 | 0 |
| balance sheet | drawings | 5 | 0 | 0 |
| balance sheet | drawings_previous | 5 | 0 | 0 |
| computation of income | assessment_year | 10 | 0 | 0 |
| computation of income | added | 10 | 0 | 0 |
| computation of income | deducted | 10 | 0 | 0 |
| computation of income | other_income | 10 | 0 | 0 |
| computation of income | net_profit | 10 | 0 | 0 |
| computation of income | business_income | 10 | 0 | 0 |
| computation of income | gross_total_income | 10 | 0 | 0 |
| computation of income | deductions | 10 | 0 | 0 |
| computation of income | total_income | 10 | 0 | 0 |
| GST certificate | constitution | 4 | 0 | 0 |
| GST certificate | registration_type | 4 | 0 | 0 |
| GST certificate | liability_from | 4 | 0 | 0 |
| GST certificate | valid_from | 4 | 0 | 0 |
| GST certificate | valid_to | 4 | 0 | 0 |
| GST certificate | issued_on | 4 | 0 | 0 |
| Udyam certificate | enterprise_type | 4 | 0 | 0 |
| Udyam certificate | classification_year | 4 | 0 | 0 |
| Udyam certificate | major_activity | 4 | 0 | 0 |
| Udyam certificate | incorporated_on | 4 | 0 | 0 |
| Udyam certificate | commenced_on | 4 | 0 | 0 |
| Udyam certificate | registered_on | 4 | 0 | 0 |

### Held-out set 1

Documents put together right: 29 of 29 (scans included). Values right 211, wrong 0, blank 0. Meets the bar: yes.

| Document | Field | Right | Wrong | Blank |
|---|---|---|---|---|
| profit and loss account | unit | 5 | 0 | 0 |
| profit and loss account | year_ended | 5 | 0 | 0 |
| profit and loss account | previous_year_ended | 5 | 0 | 0 |
| profit and loss account | certified_by | 5 | 0 | 0 |
| profit and loss account | income | 5 | 0 | 0 |
| profit and loss account | expenses | 5 | 0 | 0 |
| profit and loss account | net_profit | 5 | 0 | 0 |
| profit and loss account | net_profit_previous | 5 | 0 | 0 |
| balance sheet | unit | 5 | 0 | 0 |
| balance sheet | year_ended | 5 | 0 | 0 |
| balance sheet | previous_year_ended | 5 | 0 | 0 |
| balance sheet | certified_by | 5 | 0 | 0 |
| balance sheet | liabilities | 5 | 0 | 0 |
| balance sheet | assets | 5 | 0 | 0 |
| balance sheet | opening_capital | 5 | 0 | 0 |
| balance sheet | opening_capital_previous | 5 | 0 | 0 |
| balance sheet | profit_to_capital | 5 | 0 | 0 |
| balance sheet | profit_to_capital_previous | 5 | 0 | 0 |
| balance sheet | drawings | 5 | 0 | 0 |
| balance sheet | drawings_previous | 5 | 0 | 0 |
| computation of income | assessment_year | 7 | 0 | 0 |
| computation of income | added | 7 | 0 | 0 |
| computation of income | deducted | 7 | 0 | 0 |
| computation of income | other_income | 7 | 0 | 0 |
| computation of income | net_profit | 7 | 0 | 0 |
| computation of income | business_income | 7 | 0 | 0 |
| computation of income | gross_total_income | 7 | 0 | 0 |
| computation of income | deductions | 7 | 0 | 0 |
| computation of income | total_income | 7 | 0 | 0 |
| GST certificate | constitution | 5 | 0 | 0 |
| GST certificate | registration_type | 5 | 0 | 0 |
| GST certificate | liability_from | 5 | 0 | 0 |
| GST certificate | valid_from | 5 | 0 | 0 |
| GST certificate | valid_to | 5 | 0 | 0 |
| GST certificate | issued_on | 5 | 0 | 0 |
| Udyam certificate | enterprise_type | 3 | 0 | 0 |
| Udyam certificate | classification_year | 3 | 0 | 0 |
| Udyam certificate | major_activity | 3 | 0 | 0 |
| Udyam certificate | incorporated_on | 3 | 0 | 0 |
| Udyam certificate | commenced_on | 3 | 0 | 0 |
| Udyam certificate | registered_on | 3 | 0 | 0 |

### Held-out set 2

Documents put together right: 31 of 31 (scans included). Values right 220, wrong 0, blank 0. Meets the bar: yes.

| Document | Field | Right | Wrong | Blank |
|---|---|---|---|---|
| profit and loss account | unit | 5 | 0 | 0 |
| profit and loss account | year_ended | 5 | 0 | 0 |
| profit and loss account | previous_year_ended | 5 | 0 | 0 |
| profit and loss account | certified_by | 5 | 0 | 0 |
| profit and loss account | income | 5 | 0 | 0 |
| profit and loss account | expenses | 5 | 0 | 0 |
| profit and loss account | net_profit | 5 | 0 | 0 |
| profit and loss account | net_profit_previous | 5 | 0 | 0 |
| balance sheet | unit | 5 | 0 | 0 |
| balance sheet | year_ended | 5 | 0 | 0 |
| balance sheet | previous_year_ended | 5 | 0 | 0 |
| balance sheet | certified_by | 5 | 0 | 0 |
| balance sheet | liabilities | 5 | 0 | 0 |
| balance sheet | assets | 5 | 0 | 0 |
| balance sheet | opening_capital | 5 | 0 | 0 |
| balance sheet | opening_capital_previous | 5 | 0 | 0 |
| balance sheet | profit_to_capital | 5 | 0 | 0 |
| balance sheet | profit_to_capital_previous | 5 | 0 | 0 |
| balance sheet | drawings | 5 | 0 | 0 |
| balance sheet | drawings_previous | 5 | 0 | 0 |
| computation of income | assessment_year | 8 | 0 | 0 |
| computation of income | added | 8 | 0 | 0 |
| computation of income | deducted | 8 | 0 | 0 |
| computation of income | other_income | 8 | 0 | 0 |
| computation of income | net_profit | 8 | 0 | 0 |
| computation of income | business_income | 8 | 0 | 0 |
| computation of income | gross_total_income | 8 | 0 | 0 |
| computation of income | deductions | 8 | 0 | 0 |
| computation of income | total_income | 8 | 0 | 0 |
| GST certificate | constitution | 4 | 0 | 0 |
| GST certificate | registration_type | 4 | 0 | 0 |
| GST certificate | liability_from | 4 | 0 | 0 |
| GST certificate | valid_from | 4 | 0 | 0 |
| GST certificate | valid_to | 4 | 0 | 0 |
| GST certificate | issued_on | 4 | 0 | 0 |
| Udyam certificate | enterprise_type | 4 | 0 | 0 |
| Udyam certificate | classification_year | 4 | 0 | 0 |
| Udyam certificate | major_activity | 4 | 0 | 0 |
| Udyam certificate | incorporated_on | 4 | 0 | 0 |
| Udyam certificate | commenced_on | 4 | 0 | 0 |
| Udyam certificate | registered_on | 4 | 0 | 0 |

### Held-out set 3

Documents put together right: 28 of 28 (scans included). Values right 173, wrong 0, blank 0. Meets the bar: yes.

| Document | Field | Right | Wrong | Blank |
|---|---|---|---|---|
| profit and loss account | unit | 4 | 0 | 0 |
| profit and loss account | year_ended | 4 | 0 | 0 |
| profit and loss account | previous_year_ended | 4 | 0 | 0 |
| profit and loss account | certified_by | 4 | 0 | 0 |
| profit and loss account | income | 4 | 0 | 0 |
| profit and loss account | expenses | 4 | 0 | 0 |
| profit and loss account | net_profit | 4 | 0 | 0 |
| profit and loss account | net_profit_previous | 4 | 0 | 0 |
| balance sheet | unit | 4 | 0 | 0 |
| balance sheet | year_ended | 4 | 0 | 0 |
| balance sheet | previous_year_ended | 4 | 0 | 0 |
| balance sheet | certified_by | 4 | 0 | 0 |
| balance sheet | liabilities | 4 | 0 | 0 |
| balance sheet | assets | 4 | 0 | 0 |
| balance sheet | opening_capital | 4 | 0 | 0 |
| balance sheet | opening_capital_previous | 4 | 0 | 0 |
| balance sheet | profit_to_capital | 4 | 0 | 0 |
| balance sheet | profit_to_capital_previous | 4 | 0 | 0 |
| balance sheet | drawings | 4 | 0 | 0 |
| balance sheet | drawings_previous | 4 | 0 | 0 |
| computation of income | assessment_year | 5 | 0 | 0 |
| computation of income | added | 5 | 0 | 0 |
| computation of income | deducted | 5 | 0 | 0 |
| computation of income | other_income | 5 | 0 | 0 |
| computation of income | net_profit | 5 | 0 | 0 |
| computation of income | business_income | 5 | 0 | 0 |
| computation of income | gross_total_income | 5 | 0 | 0 |
| computation of income | deductions | 5 | 0 | 0 |
| computation of income | total_income | 5 | 0 | 0 |
| GST certificate | constitution | 4 | 0 | 0 |
| GST certificate | registration_type | 4 | 0 | 0 |
| GST certificate | liability_from | 4 | 0 | 0 |
| GST certificate | valid_from | 4 | 0 | 0 |
| GST certificate | valid_to | 4 | 0 | 0 |
| GST certificate | issued_on | 4 | 0 | 0 |
| Udyam certificate | enterprise_type | 4 | 0 | 0 |
| Udyam certificate | classification_year | 4 | 0 | 0 |
| Udyam certificate | major_activity | 4 | 0 | 0 |
| Udyam certificate | incorporated_on | 4 | 0 | 0 |
| Udyam certificate | commenced_on | 4 | 0 | 0 |
| Udyam certificate | registered_on | 4 | 0 | 0 |

### Held-out set 4

Documents put together right: 29 of 29 (scans included). Values right 134, wrong 0, blank 48. Meets the bar: no.

| Document | Field | Right | Wrong | Blank |
|---|---|---|---|---|
| profit and loss account | unit | 4 | 0 | 0 |
| profit and loss account | year_ended | 4 | 0 | 0 |
| profit and loss account | previous_year_ended | 4 | 0 | 0 |
| profit and loss account | certified_by | 4 | 0 | 0 |
| profit and loss account | income | 4 | 0 | 0 |
| profit and loss account | expenses | 4 | 0 | 0 |
| profit and loss account | net_profit | 4 | 0 | 0 |
| profit and loss account | net_profit_previous | 4 | 0 | 0 |
| balance sheet | unit | 4 | 0 | 0 |
| balance sheet | year_ended | 4 | 0 | 0 |
| balance sheet | previous_year_ended | 4 | 0 | 0 |
| balance sheet | certified_by | 4 | 0 | 0 |
| balance sheet | liabilities | 4 | 0 | 0 |
| balance sheet | assets | 4 | 0 | 0 |
| balance sheet | opening_capital | 4 | 0 | 0 |
| balance sheet | opening_capital_previous | 4 | 0 | 0 |
| balance sheet | profit_to_capital | 4 | 0 | 0 |
| balance sheet | profit_to_capital_previous | 4 | 0 | 0 |
| balance sheet | drawings | 4 | 0 | 0 |
| balance sheet | drawings_previous | 4 | 0 | 0 |
| computation of income | assessment_year | 6 | 0 | 0 |
| computation of income | added | 0 | 0 | 6 |
| computation of income | deducted | 0 | 0 | 6 |
| computation of income | other_income | 0 | 0 | 6 |
| computation of income | net_profit | 0 | 0 | 6 |
| computation of income | business_income | 0 | 0 | 6 |
| computation of income | gross_total_income | 0 | 0 | 6 |
| computation of income | deductions | 0 | 0 | 6 |
| computation of income | total_income | 0 | 0 | 6 |
| GST certificate | constitution | 4 | 0 | 0 |
| GST certificate | registration_type | 4 | 0 | 0 |
| GST certificate | liability_from | 4 | 0 | 0 |
| GST certificate | valid_from | 4 | 0 | 0 |
| GST certificate | valid_to | 4 | 0 | 0 |
| GST certificate | issued_on | 4 | 0 | 0 |
| Udyam certificate | enterprise_type | 4 | 0 | 0 |
| Udyam certificate | classification_year | 4 | 0 | 0 |
| Udyam certificate | major_activity | 4 | 0 | 0 |
| Udyam certificate | incorporated_on | 4 | 0 | 0 |
| Udyam certificate | commenced_on | 4 | 0 | 0 |
| Udyam certificate | registered_on | 4 | 0 | 0 |

Not right:

- M01 document 3 (comp_h) added: blank
- M01 document 3 (comp_h) business_income: blank
- M01 document 3 (comp_h) deducted: blank
- M01 document 3 (comp_h) deductions: blank
- M01 document 3 (comp_h) gross_total_income: blank
- M01 document 3 (comp_h) net_profit: blank
- M01 document 3 (comp_h) other_income: blank
- M01 document 3 (comp_h) total_income: blank
- M01 document 4 (comp_h) added: blank
- M01 document 4 (comp_h) business_income: blank
- M01 document 4 (comp_h) deducted: blank
- M01 document 4 (comp_h) deductions: blank
- M01 document 4 (comp_h) gross_total_income: blank
- M01 document 4 (comp_h) net_profit: blank
- M01 document 4 (comp_h) other_income: blank
- M01 document 4 (comp_h) total_income: blank
- M02 document 3 (comp_h) added: blank
- M02 document 3 (comp_h) business_income: blank
- M02 document 3 (comp_h) deducted: blank
- M02 document 3 (comp_h) deductions: blank
- M02 document 3 (comp_h) gross_total_income: blank
- M02 document 3 (comp_h) net_profit: blank
- M02 document 3 (comp_h) other_income: blank
- M02 document 3 (comp_h) total_income: blank
- M03 document 3 (comp_h) added: blank
- M03 document 3 (comp_h) business_income: blank
- M03 document 3 (comp_h) deducted: blank
- M03 document 3 (comp_h) deductions: blank
- M03 document 3 (comp_h) gross_total_income: blank
- M03 document 3 (comp_h) net_profit: blank
- M03 document 3 (comp_h) other_income: blank
- M03 document 3 (comp_h) total_income: blank
- M06 document 3 (comp_h) added: blank
- M06 document 3 (comp_h) business_income: blank
- M06 document 3 (comp_h) deducted: blank
- M06 document 3 (comp_h) deductions: blank
- M06 document 3 (comp_h) gross_total_income: blank
- M06 document 3 (comp_h) net_profit: blank
- M06 document 3 (comp_h) other_income: blank
- M06 document 3 (comp_h) total_income: blank
- M06 document 4 (comp_h) added: blank
- M06 document 4 (comp_h) business_income: blank
- M06 document 4 (comp_h) deducted: blank
- M06 document 4 (comp_h) deductions: blank
- M06 document 4 (comp_h) gross_total_income: blank
- M06 document 4 (comp_h) net_profit: blank
- M06 document 4 (comp_h) other_income: blank
- M06 document 4 (comp_h) total_income: blank

## The model readers

live, 2026-12-26, claude-haiku-5-5, 3 run(s), prompts certificates-v1, financials-v1. Median cost USD 0.00045 a document, USD 0.05 in all.

| Set | Model alone | Both together | Wrong | Blank | Model alone met the bar | Both met the bar |
|---|---|---|---|---|---|---|
| held-out set 4 | 615 of 732 (84%) | 711 of 732 (97%) | 0 | 21 | no | no |

### Held-out set 4: both together

| Document | Field | Right | Wrong | Blank |
|---|---|---|---|---|
| profit and loss account | unit | 15 | 0 | 0 |
| profit and loss account | year_ended | 15 | 0 | 0 |
| profit and loss account | previous_year_ended | 15 | 0 | 0 |
| profit and loss account | certified_by | 15 | 0 | 0 |
| profit and loss account | income | 15 | 0 | 0 |
| profit and loss account | expenses | 15 | 0 | 0 |
| profit and loss account | net_profit | 15 | 0 | 0 |
| profit and loss account | net_profit_previous | 15 | 0 | 0 |
| balance sheet | unit | 17 | 0 | 1 |
| balance sheet | year_ended | 12 | 0 | 6 |
| balance sheet | previous_year_ended | 12 | 0 | 6 |
| balance sheet | certified_by | 18 | 0 | 0 |
| balance sheet | liabilities | 17 | 0 | 1 |
| balance sheet | assets | 17 | 0 | 1 |
| balance sheet | opening_capital | 17 | 0 | 1 |
| balance sheet | opening_capital_previous | 17 | 0 | 1 |
| balance sheet | profit_to_capital | 17 | 0 | 1 |
| balance sheet | profit_to_capital_previous | 17 | 0 | 1 |
| balance sheet | drawings | 17 | 0 | 1 |
| balance sheet | drawings_previous | 17 | 0 | 1 |
| computation of income | assessment_year | 24 | 0 | 0 |
| computation of income | added | 24 | 0 | 0 |
| computation of income | deducted | 24 | 0 | 0 |
| computation of income | other_income | 24 | 0 | 0 |
| computation of income | net_profit | 24 | 0 | 0 |
| computation of income | business_income | 24 | 0 | 0 |
| computation of income | gross_total_income | 24 | 0 | 0 |
| computation of income | deductions | 24 | 0 | 0 |
| computation of income | total_income | 24 | 0 | 0 |
| GST certificate | constitution | 15 | 0 | 0 |
| GST certificate | registration_type | 15 | 0 | 0 |
| GST certificate | liability_from | 15 | 0 | 0 |
| GST certificate | valid_from | 15 | 0 | 0 |
| GST certificate | valid_to | 15 | 0 | 0 |
| GST certificate | issued_on | 15 | 0 | 0 |
| Udyam certificate | enterprise_type | 15 | 0 | 0 |
| Udyam certificate | classification_year | 15 | 0 | 0 |
| Udyam certificate | major_activity | 15 | 0 | 0 |
| Udyam certificate | incorporated_on | 15 | 0 | 0 |
| Udyam certificate | commenced_on | 15 | 0 | 0 |
| Udyam certificate | registered_on | 15 | 0 | 0 |

Not right:

- M08 document 2 (bs_i) assets: blank
- M08 document 2 (bs_i) drawings: blank
- M08 document 2 (bs_i) drawings_previous: blank
- M08 document 2 (bs_i) liabilities: blank
- M08 document 2 (bs_i) opening_capital: blank
- M08 document 2 (bs_i) opening_capital_previous: blank
- M08 document 2 (bs_i) previous_year_ended: blank
- M08 document 2 (bs_i) profit_to_capital: blank
- M08 document 2 (bs_i) profit_to_capital_previous: blank
- M08 document 2 (bs_i) unit: blank
- M08 document 2 (bs_i) year_ended: blank
- M09 document 1 (bs_i) previous_year_ended: blank
- M09 document 1 (bs_i) year_ended: blank

The model alone, not right:

- M01 document 2 (bs_i) assets: blank
- M01 document 2 (bs_i) drawings: blank
- M01 document 2 (bs_i) drawings_previous: blank
- M01 document 2 (bs_i) liabilities: blank
- M01 document 2 (bs_i) opening_capital: blank
- M01 document 2 (bs_i) opening_capital_previous: blank
- M01 document 2 (bs_i) previous_year_ended: blank
- M01 document 2 (bs_i) profit_to_capital: blank
- M01 document 2 (bs_i) profit_to_capital_previous: blank
- M01 document 2 (bs_i) unit: blank
- M01 document 2 (bs_i) year_ended: blank
- M02 document 2 (bs_i) assets: blank
- M02 document 2 (bs_i) drawings: blank
- M02 document 2 (bs_i) drawings_previous: blank
- M02 document 2 (bs_i) liabilities: blank
- M02 document 2 (bs_i) opening_capital: blank
- M02 document 2 (bs_i) opening_capital_previous: blank
- M02 document 2 (bs_i) previous_year_ended: blank
- M02 document 2 (bs_i) profit_to_capital: blank
- M02 document 2 (bs_i) profit_to_capital_previous: blank
- M02 document 2 (bs_i) unit: blank
- M02 document 2 (bs_i) year_ended: blank
- M03 document 2 (bs_i) assets: blank
- M03 document 2 (bs_i) drawings: blank
- M03 document 2 (bs_i) drawings_previous: blank
- M03 document 2 (bs_i) liabilities: blank
- M03 document 2 (bs_i) opening_capital: blank
- M03 document 2 (bs_i) opening_capital_previous: blank
- M03 document 2 (bs_i) previous_year_ended: blank
- M03 document 2 (bs_i) profit_to_capital: blank
- M03 document 2 (bs_i) profit_to_capital_previous: blank
- M03 document 2 (bs_i) unit: blank
- M03 document 2 (bs_i) year_ended: blank
- M06 document 2 (bs_i) assets: blank
- M06 document 2 (bs_i) drawings: blank
- M06 document 2 (bs_i) drawings_previous: blank
- M06 document 2 (bs_i) liabilities: blank
- M06 document 2 (bs_i) opening_capital: blank
- M06 document 2 (bs_i) opening_capital_previous: blank
- M06 document 2 (bs_i) previous_year_ended: blank
- M06 document 2 (bs_i) profit_to_capital: blank
- M06 document 2 (bs_i) profit_to_capital_previous: blank
- M06 document 2 (bs_i) unit: blank
- M06 document 2 (bs_i) year_ended: blank
- M08 document 2 (bs_i) assets: blank
- M08 document 2 (bs_i) drawings: blank
- M08 document 2 (bs_i) drawings_previous: blank
- M08 document 2 (bs_i) liabilities: blank
- M08 document 2 (bs_i) opening_capital: blank
- M08 document 2 (bs_i) opening_capital_previous: blank
- M08 document 2 (bs_i) previous_year_ended: blank
- M08 document 2 (bs_i) profit_to_capital: blank
- M08 document 2 (bs_i) profit_to_capital_previous: blank
- M08 document 2 (bs_i) unit: blank
- M08 document 2 (bs_i) year_ended: blank
- M09 document 1 (bs_i) previous_year_ended: blank
- M09 document 1 (bs_i) year_ended: blank
