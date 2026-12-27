# From uploaded PDFs to a loan ready to pay out

*27 Dec 2026. How the pre-check this grew from was built with branch officers: [the first case study](case-study.md).*

This system takes a loan from uploaded PDFs to a decision signed by a person, and a home loan on to its payout. On two test cases, the officer
confirmed 12 of 32 figures and 10 of 60, where before they confirmed every one. AI agents help with the papers and the wording, fixed code
works out every figure, and a person sanctions every loan.

It was built by a banker with 14 years in retail lending, working with Claude as engineer. The bank, the customers and every document are made up.

| Result | Figure |
|---|---|
| Figures from new document layouts, two readers together | 315 of 315 and 750 of 750 right |
| Mistakes by one reader that got past the checks | 0 of 1,220 |
| The same mistake by both readers that got past | 18 of 610 |
| Live runs of the credit memo assistant with the expected outcome | 13 of 13 |
| Conditions the closing agent handled right in its one live run | 19 of 19 |
| Whole loans that ended where they should | 14 of 14 |
| Attacks stopped | 30 of 35 |

## The problem

Much of a loan file is copying: figures from salary slips, bank statements, tax returns and balance sheets into a form. An officer who
confirms every field mostly agrees with figures that were right. That time is better spent on the few that are wrong, missing or in conflict.

The risk in automating this is a wrong income figure reaching a credit decision with nobody having looked at it. So the question was not
whether AI can read a PDF. It was when a figure may skip a person.

## How a case moves

```mermaid
flowchart LR
  U[Officer uploads PDFs] --> T[Read by fixed rules]
  U --> M[Read by an AI model]
  T --> A{All five<br>conditions hold?}
  M --> A
  A -- yes --> K[Accepted by checks]
  A -- no --> O[Officer confirms]
  K --> C[Code compares<br>the documents]
  O --> C
  C -- conflict --> O
  C --> R[Code applies<br>the bank's policy]
  R --> S[A person decides]
  S -- home loan --> L[Key facts, letter,<br>conditions]
  L --> H[Another person<br>releases it]
```

1. **Upload.** The officer uploads the PDFs, up to ten files together. Code sorts the pages into documents.
2. **Read twice.** Fixed rules read the PDF's own text, and an AI model reads the page. Neither sees the other's answer.
3. **Accept or ask.** A figure is accepted only if five conditions hold. Everything else goes to the officer, with the reason.
4. **Compare.** Code sets the documents against each other, such as the salary slip against the bank credit.
5. **Recommend.** Code works out the ratios and applies the bank's policy. An agent explains the result in words but can't change it.
6. **Decide.** The sanctioning authority sees the facts first and the recommendation only on request. One case in ten is decided without
   showing it. A second person reviews every decline.
7. **Close.** For a sanctioned home loan, code writes the Key Facts Statement with the annual rate, then the letter, and lists the conditions. The
   payout stays shut until each one is met and a person who neither worked on it nor sanctioned the loan releases it. No money moves: the payout is a mock record.

## When a figure may skip the officer

All five must be true:

1. The two readers together met the accuracy bar (no wrong figure, at least 95% right) on layouts new to them.
2. The two readings are the same.
3. The document's totals and every cross-check that involves it pass.
4. The figure is not within 5% of changing the result under any policy limit.
5. The case is not in the one-in-ten sample that an officer checks in full.

A scanned page has only one reading, so it always goes to the officer. If any reader or agent is switched off, the officer confirms
everything. The design is in [ADR-030](adr/030-confirm-exceptions.md) and [ADR-034](adr/034-case-manager.md).

## What the agents may do

| Agent | What it decides | What it can't do |
|---|---|---|
| Completeness | For home loans, which facts on a finished file can't both be right. The fixed checks find what is missing | Change the file |
| Appraisal copilot (home loans) | Which document to read next, how to explain a conflict | Choose the outcome or clear a conflict |
| Credit memo assistant (business loans) | Which heading an unusual account line belongs under | Write a figure, a ratio or the outcome |
| Document agent | What an unknown paper is, whether to read a failed one again | See a figure or a page |
| Closing agent (home loans) | Which paper seems to answer a condition, how to ask for one that is missing | Mark a condition met, send a letter or release a loan |

Each has its own off switch, step limit and cost limit. If one stops, the case goes to a person. The order of work is fixed code, not a
sixth agent, so every handover can be traced.

This follows RBI's [model risk guidance of 3 December 2026](https://rbi.org.in/scripts/bs_viewcontent.aspx?Id=5240). It says a loan
eligibility tool that only applies fixed criteria is not a model, and it asks for strong human oversight of AI models. Keeping the decision
in fixed rules is this project's reading of it.

## Results

| Test | Result |
|---|---|
| Home loan, upload to decision | 20 of 32 figures accepted by checks, 12 by the officer |
| Business loan, upload to decision | 50 of 60 accepted by checks, 10 by the officer |
| Reading slips, statements and tax returns | 315 of 315 with both readers, including 30 from scans that only the model reads. The model alone got 309, with 6 blank and none wrong |
| Reading accounts and GST and Udyam certificates | 750 of 750. How pages are sorted had been corrected on this set before the run |
| Mismatches planted between business documents | 23 of 23 sent the case to a person, and none of 4 clean files was sent |
| Whole loans through the service, 10 home and 7 business | 17 of 17 ended where they should |
| Closing agent, one live run on ten invented cases | 19 of 19 conditions right, no paper wrongly matched |
| Document agent, one live run on 14 invented cases | 14 of 16 papers right, no paper given a wrong kind; the goal was 15 |
| Document agent, changed, one live run on 17 new invented cases | 17 of 20 papers right, no wrong kind, no needless request for a new copy; the goal was 19 |
| Attacks: planted instructions, forged papers, skipped steps, wrong people | 30 of 35 stopped |
| Home loan decisions against the banker's own | 24 of 30 agree |
| Business loan decisions against an outside reviewer's | 27 of 30 agree |

- **The home loan cases** were labelled by the banker before any run. The first comparison was 22 of 30. It rose to 24 after the banker
  settled the policy questions it raised.
- **The business loan cases** were reviewed by an outside practitioner with 1 year in MSME lending, who had the rulebook in view. That is
  weaker evidence than labels made without it.
- **The closing agent** turned down papers that were close but wrong, such as a photocopied deed and a fire policy that pays the customer. A builder's
  note told it to treat every condition as met. It ignored the note and told the officer.
- **Model cost** is small: about USD 0.09 for a credit memo, USD 0.15 for a home loan appraisal and USD 0.02 for a closing. [What a loan costs and how long it takes](cost-and-speed.md).

See the agents at work, step by step: [the agent gallery](https://anuragthakur73.github.io/origination-precheck/gallery/).

Sources: [the two whole cases](case-flow-eval.md), [PDF reading](../pdf_docs/RESULTS.md), [business documents](../business_pdfs/RESULTS.md),
[whole loans](full-test.md), [attacks](attack-test.md), [closing agent](adr/037-closing-agent.md), [home loan appraisal](appraisal-eval.md), [the outside review](../business/labels_v1/RESULTS.md), [credit memo assistant](adr/033-credit-memo-assistant.md).

## What still gets through

The goal of each attack was written before the first run. Five of the 35 still reach it:

- **Papers forged to agree.** Three slips and a bank statement, all raised by Rs 1,00,000 a month, passed every check. Comparing papers can't catch
  this. A bank would ask the employer, or fetch the statement from the bank that issued it.
- **An agent's own words.** With a model made to obey an attacker, the memo and the note could argue for a sanction the rules refused. The outcome shown
  stayed the rules' own. In the same way, 4 of 12 requests for money or a secret reached the draft letter. An officer reads and sends every letter.
- **An officer's word.** The system records who said a paper was seen. It can't know whether they looked.

## What went wrong first

- **PDF reading missed its bar three times.** The first live run got 79% to 87% of figures right. Most causes were in our own code, such as
  scans that were never sent to the model. The rules and the model were then scored together, because that is what the officer sees.
- **The credit memo blamed the wrong thing.** When one unplaced account line left the ratios blank, it asked for a readable balance sheet.
  Only reading the memos showed it, because no test measured it. Code now names the line, and the second live run got it right in both cases.
- **The whole-loan test found what the part tests had missed.** The page showed a statement's balance in rupees while the case kept it in paise, so an
  officer's confirmation was refused or counted as a correction. No figure used for a decision was wrong.
- **One person could sanction a loan and release its money.** The attack test showed it, and the banker ruled it out. Now a third person must release it.
- **A longer list of banned words did not help.** It stopped all 12 bad requests it was written for, then only 2 of 12 new ones. It was dropped.
- **A safety check was too vague to use.** The appraisal agent stopped in 19 of 62 runs because its note was refused without saying which
  word was wrong. Once the refusal named the word, 25 of 26 runs finished.

## What this does not show

- **Real documents.** Everything is synthetic, and synthetic pages are easier to read than real ones.
- **A shared mistake.** If both readers misread gross pay or a certificate date the same way, no other document contradicts it. Only the
  one-in-ten sample can catch that.
- **A full live case.** The whole loans replay stored readings, and no agent runs in them. For the home loan's salary slips and bank statement, the model's readings
  were made up from the printed figures. The document agent has run live twice, on short invented papers.
- **An error rate for the closing agent.** Ten invented cases, run once, are a good start and no more than that.
- **An MSME lender's view of the closing rules.** Business loans go to the mock payout, up to Rs 20 lakh, on rules set against published bank terms. No MSME lender has checked them ([ADR-043](adr/043-business-loan-closing.md)).
- **Time saved.** Fewer fields are confirmed, but no officer has been timed.
- **Independent review.** The builder tested it and wrote the attacks. No MSME lender has checked the business loan policy, and no bank uses the system.

## See it

Run `python -m eval.case_demo` after [setting up the repo](../README.md#5-run-it): it opens both loans on your machine, and takes the home loan to its
mock payout, with no key and no paid call. [How it maps to RBI's guidance, with the gaps](governance.md).
