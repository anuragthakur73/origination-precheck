# Business loans: the rulebook against 30 labelled cases

Written by `python -m eval.business_labels --write`, offline. Made-up cases ([cases.json](cases.json)), draft policy.

- **As entered in the sheet: 27 of 30 agree** (first result: 27 of 30, business-rulebook-v4).
- As adopted by Anurag: 30 of 30. Changed: BB03, BB04 and BB30, after seeing the rulebook's answers and Claude's recommendation. This figure is not evidence that the rules are right.

**This is not an independent banker set.** The sheet was filled in by a friend of Anurag's; whether an AI tool was used is not known. It was done with the rules in view. Adopted by Anurag, 26 Dec 2026, without MSME lending experience. It shows that the code and a reader of the rules reach the same answer, no more.

| Case | Business | As entered | Adopted | Rulebook | Rulebook's reasons |
|---|---|---|---|---|---|
| BB01 | Rice mill | refer | refer | refer | DB-BL-010: Total debt to EBITDA: 4.29 |
| BB02 | Building materials dealer | refer | refer | refer | DB-BL-008: Total outside liabilities to tangible net worth: 3.58 |
| BB03 | Machine tools workshop | refer | sanction | sanction | none |
| BB04 | Footwear maker | refer | decline | decline | DB-BL-008: Total outside liabilities to tangible net worth: 5.04; DB-BL-002: the computation of income for the previous year is not on file |
| BB05 | Auto spare parts dealer | sanction | sanction | sanction | none |
| BB06 | Agricultural implements dealer (partnership firm, 2 partners) | refer | refer | refer | DB-BL-001: this policy does not cover this kind of borrower |
| BB07 | Printing press | sanction | sanction | sanction | none |
| BB08 | Tyre retreading unit | decline | decline | decline | DB-BL-006: Debt service coverage ratio (DSCR): 1.02 |
| BB09 | Restaurant | decline | decline | decline | DB-BL-004: there was a net loss in both of the last 2 years; DB-BL-006: Debt service coverage ratio (DSCR): 0.18; DB-BL-007: Interest coverage: -0.01; DB-BL-010: Total debt to EBITDA: 7.30 |
| BB10 | Packaging materials maker | refer | refer | refer | DB-BL-006: Debt service coverage ratio (DSCR): not known: the new loan's repayment schedule; DB-BL-007: Interest coverage: not known: the new loan's repayment schedule |
| BB11 | Medical store chain | sanction | sanction | sanction | none |
| BB12 | Sweets and snacks maker | refer | refer | refer | DB-BL-017: the owner's credit score is 688; 700 meets policy |
| BB13 | Paint dealer | refer | refer | refer | DB-BL-003: turnover in the return is 6% lower than in the accounts |
| BB14 | Dairy products distributor | refer | refer | refer | DB-BL-017: the owner has no credit history |
| BB15 | Goods transport operator | refer | refer | refer | DB-BL-009: Term debt to tangible net worth: 2.27 |
| BB16 | Grocery wholesaler | sanction | sanction | sanction | none |
| BB17 | Stationery distributor | refer | refer | refer | DB-BL-012: Change in sales: -7.6% |
| BB18 | Steel utensils trader | sanction | sanction | sanction | none |
| BB19 | Leather goods maker | refer | refer | refer | DB-BL-005: Current ratio: 1.09; DB-BL-006: Debt service coverage ratio (DSCR): 1.28; DB-BL-008: Total outside liabilities to tangible net worth: 3.60; DB-BL-011: Debtor days: 94 days |
| BB20 | Mobile phone retailer | decline | decline | decline | DB-BL-017: the owner's credit score is 646; 700 meets policy |
| BB21 | Handloom exporter | refer | refer | refer | DB-BL-011: Debtor days: 98 days; DB-BL-012: Change in sales: -13.8% (a fall of more than 10%) |
| BB22 | Electrical contractor | refer | refer | refer | DB-BL-011: Debtor days: 112 days |
| BB23 | Hardware retailer | decline | decline | decline | DB-BL-006: Debt service coverage ratio (DSCR): 0.98 |
| BB24 | Furniture maker | sanction | sanction | sanction | none |
| BB25 | Cotton yarn trader | refer | refer | refer | DB-BL-001: the Rs 5,70,00,000 asked for is over the policy's maximum of Rs 5,00,00,000 |
| BB26 | Plastic mouldings maker | decline | decline | decline | DB-BL-005: Current ratio: 0.91 |
| BB27 | Garment trader | refer | refer | refer | DB-BL-005: Current ratio: 1.12 |
| BB28 | Cold-storage operator | refer | refer | refer | DB-BL-006: Debt service coverage ratio (DSCR): 1.25; DB-BL-007: Interest coverage: 1.61 |
| BB29 | Bakery | refer | refer | refer | DB-BL-006: Debt service coverage ratio (DSCR): 1.34 |
| BB30 | Jewellery retailer | refer | decline | decline | DB-BL-004: the borrower or a guarantor is currently a non-performing asset |
