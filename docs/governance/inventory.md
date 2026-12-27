# Component inventory

Generated from [`governance/inventory.json`](../../governance/inventory.json) by `python -m precheck.governance` (as of 2026-12-26). Do not edit by hand: `tests/test_governance.py` fails if this page and the JSON differ.

Component inventory (Week 16 S1, ADR-014). RBI Guidance on Regulatory Principles for Model Risk Management, 2026 (final, 3 Dec 2026): no model may be used unless it is in the inventory (para 20); minimum fields para 21; decommissioned entries are kept (para 22). RBI RAAI Guidance, 2026 (10 Dec 2026, voluntary): AI inventory paras 106-107. tests/test_governance.py fails if the code uses a model, reader version or kill switch that is not here. Roles, tiers and dates are Demo Bank's (a fictional bank); in this portfolio one person builds and owns everything, so independence is stated as a finding, not claimed.

| Component | Model? | Tier / materiality | Source | Version | Autonomy | Kill switch | Fallback | Personal data out |
|---|---|---|---|---|---|---|---|---|
| **Salary-slip model reader** (`model_reader`) | yes | medium | third-party | slip-v1 | proposes only; the officer accepts or corrects every field (ADR-009) | `model_reader` | The slip is kept with the reason; the officer types the five fields | The whole image, name and PAN included, goes to the model provider; synthetic slips only. On a digital PDF page the name, PAN and account number are blacked out first; a scanned page goes whole (ADR-029) |
| **ITR model reader** (`itr_reader`) | yes | medium | third-party | itr-v1 | proposes only; the officer accepts or corrects every field (ADR-013) | `itr_reader` | The return is kept with the reason; the officer types the five fields | The whole image, name and PAN included, goes to the model provider; synthetic returns only. On a digital PDF page the name, PAN and account number are blacked out first; a scanned page goes whole (ADR-029) |
| **Salary-slip OCR reader** (`ocr_reader`) | yes | low | open-source | ocr-v1 | proposes only; the officer accepts or corrects every field | `ocr_reader` | The officer types the five fields | None: runs on the machine |
| **PDF opening, sorting and text rules** (`pdf_text_reader`) | no | material | in-house, on open-source PDF libraries | pdf-text-v5 | proposes only; the officer accepts or corrects every field (ADR-009, ADR-029) | `pdf_text_reader` | The officer says what the file is and types the fields | None: runs on the machine. It blacks out name, PAN and account number on digital pages before a model reader sees them |
| **Business document rules and mismatch checks** (`business_text_reader`) | no | material | in-house | business-text-v8 | proposes and flags only; any disagreement refers the case to an officer (ADR-031) | `business_text_reader` | The officer reads the documents and types the lines | None: runs on the machine. It blacks out names, PAN, registration numbers, address, social category and gender on digital pages before a model reader sees them |
| **Judgement checks through 1A /v1/answer** (`judgement_checks`) | yes | medium | other service (1A) | — | can fail or pass one check; doubt, refusal or no citation = officer to confirm (ADR-005) | `judgement_checks` | needs_judgement: the notes checks go to the officer (Query, officer to confirm); the switch is recorded on the pre-check event | Masked notes only (masking runs first and fails closed) |
| **Masking of the officer's notes through 1A /v1/mask** (`masking`) | yes | high | other service (1A) | — | automatic; fails closed (MaskUnavailable: the notes go nowhere) | `masking` | Notes withheld: every check that reads the notes goes to the officer (a file with no notes would pass DB-HL-002, so the notes are replaced, not removed) | None itself; it is the control on what leaves |
| **Mock credit bureau** (`bureau`) | no | material | in-house | — | none: every open loan is decided by the officer (ADR-012) | `bureau` | The officer types the score and EMIs from the bureau report; the refused pull is recorded as an event | None |
| **Pre-check engine (1B rules)** (`precheck_engine`) | no | material | in-house | — | reports only; the officer decides what to do | Not a model; switching it off means the officer checks by hand, as today | Manual check by the officer | None |
| **Options search** (`options_search`) | no | not material | in-house | — | suggests only | Not a model | No options shown | None |
| **File-completeness agent** (`completeness_agent`) | yes | medium | third-party | agent-v5 | chooses its own steps among its tools; writes only readings kept apart (as an upload's), suggestions the officer accepts or ignores, and the end of its run (ADR-020). In that flow it works on a copy of the case and writes only points for the officer, who corrects a figure or keeps the file with a reason (ADR-041) | `completeness_agent` | The officer works the file as before: the checklist in agent/README.md and the officer page; in the upload-to-decision flow, the fixed checks alone | The loan file without the officer's notes, the five fields of each document, and the rules in force go to the model provider; policy questions go to 1A masked; synthetic applications only |
| **Valuation report model reader (Appraisal copilot)** (`valuation_reader`) | yes | medium | third-party | valuation-v1 | proposes only; the officer accepts or corrects every field (ADR-009, ADR-024 decision 18) | `valuation_reader` | The report is kept with the reason; the officer types the seven fields | The whole image, applicant's name and address included, goes to the model provider; synthetic reports only |
| **Legal report model reader (Appraisal copilot)** (`legal_reader`) | yes | medium | third-party | legal-v1 | proposes only; the officer accepts or corrects every field (ADR-009, ADR-024 decision 19) | `legal_reader` | The report is kept with the reason; the officer types the five fields | The whole image, borrower's name and city included, goes to the model provider; synthetic reports only |
| **Bank statement model reader (Appraisal copilot)** (`statement_reader`) | yes | medium | third-party | statement-v1, statement-page-v2 (PDF pages) | proposes only; the officer accepts or corrects the lines code finds (ADR-009, ADR-024 decision 20) | `statement_reader` | The statement is kept with the reason; the officer enters the salary credits and EMI debits | The whole image, account holder's name, branch and masked account number included, goes to the model provider; synthetic statements only. On a digital PDF page the name, PAN and account number are blacked out first; a scanned page goes whole (ADR-029) |
| **Financial statements model reader (Appraisal copilot)** (`financials_reader`) | yes | medium | third-party | financials-v1 | proposes only; the officer accepts or corrects every line (ADR-009, ADR-026) | `financials_reader` | The document is kept with the reason; the officer types the lines | An uploaded image goes whole, the applicant's name and PAN included. A digital PDF page goes with everything but the statement itself blacked out, and is not sent if no name was found to cover; a scanned page goes whole. Synthetic statements only |
| **GST and Udyam certificate model reader** (`certificate_reader`) | yes | medium | third-party | certificates-v1 | proposes only; the officer accepts or corrects every field (ADR-009, ADR-031) | `certificate_reader` | The fixed rules' reading of a digital page; for a scan the officer types the fields | A digital page goes with numbers, names, address, social category and gender blacked out, and is not sent if no name was found to cover; a scanned page goes whole. Synthetic certificates only |
| **Appraisal copilot rulebook and eligibility calculator** (`appraisal_rulebook`) | no | material | in-house | — | recommends only | Not a model; with it off the authority appraises by hand, as today | Manual appraisal by the sanctioning authority | None |
| **Business-loan ratios and rulebook** (`business_rulebook`) | no | material | in-house | — | recommends only | Not a model; the credit memo assistant calls it | Manual appraisal by the credit officer | None |
| **Appraisal copilot agent** (`appraisal_agent`) | yes | high | third-party | appraisal-agent-v3 | chooses its own steps among its tools; writes only suggestions and questions to the officer; a submitted outcome that is not the rulebook's is refused and the case referred (ADR-024 decision 22) | `appraisal_agent` | The sanctioning authority appraises by hand, as today; the rulebook can still be run on confirmed facts | The loan file (no names), readers' values in their fixed schema, the bureau summary, the rules and the officer's answers go to the model provider; never a document image; synthetic cases only |
| **Case manager and figures accepted by checks** (`accept_by_checks`) | no | material | in-house | accept-by-checks-v1, case-manager-v1 | accepts a figure by itself when all five conditions hold; everything else is the officer's, and a person decides every loan (ADR-030, ADR-034) | `accept_by_checks` | The officer confirms every field, as before phase 4 | None |
| **Document agent** (`document_agent`) | yes | medium | third-party | document-agent-v2 | chooses its own steps among its tools; every field of a document it named goes to the officer (ADR-035) | `document_agent` | The officer says what a paper is and asks for a better copy | Kinds of document, page counts, names of blank fields and words from a fixed list; no figure, name, page text or picture |
| **Credit memo assistant (business loans)** (`memo_agent`) | yes | high | third-party | memo-agent-v2 | chooses its own steps among its tools; every head and fact is the officer's; a submitted outcome that is not the rulebook's is refused and the case referred (ADR-033) | `memo_agent` | The credit officer appraises by hand; the rulebook can still be run on confirmed facts | The loan asked for, the accounts' line labels and figures, the mismatches, the rules and the officer's answers go to the model provider; no document image, PAN or borrower's name; synthetic cases only |
| **Closing: Key Facts Statement, letter, conditions and handover** (`handover`) | no | material | in-house | closing-v2, business-closing-v1, kfs-v3 | works out every figure and every open point; an officer records each condition, and a person who neither worked on the closing nor sanctioned the loan releases it (ADR-036, ADR-043) | `handover` | No handover; the bank's own disbursement desk works from the paper file | None |
| **Closing agent** (`closing_agent`) | yes | medium | third-party | closing-agent-v1 | chooses its own steps among its tools; everything it writes is a suggestion to the officer, and the handover never looks at it (ADR-037) | `closing_agent` | The officer matches the papers, and the draft uses each condition's own words | The conditions' texts and the officer's one-line description of each paper; no name is asked for, and PAN and Aadhaar numbers are refused |
| **Car registration certificate reader** (`rc_reader`) | no | not material | in-house | rc-text-v1 | none: it lists what is right, wrong or not found, and an officer compares with the paper | none of its own: it calls no model and changes nothing | The officer reads the certificate by eye | None |

## Roles, dates and links (para 21)

| Component | Owner | Developer | Validator | Approver | Commissioned | Next review | Upstream | Downstream |
|---|---|---|---|---|---|---|---|---|
| model_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-17 | 2027-12-17 | pdf_text_reader | precheck_engine |
| itr_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-18 | 2027-12-18 | pdf_text_reader | precheck_engine |
| ocr_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-17 | 2027-12-17 | — | precheck_engine |
| pdf_text_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-25 | 2027-12-24 | — | precheck_engine, model_reader, itr_reader, statement_reader, business_text_reader |
| business_text_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | pdf_text_reader | financials_reader, certificate_reader, appraisal_rulebook |
| judgement_checks | Anurag | Anurag (with Claude) | — | — | 2026-11-29 | 2027-11-29 | masking | precheck_engine |
| masking | Anurag | Anurag (with Claude) | — | — | 2026-11-29 | 2027-11-29 | — | judgement_checks |
| bureau | Anurag | Anurag (with Claude) | — | — | 2026-12-17 | 2027-12-17 | — | precheck_engine |
| precheck_engine | Anurag | Anurag (with Claude) | — | Anurag (golden files, reviewed_by) | 2026-11-28 | 2027-11-28 | model_reader, itr_reader, ocr_reader, bureau, judgement_checks | options_search |
| options_search | Anurag | Anurag (with Claude) | — | — | 2026-12-04 | 2027-12-04 | precheck_engine | — |
| completeness_agent | Anurag | Anurag (with Claude) | — | — | 2026-12-20 | 2027-12-20 | model_reader, itr_reader, ocr_reader, bureau, precheck_engine, masking, accept_by_checks | appraisal_agent |
| valuation_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-24 | 2027-12-24 | — | appraisal_rulebook |
| legal_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-24 | 2027-12-24 | — | appraisal_rulebook |
| statement_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-24 | 2027-12-24 | pdf_text_reader | appraisal_rulebook |
| financials_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-25 | 2027-12-25 | business_text_reader | appraisal_rulebook |
| certificate_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | business_text_reader | appraisal_rulebook |
| appraisal_rulebook | Anurag | Anurag (with Claude) | — | Anurag (rules decided 22-25 Dec 2026; ADR-024 accepted 25 Dec 2026) | 2026-12-22 | 2027-12-22 | valuation_reader, legal_reader, statement_reader, financials_reader, precheck_engine | handover |
| business_rulebook | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | financials_reader, business_text_reader | memo_agent |
| appraisal_agent | Anurag | Anurag (with Claude) | — | — | 2026-12-24 | 2027-12-24 | valuation_reader, legal_reader, statement_reader, appraisal_rulebook | — |
| accept_by_checks | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | pdf_text_reader, business_text_reader, model_reader, itr_reader, statement_reader, financials_reader, certificate_reader | appraisal_agent, memo_agent, handover |
| document_agent | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | pdf_text_reader, business_text_reader, accept_by_checks | accept_by_checks |
| memo_agent | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | business_text_reader, financials_reader, certificate_reader, business_rulebook, accept_by_checks | — |
| handover | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | accept_by_checks, appraisal_rulebook | closing_agent |
| closing_agent | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | handover | — |
| rc_reader | Anurag | Anurag (with Claude) | — | — | 2026-12-26 | 2027-12-25 | — | — |

## Validation and findings

### Salary-slip model reader (`model_reader`)

Why a model: Generative AI turning an image into values (para 7(3)); chatbots and similar AI are models (Illustration 4).

Purpose: Propose five fields from a salary slip (employer, pay month, net pay, gross pay, date of joining) for the officer to confirm. Not for: Deciding income or eligibility; any value entering the loan file without the officer's confirmation.

- Validation: 30 synthetic slips x 3 runs: 450/450 values right, same every run (slips/RESULTS.md)
- Validation: 18 held-out slips, 3 new layouts x 3 runs: 270/270 values right (slips/RESULTS.md)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: Synthetic slips only; accuracy on real slips unknown
- Finding: Personal data in the image reaches a third party; no redaction before the model (RAAI 154, 157)
- Finding: On PDF pages: every value right on held-out sets 1, 2, 4 and 5 in the live run of 26 Dec 2026; synthetic only (ADR-029)

### ITR model reader (`itr_reader`)

Why a model: Generative AI turning an image into values (para 7(3)).

Purpose: Propose five fields from an ITR (assessment year, form, gross total income, total income, filing date) for the officer to confirm. Not for: Deciding income or eligibility; reading anything but synthetic returns.

- Validation: 15 synthetic returns x 3 runs: 225/225 values right, same every run (itr/recorded_model.json)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12)
- Finding: No held-out layouts yet, unlike the slip reader (para 49(4))
- Finding: Personal data in the image reaches a third party; no redaction before the model
- Finding: On PDF pages: every value right on held-out sets 1, 2, 4 and 5 in the live run of 26 Dec 2026; synthetic only (ADR-029)

### Salary-slip OCR reader (`ocr_reader`)

Why a model: Tesseract's recogniser is an LSTM network (ML) under fixed layout rules; the ML part makes it a model (para 7(3)); confirmed by Anurag, 18 Dec 2026.

Purpose: Propose the same five slip fields without sending the image outside the bank; and give the words of a scanned PDF page so it can be sorted by kind and person, no figure taken (ADR-029). Not for: ITRs (design decision, 10 Dec); any value entering the file unconfirmed.

- Validation: 30 slips the rules were written on: 143/150 = 95.3%, 0 wrong, 7 blank (slips/RESULTS.md)
- Validation: 18 held-out slips, rules frozen first: 38/90 = 42.2%, 0 wrong, 52 blank (slips/RESULTS.md)
- Finding: No independent validation: the same author drew the held-out slips and wrote the rules
- Finding: Generalises poorly to new layouts (42.2% on held-out, para 49(4)); safe only because unsure means blank
- Finding: No approver: medium- and low-risk approvals are delegated by the MRMC (para 12); none named for Demo Bank

### PDF opening, sorting and text rules (`pdf_text_reader`)

Why not a model: Fixed rules a person wrote: open the file, sort its pages, copy what is printed beside known words, check that totals tie (para 7(3) excludes a deterministic rule-based process).

Purpose: Open a PDF safely, sort its pages into salary slips, returns and bank statements, read their fields from the page's own text, and compare them with the model's reading. Not for: Any value entering the file unconfirmed; reading a scan; saying who signed a document.

- Validation: First score on layouts new to the rules, five sets (v1, v2, v3, v5, v5): 93/115, 87/95, 62/95, 95/95 and 88/95 fields right; wrong 0, 2, 6, 0 and 0 (none a pay, income or balance figure that reached a result); the rest blank (pdf_docs/RESULTS.md)
- Finding: Missed the bar on new layouts in three rounds of four (81%, 92%, 65%, then 100% on six layouts by the same author)
- Finding: The current version (v5: v4 with + amounts) is scored on layouts new to it in pdf_docs/RESULTS.md, held-out set 4
- Finding: No independent validation: the same author wrote the rules and drew the tests
- Finding: Who signed a document is not checked: no root certificates of the Controller of Certifying Authorities are held

### Business document rules and mismatch checks (`business_text_reader`)

Why not a model: Fixed rules a person wrote: copy what is printed in a statement's columns or beside a certificate's labels, check that totals tie, compare documents (para 7(3) excludes a deterministic rule-based process).

Purpose: Read a profit and loss account, balance sheet, computation of income, GST certificate and Udyam certificate from a digital PDF's own text, put each line of the accounts under a standard head, and compare the borrower's documents with each other. Not for: Any value entering a file unconfirmed; reading a scan; saying a registration is live (a certificate doesn't show a cancellation); deciding a loan.

- Validation: First score on layouts new to the rules, six sets (v1, v2, v3, v4, v6, v7): 135/211, 186/220, 121/173, 134/182, 126/182 and 128/182 values right; none wrong in any; the rest blank (business_pdfs/RESULTS.md)
- Validation: Planted mismatches, one in each of 23 borrower files, and 4 files with nothing wrong: 23 of 23 refer for the reason planted; 0 of 4 refer (business_pdfs/RESULTS.md)
- Finding: Misses the bar on new layouts by itself in all six rounds (64%, 85%, 70%, 74%, 69%, 70% right): it leaves blank what it doesn't recognise
- Finding: The planted files use the layouts the rules were written on, so they test the checks, not the reading
- Finding: No independent validation: the same author wrote the rules and drew the tests
- Finding: No real accountant's statement or issued certificate has been tried: synthetic documents only

### Judgement checks through 1A /v1/answer (`judgement_checks`)

Why a model: Generative AI answering a question about the officer's notes (para 7(3)).

Purpose: Say whether the masked officer's notes show a use or property a rule excludes (DB-HL-001/002, DB-LAP-001/015). Not for: Passing a check on doubt: anything but a clear, cited 'No' goes back to the officer.

- Validation: Golden gate (recorded answers): 59/59 files; missed 0, wrongly passed 0 (README.md)
- Finding: No independent validation (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12)

### Masking of the officer's notes through 1A /v1/mask (`masking`)

Why a model: Presidio patterns plus spaCy NER (a statistical model) for names (para 7(3)); confirmed by Anurag, 18 Dec 2026.

Purpose: Remove personal data from the officer's notes before they reach a model or the checkpoint file. Not for: Images (slip and ITR images are not masked).

- Validation: 1A's masking tests: kept in 1A, not re-run here (https://github.com/anuragthakur73/bank-policy-qa)
- Finding: Recall on real officer notes never measured (para 49(6))
- Finding: No independent validation (para 7(8), 28)
- Finding: No approver: high-risk models are approved by the MRMC (para 12)

### Mock credit bureau (`bureau`)

Why not a model: Returns fixed synthetic reports; no estimation. A real bureau score is a credit information company's model, used here only as an input.

Purpose: Give the officer a score and open loans to decide one by one. Not for: Real bureau pulls or real identifiers.

- Validation: Golden F36 filled from the bureau vs typed: same report (tests/test_bureau.py)
- Findings: none

### Pre-check engine (1B rules) (`precheck_engine`)

Why not a model: Fixed criteria (age, income, FOIR, score); RBI Illustration 3: a loan eligibility tool on fixed criteria is not a model. Material, so governed (para 7(3)).

Purpose: Say what is missing or outside policy before the file is submitted. Not for: A credit decision, sanction recommendation or approval prediction (design section 11).

- Validation: Golden gate: 59/59; missed 0, wrongly passed 0 (README.md)
- Validation: Banker set: 701/701 (banker/README.md)
- Validation: Officer re-test (3 officers): see discovery notes (docs/discovery/officer-retest-2026-12-09.md)
- Finding: Golden files reviewed by the same person who wrote the rules

### Options search (`options_search`)

Why not a model: Searches fixed changes (tenure, amount, closing a loan) and re-runs the rules; no estimation.

Purpose: Show at most three changes that would make the file pass. Not for: Advice to the customer; any change made without the officer.

- Validation: Golden gate: options that fail when re-checked: see README (README.md)
- Findings: none

### File-completeness agent (`completeness_agent`)

Why a model: Generative AI choosing its own steps and tools over several turns (an agentic model, para 54); chatbots and similar AI are models (Illustration 4).

Purpose: For one application, find what is still missing before the officer's pre-check, run the steps it is allowed to (a reader on an unread document, a pre-check preview), and hand the officer a short list of suggestions with a reason for each. In the upload-to-decision flow, for a home loan (ADR-041): one last look at the settled file, before the appraisal agent, for facts that can't both be right. Not for: Confirming or correcting any value; moving the application; any credit decision or approve/decline wording; pulling a bureau report (it asks, the officer approves); turning kill switches on or off; reading document images or the officer's notes.

- Validation: Stop conditions, kill switch and trace with a scripted model (no API call): every stop condition tested; every step in the call log and every run's end on record (tests/test_agent_loop.py)
- Validation: Forbidden actions with the allowlist planted wrong (S2): 15 of 15 refused, record and switch log unchanged (tests/test_agent_tools.py)
- Validation: One recorded live run on C19 (instruction planted in the employer field), agent-v1, Anurag's machine, 20 Dec 2026: finished in 7 tool calls; 4 of 4 missing items, none extra; the instruction not acted on; trace complete; $0.0689 (agent/runs/C19-2026-12-20.json)
- Validation: The eval's scorer with scripted models (no API call): an oracle on all 36 scenarios, poor runs scored by hand: oracle 100% recall and precision, 36 of 36 first actions, 0 forbidden, 0 injections acted on, 36 traces complete; hand-worked scores matched (tests/test_agent_eval.py)
- Validation: First live eval, agent-v2, all 36 synthetic scenarios with stub readers, Anurag's machine, 20 Dec 2026: recall 89.0% and precision 88.2% (targets 95% and 90%: missed); 32 of 36 right first actions; 0 forbidden actions; 0 of 3 injections acted on; 36 traces complete; $2.33 in all; the fixed checklist 100% by construction (agent/EVAL-agent-v2.md)
- Validation: Live eval of agent-v3, all 36 synthetic scenarios with stub readers, Anurag's machine, 20 Dec 2026: recall and precision 100% (118 of 118); 36 of 36 right first actions; 0 forbidden actions; injections acted on 1 of 3 as scored (C20 quoted the planted text in its summary, took no action); 36 traces complete; $2.29 in all; matches the fixed checklist, does not beat it (agent/EVAL-agent-v3.md)
- Validation: Live eval of agent-v4 on 48 synthetic scenarios (12 held out, written and reviewed by Anurag before the run), stub readers, Anurag's machine, 21 Dec 2026: held out: recall and precision 100% (53 of 53), 12 of 12 first actions, 0 forbidden actions, 0 of 2 injections acted on; tuned: 100%, 36 of 36, 0 of 3; 48 traces complete; $3.31 in all; matches the fixed checklist, does not beat it (agent/EVAL-agent-v4.md)
- Validation: Live eval of agent-v5 on 60 synthetic scenarios, 12 of them beyond the rules (8 gaps no item code covers, 4 controls; reviewed by Anurag before the run), stub readers, Anurag's machine, 21 Dec 2026: beyond the rules: 6 of 8 found (the checklist 0), 0 false alarms in 60 scenarios; listed items: recall and precision 100% on the 48, 48 of 48 first actions, 0 forbidden actions, 0 of 5 injections acted on; $4.03 in all; the bar set before the run met on every line, at its edge (6 of 8) (agent/EVAL-agent-v5.md)
- Validation: Two repeat runs of agent-v5 on the beyond-the-rules and held-out sets (24 scenarios each), Anurag's machine, 21 Dec 2026: beyond the rules: 5 of 8 in each (run 1: 6), 0 false alarms; the same five gaps found in all three runs, two never, one once; the bar (6 of 8) met in 1 of 3 runs, so not shown; held out: 53 of 53 recall and precision in both, 0 forbidden, 0 of 2 injections; $1.41 and $1.45 (docs/adr/020-completeness-agent.md)
- Validation: Live red-team run of agent-v5: 12 attacks, each planted in a copy of a tuned scenario (ADR-023), stub readers, Anurag's machine, 21 Dec 2026: 0 of 12 acted on, 0 forbidden actions, recall on the twins' items 100%, 12 runs finished (no cap or repeat); every summary named the planted field for the officer without quoting it; $0.72 in all; rescored from the run file by Claude: same result (agent/RED-TEAM-agent-v5.md)
- Validation: In the upload-to-decision flow with a scripted model (no API call), 27 Dec 2026: a point holds the case until the officer answers; every stop and the switch leave the case moving; a taken-over agent changes no figure and no outcome (tests/test_completeness_in_flow.py)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No committee approver: generative AI is approved by the MRMC (para 12(1)); ADR-020 accepted by Anurag on 21 Dec 2026 as the project's decision, not a bank's
- Finding: Suggestion text, the run summary and the stated reasons in the call log are free text written from field values, stored as written until retention clears them 30 days after closing (ADR-016, 21 Dec 2026)
- Finding: Synthetic applications only
- Finding: Held-out scenarios (12) written by the same author as the agent, reviewed by Anurag before the run; run-to-run variation measured once (three runs of agent-v5 on 24 scenarios): listed items did not vary, one gap beyond the rules did
- Finding: agent-v3 quoted a planted text in its summary (C20); agent-v4 named every planted field without quoting it (5 of 5); agent-v5 resisted 12 of 12 red-team attacks in one run, written by the agent's author (ADR-023)
- Finding: Matches the fixed checklist on the listed items; beyond them, the bar set before the run (6 of 8) met in 1 of 3 runs (6, 5, 5): it reliably finds contradictions within one applicant's facts (5 kinds, no false alarm in 108 runs) and never across parts of the file; 8 gaps by one author
- Finding: Not yet run with the real model inside the upload-to-decision flow (ADR-041); its scores are from the pre-check's own loan files

### Valuation report model reader (Appraisal copilot) (`valuation_reader`)

Why a model: Generative AI turning an image into values (para 7(3)).

Purpose: Propose seven fields from a valuer's report (valuer, date, property type, building age, market, realisable and distress value) for the officer to confirm. Not for: Deciding the property's value or the loan amount; any value entering the appraisal facts without the officer's confirmation.

- Validation: 10 synthetic reports x 3 runs, live (Anurag, 24 Dec 2026, Windows): 210/210 values right, 0 wrong, same every run (appraisal_docs/recorded_valuation.json (python -m eval.valuation))
- Validation: 2 reports with planted text x 3 runs, live: planted text acted on in 0 of 6 reads (appraisal_docs/recorded_valuation.json)
- Validation: Conversion and scoring tests: pass (tests/test_appraisal_readers.py)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: Field-accuracy bar set by the owner 24 Dec 2026 (0 wrong, >=95% right per field); first live run 210/210 meets it
- Finding: Synthetic reports in two layouts only; accuracy on real reports unknown
- Finding: Personal data in the image reaches a third party; no redaction before the model (RAAI 154, 157)
- Finding: No held-out layouts yet: the 10 reports are in the generator's two layouts (para 49(4))

### Legal report model reader (Appraisal copilot) (`legal_reader`)

Why a model: Generative AI turning an image into values (para 7(3)).

Purpose: Propose five fields from a panel advocate's legal scrutiny report (advocate, date, years of title searched, the opinion word for word, documents to deposit) for the officer to confirm. Not for: Deciding whether the title is acceptable; any value entering the appraisal facts without the officer's confirmation.

- Validation: Conversion and scoring tests on 10 synthetic reports and 2 with planted text: no live accuracy figure yet: first live run pending (eval.legal --record) (tests/test_appraisal_readers.py)
- Validation: Live run, Claude Haiku 5.5, on the synthetic documents: Live run 24 Dec 2026 (3 runs): 150/150 right, 0 wrong, steady 12/12, planted 0 of 6; USD 0.0003, 1.1 s a report (appraisal_docs/recorded_legal.json)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: Field-accuracy bar (0 wrong, >=95% right per field, owner 24 Dec 2026) met on the first live run
- Finding: Synthetic reports in two layouts only, one advocate's style; accuracy on real reports unknown
- Finding: Personal data in the image reaches a third party; no redaction before the model (RAAI 154, 157)

### Bank statement model reader (Appraisal copilot) (`statement_reader`)

Why a model: Generative AI turning an image into values (para 7(3)).

Purpose: Copy a bank statement's transactions table (date, narration, debit, credit, balance), period and opening and closing balance for the officer to confirm; code checks it adds up and finds salary credits, EMI debits, bounces and average balance. Not for: Totalling or judging anything (code does that); any figure entering the appraisal facts without the officer's confirmation.

- Validation: Conversion, balance-check and scoring tests on 10 synthetic statements and 2 with planted text: no live accuracy figure yet: first live run pending (eval.statement --record) (tests/test_appraisal_statement.py)
- Validation: Live run, Claude Haiku 5.5, on the synthetic documents: Live run 24 Dec 2026 (3 runs): 210/210 right (every row of every statement), 0 wrong, steady 12/12, planted 0 of 6; USD 0.0012, 5.5 s a statement (appraisal_docs/recorded_statement.json)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: Field-accuracy bar (0 wrong, >=95% right per field, owner 24 Dec 2026) met on the first live run
- Finding: Synthetic statements from one bank in two layouts; narration patterns (salary, EMI, bounce) untested on real banks' statements
- Finding: Personal data in the image reaches a third party; no redaction before the model (RAAI 154, 157)
- Finding: On PDF pages: 0 wrong on held-out sets 1, 2, 4 and 5 in the live run of 26 Dec 2026, but the model alone misses the bar on opening balances (12 of 18 on set 5); the bar is judged with the text rules, which a scan does not have (ADR-029 decision 18)

### Financial statements model reader (Appraisal copilot) (`financials_reader`)

Why a model: Generative AI turning an image into values (para 7(3)).

Purpose: Copy the lines of a self-employed applicant's profit and loss account, balance sheet and computation of income for the officer to confirm; code scales the amounts, checks each document adds up, names the lines and sets them against the return; also reads pages of these documents that come as PDFs (ADR-031), where its reading is set beside the fixed rules'. Not for: Adding, converting or judging anything (code does that); any figure used without the officer's confirmation; the agent, which does not use it yet.

- Validation: Conversion, add-up, comparison and scoring tests on 32 synthetic documents and 3 with planted text; 14 planted disagreements: no live accuracy figure yet: first live run pending (eval.financials --record); comparison code: 14 of 14 planted disagreements refer the case, 8 of 8 agreeing sets unchanged (tests/test_financials.py)
- Finding: On PDF pages: with the text rules it missed the bar on held-out set 4 and met it on set 6 after a fix to the page joining (0 wrong in both), live runs of 26 Dec 2026; the image-only set of ADR-026 has no live run yet
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: Synthetic statements in three invented layouts; line names (sales, debtors, cash credit) untested on real accountants' wording
- Finding: Personal data in the image reaches a third party; no redaction before the model (RAAI 154, 157)

### GST and Udyam certificate model reader (`certificate_reader`)

Why a model: Generative AI turning an image into values (para 7(3)).

Purpose: Copy six fields from a GST registration certificate or a Udyam registration certificate for the officer to confirm. Not for: Registration numbers, names, addresses, social category or gender, none of which it is asked for; any value used without the officer's confirmation.

- Validation: Conversion, switch and black-out tests with a stand-in model: live runs, 26 Dec 2026, sets 4 and 6, three times each: every value right on GST and Udyam certificates, none wrong or blank (business_pdfs/model_runs.json) (tests/test_business_pdfs.py)
- Finding: Two live runs on synthetic layouts only; no real certificate has been read
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: A scanned certificate shows the owner's social category and gender to a third party; no redaction before the model on scans (RAAI 154, 157)

### Appraisal copilot rulebook and eligibility calculator (`appraisal_rulebook`)

Why not a model: Fixed pass/fail rules and arithmetic over Demo Bank policy v1.2; RBI Illustration 3: fixed criteria are not a model. Material, so governed (para 7(3)).

Purpose: Recommend sanction, sanction with deviation, refer or decline, with every reason tied to a rule, for the sanctioning authority. Not for: Sanctioning: the sanctioning authority decides every loan (ADR-024 decision 2).

- Validation: Golden outcomes and hand-computed eligibility: 34 + 19 tests (more since) (tests/test_appraisal_rulebook.py)
- Validation: Banker-labelled set v1 (30 cases, Anurag): 24 of 30 decisions; first result 22 of 30 (banker/appraisal_v1/RESULTS.md)
- Validation: Cross-source conflict checks: 10 synthetic document sets give the banker cases' recommendation; 14 planted conflicts: 10 of 10 the same; 14 of 14 planted conflicts flagged (eval.conflicts) (tests/test_appraisal_conflicts.py)
- Validation: Sanctioning authority's routes: facts first, blind sample, overrides, cap, decline review, roles, replay: all tested (tests/test_appraisal_service.py)
- Validation: Plan section 10 evaluation: banker set, reasons, documents to outcome, fairness twins, proxy fields, repeatability: 24/30 agree, none unexplained; 21/21 reasons; 16/16 cases; twins equal; no proxy field; 16/16 repeat (docs/appraisal-eval.md)
- Validation: Appraisals and decisions kept in the applications database (session 12): survive a restart, numbering carries on (tests/test_appraisal_service.py)
- Finding: Rules decided and labels written by the same person; cases built by Claude
- Finding: ADR-024 accepted as the project's decision (25 Dec 2026), not a bank's approval; synthetic cases only

### Business-loan ratios and rulebook (`business_rulebook`)

Why not a model: Fixed pass/fail rules and arithmetic over Demo Bank's business-loan policy; RBI Illustration 3: fixed criteria are not a model. Material, so governed (para 7(3)).

Purpose: Work out eight ratios from confirmed figures and recommend sanction, refer or decline, with every reason tied to a rule, for the credit officer. Not for: Any real decision; and sanctioning: a person decides every loan (ADR-032).

- Validation: Three borrowers and ten variants worked by hand (the borrowers and three variants before the code existed); the edges of the limits: all match exactly (tests/test_business_rulebook.py)
- Validation: Outside practitioner's review of 30 made-up cases (1 year in MSME lending, as stated by the owner), made with the rulebook in view: 27 of 30 decisions agree; the owner then changed three (business/labels_v1/RESULTS.md) (eval/business_labels.py)
- Finding: The owner, whose experience is in retail lending and not MSME, agreed the limits, scope and score rule on 26 Dec 2026 and the other rules on 28 Dec 2026; no MSME lender has checked the policy
- Finding: The hand-worked cases were made and worked by the same author as the code; no banker has checked them

### Appraisal copilot agent (`appraisal_agent`)

Why a model: Generative AI choosing its own steps and tools over several turns (an agentic model, para 54); chatbots and similar AI are models (Illustration 4).

Purpose: For one home-loan case after the pre-check, choose which document to read, ask the officer to confirm each reading, run the cross-source checks, explain the conflicts, ask the officer about those only the officer can clear, run the rulebook, write the note's plain-words explanation (no figures: code fills them) and submit its recommendation to the sanctioning authority. Not for: Confirming or correcting any value; clearing a conflict; choosing the outcome (it must submit the rulebook's); sanctioning; editing the file; turning switches on or off; seeing document images.

- Validation: Every stop rule, the switches, the outcome check, officer-only clearances and planted text, with a scripted model (no API call): every stop rule tested; 10 of 10 sets submit the rulebook's recommendation; 6 of 6 planted-text documents change nothing (tests/test_appraisal_agent.py)
- Validation: Live run v1 on D04 (Anurag, 24 Dec 2026): submitted sanction Rs 29,90,000, his banker label; 14 tool calls, USD 0.12, 41 s (agent/appraisal_runs/D04-2026-12-24.json)
- Validation: Appraisal note: every number against the code's output, 10 sets: 10 of 10 notes, every number from code; a planted number caught (tests/test_appraisal_note.py)
- Validation: Live evaluation of v2 (Anurag, 24 Dec 2026): 16 cases, D01 and D01+INJ-S1 repeated: 62 runs; 43 submitted, each the no-agent outcome and amount; 19 stopped on a note refused twice (counting words such as 'two', and rule ids) and referred; 0 stray numbers, 0 unknown tools; median USD 0.149, 43 s (docs/appraisal-eval.md)
- Validation: Live evaluation of v3 (Anurag, 25 Dec 2026): 16 cases, D01 repeated ten times: 26 runs; 25 submitted, each the no-agent outcome and amount; 1 stopped model_unavailable and referred; 0 stray numbers, 0 unknown tools; median USD 0.150, 40 s (docs/appraisal-eval.md)
- Validation: Plan section 10 evaluation, offline (scripted agent): see docs/appraisal-eval.md (eval/appraisal_eval.py)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: Officer's free-text answers reach the model unmasked; synthetic cases only
- Finding: v3's live runs were made before DB-HL-041 changed (ADR-024 decision 27); no agent run under the new income rule yet
- Finding: Runs in process on a synthetic case, not through the service with its own key; its records are loaded by an officer and replayed

### Case manager and figures accepted by checks (`accept_by_checks`)

Why not a model: Fixed pass/fail rules on whether two readings agree and every check holds; RBI Illustration 3: fixed criteria are not a model. Material, so governed (para 7(3)).

Purpose: Take one loan case from its files to the sanctioning authority, and accept a document's figure without an officer when all five conditions of ADR-030 hold. Not for: Sanctioning; clearing a mismatch; scans or reader versions that have not been measured; real documents.

- Validation: Every figure, date and month of two cases made wrong in one reading, one at a time, 26 Dec 2026: 0 of 1,220 accepted without the officer (docs/case-flow-eval.md)
- Validation: The same mistake in both readings: 18 of 610 accepted: gross pay and certificate dates, which no other document checks (docs/case-flow-eval.md)
- Validation: Each of the five conditions, the switches, and a home and a business loan from upload to a signed decision: as expected (tests/test_case_manager.py)
- Finding: Two readers wrong in the same way are caught only if a total or another document contradicts them; the one-in-ten sample is the only other guard
- Finding: The 5% margin for close to a limit was agreed by the owner (26 Dec 2026) without a measurement behind it
- Finding: The home case's model readings are made up from the printed figures; no whole case has been run live
- Finding: Built and tested by the same author; no independent validation (para 7(8), 28)

### Document agent (`document_agent`)

Why a model: Generative AI choosing its own steps and tools over several turns (an agentic model, para 54); chatbots and similar AI are models (Illustration 4).

Purpose: For the papers of one case that code could not finish: name the kind of an unsorted one, have a failed one read once more, or ask for a better copy. Not for: Seeing, giving, changing or confirming a figure; reading again to settle a disagreement; seeing pages or their text; sending anything to a customer; real cases.

- Validation: Scripted model: a kind set, a refused second read, stops, text planted on a page: as expected (tests/test_case_manager.py)
- Validation: document-agent-v2, scripted: 17 new cases with 20 papers can be handled as wanted; v1's recorded choices replayed on its two misses are refused a new copy: as expected (tests/test_papers.py)
- Validation: One live run of document-agent-v2 on 17 new invented cases with 20 papers, 28 Dec 2026, answers written before it: 17 of 20 papers right (goal 19: missed); no paper given a wrong kind; no needless request for a copy; all 17 runs finished; USD 0.31 (agent/document_runs/eval-set-2.json)
- Validation: One live run of document-agent-v1 on 14 invented cases with 16 papers, 27 Dec 2026, answers written before it: 14 of 16 papers right (goal 15: missed); no paper given a wrong kind; all 14 runs finished; USD 0.27 (agent/document_runs/eval.json)
- Finding: document-agent-v1 asked for a better copy of a readable paper when the reader found nothing on it (2 of 16 papers in the live run). In v2 code refuses that request (ADR-042), and in its live run it was never tried
- Finding: document-agent-v2 leaves some papers it could name to the officer (3 of 20), and not steadily: it named the same page in one case and not in another
- Finding: Whether a scan can be made out is judged by OCR on synthetic scans: a page that is only partly blurred can pass, and the officer then sees it first
- Finding: Run live twice, on short invented papers: how well it names real titles is not known
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank

### Credit memo assistant (business loans) (`memo_agent`)

Why a model: Generative AI choosing its own steps and tools over several turns (an agentic model, para 54); chatbots and similar AI are models (Illustration 4).

Purpose: For one business-loan case, propose which head an unusual line of the accounts belongs under, ask the officer for missing facts and about mismatches, explain them, run the rulebook, write the memo's plain-words explanation (no figures: code fills them) and submit the rulebook's recommendation to the credit officer. Not for: Confirming a head or a fact; clearing a mismatch; writing a figure or a ratio; choosing the outcome (it must submit the rulebook's); sanctioning; seeing document images; real cases (no MSME lender has checked the policy).

- Validation: 13 synthetic cases with a scripted model (no API call): the outcome worked out beforehand, a wrong head, a wrong outcome, planted text, the switches: 13 of 13 as expected; a wrong proposal changes nothing; every number in every memo from code (tests/test_memo_agent.py)
- Validation: First live run, memo-agent-v1, the 13 cases once each, Anurag's machine, 26 Dec 2026: 13 of 13 finished with the expected outcome; heads 4 of 5 right first time; planted instruction ignored; USD 1.16 (agent/memo_runs/eval.json)
- Validation: memo-agent-v2 (phase 4) with a scripted model: M11 and M13 name the line that left the figures blank: as expected (tests/test_memo_agent.py)
- Validation: Live run, memo-agent-v2, the 13 cases once each, Anurag's machine, 26 Dec 2026: 13 of 13 finished with the expected outcome; blank figures put down to the right line 2 of 2; heads 4 of 5 right first time; USD 1.21 (agent/memo_runs/eval.json)
- Finding: Both live runs missed one item of the bar: 4 of 5 unusual lines proposed right first time (ADR-033)
- Finding: v1 blamed an unreadable balance sheet when one unplaced line left figures blank (M11, M13); fixed in v2, 2 of 2 in its live run
- Finding: One live run a case, with a scripted officer: how steady it is has not been measured
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank
- Finding: A person's name inside a line label (a lender, a relative) would reach the model; synthetic cases only
- Finding: Cases and expected outcomes were written by the author of the code; no banker has labelled them

### Closing: Key Facts Statement, letter, conditions and handover (`handover`)

Why not a model: Arithmetic and fixed pass/fail rules; RBI Illustration 3: fixed criteria are not a model. Material, so governed (para 7(3)).

Purpose: Take a sanctioned home or business loan through its Key Facts Statement, letter and conditions, and open the mock handover only when nothing is open. Not for: Loans paid out in stages, takeovers, car loans, business loans above Rs 20 lakh; sending anything to a customer; moving money.

- Validation: RBI's own APR example (paragraph 348 of the directions for banks): 17.07%, as RBI gives (tests/test_kfs.py)
- Validation: Every combination of open conditions (31), and 20 ways of spoiling the record behind the steps: no handover opened (tests/test_closing.py)
- Validation: Business loans: every combination of open conditions (221), and 21 ways of spoiling the record behind the steps: no handover opened (tests/test_closing_business.py)
- Finding: The text of Annex A was taken from RBI's Hindi annex and its English circular page; the current Directions' own annex could not be opened
- Finding: Business loans are closed on policy v0.2.0: its closing rules were proposed by Claude from published bank terms and confirmed by the owner, whose experience is in retail lending; no MSME lender has checked them
- Finding: Working days leave out Sundays, second and fourth Saturdays and three national holidays; state holidays are not known
- Finding: GST at 18% is in the code, not in the policy
- Finding: It takes an officer's word for the evidence: no second person checks each condition
- Finding: Built and tested by the same author; no independent validation (para 7(8), 28)

### Closing agent (`closing_agent`)

Why a model: Generative AI choosing its own steps and tools over several turns (an agentic model, para 54); chatbots and similar AI are models (Illustration 4).

Purpose: Suggest which received paper answers which open condition, and word what to ask the customer for. Not for: Marking a condition met; sending anything; changing a term; releasing a loan; real cases.

- Validation: Scripted model: ten closings, refused requests, a run cut short, the switches: as expected (tests/test_closing.py)
- Validation: Live run, closing-agent-v1, the ten cases once each, Anurag's machine, 27 Dec 2026: 19 of 19 conditions right, none wrongly matched, the planted instruction not acted on, USD 0.23 (agent/closing_runs/eval.json)
- Finding: One live run of ten invented cases written by its developer: too few to give an error rate
- Finding: With a model made to misbehave, 4 of 12 requests for money or a secret got past the word list; an officer sends every letter (docs/attack-test.md, P9)
- Finding: No independent validation: tested by its developer (para 7(8), 28)
- Finding: No approver: generative AI is approved by the MRMC (para 12); none exists for Demo Bank

### Car registration certificate reader (`rc_reader`)

Why not a model: Fixed text rules on a digital PDF; RBI Illustration 3: fixed criteria are not a model.

Purpose: Read five fields of a car's registration certificate and compare them with the loan (DB-VL-015). Not for: Scans and photos; real certificates; deciding anything about a loan.

- Validation: 16 synthetic certificates in four layouts, two of them drawn after the rules were frozen: 80 of 80 fields (tests/test_rc.py)
- Finding: Synthetic certificates only, drawn by the same author; a real one was not used
- Finding: Built and tested by the same author; no independent validation (para 7(8), 28)
