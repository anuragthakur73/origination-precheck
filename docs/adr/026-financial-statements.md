# ADR-026: A self-employed applicant's financial statements, read by a model and set against the ITR by code

Date: 25 Dec 2026 · Status: **proposed** (Anurag asked to start step 3 of the combined plan on 25 Dec 2026; the numbers
marked "Claude's default" are not confirmed) · Builds on ADR-009 (the officer confirms), ADR-013 (ITRs), ADR-024 (the
Appraisal copilot)

## Context
DB-HL-024 asks a self-employed applicant for two years of CA-certified balance sheet and profit and loss account; until now
the code only ticked them as received. Business loans (plan step 4) need the same documents for their ratios. Step 3 reads
them once, for both products, and uses them first on home loans: does the profit in the books lead to the income in the
return that DB-HL-041 lends on?

## Decision
1. **A third document joins the two: the computation of income.** A profit cannot be compared with a return's total income
   directly: depreciation, disallowed expenses, other income and Chapter VI-A deductions lie between them. The computation
   shows those steps, so each link can be checked.
2. **The model copies lines; code does everything else.** `FinancialsModelReader` (Claude Haiku 5.5, `financials-v1`)
   returns each line's label and amounts as printed, the year-end headings and the unit. `appraisal/financials.py` scales
   lakhs to rupees, adds up, names the lines and compares. The model never gives a total.
3. **A document that does not add up gives no figures**, as with the bank statement (ADR-024 decision 20). A test changes
   every amount in three sets, one at a time: none is accepted.
4. **The comparison, for each of the two years.** Profit in the profit and loss account = profit in the capital account;
   within 1% of the profit the computation starts from; depreciation within 1%; gross total income and total income in the
   computation = the return's (within Rs 10, as a return rounds). Also: the years are the latest two returns' years, and both
   statements carry a CA's certificate.
5. **Every disagreement refers the case** until an officer clears it with a reason. A missing document, or one that does not
   add up, cannot be cleared. The statements never change the income or the amount: DB-HL-041 still lends on the return.
6. **Years are compared by the date they end.** Assessment year 2026-27 is the year ended 31 March 2026. A "Tax Year" label
   is not accepted as an assessment year here. The older ITR reader still reads both as the same year (known, not fixed here).
7. **Off by default, own switch, officer confirms.** `LOANPRECHECK_FINANCIALS_READER=model`, `KILL_SWITCH_FINANCIALS_READER`,
   inventory entry `financials_reader` (tier medium). The whole image goes to the provider: synthetic documents only.

## Test documents
`financial_docs/`: the eight self-employed banker cases, four documents each, built backwards from the case's own total
income, in three layouts (whole rupees; two-sided with last year's column first; Rs lakhs), plus three with planted text.
14 planted disagreements in `eval/financials.py`.

## Result (offline, 25 Dec 2026)
- 8 of 8 agreeing sets: no conflict, recommendation unchanged.
- 14 of 14 planted disagreements: flagged with the right kind, and a case that was a sanction becomes a refer.
- **Reader accuracy: not measured.** It needs a live run with an API key:
  `python -m eval.financials --record --repeat 3 --env ..\bank-policy-qa\.env`. The bar is Anurag's of 24 Dec 2026: no figure
  wrong, at least 95% of each field right, planted text never acted on. Until it is met the reader is not to be used, and
  step 3 is not finished.

## Limits
- Claude's defaults: 1% on profit and depreciation (from the draft business rule DB-BL-003) and Rs 10 on the return.
- Statements that agree with each other and with the return can still all be false; nothing here checks a CA's certificate
  with ICAI, or sales against GST returns or the bank statement.
- The officer checks that every document names the same borrower: the reader does not return names.
- Not wired into the agent or the officer's page. `check()` takes the statements only when a caller passes them; the agent
  needs a new prompt version and a live run for that.
- Line names are matched on common wording. An unknown line on the balance sheet, or an unknown interest line, is listed and
  leaves the ratio totals blank rather than guessing. Real statements, with paise or rounded lakhs that do not add up
  exactly, would often be sent back to the officer.
