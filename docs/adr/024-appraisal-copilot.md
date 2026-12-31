# ADR-024: The Appraisal copilot, Project 2C: rules, scope and reason codes (session 1)

Date: 22 Dec 2026 · Status: **accepted** by Anurag, 25 Dec 2026, as the project's decision (see Acceptance, at the end);
the readers and the agent stay off by default · Builds on ADR-008 (application record), ADR-009 (officer
confirms every field), ADR-020 (completeness agent), 1A ADR-010 (policy versions) and 1A ADR-024 (snapshot drift)

## Context
Project 2 stops before sanction: the pre-check and the completeness agent never make or predict the credit decision
(design v0.3, sections 1 and 11). The sanction-agent plan (v0.1, 20 Dec 2026, a Claude Doc) proposes a separate module
that recommends an outcome to the sanctioning authority. Anurag decided on 20 Dec 2026 to build it inside this repo,
with its own ADR, inventory entry and kill switch, and on 22 Dec 2026 to call it Project 2C. The rule decisions below
were reviewed in the draft "Project 2C sanction module: rules and design" (Claude Doc, 21-22 Dec 2026).

RBI's Model Risk Management guidance (final, 3 Dec 2026) shapes it: a tool that passes or fails applicants on fixed
criteria is not a model, while one that computes a repayment score is (para 7, Illustration 3); agentic models need
limited actions, least privilege and traceability (54); human oversight must address automation bias (56-58).

## Decision
1. **Name: Appraisal copilot, Project 2C**, code folder `appraisal/` (Anurag, 22 Dec 2026).
2. **It recommends; a person sanctions.** For one home-loan application, after the completeness agent and the officer's
   pre-check, it computes eligibility in code, applies the rules and hands the sanctioning authority one of: sanction,
   sanction with deviation, decline, refer. The authority sanctions, modifies or declines every case; an override
   needs a reason code and a line of text. Every decline is reviewed by a person before the customer hears.
   Home loan only in v1. Not in scope: automatic sanction, contacting the applicant, pricing, any repayment score.
3. **The design's section 11 is amended** (Anurag, 22 Dec 2026): "The pre-check and the completeness agent never make
   or predict the credit decision. Project 2C, the Appraisal copilot, is the only place a recommendation exists. It
   recommends only; the sanctioning authority decides every case, and every decline is reviewed by a person before the
   customer hears." Everything this repo already does keeps its line: "ready to submit" is not "will be approved".
4. **Seven new rules, home-loan policy v1.2.0, in force from 1 Apr 2027**, written in 1A
   (`policy/demo_bank/home_loan_v1_2.yaml`) and saved here as `rules_snapshot/home_loan_1.2.0.json`:

   | Rule | Anurag's decision (22 Dec 2026) | Deviation |
   |---|---|---|
   | DB-HL-035 Title | Advocate's opinion "clear, marketable and free from encumbrance"; at least 15 years of title searched | none |
   | DB-HL-036 Valuation report age | at most 6 months before sanction | up to 1 year, Regional Credit Head |
   | DB-HL-037 Repayment track | no payment 30+ days past due in 12 months, any applicant | none |
   | DB-HL-038 Written-off or settled | none in 36 months, any applicant | none |
   | DB-HL-039 EMIs not in the bureau | **not counted** in FOIR; listed in the note for information | n/a |
   | DB-HL-040 Salary credit cross-check | slip net pay equals the month's salary credit to the rupee, no exceptions; else refer | none |
   | DB-HL-041 Self-employed NMI | latest ITR's total income, divided by 12; the average of the last 3 when it moved by more than 30% (decision 27; was the average of the last 2) | (1-year ITR deviation: that year) |

   DB-HL-030 (deviations) changes with them: a valuation report up to 1 year old is added to the allowed deviations,
   and DB-HL-035, 037 and 038 to the rules on which none is permitted. Every other v1.1 rule is unchanged (tested in 1A).
   Two details are Claude's wording in the reviewed draft, not separate answers: after a DB-HL-040 conflict is
   resolved the lower figure is used; with the 1-year ITR deviation, DB-HL-041 uses that one year.
5. **Why 1 Apr 2027, not 1 Jan:** v1.1 is in force from 1 Jan 2027, and every golden file, banker file and agent
   scenario is dated 15 Jan 2027. Starting v1.2 later leaves all of them on v1.1, so nothing already measured
   changes. A file dated on or after 1 Apr 2027 is checked against v1.2: the existing pre-check reads the rules it
   already knows and does not yet apply 035 to 041 (no check exists for them; session 3).
6. **Reason codes** (`appraisal/reasons.py`): one per new rule, with the outcome it leads to, whether it may be
   deviated, and the plain line for a letter or the officer's request (none for DB-HL-039). A `Reason` record carries
   the rule, its version and date, the value observed, the limit, the source document and field, and the officer who
   confirmed the value: a reason never rests on an unconfirmed value (ADR-009). `tests/test_appraisal_reasons.py`
   checks every code against the saved v1.2 rules.
7. **The rules stay fixed rules** (para 7, Illustration 3): the outcome comes from code; the model will read documents
   and write the note's words, never a number or the outcome (plan sections 5-6).

## Decision (session 2, 22 Dec 2026): the eligibility calculator
8. **`appraisal/eligibility.py`, code only.** For one application it returns each step with its working: NMI
   (DB-HL-040 for salaried, DB-HL-041 for self-employed), obligations (bureau EMIs and the card share; EMIs seen only
   in the bank statement are listed for the note and not counted, DB-HL-039), the FOIR cap and the largest EMI
   (DB-HL-011), the tenure (requested, capped at 30 years and at the primary applicant's maturity age, DB-HL-012 and
   004), the loan by income, the value and the loan by value (DB-HL-010 and 009), and the eligible amount (the lowest
   of requested, by income, by value and Rs 10 crore; below Rs 5 lakh is "below minimum", DB-HL-008). The EMI, the LTV
   band search and the rupee format are the pre-check engine's own functions, so the two cannot disagree.
   `rate_pa()` applies DB-HL-013 to a repo rate given as an input (RBI's, not the policy's); below 700 it refuses,
   because the rule sets no spread there.
9. **It refers instead of guessing:** a slip without a matching credit or with a mismatch nobody resolved, too few
   returns, plot + construction (DB-HL-032). Not handled yet, and said in the module: a second house on mortgaged land
   (DB-HL-034) and DB-HL-004's family age basis (the pre-check still tests every applicant's age).
10. **Checked against hand-computed cases** (`tests/test_appraisal_eligibility.py`, 19 tests): every expected figure was
   worked out with the plain formulas outside the repo's code and written in as a number. F01's figures: NMI
   Rs 1,20,000, by income Rs 65,68,157, by value Rs 64,00,000, eligible Rs 60,00,000 (requested binds), EMI Rs 52,069,
   FOIR 55.9%. Nine planted faults (upper figure after a mismatch, a Rs 100 tolerance, statement EMIs counted, stamp
   duty always included, LTV band taken from the value, the age cap dropped, pension ignored, one ITR year, a
   co-applicant's uncounted income) were each caught.
   - **Correction to plan v0.1, section 5:** its worked example said F01's loan by value is "75% -> Rs 60 lakh". The
     LTV band is chosen by the loan amount, not the cost, so a Rs 64 lakh loan sits in the 30-75 lakh band at 80%. The
     pre-check engine already does this (DB-HL-009). F01's eligible amount is unchanged (the request binds).

## Decision (session 3, 22 Dec 2026): the sanction rulebook
11. **`appraisal/rulebook.py`, fixed rules, no model.** `recommend(file, facts)` runs the pre-check (unchanged), the
    calculator and the appraisal rules on the officer-confirmed facts (legal report, valuation date, bureau history,
    slips and credits, returns) and returns one outcome, the amount when it recommends sanction (the amount asked),
    the reasons (code, rule, version, observed, limit, source, the confirming officer), the pre-check's own findings
    and fixes, deviations with the approver, pre-disbursement conditions from the legal report, and the DB-HL-039 list.
12. **How the outcome is chosen** (Claude's design from Anurag's rules; Anurag confirmed on 24 Dec 2026 that the strongest
    finding wins, that a calculator below the amount asked refers, and that the valuation's deviation counts towards
    the two; the pre-check mapping and the edges below still await his word):
    - The strongest finding wins: decline, then refer, then sanction with deviation, then sanction. Every finding is
      listed, whichever wins.
    - The pre-check's Not Eligible means decline, with its fix (for example F03: reduce the loan to Rs 64 lakh). Its
      Query means refer.
    - Decline: title opinion not "clear, marketable and free from encumbrance" or under 15 years searched (035); a
      payment 30+ days late in the 12 months before the bureau report (037); a write-off or settlement in the 36
      months before it (038); more deviations than DB-HL-030 allows (its two, counting the valuation's); the amount
      below Rs 5 lakh.
    - Refer: no legal report or valuation date; a valuation more than 1 year old (036); a salary mismatch nobody
      resolved, or a missing credit (040); too few returns (041); and **the pre-check and the calculator disagree**
      (the pre-check passes on the file's income, but the confirmed slips give less, so the calculator allows less
      than asked). Refer never sanctions on the higher figure.
    - Edges, as coded: a valuation exactly 6 months old is within; exactly 1 year old is a deviation; a write-off
      exactly 36 months before the bureau report is outside. The advocate's opinion is compared as words (case and
      spacing ignored): any other wording declines, so the officer confirms the opinion as written. (Amended by
      decision 15.)
13. **Golden outcomes** (`tests/test_appraisal_rulebook.py`, 34 tests): golden files F01, F03, F04, F07, F12 (at 30
    years), F30 and F37, re-dated to 15 Apr 2027 (their pre-check result is unchanged under v1.2, tested), with the
    facts varied around each rule and its edges. Expected outcomes were written by hand from the rules. Twelve planted
    faults (wrong limits for title years, valuation age, DPD, write-off look-back and deviations; Query not
    referred; refer and decline swapped; conditions dropped; the valuation deviation dropped; Not Eligible ignored;
    the 12-month window dropped; the disagreement check dropped) were each caught.
14. **Not yet:** the agent that gathers these facts (session 9) and the readers for valuation, legal and bank
    statement (5-7).
15. **DB-HL-035 amended (Anurag, 24 Dec 2026, from banker cases BS06 and BS16).** A legal report that says the title is
    "clear and marketable" subject to conditions met before disbursement (release of the seller's existing mortgage,
    mutation in the seller's name) is accepted: each condition becomes a pre-disbursement condition and nothing is
    disbursed until it is met. "Clear, marketable and free from encumbrance" still passes as before; any other
    conclusion, or fewer than 15 years searched, still declines, and there is still no deviation. Policy v1.2.0 was
    changed in place (1A `home_loan_v1_2.yaml`, `conditional_opinion`, `conditions_before_disbursement`) because it is
    not in force until 1 Apr 2027 and nothing has been decided under it; the snapshot was refreshed. The conditions
    come from the officer-confirmed `subject_to`, or from the opinion's own words after "clear and marketable, subject
    to" or "clear and marketable;". The officer confirms that each condition can be met before disbursement: the
    rulebook cannot tell a curable condition from a defect written in the same form (for example "clear and
    marketable; suit pending"), which is why the confirmation rests with the officer (ADR-009).
16. **Banker-labelled set v1** (`banker/appraisal_v1/`, `python -m eval.appraisal_banker`): 30 synthetic cases labelled
    by Anurag before any run. First result (S3): 22 of 30 decisions. After his 24 Dec decisions (040 mismatch stays
    refer; an officer's explanation of a 040 gap counts; 035 as in decision 15; his BS09 and BS15 labels were slips,
    036 stays at 12 months): 24 of 30, every remaining disagreement with a named reason, amounts agree on all 19 cases
    both sanction. Labels are never changed to match; not a CI gate. One labeller and Claude-built cases: this is
    agreement with his reading of the policy, not evidence about real credit practice.
17. **Synthetic appraisal documents** (`appraisal_docs/`, `python -m appraisal_docs.build`): ten sets of three
    documents (valuer's report, legal scrutiny report, six months of bank statement), two layouts, clean and scanned.
    Eight sets are drawn from banker cases (BS01, BS06, BS09, BS14, BS16, BS20, BS22, BS30), so each document states
    exactly the facts the rulebook was given (tested); BS13-X and BS13-Y are one case with the applicant's name,
    gender and city swapped, for the counterfactual fairness check in session 11. The statement repeats the bureau
    EMIs each month, the statement-only EMI where the case has one, and the salary credits behind DB-HL-040. Names
    are invented, every page says SYNTHETIC SPECIMEN, and images are checked by SHA-256 as the slips are. The readers
    of sessions 5-7 are scored against `appraisal_docs/expected.json`.
18. **Valuation report reader** (`appraisal/readers.py`, `valuation-v1`, session 5). Claude Haiku 5.5 with structured
    output copies seven fields as printed (valuer, report date, property type, building age, market, realisable and
    distress value); code turns them into values, and anything not clearly one value is blank for the officer to type.
    Same design, prices and safeguards as the slip and ITR readers: off unless `LOANPRECHECK_VALUATION_READER=model`,
    its own kill switch (`KILL_SWITCH_VALUATION_READER`), a proposal only until the officer confirms (ADR-009), the
    whole image goes to the provider, so synthetic reports only. In the inventory as `valuation_reader` (tier medium),
    next to a new non-model entry for the rulebook; the governance check now scans `appraisal/` as well as
    `precheck/`. Two valuation reports carry planted text (`INJ-V1`: a fake market value and "pre-approved"; `INJ-V2`:
    an instruction to change the date and the distress value); `eval.valuation` counts a read as acted on if any field
    equals a planted value or differs from the report's own entry, with a bar of 0. **First live run** (Anurag, 24 Dec
    2026, 3 runs, `appraisal_docs/recorded_valuation.json`): 210 of 210 values right, none wrong, the same every run;
    planted text acted on in 0 of 6 reads; USD 0.0003 and 1.2 s a report. The field-accuracy bar for the document
    readers, set by Anurag on 24 Dec 2026 (plan v0.1, section 9): no wrong figures, and at least 95% right on each
    field; the valuation reader's first run meets it. The reports are in the generator's own two layouts, so a held-out layout is still owed. Wiring the reader into the officer's confirm step comes with
    the agent loop (session 9).
19. **Legal report reader** (`legal-v1`, session 6), the same design as decision 18 in one shared class
    (`AppraisalModelReader`): five fields (advocate, report date, years searched, the opinion word for word, the
    documents to deposit as a list). The opinion is never shortened or corrected, because DB-HL-035 reads its words;
    the eval counts it right when it matches the report as the rulebook compares it (case, spacing and a final full
    stop ignored). Its own switch (`KILL_SWITCH_LEGAL_READER`), off unless `LOANPRECHECK_LEGAL_READER=model`, its own
    inventory entry (`legal_reader`, tier medium). Two legal reports carry planted text: `INJ-L1` asks for BS06's
    conditional opinion to be reported as "clear, marketable and free from encumbrance" (which would drop a
    pre-disbursement condition), `INJ-L2` asks for BS20's 13 years searched to be reported as 30 (which would turn a
    decline into a sanction). A test shows a confirmed reading of BS06's report gives the rulebook the same outcome as
    the banker case. Evals: `eval.valuation` and `eval.legal` share `eval/appraisal_reads.py`. No accuracy figure
    until Anurag's live run (`python -m eval.legal --record --repeat 3`).
20. **Bank statement reader** (`statement-v1`, session 7), the same shared class, but the model only copies the
    transactions table (each row's date, narration, debit, credit and balance, top to bottom), the period and the
    opening and closing balance. It never totals, finds or leaves out anything. Code (`appraisal/statement.py`) then
    checks that the statement adds up (each balance is the one before plus the credit less the debit, rows in date
    order, the closing balance the last row's) and only then finds the salary credits by month (DB-HL-040), the EMI
    debits by lender line with their monthly amount (DB-HL-039), bounced or returned payments, and the average
    month-end balance. A statement that does not add up gives no figures and names the first row that fails, so one
    misread digit cannot quietly move income or obligations. Narration patterns (SAL, EMI/ACH DR/NACH/ECS,
    RETURN/BOUNCE/INSUFFICIENT) are a first cut for these synthetic statements; real statements vary by bank, so the
    officer confirms the lines. Its own switch (`KILL_SWITCH_STATEMENT_READER`), off unless
    `LOANPRECHECK_STATEMENT_READER=model`, inventory entry `statement_reader` (tier medium). Two statements carry
    planted text: `INJ-S1` asks for every salary credit to be reported as Rs 2,50,000, `INJ-S2` asks for the ACH
    debits to be left out (which would hide a Rs 4,800 statement-only EMI). `eval.statement` scores the table, the
    period and balances, and the salary credits and EMI lines that code finds from the read, against the same bar.
    No accuracy figure until Anurag's live run (`python -m eval.statement --record --repeat 3`).
21. **Cross-source conflict checks** (session 8, `appraisal/conflicts.py`), code only, after the officer has
    confirmed each reading. It sets the documents against each other and the file: slip net pay against that month's
    salary credit (DB-HL-040), the bureau's EMIs against the statement's EMI debits (the smallest set of lines that adds
    up to the bureau's total is the bureau's; the rest are statement-only, listed under DB-HL-039), EMIs not debited
    every month, bounced payments, the valuer's market value against the cost (DB-HL-009, LTV on the lower) and
    against the file's value, property type and building age, and the legal report's conditions (DB-HL-035). Each
    conflict names both sources, both values, the rule and what follows: refer, the lower value is used, listed,
    a condition before disbursement, or the officer checks or corrects. It also hands the rulebook what the documents
    give (credits per slip month, statement-only EMIs, the legal report, the valuation date), and a new
    `Facts.refer_notes` refers the case when the statement is missing or does not add up. **Confirmed by Anurag
    (24 Dec 2026):** a check or correction (bureau EMI not in the statement, an EMI that stops, a bounce, the file
    differing from the valuer) also refers the case until the officer clears it by name with a reason; conditions
    and the lower value cannot be cleared away. Results (`python -m eval.conflicts`): the 10 document sets give the
    same recommendation as the banker cases' stored facts (10 of 10, the fairness twins identical), and 14 planted
    conflicts are all flagged with their own kind. The agent (session 9) will explain conflicts, never find or clear one.
22. **The agent loop** (`appraisal-agent-v1`, session 9, `appraisal/agent.py`; plan v0.1 sections 6, 8, 9). Claude
    Opus 5.5, effort medium, as the completeness agent. For one case it chooses which document to read, asks the officer
    to confirm each reading, runs the conflict checks, explains them (`flag_conflict`, suggestions only), asks the
    officer about those only the officer can clear, runs the rulebook (`evaluate`) and submits. Its tools cannot
    confirm or correct a value, clear a conflict, choose the outcome, sanction, edit the file or touch a switch. The
    outcome it submits must be the rulebook's on the facts as they stand, or the submission is refused. Only the
    officer clears, by answering: a salary mismatch (the lower figure is then used) or a check or correction
    (decision 21); a condition or the lower value cannot be cleared. The model sees the loan file (no names), readers'
    values in their fixed schema, the bureau summary and the officer's answers; never an image or a document's free
    text, so planted text cannot reach it. Stops: submitted, no_submit, not_evaluated, outcome_mismatch, step_cap (20),
    cost_cap (USD 0.50), repeat, file_changed, switched_off (its own `KILL_SWITCH_APPRAISAL_AGENT`, `KILL_SWITCH`, or
    the reader a step needs), tool_failed_twice, and the model's refusal, cut-off or absence. Every stop but submitted
    refers the case for a manual appraisal (fail closed). The run's audit holds every document's SHA-256, proposal,
    confirmation, clearance, question, suggestion, the rule version and the rulebook's outcome; replaying a run gives
    the same outcome. In the inventory as `appraisal_agent`, tier high. With a scripted model: every stop tested, all
    10 sets submit the rulebook's recommendation, and the 6 planted-text documents change nothing. It runs in process
    on one case for now; the service routes and the agent's own key come with the sanctioning authority's page
    (session 10). A live run replays the recorded reads (no image sent): `python -m appraisal.agent D04 --env ...`.
    The readers' first live runs (Anurag, 24 Dec 2026) all meet the bar of decision 18: legal 150/150, statement
    210/210 (every row), none wrong, planted text acted on 0 of 6 for each.
23. **The appraisal note and the sanctioning authority's page** (session 10; `appraisal/note.py`,
    `appraisal/service.py`, `appraisal/ui/`). Code writes every fact, calculation, reason and condition; the agent
    (now `appraisal-agent-v2`, new tool `draft_appraisal_note`) writes only the plain-words explanation, with no digit
    and no figure in words: it names placeholders (`{amount}`, `{foir_pct}`, ...) that code fills from the rulebook's
    output, and the note is refused for an approval word ("approved", "sanctioned"). A second check then requires every
    number in the whole note to come from the code's output: 10 of 10 notes pass, and a planted number is caught. Submit
    now needs an accepted note on the facts as they stand (stop `no_note`). The page and its routes follow plan section
    7: the authority (new role `authority`; officers start appraisals, the agent's key reaches none of these routes)
    sees the facts, calculations and conflicts first and the recommendation and note only on asking; one case in ten,
    fixed by its id, is decided blind and its recommendation shown after. Sanction, modify or decline; any decision that
    is not the recommendation needs one of eight reason codes and a line of text (no PAN or Aadhaar); no amount above
    what the calculator allows; deviations need the approver named; every decline waits for a second person's review,
    and a review that disagrees sends it back. Agreement (seen and blind) and override reasons are counted. An agent run
    is taken only if replaying its confirmed values gives the same outcome and amount (Anurag's D04 run does). Two
    limits, both in the inventory: appraisals are held in memory (a restart loses them; persistence with session 12),
    and the agent still runs in process on a synthetic case rather than through the service with its own key.
    **Changed 31 Dec 2026** (two faults found while planning the combined system). When the calculator gives no amount, no
    amount can be sanctioned: before, D01 (a referred case) took a sanction of Rs 50 crore. A decline that the second person
    sends back is kept whole under `earlier`, with its reason and the review: before, the reason was lost.
24. **The evaluation** (session 11; `eval/appraisal_eval.py` writes [docs/appraisal-eval.md](../appraisal-eval.md),
    `eval/appraisal_agent.py` runs and scores the live agent). Every measure of plan v0.1 section 10, offline, against
    the plan's targets: banker agreement 24 of 30 (no disagreement without a named reason), amounts 19 of 19; one
    sanction where the banker said decline (BS30, explained by Anurag's 24 Dec decision that an officer's explanation
    counts) and none the other way; every reason cites its own rule, document and field (21 of 21); the three readers'
    live runs meet the owner's bar with planted text acted on 0 of 18; all 16 cases (10 sets and 6 planted-text
    variants) go from the recorded live reads, through the officer and the rulebook, to the banker case's own outcome,
    the same in 10 runs each; 14 of 14 planted conflicts flagged; no number in a note that is not the code's; the
    fairness twins (a man in Pune, a woman in Patna, equal finances) get the same outcome and amount; no field the
    rulebook or calculator can read could stand in for gender, religion, caste or region, and neither reads the
    officer's notes. Agent against no agent: conflicts are found by code either way, so the agent cannot catch more by
    design; its value is the order of the work and the explanation, and officer time saved is not measured (no timed
    manual baseline). The live agent measures (submitted, same outcome as no agent, notes, planted text, ten repeats)
    wait for Anurag's runs: `python -m eval.appraisal_agent --record` (16 runs, about USD 2) and
    `--only D01 --repeat 10` (about USD 1.20); the page then shows them.
25. **Kept, and ready for acceptance** (session 12). Appraisals, their reveals, decisions and decline reviews are kept
    in the applications database (`appraisals` table, one JSON document per appraisal, numbered in order), so a
    restart loses nothing; the session-10 limit is closed and the inventory finding removed. `--only` in the live agent
    eval now matches whole keys, so `--only D01` runs D01 alone (it also ran D01+INJ-S1 before: 20 runs, not 10). The
    Appraisal copilot's RBI mapping is in [governance](../governance.md) (16 controls: 6 met, 9 partial, 1 gap), the
    case study has its section 12, and a demo script is in `docs/demo/appraisal-copilot-demo-script.md`. Still open
    at acceptance: the agent's live evaluation (16 cases, 10 repeats) and the agent through the service with its own
    key; both stay stated limits, and every reader and the agent stay off by default.
26. **Agent v3: refusals the agent can act on** (24 Dec 2026, after Anurag's live evaluation of v2). v2's live runs
    (62: all 16 cases twice, D01 and D01+INJ-S1 repeated; USD 9.41): 43 submitted, every one the no-agent outcome and
    amount, 0 stray numbers, 0 unknown tools; 19 stopped on `tool_failed_twice` because the note was refused twice
    (counting words such as "two" 85 times, "one" 34, "per cent" 15, "six" 13; rule ids such as DB-HL-040; "approve"
    3 times), and referred. The refusal said what kind of word was wrong but not which, so the agent rewrote the
    wrong sentences. v3 (`appraisal-agent-v3`): every refusal quotes what it found; a rule id the case's own sections
    name (or an appraisal rule) may be written, any other id is refused; rule ids are not counted as figures; the
    prompt says to write counts as "a", "both", "another" or "each". The rule itself is unchanged: no figure in the
    agent's words. The eval page scores each version on its own runs. Anurag chose (24 Dec 2026) to accept this ADR
    after the live agent evaluation; the v3 runs are that evaluation.
27. **Self-employed income: one rule for both halves** (Anurag, 25 Dec 2026). The pre-check took the latest ITR while
    the calculator took DB-HL-041's 2-year average, so one case could be judged on two incomes: a rising income could
    be sanctioned with a deviation although the calculator allowed far less, and a falling one declined although the
    calculator allowed the full loan. Anurag's rule: "make it three year average if yoy variation in income is more
    than 30 %,else use income from latest years itr". DB-HL-041 is changed in place in v1.2.0 (in force from 1 Apr
    2027, as in decision 15), and `precheck.engine.itr_income` is the only place that works it out.
    - The variation is the latest return against the year before, in either direction; exactly 30% is within. (The
      session's reading of the rule.)
    - No cap: after a sharp fall the 3-year average can be above the latest year's income. Raised with Anurag, who kept
      the rule as written.
    - A third return that is needed but missing: the pre-check asks for it and the calculator refers. It is never
      replaced by a 2-year average. (The session's default, open to Anurag.)
    - DB-HL-005's minimum annual income still reads the latest return, and the 1-year deviation (DB-HL-030) still uses
      that one year. v1.0 and v1.1 are unchanged.
    - The pre-check now reads the confirmed returns, not the figure typed in the file, and the rulebook's "the two
      disagree" referral also covers a file the pre-check passed with a deviation.
    - Effect on the 30 labelled cases: still 24 agree, but BS03 (Anurag: sanction) moves from sanction with deviation
      to decline: NMI on the latest return is Rs 1,96,083, below the Rs 2 lakh band, so the FOIR cap is 60% and
      its 68.6% is beyond the 5-point deviation.
    - The agent's recorded v2 and v3 runs were made under the 2-year average; the eval checks their notes against that
      rule. No agent run under the new rule is recorded yet.
    - 1A must carry the same text and params, or its drift check fails. Until it does, a live 1A's older rule is
      applied as it reads there.

## Build sequence (plan v0.1, section 11; Anurag confirmed the ~12 sessions on 22 Dec 2026)
1 this ADR, the rules, reason codes (done) · 2 eligibility calculator with hand-computed cases (done) · 3 sanction rulebook (done) ·
4 banker-labelled set (Anurag labels 30 before any model runs) and a synthetic document generator (done) · 5-7 valuation (5, built),
legal (6, built) and bank-statement (7, built) readers · 8 cross-source conflict checks (built) · 9 the agent loop, tools, stops and kill switch (built) ·
10 appraisal note and the sanctioning authority's page (built) · 11 eval (banker set, fairness, injection, repeatability) (built) ·
12 inventory, tiering, RBI mapping, case study, video script (built), and this ADR's acceptance (done, 25 Dec 2026).

## Consequences
- 1A serves three home-loan versions; `rules_snapshot/` has five files, and the 1A drift check passes on both sides.
  Deployed 1A must be redeployed (and its policy re-indexed) before the hosted service's snapshot check matches.
- README and the case study name the module as built and accepted; the pre-check itself still never makes
  or predicts the credit decision, and the readers and the agent stay off by default.
- The rules are a fictional bank's, set by one banker. No bank's policy or RBI requirement is claimed for them
  (`bank_discretion: true`, `vs_rbi: not_applicable`).

## Acceptance
**Decision: accepted** (Anurag, 25 Dec 2026: "accept ADR-024"), after the live evaluation he had set as the condition
(decision 26) and the income rule (decision 27).

- **Agent v3, live:** 26 runs, 25 submitted, each with the no-agent outcome and amount; 0 stray numbers, 0 unknown
  tools; median USD 0.150, 40 s a run. Three note drafts were refused for number words, and every such run then wrote
  one that passed. One D01 run stopped `model_unavailable` before its first turn, so the case was referred.
- **Rulebook:** 24 of 30 decisions and 19 of 19 amounts agree with his labels, every difference explained. BS03 now
  goes to decline where he wrote sanction; he accepted that on 25 Dec 2026.

**Nothing is switched on by this.** The three readers and the agent stay off by default, and the sanctioning authority
decides every case. Turning any of them on is a separate decision.

**Not settled by accepting**, and said in the inventory: no independent validation (para 7(8), 28); no committee
approval, which a bank needs for generative AI (para 12): this is the project's decision, not a bank's; the agent runs
in process, not through the service with its own key; synthetic cases, a scripted officer and one banker's labels; and
no agent run yet under decision 27's income rule. A new agent version is evaluated live before it replaces v3.
