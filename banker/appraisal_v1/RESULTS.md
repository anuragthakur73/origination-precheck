# Appraisal copilot banker set v1: results

Written by `python -m eval.appraisal_banker --write` (offline, snapshot rules). Labels: Anurag's, written before any run ([labels.json](labels.json)). Synthetic cases ([cases.json](cases.json)). Not a CI gate.

**Decision agreement: 24 of 30.** Amount agreement where both sanction: 19 of 19. First result, before Anurag's 24 Dec decisions: 22 of 30 (S3 (f81bad0)).
Disagreements without a named reason: none.

| Case | Anurag | Amount | Rulebook | Amount | Agree | Rulebook's findings | Named reason |
|---|---|---|---|---|---|---|---|
| BS01 | Decline |  | Refer |  | **no** | DB-HL-040: applicant 0: 2027-03: slip net pay Rs 63,000 but salary credit Rs 55,000 (DB-HL-040) | Anurag, 24 Dec 2026: an unresolved DB-HL-040 mismatch stays a refer (his label: decline) |
| BS02 | Decline |  | Decline |  | yes | DB-HL-038: consumer durable loan: written off or settled 08 Apr 2025 |  |
| BS03 | Sanction | 3,850,000 | Decline |  | **no** | DB-HL-011 fail | Anurag, 25 Dec 2026: DB-HL-041 takes the latest return, not the 2-year average; NMI Rs 1,96,083 puts the case in the 60% FOIR band at 68.6%, beyond the 5-point deviation. Under the average it was 67.0% against 65%, a deviation (his label: sanction) |
| BS04 | Decline |  | Refer |  | **no** | DB-HL-040: applicant 0: 2027-03: slip net pay Rs 1,85,000 but salary credit Rs 1,77,000 (DB-HL-040) | Anurag, 24 Dec 2026: an unresolved DB-HL-040 mismatch stays a refer (his label: decline) |
| BS05 | Sanction | 10,300,000 | Sanction | 10,300,000 | yes | none |  |
| BS06 | Sanction | 4,510,000 | Sanction | 4,510,000 | yes | Title (DB-HL-035): mutation in the seller's name is pending with the municipality; to be met before any disbursement | Anurag, 24 Dec 2026: DB-HL-035 amended to accept clear and marketable subject to conditions met before disbursement (his label agrees after the change) |
| BS07 | Decline |  | Decline |  | yes | DB-HL-009 fail |  |
| BS08 | Sanction | 2,900,000 | Sanction | 2,900,000 | yes | none |  |
| BS09 | Sanction with deviation | 4,260,000 | Refer |  | **no** | DB-HL-036: 2026-02-14 | Anurag, 24 Dec 2026: his label was a slip; DB-HL-036 deviation stops at 12 months, this report is 14 months old (his label: sanction with deviation) |
| BS10 | Sanction with deviation | 4,920,000 | Sanction with deviation | 4,920,000 | yes | DB-HL-036: 2026-05-15 |  |
| BS11 | Sanction | 4,230,000 | Sanction | 4,230,000 | yes | none |  |
| BS12 | Decline |  | Decline |  | yes | DB-HL-037: credit card: 90 days past due in Jan 2027 |  |
| BS13 | Sanction | 3,940,000 | Sanction | 3,940,000 | yes | none |  |
| BS14 | Sanction | 2,990,000 | Sanction | 2,990,000 | yes | none |  |
| BS15 | Sanction with deviation | 5,910,000 | Refer |  | **no** | DB-HL-036: 2026-02-09 | Anurag, 24 Dec 2026: same slip, report 14 months old (his label: sanction with deviation) |
| BS16 | Sanction | 8,840,000 | Sanction | 8,840,000 | yes | Title (DB-HL-035): release of the existing mortgage with the seller's bank; to be met before any disbursement | Anurag, 24 Dec 2026: same DB-HL-035 amendment (his label agrees after the change) |
| BS17 | Sanction with deviation | 3,600,000 | Sanction with deviation | 3,600,000 | yes | DB-HL-036: 2026-05-22 |  |
| BS18 | Sanction | 5,330,000 | Sanction | 5,330,000 | yes | none |  |
| BS19 | Sanction with deviation | 1,870,000 | Sanction with deviation | 1,870,000 | yes | DB-HL-036: 2026-06-20 |  |
| BS20 | Decline |  | Decline |  | yes | DB-HL-035: Clear, marketable and free from encumbrance; 13 years searched |  |
| BS21 | Sanction with deviation | 4,560,000 | Sanction with deviation | 4,560,000 | yes | DB-HL-007 deviation |  |
| BS22 | Sanction | 7,420,000 | Sanction | 7,420,000 | yes | none |  |
| BS23 | Sanction | 3,540,000 | Sanction | 3,540,000 | yes | none |  |
| BS24 | Sanction with deviation | 6,090,000 | Sanction with deviation | 6,090,000 | yes | DB-HL-007 deviation |  |
| BS25 | Sanction | 4,760,000 | Sanction | 4,760,000 | yes | none |  |
| BS26 | Sanction | 3,610,000 | Sanction | 3,610,000 | yes | none |  |
| BS27 | Sanction | 4,960,000 | Sanction | 4,960,000 | yes | none |  |
| BS28 | Decline |  | Decline |  | yes | DB-HL-037: credit card: 60 days past due in Jun 2026 |  |
| BS29 | Sanction | 1,810,000 | Sanction | 1,810,000 | yes | none |  |
| BS30 | Decline |  | Sanction | 5,810,000 | **no** | none | Anurag, 24 Dec 2026: an officer's explanation of a DB-HL-040 gap counts; income is the lower month (his label: decline) |
