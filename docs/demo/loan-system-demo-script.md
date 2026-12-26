# Loan system: demo video script (about 2.5 minutes)

For a screen recording on synthetic data (phases 1 to 4 of the loan system, [ADR-034](../adr/034-case-manager.md)). Every step below was tried on the
screens on 27 Dec 2026. No key, no paid call: stored replies stand in for the model.

**Before recording:** run `python -m eval.case_demo` in the repo folder. It prints three addresses with a key each; this script uses the first two. Sign in as the officer in one browser
tab and as the authority in another before you press record, so no key is on screen.

| Time | Screen | Say |
|---|---|---|
| 0:00 | Officer page, list of cases | "A loan file is mostly copying figures from papers. This system reads the papers, and asks a person only about what it can't be sure of. The bank and every document are made up." |
| 0:15 | Open the business loan, choose `business_pdfs/held_out_6/Q06.pdf`, "Read them" | "One PDF of 14 pages: accounts, tax returns, GST and Udyam certificates. Code sorts the pages into eight documents." |
| 0:30 | The numbers at the top | "60 fields. 50 are accepted without me, because fixed rules and an AI model read the same value and every check agreed. Ten are left for me." |
| 0:45 | Open D1, the profit and loss account | "Each value sits beside its page, and says who confirmed it. Accepted by checks never carries an officer's name." |
| 1:00 | Open D5, then D6: "Confirm these fields" on each | "These tax returns have only one reading, so I check them myself. With nothing left open, the case goes to the sanctioning authority." |
| 1:20 | All cases, open the home loan | "This one is stuck. The March salary slip says Rs 2,32,000, but the bank received Rs 2,22,000. No AI may clear that." |
| 1:35 | Type a reason, "Clear it" | "I say what I found. My reason goes on record, and the lower figure is used." |
| 1:45 | Authority page, open the business loan | "The authority sees the facts and ratios first." |
| 2:00 | "Show the recommendation" | "The recommendation appears only when asked. Fixed rules make it. One case in ten is decided without it." |
| 2:10 | Decision "Sanction", "Record the decision" | "A person signs every loan." |
| 2:20 | [Results page](../case-flow-eval.md) | "I planted 1,220 mistakes by one reader, and none got past the checks. When both readers made the same mistake, 18 of 610 did. This is all synthetic, and that is what a real pilot would have to test." |

**Don't say** that the model is reading live in this video, that it saves a measured amount of time, or that a bank uses it.
