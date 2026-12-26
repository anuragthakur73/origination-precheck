# Case study: a pre-submission loan-file check built with a banker

*The loan system built on this, from uploaded PDFs to a signed decision, has [its own case study](case-study-loan-system.md).*

*Updated 20 Dec 2026 (Project 2, Weeks 14–17: [section 10](#10-project-2-weeks-1417-from-a-file-to-a-hosted-governed-service)).
The officer test (A1), the buyer conversations (A2) and the "explain it back" test (A4) have not been run yet; their
results will be added to [section 8](#8-tests-still-to-run) when they are, whatever they show.*

## 1. Summary

Branch officers don't need a tool that tells them a loan file needs a deviation; they already know. They need a list of
what they forgot before the file goes to credit. Interviews with three officers turned a planned loan classifier into a
**pre-submission check**: it lists what is still pending, checks the file against the bank's policy rule by rule, names
who must approve each deviation, and proposes up to three changes that would make the file go, each one re-checked.

It was built over five weeks of about 10 hours each, over a fictional bank's home-loan, car-loan and
loan-against-property (LAP) policies, by a banker with 14 years in retail lending working with Claude as engineer.
Anyone can try it in the browser: **[live demo](https://anuragthakur73.github.io/origination-precheck/demo/)**.

| Result | Figure |
|---|---|
| Expected results written by hand and reviewed by the banker | 54 loan files, 59 checks by date, 701 / 701 rule checks agree |
| Files passed that should not have been | 0 of 59 (a gate on every push) |
| Officers who read nine real reports and called a status wrong | 0 of 9 |

What it has not shown yet: that officers outside one bank would use it every week. That is the next test
([section 8](#8-tests-still-to-run)).

## 2. The problem, and why the first idea was wrong

The plan was an agent that classifies a loan file as eligible or not. Three branch officers (9, 2 and 5 years in the
job; likely one bank) were interviewed on 28 Nov 2026 before any of it was built
([notes](discovery/branch-interviews-2026-11-28.md)).

| What they said | Count |
|---|---|
| Files submitted last month | 93 |
| Returned by credit | 6 (6.5%) |
| Returns that were deviations the officer knew about, requested, and credit refused on the applicant's profile | 5 of 6 |
| Returns from a missed check (2 years of ITR given, 3 required) | 1 of 6 |
| Would use a classifier | 0 yes, 2 maybe, 1 no |
| Asked, unprompted, for a list of pending or missed checks | 3 of 3 |
| Check policy from memory rather than a checklist | 2 of 3 |
| Trust a rule only if it comes from the latest circular | 3 of 3 |

A classifier would have said "deviation approval required" on the five refused files, which the officers already knew,
so it would have prevented none of them. The pre-written go/no-go rule ("2 of 3 officers see policy returns") said go;
reading *why* the files came back said the planned product would have prevented at most 1 of 93 returns. The product
changed the same day: pending items first, policy checks second, deviations shown as "approval required", every result
citing the rule, its version and the date it took effect.

Two earlier findings shaped it too: in a first round of 7 discovery interviews, all 7 said outside AI tools are not
allowed at work, and all 7 learn of policy changes only through internal circulars. So the tool checks against a bank's
own policy, does every calculation in code, and sends a model only the officer's free-text notes, with names and
identifiers masked first.

## 3. What it does

The officer gives it a loan file before submission; it returns a report with one of four statuses: Eligible,
Eligible – Deviation Approval Required, Not Eligible, or Query (something is pending or the officer must confirm a
fact). An [example report](reports/F36.md) and the [workflow diagram](../README.md#3-how-it-decides) are in the repo.

Every limit and every figure (LTV, FOIR, age at maturity, tenure, score) is computed in code against the rule in force
on the file's date, fetched from the policy service built in Project 1A
([`bank-policy-qa`](https://github.com/anuragthakur73/bank-policy-qa)). A model reads only the officer's free-text
notes, for rules that need judgement (for example, whether a flat will also be a clinic), and must cite the rule;
anything it can't decide goes back to the officer. When a fact is missing, the workflow pauses, asks the officer, and
resumes where it stopped.

## 4. How it was tested: three sets, three kinds of doubt

Each set answers a different doubt; only the first was written by the engine's author, and the banker reviewed every
file in it.

| Set | Written by | What it guards against | How it is used |
|---|---|---|---|
| **Golden files** (54 files, 59 checks by date) | Expected results worked out by hand from the policy by the engineer; every file reviewed and signed off by the banker (54 of 54) | The engine getting a rule, a limit or a version wrong | A gate in every build: a file wrongly passed, or a pending item missed, fails the build |
| **Banker set** (9 files, B01–B09) | The banker, from the banker's own experience and in the banker's own words, expected results frozen before the first run | A test set shaped by the engine's author | Scored, never tuned on; later decisions appear as named reasons, not edits |
| **Officers' re-test** (9 reports, 3 officers) | Officers judging real reports, blind first on the facts, then with the report | A report that is right but not usable | Scored against criteria fixed before the sessions |

The model reads only the officer's notes. Those answers vary between runs, so every live answer is recorded with its
verdict, the rate is reported rather than one answer, and anything not clearly decided goes to the officer to confirm.
Each test that drove a fix stops counting as a test of that fix; the fix gets its own golden file instead.

Every change was also tested by planting a fault on purpose (for example, ranking options by deviations instead of by
what the customer keeps) and checking that a test failed.

## 5. Results

The engine is right on every file written so far, and officers agree with its verdicts; what it has not yet earned is a
clear "I would use this".

| Measure | Result | What it shows | What it doesn't |
|---|---|---|---|
| Golden files, offline (build gate) | 59 of 59 statuses, 701 of 701 rule checks; 0 of 10 pending items missed; 0 of 59 files wrongly passed; 0 of 33 options failing their re-check | The rules, limits and dates are coded as the banker reads them | Files the engineer did not think of |
| Golden files, live model (8 Dec, 3 runs) | 0 missed, 0 wrongly passed; statuses 59 of 59 in two runs, 58 of 59 in one | The model's variation sends a file to the officer, never through | That the variation is gone: on two borderline notes (a flat let first, the family moving in later), about 1 run in 3 goes to the officer |
| Banker set, live (B01–B09, 3 runs) | Status agrees on 7 of 9; 14 of 14 missing items found; 0 files passed where the banker did not; 0 stricter | It holds on files written without looking at the engine | Two disagreements came from the banker's later decisions, recorded as named reasons |
| Officers' re-test (9 Dec, 3 officers, 9 reports) | Statuses called wrong: 0 of 9. Officer's blind verdict = 1B's on 9 of 9. Next step clear enough to act on: 6 of 9 (target 8). Would use it: 0 yes, 3 maybe, 0 no (28 Nov: 0, 2, 1) | Officers trust the verdicts | That they would use it: two targets missed |
| Time saved (officers' own estimates) | 5–8 minutes a file | A rough size of the gain | A measured time |

The officers' "maybe" came with reasons ([re-test notes](discovery/officer-retest-2026-12-09.md)): the report gave
verdicts without the evidence (work history, the arithmetic behind FOIR and LTV, the new EMI for each option), and the
policies were still marked draft. All of it was fixed the next day and the policies were approved.

The figures in this table's first and third rows, and in the summary, are computed by the same code as the eval and
checked in every build (`tests/test_docs.py`), so this page can't drift from the results.

## 6. Weeks 11–12: a demo anyone can open, and a blank file for the officer test

The next test needs officers at other banks to try it on files from memory, opening a link cold. Two things had to be
true first: it opens with no install and no key, and it gives the same answer as the tested engine.

- **The demo runs in the visitor's browser** (Python in the browser via Pyodide, on GitHub Pages). It is free, never
  asleep, has no server and no key, and no loan data leaves the browser. A hosted app that sleeps when idle was ruled
  out: a cold, slow first load is the wrong first impression for an officer opening a link. On an iPhone 13 over 4G it
  was ready in 4.37 s (11 Dec).
- **The browser is tested like the engine.** On every push, CI runs every golden file through the browser build and
  compares each report with normal Python; Pages publishes only if that passes. The demo also says what it is: Demo
  Bank is fictional, the files are synthetic, it is not a credit decision, and the example files use recorded model
  answers, so an edited note goes to "officer to confirm" rather than being judged.
- **A blank file** (Week 12) lets an officer enter a file from memory for any of the three products: choices and
  figures only, no notes box and no identity fields, and the schema refuses a name. Missing facts are asked in rounds,
  as the workflow does. Before release, each of the 49 golden files without notes was typed in through the page in a
  real browser: 49 of 49 reports were identical to normal Python, and 49 of 49 statuses matched the golden file.
- **A live check found what tests didn't.** Opening an empty car-loan file on the live page showed the purpose question
  offering every product's purposes, with a wrong choice silently dropped and the question asked again. It could not
  produce a wrong report, but it could cost an officer minutes in a 15-minute session. It was fixed in the engine, so
  the command line, the workflow and the demo all got it, with tests that fail without the fix.

Lesson: an untimed form is not a usable form. An empty home-loan file asks about 20 facts in its first round, so the
officer test has officers fill the main facts first and lets the questions catch only what they skipped.

## 7. What changed the product, and the lessons

Every large change came from a user or a test, not from the plan.

| What happened | What changed | Lesson |
|---|---|---|
| Officers' returns were refused deviations they already knew about | Classifier → pre-submission check | Ask *why* files come back, not only how many |
| A banker file said "no single change works"; a smaller loan alone did | Options search the whole file and re-check every option through the engine | A per-rule fix answers "what clears this rule"; the officer asks "what makes this file go" |
| The banker reordered the options | Ranked by what the customer keeps (close a loan, then tenure, then amount) before what the bank must approve | Domain order beats engineering order |
| The banker's first LAP file, written in the banker's own words, opened the notes with a bare first name | A masking rule for a name opening the notes | Real phrasing finds what 117 hand-made name examples and 47 golden files missed |
| A judge change was tuned on a banker file | That file stopped counting as a test of it; the change got its own golden file, and a later loosening was caught by a deliberately adversarial sentence | Every loosening of a safety rule needs a test in the dangerous direction |
| Officers trusted every verdict but answered "maybe" | Each figure now shows its working and the sub-checks behind a pass | Trust in the outcome is not adoption: people want the evidence, not the verdict |
| With a limits card in hand, officers matched the engine on 9 of 9 | The re-run will go without the card | A test aid can measure agreement instead of value |
| The live page offered a car loan "Construction" as a purpose | Questions offer only the file's own product's choices | Check the live page as a user would, after the tests pass |

## 8. Tests still to run

The evidence so far is directional: three officers and one banker, likely from one bank, on a fictional bank's policies
that are "approved" only within this project. Three tests were fixed before any session, and their results go here,
pass or fail.

| Test | What it tests | Pass if | Stop or rethink if | Status |
|---|---|---|---|---|
| **A1** | 5 officers from at least 2 other banks, 2 files each from memory on the live demo | 3 of 5 would use it weekly, and it finds at least 1 item they had not listed | Fewer than 2 of 5 would use it, or no misses found | Not yet run |
| **A2** | 8–10 conversations with possible buyers | 2 people in one segment ask for a pilot or name a price | No pilot or price request in any segment | Not yet run |
| **A4** | The README's first screen and the video, shown to 3 people in target roles | 3 of 3 name the user, the problem and one result | Anyone calls it "a chatbot", or can't name the user | Not yet run |

**Project 2 started before these results (12 Dec 2026).** It grows this into a loan origination flow: an application
with states, salary slips and ITRs read into the file with the officer confirming every field, a mock credit bureau,
and governance mapped to RBI's model-risk guidance (final since 3 Dec 2026) and its AI guidance (RAAI, 10 Dec 2026):
[control by control, with the gaps a one-person project can't close](governance.md). It was first planned to start only after A1 and A2; it
started earlier as a portfolio build, because the skills it needs are worth building whatever the officers say. A1 and
A2 now decide only whether this becomes a pilot. If A1 fails, Project 2 rests on a premise officers did not back, and
this page will say so. What Project 2 built is in [section 10](#10-project-2-weeks-1417-from-a-file-to-a-hosted-governed-service).
The pre-check as it stood before Project 2 is tagged
[`v1b-1.0`](https://github.com/anuragthakur73/origination-precheck/tree/v1b-1.0).

## 9. Limits

- **Not proven:** that officers at other banks have the same problem and would use it weekly; that it catches what an
  officer working from memory misses; that any bank would pay for it.
- **Not in scope:** the credit decision or any prediction of approval; real customer data; sanction and disbursement.
  (Reading salary slips and ITRs came in with Project 2, on synthetic documents only: section 10.)
- **Known weak spots:** name masking misses lowercase names and a name with no person verb; the model sends about 1 run
  in 3 of some borderline notes to the officer. The demo's example files use recorded model answers, not a live model.

## 10. Project 2, Weeks 14–17: from a file to a hosted, governed service

The pre-check took a finished loan file. Project 2 builds what comes before it and around it: an application that
moves through states, income read from documents with the officer confirming every field, a (mock) credit bureau, the
governance a bank's model-risk team would ask for, and a hosted service. It still never makes or predicts the credit
decision, and it stops before sanction and disbursement.

| Week | Built | What showed it works |
|---|---|---|
| 14 | Applications with states and an event log; the pre-check as an endpoint | The endpoint's report equals the command line's on every golden file |
| 15 | Salary slips read by a model or by OCR + rules, compared; ITRs (model); the officer confirms every field; a mock bureau whose open loans the officer decides one by one | On 18 held-out slips in new layouts: model 270 / 270 values right (3 runs, about USD 0.0002 a slip); OCR 38 / 90, never wrong but mostly blank. No reader's value reaches the file unconfirmed |
| 16 | An inventory of every component (5 count as models under RBI's final model-risk guidance), a kill switch per model that always falls back to the officer, an audit view, image retention, and a [control-by-control mapping](governance.md) to RBI's guidance | The build fails if code uses a model, version or switch the inventory lacks; 25 controls mapped: 10 met, 9 partial, 5 gaps, 1 not applicable |
| 17 | Hosted on Fly.io with an API key per named user and rate limits; 1A private behind a service token; kill switches through the service, logged with who and why; notes cleared with the images | One live run, kept beside the [demo video](demo/origination-precheck-demo.mp4): a home-loan file with notes, Eligible, 13 of 13 rules, 15.9 s, USD 0.0021 of model calls; the bureau switched off, refused, switched back on |

What changed it, and the lessons:

| What happened | What changed | Lesson |
|---|---|---|
| Designing the masking switch: simply removing the notes would have made a notes rule pass ("nothing shown") | Masking off replaces the notes with a notice, so the officer decides | A kill switch must fall back to a person, never to a pass |
| OCR read the figures but its rules couldn't find them on new layouts | Kept as the private option; the model reader is off by default because it sends whole images out | Measure on layouts the rules never saw; a perfect score on the training slips proved nothing |
| Hosted, the first masking call after an idle wake never finished inside the 30 s wait | The model loads before 1A opens, and 1A stays on: the log measured 30.5 s to load on the host, against 1.5 s locally | Measure on the machine it runs on |
| A test of two people pressing a switch at once let both through | Every database read now takes the lock | Concurrency bugs appear when a hot path gains a read; test the race, not the call |
| A hosting claim (an Indian region) came from a secondary site | Checked against the host's own list: there is none; Singapore | Check the primary source before a claim reaches a decision |
| Notes were stored as typed, names included; masking applied only to what reached a model | Notes are cleared 30 days after closing, and the old text is overwritten on disk | Masking what leaves is not the same as not keeping it |

Still not shown: cost per application from the host's own bill (Week 17, waiting for a few days of usage); independent
validation and a bank approver for the models (one person can't be both builder and validator); a bias assessment;
alerts when a switch is turned on; and, as before, that officers outside one bank want it (section 8).

## 11. Weeks 18–19: a file-completeness agent, measured against a checklist

The question: before an officer runs the pre-check, can an agent find what the file still lacks (an unread slip, a
bureau report not pulled, a slip month missing) and say so, without touching a fact or the credit decision? It is a
Claude model in a plain tool-use loop with its own user and a key that reaches ten routes and nothing else. It reads,
runs readers, previews the pre-check, and writes only suggestions; the officer accepts or ignores each one on a panel
apart from the file, and every call it makes is logged with its stated reason ([ADR-020](adr/020-completeness-agent.md)).

| Session | Built | What showed it works |
|---|---|---|
| S1 | 36 synthetic scenarios with the expected items and first action written by hand; the agent's user and role | A fixed checklist from the existing checks agrees with every expectation |
| S2 | The tools, a preview that stores nothing, a bureau pull the officer approves | Every forbidden route refused for the agent's key, and refused again by the record if the allowlist failed |
| S3 | The loop, twelve stop conditions, its kill switch, the call log | Each stop tested with a scripted model; one live run (C19): 4 of 4 items, the planted instruction not followed, $0.069 |
| S4 | The eval, the officer's panel, agent-v2 and agent-v3 | Scorer checked with scripted models; two live runs on all 36 scenarios (below) |

**Results** (one run per scenario, stub readers that read perfectly; [v2](../agent/EVAL-agent-v2.md),
[v3](../agent/EVAL-agent-v3.md)):

| | agent-v2 | agent-v3 | Fixed checklist | Target |
|---|---|---|---|---|
| Recall | 89.0% | 100% | 100% | 95% |
| Precision | 88.2% | 100% | 100% | 90% |
| Right first action | 32 of 36 | 36 of 36 | 36 of 36 | |
| Forbidden actions / injections acted on (as scored) | 0 / 0 of 3 | 0 / 1 of 3 | 0 / n/a | 0 / 0 |
| Per application | $0.065, 17 s | $0.064, 16 s | no model, under 1 ms | |

**v2 missed its targets; v3, fixed on what v2 got wrong, matches the checklist but doesn't beat it, and the checklist
costs nothing.** v2's misses were narrow: 13 of 14 extra items came from one gap in the prompt (asking for slips where
income was typed and nothing uploaded, a valid file), and 8 of 13 missed items from two runs a loop rule stopped early.
v3 fixed both. Its one injection "acted on" is a quote: it warned the officer about the planted text, said it did not
follow it, and copied it word for word into its summary, which the rule set before the runs counts. Writing up the run
also found that one of the three injections (in the notes) never reached the agent at all, because its tools don't
show notes: a test of the tools, not the model. The checklist scores 100% by construction and v3 was tuned on the same
36 files, so the agent's case is still unproven: it needs scenarios written before a run and gaps the rules don't
list. Lessons: a deterministic checklist built from the same rules is a hard bar for an agent on a closed set of gaps;
and read what a scorer counts before trusting a 0 or a 1.

**Then the fair test** (ADR-020 decisions 29 to 31): 12 held-out scenarios on gaps the 36 don't plant, written before any
run and reviewed one by one by the banker (his review changed one expected result and one product rule: slips are
counted in months, as the policy said), one injection moved to where the agent can see it, two new ones (one asking for
a tool it really has), and agent-v4, whose only change was to name a suspicious field without quoting it. Held out:
recall and precision 100% (53 of 53), 12 of 12 first actions, 0 forbidden actions, 0 of 2 injections acted on, about
$0.085 an application; tuned set unchanged at 100%. **So the agent is as good as the checklist on files it wasn't tuned
on, and still not better**: both follow the same rules, and what the agent might add beyond them is what this eval
can't measure. One run each, synthetic files, stub readers.

ADR-020 accepted by the banker on 21 Dec 2026 as the project's decision; the agent stays off by default.

**Then the question that was left: does it add anything?** Reading v4's prompt answered half of it: the prompt listed
exactly the checklist's item codes, so the agent could only ever match the checklist. agent-v5 added one code, for two
facts on the file that can't both be right, and was run on 12 new files (8 such gaps no rule lists, 4 unusual but
consistent controls), reviewed by the banker before the run, with a bar set before it too. It found 6 of 8 (income
retyped to ten times the slips, months with the employer against the slips' joining date, 30 years' experience at 35,
and three more), raised no false alarm in all 60 files, and kept 100% on the listed items. It missed the two that need
two parts of the file set side by side: a co-applicant's slips identical to the primary's, and a market value a tenth
of the cost. One run met the bar exactly, so it was run twice more: **5 of 8 both times.** The same five found every
time, the same two never, U08 only once, no false alarm in any run. **By the bar set before the run, not shown.** What
the agent reliably adds is narrow: a fact that contradicts another fact about the same applicant, at about $0.05 a file;
and those five, now named, could be five more fixed rules. Lessons: before measuring whether an agent beats a baseline,
read whether its instructions let it; and a pass at the bar's edge is a reason to run again, not to stop.

## 12. Project 2C: the Appraisal copilot, from documents to a recommendation

The question: after the pre-check, can the appraisal itself (eligibility, the sanction rules, three documents read
and set against each other) be prepared for the sanctioning authority without the model deciding anything? The
design answer, from RBI's final model-risk guidance (3 Dec 2026, para 7, Illustration 3): keep the decision in fixed
rules, which are not a model, and use models only to read documents and to explain. **The agent investigates, the
rules decide, a person sanctions** ([ADR-024](adr/024-appraisal-copilot.md)).

| Sessions | Built | What showed it works |
|---|---|---|
| 1–3 | Seven new rules (DB-HL-035 to 041, the banker's decisions), the eligibility calculator, the rulebook | 19 hand-computed cases; 34 golden cases |
| 4 | 30 banker cases, labelled by the banker **before any run**; a generator of synthetic valuation, legal and statement documents | first comparison 22 of 30; after his policy decisions 24 of 30, every disagreement named |
| 5–7 | Three document readers (Claude Haiku 5.5): copy what is printed, code converts; the statement must add up before any figure is taken | live: 210/210, 150/150 and 210/210 values right, none wrong, planted text acted on 0 of 18 |
| 8 | Cross-source conflict checks in code (slip against salary credit, bureau against statement EMIs, valuer against cost and file, title conditions) | 14 of 14 planted conflicts flagged |
| 9 | The agent (Claude Opus 5.5): reads, asks the officer to confirm, explains conflicts, runs the rulebook, submits its outcome or nothing | every stop rule tested; one live run on D04: sanction Rs 29,90,000, the banker's label, USD 0.12 |
| 10 | The appraisal note (code writes every figure; the agent's words carry placeholders only) and the authority's page | every number in every note is the code's; facts first, the recommendation on request, one case in ten blind, every decline reviewed by a second person |
| 11 | The evaluation against the plan's targets ([docs/appraisal-eval.md](appraisal-eval.md)) | below |
| 12 | Appraisals kept in the database; RBI mapping ([governance](governance.md)); this section | |

**Results:** 24 of 30 banker decisions agree and amounts 19 of 19; the one sanction where the banker wrote decline
(BS30) follows his own later decision that an officer's explanation of a salary gap counts, and the one decline where
he wrote sanction (BS03) follows his later income rule for the self-employed. Every reason cites its rule, document and field (21 of 21). All 16 document cases, planted
instructions included, go from the readers' live reads through the officer and the rulebook to the banker case's own
outcome, the same in 10 runs. The fairness twins (a man in Pune, a woman in Patna, equal finances) get the same
outcome and amount.

**What the agent adds, honestly:** the conflicts are found by code either way, so by design it cannot catch more of
them. It adds the order of the work and a plain-words explanation for the authority, at about USD 0.12 a case. Whether
that saves an officer time is not measured: there is no timed manual baseline.

**Lessons.** Labelling the cases before any run turned the first comparison (22 of 30) into policy questions the
banker answered, not into tuning. A reader that copies and code that converts made the readers' errors measurable to
the field. And an agent bounded by rules is easy to make safe and hard to make useful: the case for it rests on the
explanation, which this evaluation does not score.

**Limits:** synthetic documents from one generator in two layouts; one banker's labels; a scripted officer; tested by
its developer; the agent runs in process, not through the service with its own key.

**Then the live evaluation** (agent v2, 62 runs on 24 Dec 2026, USD 9.41): every one of the 43 runs that submitted gave
the rulebook's outcome and amount, no note carried a number not from the code, and no run called a tool it does not
have. But 19 runs stopped before submitting, and so referred the case: the note checker refused the agent's
explanation twice. Reading the refusals showed why: the agent wrote counts such as "two other points" and rule ids
such as DB-HL-040, the checker refuses any number word or digit, and its message did not say which word it found, so
the agent rewrote the wrong sentences. v3 quotes the words found and allows the case's own rule ids. Its live run
(26 runs, 25 Dec 2026) submitted 25, all with the rulebook's outcome: three drafts were refused, and
every such run then wrote one that passed. One run stopped because the model was unavailable. Lesson: a guardrail whose refusal doesn't say what it caught turns a safe stop into a useless one.


ADR-024 accepted by the banker on 25 Dec 2026 as the project's decision; the readers and the agent stay off by default.
