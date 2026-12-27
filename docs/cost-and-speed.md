# What a loan costs to run, and how long it takes

*27 Dec 2026*

**A home loan takes about USD 0.18 of AI and a business loan about USD 0.09.** These are estimates that add up the parts below: 67 seconds for a home loan
before closing, 44 for a business loan up to its credit memo.

| Median on invented loans | Live runs | Tokens in / out | USD | Seconds |
|---|---|---|---|---|
| Pre-check, rules only (`python -m eval.speed`) | no model | none | 0 | 0.017 |
| Pre-check with notes | 1 | not recorded | 0.002 | 15.9 |
| Read a salary slip | 132 | 2,800 / 80 | 0.0003 | 0.9 |
| Read a bank statement | 66 | 10,400 / 6,800 | 0.0044 | 21.7 |
| Home loan appraisal | 25 | 129,700 / 3,200 | 0.152 | 40 |
| Business credit memo | 13 | 46,600 / 2,000 | 0.089 | 25 |
| Closing agent | 10 | 7,000 / 550 | 0.022 | not recorded |
| Document agent | 14 | 6,800 / 390 | 0.018 | not recorded |
| Completeness agent | 59 | 43,900 / 1,100 | 0.070 | 15 |

The last two are not in the totals: one runs only for papers the rules can't sort, the other is outside the loan flow.

- **The appraisal agent is over 80% of a home loan's AI cost.** It sends the case again on each of about 17 turns.
- **It does not change the decision.** All 25 finished runs matched the rules' own outcome. The money buys a written explanation.
- **Some slow runs are unexplained.** Two of 59 completeness runs took 12 and 16 minutes; the rest took under one.
- **Hosting is extra:** about USD 16 a month, estimated from [Fly.io's prices](adr/017-hosting-and-auth.md).

**Not known yet:** the real bills, an officer's time saved, and speed on real papers or with many users.

Model costs are token counts at [list prices](https://platform.claude.com/docs/en/about-claude/pricing), not a bill. Runs: [agents](../agent),
[PDFs](../pdf_docs/recorded_model.json), [hosted pre-check](demo/live-run-20261219-2003.json).
