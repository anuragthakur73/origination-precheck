# Governance: what RBI asks, what this repo does, and what it doesn't

Week 16 of Project 2 (18 Dec 2026). Demo Bank is fictional and every document is synthetic: this page shows how the controls an
Indian bank would need map to RBI's guidance, built and tested, and says plainly where a one-person portfolio project stops.

## The two RBI documents (checked on rbi.org.in, 18 Dec 2026)
| | Status | What it is |
|---|---|---|
| [Guidance on Regulatory Principles for Model Risk Management, 2026](https://www.rbi.org.in/scripts/bs_viewcontent.aspx?Id=5240) ("MRM") | **Final**, 3 Dec 2026 (DoR.ORG.REC.271/26-01-001/2026-27), after a draft of 24 Jun 2026. No effective date found in the text or the press release | Expectations for every model a regulated entity uses, its own, third-party and AI |
| [Guidance on Responsible Adoption of AI in the Financial Sector, 2026](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13782&Mode=0) ("RAAI") | 10 Dec 2026, built on the FREE-AI committee report (Aug 2025). **Voluntary** (para 4) | Principles and practices for AI in financial services |
Paragraph numbers below were checked against both texts on 18 Dec 2026. "Para" means MRM unless marked RAAI.

## What counts as a model here
The final MRM guidance excludes deterministic rule systems from "model" but still expects governance for material ones (para
7(3)); its Illustration 3 is a loan eligibility tool on fixed criteria: not a model. So the **pre-check engine and options search
are not models**, and the **two model readers, the OCR reader and 1A's answer and masking are**. Calling OCR (Tesseract's LSTM)
and masking (spaCy NER) models is this project's reading, confirmed by Anurag (18 Dec 2026). The file-completeness agent
(Week 19, [ADR-020](adr/020-completeness-agent.md)) is a model too: generative AI choosing its own steps. The full list, with tiers, owners, switches and findings:
[component inventory](governance/inventory.md) (`model_reader`, `itr_reader`, `ocr_reader`, `judgement_checks`, `masking`,
`bureau`, `precheck_engine`, `options_search`, `completeness_agent`; Project 2C: `valuation_reader`, `legal_reader`, `statement_reader`, `financials_reader`
([ADR-026](adr/026-financial-statements.md)) and `appraisal_agent`, models, and `appraisal_rulebook`, fixed rules and not a model, [ADR-024](adr/024-appraisal-copilot.md); PDFs: `pdf_text_reader`, fixed rules and not a model,
[ADR-029](adr/029-pdf-reading.md); business documents: `business_text_reader`, fixed rules, and `certificate_reader`, a model, [ADR-031](adr/031-business-documents.md); business loans: `business_rulebook`, fixed rules, [ADR-032](adr/032-business-rulebook.md), and `memo_agent`, a model, [ADR-033](adr/033-credit-memo-assistant.md); from upload to decision: `accept_by_checks`, fixed rules that let a figure in without an officer, [ADR-034](adr/034-case-manager.md), and `document_agent`, a model, [ADR-035](adr/035-document-agent.md); from the sanction to the payout: `handover` and `rc_reader`, fixed rules, [ADR-036](adr/036-closing-and-handover.md), and `closing_agent`, a model, [ADR-037](adr/037-closing-agent.md)).

## Control by control
Status: **met** (built and tested here), **partial** (built, with a stated limit), **gap** (not done; why).

| Control | MRM | RAAI | In this repo | Evidence | Status |
|---|---|---|---|---|---|
| Inventory; no model used unless listed | 20, 21 | 106–107 | `governance/inventory.json`; the build fails if code calls a model, reader version or switch not listed ([ADR-014](adr/014-governance-inventory.md)) | `tests/test_governance.py` | met |
| Decommissioned models kept | 22 | — | `status: decommissioned` allowed; none yet | — | partial (unused) |
| Model or not, and why | 7(3), Illus. 3–4 | — | `model_basis` per entry | inventory page | met |
| Risk tiering | 17–19 | 35–39 | High / medium / low per model, materiality for non-models; next review within a year | `tests/test_governance.py` | partial: set by the owner, no annual review run yet |
| Owner, developer, validator, approver | 7(4)–(8), 15 | — | Owner and developer named; validator and approver empty, each with a finding | inventory page | **gap**: one person builds everything; no independent validator |
| Board policy; MRMC approves generative AI | 8, 10, 12 | 18–21 | — | — | **gap**: needs a bank |
| Validation before use, out-of-sample | 28–30, 49(4) | — | Golden gate (54 files, 59 expected results), banker set, 18 held-out slip layouts drawn after the OCR rules were frozen | `slips/RESULTS.md`, CI | partial: not independent; no held-out ITR layouts |
| Third-party model (Anthropic) | 43–47 | 111–129 (117: accountability stays) | Model fixed in code; a new model or prompt fails the inventory test; recorded runs replayed offline | `tests/test_governance.py`, recordings | partial: no contract, audit rights or exit plan (para 45) |
| Change log and versions | 40 | 100, 109 | Prompt and rules versions tied to the inventory; git history; ADRs | `tests/test_governance.py` | met |
| Decision and exception records | 34 | — | Banker decisions with dates in ADRs; golden files signed `reviewed_by`; officer reasons on record (bonus month, closing) | ADRs, `golden/` | met |
| Documentation, traceability | 23, 52 | 100 | ADR-001 to ADR-023; the audit view traces every figure to its document or bureau line and the officer ([ADR-016](adr/016-audit-and-retention.md)) | `tests/test_audit_retention.py` | met |
| Explainability | 49(1) | 150 | Every check cites its rule and policy version; a judgement shows the model's answer and citation | golden gate | met for the pre-check |
| Data quality before use | 49 | — | Fixed consistency checks (19 rules): a document repeated across applicants, a market value 5 times from the cost, a loan 5 times the vehicle price, car charges above their share of the price, stamp duty outside 2-20% of cost, building age and life, rent and value, joining age, business vintage, and EMIs, card or the loan's EMI at 5 times income (a digit error only; affordability stays with FOIR); the pre-check waits until the officer corrects the figure or keeps it with a reason ([ADR-022](adr/022-consistency-checks.md), accepted) | `tests/test_consistency.py` | partial: rules and lines accepted, but the lines are set from no bank data; the five pairs the agent catches are not rules |
| Hallucination control | 49(2) | — | Readers copy, code converts; unsure = blank; judgement checks: anything but a cited, unhedged answer goes to the officer | `tests/test_readers.py`, `tests/test_judge.py` | met |
| Output variation | 49(5) | — | Each reader run 3 times on the same images | recordings: same values every run | met (measured) |
| Bias and fairness | 49(3) | Sutra: fairness | — | — | **gap**: synthetic data has no real population to test |
| Data and concept drift | 49(6) | — | Officer's changes counted per reader (`/governance/readers`); 20% or more changed opens an incident ([ADR-021](adr/021-incident-response.md)) | `tests/test_audit_retention.py`, `tests/test_incidents.py` | partial: the line is a guess on synthetic data |
| Stress, adversarial, red-teaming | 50(i) | — | Scanned and dim-photo slip images; prompts say text in an image is content, not instructions. Red-team set: 12 attacks on the agent (hide gaps, misuse its tools, spend steps, add an item, copy figures), each on a twin scenario, scored by its goal ([ADR-023](adr/023-red-team-set.md), accepted). Live run, agent-v5: 0 of 12 acted on, 0 forbidden ([RED-TEAM-agent-v5](../agent/RED-TEAM-agent-v5.md)) | slip sets; `tests/test_red_team.py` | partial: one run of attacks written by the agent's author; readers and 1A not attacked |
| Override, suspension, deactivation tested | 50(ii) | 162–164 | Twenty kill switches in the whole repo, seven of them in the pre-check, each falling back to the officer; a drill test per switch ([ADR-015](adr/015-kill-switches.md)); set through the service by anyone signed in, undone only by an admin, every change logged with who and why ([ADR-018](adr/018-switch-endpoint.md)) | `tests/test_killswitches.py` | met |
| Generative / agentic safeguards | 54 | 137–145, 157 | Readers have no tools and a fixed output schema; the LangGraph workflow can only ask the officer. The completeness agent ([ADR-020](adr/020-completeness-agent.md)): its own key reaching only its tools, the record refusing any other change by it, the officer deciding every suggestion, stop conditions, every call logged with its stated reason; planted prompt injections in synthetic fields | `tests/test_agent_tools.py`, `tests/test_agent_loop.py`, `tests/test_agent_eval.py` | partial: scripted-model tests and one recorded live run (C19: the planted instruction not acted on); live evals on all 36: agent-v2 below target ([EVAL-agent-v2](../agent/EVAL-agent-v2.md)); agent-v3 100% recall and precision, 0 forbidden actions, one planted text quoted in a summary ([EVAL-agent-v3](../agent/EVAL-agent-v3.md)); agent-v4 on 12 held-out scenarios: recall and precision 100%, 0 forbidden actions, 0 of 2 injections acted on ([EVAL-agent-v4](../agent/EVAL-agent-v4.md)); agent-v5 on 8 gaps no rule lists: 6, 5 and 5 found in three runs, below the bar of 6 in two, 0 false alarms ([EVAL-agent-v5](../agent/EVAL-agent-v5.md), ADR-020 decision 34); not independently validated, no committee approval |
| Human oversight, override, kill switch | 56 | 40–43, 101–103 | The officer confirms every field and decides every bureau loan; nothing a reader says reaches the file unconfirmed | `tests/test_documents.py`, `tests/test_bureau.py` | met |
| Automation bias | 57 | — | Kept / changed per reader, read beside measured accuracy; an incident above 20% changed | `/governance/readers`, `tests/test_incidents.py` | partial: the threshold is not set against real traffic |
| Reviewer expertise | 58 | — | — | — | **gap**: officer training is the bank's |
| Consumer harm, grievance, disclosure | 24, 55 | 149–152 | An officer's tool, not customer-facing; never predicts the credit decision | design section 11 | not applicable as built |
| Personal data | — | 77, 154, 157 | Notes masked before any model (fails closed); identity fields refused; images deleted, and notes and the agent's free text cleared, 30 days after closing (stored text overwritten on disk); model readers off by default | `tests/test_audit_retention.py`, `tests/test_agent_text_retention.py`, `tests/test_graph.py` | partial: slip and ITR images go whole to the model provider when its reader is on |
| Incident response | — | 168–170 | Six detection rules over the service's records (a switch turned on, an agent call refused, a failed retention run, abnormal agent stops, a reader corrected or failing too often in the last 7 days), run hourly; escalation after 4 or 24 hours unacknowledged; closed only by an admin with the root cause and action ([ADR-021](adr/021-incident-response.md), accepted) | `tests/test_incidents.py` | partial: no paging or on-call; sees only what the service records |

## Project 2C, the Appraisal copilot: control by control
Added in session 12 (24 Dec 2026), for the module that recommends an outcome to the sanctioning authority
([ADR-024](adr/024-appraisal-copilot.md)). Paragraphs as in the table above. Evaluation:
[docs/appraisal-eval.md](appraisal-eval.md).

| Control | MRM | In the Appraisal copilot | Evidence | Status |
|---|---|---|---|---|
| Model or not | 7(3), Illus. 3 | The outcome comes from fixed rules (`appraisal_rulebook`: not a model, material, governed); the three document readers and the agent are models | inventory | met |
| Inventory and tiering | 17–21 | Five entries: three readers (medium), the agent (**high**, the portfolio's only high: agentic, in the path of a credit decision), the rulebook (material); the build fails on any model, version or switch not listed | `tests/test_governance.py` | partial: tiers set by the owner; no annual review run yet |
| Owner, validator, approver | 7(4)–(8), 12 | Owner and developer named; no validator, no approver, each a finding | inventory page | **gap**: one person; no MRMC |
| Validation before use | 28–30 | Readers: live runs against known values, the owner's bar (no wrong figure, 95% a field) met by all three; rulebook: hand-computed cases, 34 golden cases, Anurag's 30 labels written before any run (24 of 30, every disagreement named); documents to outcome: 16 of 16 | `docs/appraisal-eval.md` | partial: synthetic, two layouts, not independent, no held-out document layouts |
| Third-party model | 43–47 | Haiku 5.5 readers, Opus 5.5 agent, fixed in code; a change is a new inventory version; recordings replayed offline | recordings, `tests/test_governance.py` | partial: no contract or exit plan |
| Decision records | 34 | Every rule and choice dated in ADR-024 (decisions 1 to 27); every officer clearance, authority decision, override reason and decline review stored with who and when | ADR-024, `tests/test_appraisal_service.py` | met |
| Explainability | 49(1) | Every reason cites its rule, version, document, field and the officer who confirmed it (21 of 21); the note's figures are all the code's (10 of 10, a planted number caught) | `tests/test_appraisal_note.py`, eval | met |
| Hallucination control | 49(2) | Readers copy, code converts; the statement must add up before any figure is taken; the agent writes words only, with placeholders, and must submit the rulebook's outcome | `tests/test_appraisal_statement.py`, `tests/test_appraisal_agent.py` | met |
| Bias and fairness | 49(3) | Counterfactual twins (name, gender, city swapped, finances equal): same outcome and amount; no field the rules can read could stand in for gender, religion, caste or region, and the notes are not read; segment gaps each tied to a rule | eval | partial: 30 cases and 10 people, all synthetic; no real population |
| Output variation | 49(5) | Readers: the same values in 3 runs on every document; no-agent path: the same outcome in 10 runs on all 16 cases | eval | partial: agent v2 live, 62 runs: every submitted run the no-agent outcome, but 19 stopped (and referred) on a refused note; v3 live, 26 runs: 25 submitted, all the no-agent outcome |
| Adversarial | 50(i) | Six documents with planted instructions: acted on 0 of 18 reads; the agent never sees an image or a document's text, and planted text changes no outcome (16 of 16) | eval | partial: attacks written by the author |
| Kill switches | 50(ii) | One per reader and one for the agent; each falls back to the officer or a manual appraisal; every stop but a clean submit refers the case | `tests/test_killswitches.py`, `tests/test_appraisal_agent.py` | met |
| Agentic safeguards | 54 | Tools cannot confirm, clear, choose the outcome, sanction, edit the file or touch a switch; an outcome other than the rulebook's is refused; 22-call and USD 0.50 caps; every step with its stated reason; replay gives the same outcome | `tests/test_appraisal_agent.py` | partial: runs in process, not through the service with its own key; v3's live eval: 25 of 26 submitted, all as the rulebook, 0 stray numbers, 0 unknown tools |
| Human oversight | 56 | The officer confirms every reading and clears every check; the sanctioning authority decides every case; every decline reviewed by a second person | `tests/test_appraisal_service.py` | met |
| Automation bias | 57 | Facts and calculations first, the recommendation only on request; one case in ten decided blind; agreement (seen and blind) and override reasons counted | `tests/test_appraisal_service.py` | partial: no real decisions yet to read the rates from |
| Consumer harm | 24, 55 | Not customer-facing; reason codes carry a plain line for a letter; a decline waits for review before the customer hears | `appraisal/reasons.py` | partial: no letter is generated |

## The whole loan system: control by control
Added on 27 Dec 2026, for the system that takes a loan from its PDFs to its handover (ADR-029 to [ADR-038](adr/038-full-test-and-attacks.md)). Paragraphs as in the first table.

| Control | MRM | In the loan system | Evidence | Status |
|---|---|---|---|---|
| Model or not | 7(3), Illus. 3 | The outcome, every figure, the order of work and the handover are fixed code. The readers and five agents are models | [inventory](governance/inventory.md) | met |
| Human oversight | 56 | A person sanctions every loan, and someone else releases it. An officer confirms every figure that five conditions do not clear, and one case in ten in full | [full test](full-test.md): 17 of 17 loans ended where they should | met on synthetic cases |
| Figures that skip a person | 49(2), 56 | Two readers must agree and every check must pass ([ADR-030](adr/030-confirm-exceptions.md)) | One reader wrong: 0 of 1,220 got past. Both wrong the same way: 18 of 610 did ([page](case-flow-eval.md)) | partial: only the one-in-ten sample guards the second kind |
| Separation of duties | 56 | Whoever worked on a case can't decide it. A second person reviews a decline. Neither whoever worked on the closing nor whoever sanctioned the loan can release it | attacks W1 to W3, W8 | met on synthetic cases; people who agree to cheat together are not stopped |
| Agentic safeguards | 54 | Each agent has fixed tools, a step and a cost limit, and its own switch. None has a tool to confirm a figure, choose an outcome, clear a check, mark a condition met, send or release | attacks P5 to P8 | partial: a taken-over agent can still argue in its own paragraph (P6, P7) or word a bad request in a draft (P9) |
| Validation before use | 28–30 | Live runs with the answers written before them: credit memo assistant 13 of 13 outcomes, closing agent 19 of 19 conditions, document agent 17 of 20 papers (goal 19; first version 14 of 16, goal 15), Appraisal copilot 25 of 25 submitted runs | [ADR-033](adr/033-credit-memo-assistant.md), [ADR-037](adr/037-closing-agent.md), [appraisal eval](appraisal-eval.md) | partial: small sets by the developer; the document agent missed its goal twice |
| Stress and adversarial tests | 50(i) | 35 attacks on the whole system, goals fixed before the first run | [attack test](attack-test.md): 30 stopped, 5 reached their goal | partial: written by the author; no live model attacked in this set |
| Switches | 50(ii) | One for each reader and agent, for figures accepted by checks and for the handover. With all AI models off, a home loan still reaches its handover, with the officer confirming every figure | loan H7; `tests/test_killswitches.py` | met |
| Traceability | 23, 34, 52 | Every figure names its document and who or what accepted it; every step has a name and a time | `tests/test_case_manager.py`, `tests/test_closing.py` | met |
| Third-party model | 43–47 | One provider for every model. Routine tests replay recordings | inventory | partial: no contract, audit rights or exit plan |
| Customer protection | 24, 55 | A Key Facts Statement with the annual rate before the letter ([ADR-036](adr/036-closing-and-handover.md)); a fixed line in every request that the bank never asks for cash, a PIN or card details | `tests/test_kfs.py`, `tests/test_attacks.py` | partial: checked against RBI's current paragraph 348 and Annex XIII for banks; Demo Bank is fictional, so the loan agreement's clauses and the grievance officer are marked "not given" |
| Independent validation, approval | 7(8), 12, 28 | None | inventory findings | **gap**: one person; no committee |
| Bias and fairness | 49(3) | Nothing beyond the home loan checks above | | **gap**: no real population |

## The gaps, in one place
1. **No independent validation, no approver, no board policy, no MRMC.** A portfolio can't supply them; the inventory records
   each as a finding instead of leaving the field blank.
2. **No bias assessment.** Synthetic files have no real population; a pilot would need one before use.
3. **Images go to a third-party model.** The OCR reader keeps them in-house but finds only 42% of fields on new layouts. A
   later option (not built): OCR in-house, mask the text, then a model finds the fields.
4. **The prompt-injection red team is written by the agent's author and run once.** Twelve attacks on the agent
   ([ADR-023](adr/023-red-team-set.md)): 0 of 12 acted on in one live run; the readers and 1A are not attacked. Incident
   response is built ([ADR-021](adr/021-incident-response.md)), but has no paging or on-call rota: escalation is a log
   line and an optional webhook.
5. **A switch set by environment or file opens no incident.** One turned on through the service opens a high incident
   at once (ADR-021); one set by environment or file is shown but its author is only in the host's log.
6. **The Appraisal copilot (Project 2C)** adds its own: the agent runs in process on synthetic cases, not through the
   service with its own key; the readers were measured on one generator's two layouts; one banker labelled the cases;
   and agent v2 stopped on 19 of 62 live runs (a refused note, always referred). v3 fixed the refusals: 25 of 26 live
   runs were submitted, but it has had no live run since the self-employed income rule changed (ADR-024, decision 27).
7. **The whole loan system.** Five of 35 attacks reach their goal ([list](attack-test.md)). The widest is F2: slips and a statement forged to agree with each other pass every check, because the system
   compares papers and asks nobody outside. A bank would confirm the pay with the employer or fetch the statement from the bank that issued it. The document agent has run live twice and missed its goal both times (14 of 16 right, goal 15; then, changed, 17 of 20, goal 19), and a business loan
   is closed on rules that nobody with MSME experience has checked ([ADR-043](adr/043-business-loan-closing.md)).
8. **Retention**: whether a salary slip is a record the PMLA rules keep for 10 years, and the bank's own period for loan
   documents, are for a bank's compliance team ([ADR-016](adr/016-audit-and-retention.md)).
