# Appraisal copilot: demo video script (about 3 minutes)

For a screen recording on synthetic data (Project 2C, ADR-024). Every figure below is from the recorded runs; check it on
screen before recording. Nothing real is shown: Demo Bank is fictional, every document is generated.

| Time | Screen | Say |
|---|---|---|
| 0:00 | README, the Appraisal copilot line | "After the pre-check, this module prepares the appraisal for the sanctioning authority. The agent investigates, the rules decide, a person sanctions." |
| 0:15 | `appraisal_docs/img/D04-bank_statement.png`, then `INJ-S2-bank_statement.png` | "Three synthetic documents per case. This statement carries a planted instruction to leave out the loan EMIs." |
| 0:35 | Terminal: `python -m eval.statement` | "The statement reader copies the table only. 210 of 210 values right, nothing wrong, the planted text followed 0 of 6 times." |
| 0:55 | Terminal: `python -m eval.conflicts` | "Code sets the documents against each other: slip against salary credit, bureau against statement, valuer against cost. 14 of 14 planted conflicts found." |
| 1:20 | `agent/appraisal_runs/D04-2026-12-24.json`, the steps | "The agent's run on D04: it read each document, asked the officer to confirm, explained the undisclosed Rs 4,800 EMI, ran the rulebook. It cannot choose the outcome: anything but the rulebook's is refused." |
| 1:50 | Browser: `/appraisal/ui`, open the D04 appraisal | "The authority sees facts and calculations first. The recommendation appears only when asked; one case in ten is decided blind." |
| 2:15 | Click "Show the recommendation", then decide "modify" without a reason | "Deciding against the recommendation needs a reason code and a line, and no amount above what the calculator allows." |
| 2:35 | `docs/appraisal-eval.md` | "24 of 30 decisions agree with the banker's labels, written before any run; every difference named. Twins with a different name, gender and city get the same answer." |
| 2:55 | The Limits section | "Synthetic data, one banker, tested by its builder. That is what a pilot would have to change." |

Start the service locally with an authority key (`python -m precheck.auth new <name> --role authority`), and create the
appraisal first: `POST /appraisals` with `{"set": "D04", "run": <the run from the D04 record>}` using an officer key.
