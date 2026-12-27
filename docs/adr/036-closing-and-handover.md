# ADR-036: From sanction to handover, by fixed code

Date: 27 Dec 2026 · Status: **accepted** by Anurag, 27 Dec 2026 ("Accept and merge") · Follows the authority's decision of ADR-024 and ADR-034 · Phase 5

## Context
After the sanction a home loan still needs a Key Facts Statement (KFS), a letter, its conditions met, and a payout. The plan's test for this phase: no handover opens while
a condition is unmet. The bank's rules are DB-HL-014 to 028 and 035. RBI's are in the [KFS circular of 15 April 2024](https://www.rbi.org.in/Scripts/FS_Notification.aspx?Id=12663).

RBI moved its conduct rules for banks into the [Responsible Business Conduct Directions, 2025](https://www.rbi.org.in/SCRIPTs/BS_ViewMasDirections.aspx?id=13140), updated as on 1 October 2026.
They define the KFS and carry its format as Annex XIII. The [same directions for NBFCs](https://rbidocs.rbi.org.in/rdocs/notification/PDFs/362MD26CA543937BA439A97E1BCFC08CF5808.PDF), paragraph 29, repeat the
2024 rules and the same worked example. The banks' KFS paragraphs and Annex XIII themselves could not be opened here (the paragraphs were read later: see the update at the end). An
[amendment of 15 June 2026](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13485&Mode=0), in force from 1 January 2027, is about mis-selling and consent; it changes no KFS figure.

## Decision
1. **One gate, worked out afresh** (`blocks()` in `appraisal/closing.py`). It rebuilds the KFS from the sanctioned terms, compares it with the one the borrower accepted, and looks at the letter and
   every condition. A saved status opens nothing. The answer is the full list of what is open.
2. **Order:** decision, KFS, the borrower's acceptance, letter, the letter's acceptance, conditions, handover. DB-HL-025 wants the KFS before the sanction, but its amount is
   known only once the authority has decided. So the authority's decision stays inside the bank, and the loan is sanctioned *to the borrower* by the letter, which needs an accepted KFS.
3. **The KFS is arithmetic** (`appraisal/kfs.py`): EMI rounded up to a rupee, interest to the paisa, APR as 12 times the monthly internal rate of return. It gives 17.07% on RBI's own example.
   Policy charges are read from the policy. The officer types legal, valuation, insurance and stamp duty, as an actual cost or an upper limit. None can be left out.
4. **GST is counted in the APR**, at 18%. The refundable dishonour deposit is shown and not counted. RBI lets a lender show charges without GST; this is the more cautious way.
5. **The KFS is valid for 3 working days.** Sundays, second and fourth Saturdays and three national holidays are left out. A lapsed or changed KFS needs a new one with a new number, and the letter falls away.
6. **The spread is checked:** the loan's rate less the repo rate the officer types must be the spread DB-HL-013 gives this borrower.
7. **Conditions before the payout:** each one in the legal report, property insurance, the signed agreement, the charges paid, and any the authority adds before the letter. The mortgage comes after, within 60 days of
   the sale deed or possession, because DB-HL-023 says so.
8. **An officer records each condition with what they saw. Another person, the authority or an admin, releases the loan.** Nobody who worked on the closing can. Nor can the person who sanctioned the loan (Anurag, 27 Dec 2026, after attack W8 of [ADR-038](038-full-test-and-attacks.md)).
9. **The handover is a record in this database** in place of a loan system. No money moves and nothing is sent. Its own switch, `handover`, shuts it.
10. **A car's registration certificate** is read by fixed text rules (`precheck/rc.py`) and compared with the loan: chassis, engine, the bank's charge, validity, and DB-VL-015's 30 days. It stands
    alone, because car loans are not appraised here.
11. **Kept:** as in ADR-016. Free words go 30 days after the handover; who did what stays. An untouched closing is cancelled after 90 days.

## Tested
All 31 combinations of open conditions, and 20 ways of changing the record behind the steps: no handover opened. Offline only; the certificates are synthetic, 80 of 80 fields right in four layouts,
two of them drawn after the rules were frozen.

## Limits
- **Only a loan to buy a finished house or flat.** Construction, stages, repairs and takeovers are closed by hand.
- **Business loans** stopped at the sanction in this phase, because the policy had no rate, fee, letter or security rule. [ADR-043](043-business-loan-closing.md) takes them on.
- Paying out before the mortgage exists is what the policy allows. A real bank would want cover for that time; DB-HL-023 names interim security only for a delayed mortgage.
- DB-HL-015 charges the fee only after the sanction, and DB-HL-019 speaks of paying it at login. This follows DB-HL-015.
- State bank holidays are not known, so a KFS can lapse a day early for the borrower. The officer then issues a new one.
- One person records each condition. The second person sees the evidence line, not the paper.
- KFS Part 2 says that the loan is not transferred, co-lent or digital; Demo Bank has no loan agreement or grievance officer to name.

## Update, 27 Dec 2026: checked against RBI's current text for banks

Status: **accepted** by Anurag, 28 Dec 2026 IST ("Merge now")

**Read:** paragraphs 348 to 353 of the [directions for banks](https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13140), as updated on 1 October 2026, from RBI's own page saved for Project 1A.
**Not read:** Annex XIII, the format of Parts 1 and 2. RBI's site asks for a code from an image before it shows the file. The rows follow Annex A of the 2024 circular. Paragraph 348 quotes row numbers 2, 4, 5, 6,
8A, 8B and 9 of Annex XIII, and they are the 2024 numbers. That is a sign that the format is the same, and not proof.

| RBI's rule | Before | Now |
|---|---|---|
| 348(1)-(2): number, language, explained and acknowledged, 3 working days, bank bound | met | no change |
| 348(3)(i): APR method, and an APR sheet of 11 rows | method met; rows 2 (a to d), 3, 4, 10 and 11 missing from the sheet | every row, in RBI's order |
| 348(3)(ii): repayment schedule | met; the second column had another name | RBI's name |
| 348(4): others' charges in the APR, shown apart, with receipts | in the APR and apart; receipts not mentioned | receipts promised in the statement |
| 348(5): nothing charged that is not in the KFS | met | no change |
| 348(6): a summary box in the loan agreement | "attached to" the agreement | the condition says "as a summary box" |
| 351(6): amount and reason of a penal charge | amount given, reason implied | reason stated |
| 353(8): prepayment charges, or none | met | no change |
| 2024 Annex A, row 7: reset period in months, for benchmark and spread | "every quarter" | every 3 months; the spread is not reset |
| 2024 Annex A, Part 2: six rows | rows 1 to 3 in one line | one line each; what Demo Bank does not have is marked "not given" |

The bank's own DB-HL-019 also wants the use of the dishonour deposit in the KFS. It was missing, and is there now. No figure changed: the APR, EMI and schedule are the same.

**Also found, in the sanction letter:** paragraph 356 wants it to say when and where the original property documents come back. It did not. It now does, from DB-HL-028 (`closing-v2`).

**Effect:** the format is now `kfs-v2`. A closing that is open with an older statement needs a new one, because the gate compares the two. An older statement can still be read, under a line saying it is not the original.

**Coming:** RBI's [draft Sixth Amendment](https://www.rbi.org.in/Scripts/bs_viewcontent.aspx?Id=5245) would, from 1 April 2027, require the benchmark, reset frequency and spread of a floating loan in both the sanction letter and
the KFS. Both already show them. It is a draft: check the final text.

## Update, 28 Dec 2026: checked against Annex XIII itself

Status: **accepted** by Anurag, 28 Dec 2026 IST ("Merge now"), for home loans and business term loans

Anurag downloaded RBI's file (`170MD01102026_AN13.pdf`, two pages). This closes the "not read" point above. The rows and their order are the ones already used: ten in Part 1, six in Part 2.
Three places differed, and are changed in `kfs-v3`:

- **Row 1** holds the proposal number, which stood only in the heading.
- **Row 8** has four fixed rows for each payee: processing, insurance, valuation, any other. A charge that did not apply was left out; it now says "none".
- **Row 10** has five: late payment, other penal charges, foreclosure, changing between floating and fixed, any other. "Other penal charges: none" was missing. The dishonour charge is under "any other", because
  the bank's policy treats it as a service charge with GST and not as a penalty. That is my reading, not RBI's text.

It is laid out as numbered lines and not as RBI's ruled table. The clauses on recovery agents and complaints and the grievance officer (Part 2, rows 1 to 3) stay "not given": a real bank has to fill them.
No figure changed. A closing that is open with an older statement needs a new one.
