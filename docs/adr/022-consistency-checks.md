# ADR-022: Consistency checks: fixed rules for figures that can't both be right (Project 2)

Date: 21 Dec 2026 · Status: **accepted** by Anurag, 21 Dec 2026 (see Acceptance, at the end): 19 rules,
the lines as proposed, findings block the pre-check · Follows ADR-020 decision 34

## Context
Three runs of agent-v5 on eight disagreements no rule listed (ADR-020 decisions 32-34) found five every time and missed
three: U03 (a co-applicant's slips repeating the primary's) in all three runs, U04 (a market value a tenth of the cost)
in all three, and U08 (a loan ten times the ex-showroom price) in two. Asked whether to make the agent catch them (a
v6 prompt and a new held-out set) or write rules, Anurag chose "write the checks as rule if it is a better fit"
(21 Dec 2026). Rules fit better here: each of the three is a plain comparison of figures already on the file, a rule
catches it every time at no cost, and the agent missed them even when the prompt allowed them.

## Decision
1. **Three rules** (`precheck/consistency.py`), no model:
   - `same_documents`: an applicant's confirmed slip or return repeats another applicant's in every field.
   - `value_vs_cost`: the property's market value and its cost are 5 times apart or more, either way.
   - `price_vs_loan`: the loan is 5 times the vehicle's ex-showroom price or more. Only that way: a loan far below the
     price is a large down payment.
2. **The line is 5 times** (`RATIO`), Claude's first proposal, accepted by Anurag (21 Dec 2026). A lost or added digit is 10 times. The golden files and
   the U10 control differ by 12% or less. A real valuation gap of 5 times or more would still be flagged, and the
   officer keeps it with a reason (3).
3. **Each finding is the officer's to settle before the pre-check**, as an undecided bureau report already is. Moving to
   ready_for_precheck, or running a pre-check, is refused with the finding's text. The officer settles it in one of two
   ways. One is to correct the figure, and the finding goes. The other is to keep it with a reason (5 to 300 characters;
   `POST /applications/{id}/checks/clear`, or "Checked: keep as it is" on the officer page). That is recorded as a
   `check_cleared` event and kept for those values only: change one of them and the check runs again. An agent can't
   clear one.
4. **Shown apart from the file and the agent's suggestions**: a panel on the officer page ("Figures that can't both be
   right") and `GET /applications/{id}/checks`. The texts give figures and document ids, never a name.
5. **The fixed checklist lists them** (`check:<...>` items, for the officer), so the agent's eval counts them as listed
   items. U03, U04 and U08 move from "beyond the rules" to listed items in `agent/scenarios.json`. Five gaps stay beyond
   the rules. The eval's bar keeps its share (6 of 8 = 0.75, so 4 of 5).
6. **The agent is unchanged** (still agent-v5). It does not know the `check:` codes and its tools don't show the
   findings, so a future run would miss these three as listed items. Teaching it would be a new version and a new eval.
   Not needed, since the rule already catches them.

## Consequences
- The three disagreements are caught on every file, before any pre-check, at no cost. Tested (`tests/test_consistency.py`):
  each rule fires at its line and not one rupee below, only on its scenario among all 60, blocks until settled, and comes
  back when the figures change. The officer page was checked in a browser.
- Golden files, the banker set and every earlier scenario are unchanged: no rule fires on them.
- Recorded agent runs keep the expectations they were scored on; the current `scenarios.json` differs for U03, U04 and
  U08.

## Limits
- Three rules for three cases seen in a synthetic set. The addendum below adds sixteen more; the five pairs the agent
  catches (#1-5) are still not rules.
- `same_documents` needs every field equal, so a re-typed copy with one figure changed passes.
- Findings block (accepted). If officers find that heavy, they could warn without blocking instead: a change to this ADR.

## Addendum, 21 Dec 2026: sixteen more rules
Claude listed 25 pairs of fields that can't both be right. Anurag's choice: the pairs the agent already catches stay
with the agent, and the others become rules. "#10 check if stamp-duty logic flags implausible ratio. #21 and #25 should
only catch a digit error. #13 and #14 ok."

| # | Pair | Rule | Fires when |
|---|---|---|---|
| 1-5 | Employer months, experience, age, slip pay, return income against the file | none: the agent's | it caught all five in all three v5 runs |
| 6 | First-year insurance, ex-showroom | `insurance_vs_price` | above 50% of the price |
| 7 | Road tax, ex-showroom | `road_tax_vs_price` | above 50% of the price |
| 8 | Registration, ex-showroom | `registration_vs_price` | above 20% of the price |
| 9 | Accessories or extended warranty, ex-showroom | `addon_vs_price` | either above 50% of the price |
| 10 | Stamp duty and registration, cost | `stamp_duty_vs_cost` | below 2% or above 20% of cost; 0 is not checked |
| 11 | LAP loan, market value | `lap_loan_vs_value` | loan 5 times the value or more |
| 12 | Plot price + construction estimate, market value | `plot_vs_value` | 5 times apart or more, either way |
| 13 | Building age, under construction | `age_under_construction` | under construction and age above 0 |
| 14 | Building age, residual life | `building_life` | together above 100 years |
| 15 | LAP rent, market value | `rent_vs_value` | a year's rent above 50% of the value |
| 16, 17, 20 | Return total and gross, slip net and gross, co-applicant's documents | already rules | `total_over_gross`, `net_over_gross`, `same_documents` |
| 18 | Slip's joining date, age | `joined_before_14` | the joining date is surely before the 14th birthday |
| 19 | Return filed date, assessment year | already a stop | `filed_date` in `documents.py`: filed before 1 April of the year |
| 21 | Existing EMIs, monthly income | `emis_vs_income` | EMIs 5 times the applicant's monthly income or more |
| 22 | Card outstanding, monthly income | `card_vs_income` | 5 times the applicant's monthly income or more |
| 23 | Business vintage, age | `business_vs_age` | the business started before the applicant was 18 |
| 24 | Years of returns, business vintage | `itr_years_vs_business` | more returns than vintage + 1 |
| 25 | The loan's EMI, income | `loan_emi_vs_income` | EMI 5 times the counted applicants' monthly income or more |

- **#10.** DB-HL-010 (`engine.py`) only decides whether stamp duty counts in the cost (cost at or below the policy's
  line). It never checks the ratio, so #10 is a rule. A 0 is left alone: building on land the customer owns pays none
  (golden F53, F54).
- **#21, #22 and #25 catch a digit error only.** Their line is 5 times the monthly income (`RATIO`). An EMI of 83% of
  income passes (tested): that is FOIR's to judge, and the engine already does. Monthly income is the take-home, or the
  latest return's income over 12. #25 sums the applicants whose income is counted and computes the EMI with the
  engine's own formula.
- **#18.** The file holds age, not date of birth (DPDP). The rule fires only when the joining date falls before the 14th
  birthday for every birth date that age allows, so age 17 with a 2022 joining date fires and 18 does not.
- **When the price is in doubt, only the price is flagged.** If `price_vs_loan` fires, the car charges are not compared
  with that price: one lost digit would otherwise give two or three findings. U08 still shows one.
- **Items.** Per-applicant findings use the field path (`check:applicants[0].existing_emis`), the rest the property or
  vehicle field.
- **Checked.** No new rule fires on the 54 golden files, the banker set or the 60 scenarios. Each is tested at its line
  and just inside it (`tests/test_consistency.py`).
- **Lines.** Every line was Claude's proposal, set from no bank data: the shares of the price, 2-20%, 100 years, 50% of
  the value, 14 and 18 years, 5 times. Anurag accepted them as proposed ("accept proposed lines", 21 Dec 2026). They
  are still not measured on real files; a line that flags too much or too little at the branch is changed here. #23 may be wrong for a family business older than its present owner:
  the officer then keeps it with a reason.

## Acceptance
Accepted by Anurag on 21 Dec 2026: "accept proposed lines", then "keep blocking and accept adr-022".
- **Rules:** the 3 of the decision and the 16 of the addendum, 19 in all, as built. Pairs #1-5 stay with the agent.
- **Lines:** as proposed, 5 times included. Set from no bank data; a line that proves wrong at the branch is changed here.
- **Blocking:** kept. An open finding stops the move to ready_for_precheck and the pre-check itself until the officer
  corrects the figure or keeps it with a reason (decision 3).
