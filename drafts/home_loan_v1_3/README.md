# Draft test files for home loan policy v1.3

**Reviewed by Anurag on 31 Dec 2026; the policy itself is still a draft.** Nothing reads this folder yet. The policy is `policy/drafts/home_loan_v1_3.yaml` in bank-policy-qa.
Expected results were written by Claude from the draft policy text, before any code for v1.3 exists. All facts are made up.

His answers are in [reviews.csv](reviews.csv). After a change there, run `python -m drafts.home_loan_v1_3.build`.

"Today" is the pre-check alone; the appraisal step also catches T14 and the settled loan in T15.

| File | Case | Expected under v1.3 | Authority | Today (v1.2) |
|---|---|---|---|---|
| [T01](files/T01.json) | Self-employed, income up from Rs 12 lakh to Rs 16 lakh, two tax returns | ask the customer: Tax return of the third year (DB-HL-024) | – | Query – Pending Documents: Annual income in the third year's ITR (income changed by more than 30%) |
| [T02](files/T02.json) | Self-employed, income up from Rs 12 lakh to Rs 15 lakh, two tax returns | Sanction | Regional Credit Head | Eligible |
| [T03](files/T03.json) | Passport shows an old address; electricity bill is 1 month old | Sanction | Branch Credit Manager | Eligible |
| [T04](files/T04.json) | Passport shows an old address; electricity bill is 3 months old | ask the customer: Newer address proof (DB-HL-042) | – | Eligible |
| [T05](files/T05.json) | Takeover from another lender; its list of original property documents is missing | ask the customer: Existing lender's list of the original documents it holds (DB-HL-043) | – | Query – Pending Documents: Property cost / agreement value; Stamp duty and registration amount |
| [T06](files/T06.json) | Customer's papers complete; valuation report missing | ask the bank: Valuation report (DB-HL-044) | – | Query – Pending Documents: Market value (valuation); Valuation report |
| [T07](files/T07.json) | No PAN and no Form 60 | ask the customer: PAN, or Form 60 where there is no PAN (DB-HL-042) | – | Eligible |
| [T08](files/T08.json) | Renovation of a house Demo Bank has not financed; no certified cost estimate | ask the customer: Cost estimate certified by an engineer or architect (DB-HL-024) | – | Query – Pending Documents: Property cost / agreement value; Stamp duty and registration amount |
| [T09](files/T09.json) | Rs 28 lakh, everything in order | Sanction | Branch Credit Manager | Eligible |
| [T10](files/T10.json) | Rs 28 lakh with a FOIR deviation | Sanction with deviation | Regional Credit Head | Eligible – Deviation Approval Required |
| [T11](files/T11.json) | Rs 1.8 crore with one deviation | Sanction with deviation | Head Office Credit Committee | Eligible – Deviation Approval Required |
| [T12](files/T12.json) | Father 57 with a pension and an earning son 29, 25 years | Sanction | Regional Credit Head | Eligible |
| [T13](files/T13.json) | An EMI that is rounded down today | Sanction | Branch Credit Manager | Eligible |
| [T14](files/T14.json) | March salary slip and bank credit differ, and nobody has settled it | Refer | – | Eligible |
| [T15](files/T15.json) | Rs 70 lakh on Rs 80 lakh, and a loan settled 20 months ago | Decline | Regional Credit Head | Not Eligible |
