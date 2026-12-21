# ADR-022: Consistency checks: three fixed rules for figures that can't both be right (Project 2)

Date: 21 Dec 2026 · Status: proposed (Claude; the rules are Anurag's choice, the line and the blocking are for him to
confirm) · Follows ADR-020 decision 34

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
2. **The line is 5 times** (`RATIO`), Claude's first proposal. A lost or added digit is 10 times. The golden files and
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
- Three rules for three cases seen in a synthetic set. Other implausible pairs (a car's insurance above its price, a
  LAP loan far above the property value) are not checked.
- `same_documents` needs every field equal, so a re-typed copy with one figure changed passes.
- Blocking is the proposal. If officers find it heavy, the findings could warn without blocking; that is Anurag's call.
