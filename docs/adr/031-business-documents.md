# ADR-031: Reading a business borrower's PDFs, and comparing them

Date: 26 Dec 2026 · Status: **accepted** by Anurag, 26 Dec 2026 (see Acceptance, at the end) · Builds on ADR-009 (the officer confirms), ADR-026 (financial statements), ADR-029 (PDFs) · Phase 2 of
the multi-agent plan

## Context
A proprietor's loan file holds two years' accounts, a computation of income for each return, the returns, a GST registration
certificate and a Udyam registration certificate. The risk is in what they say about each other: accounts prepared for the bank that show
more than the return does, a certificate that belongs to another firm. ADR-029 reads slips, returns and statements. This adds the rest.

## Decision
1. **Five more kinds**: profit and loss account, balance sheet, computation of income, GST certificate (Form GST REG-06), Udyam certificate.
   A page the rules can't place is left for the officer, as before.
2. **Two readings, as in ADR-029.** Fixed rules (`precheck/pdf_business.py`) read a digital page's own text. The model readers read a picture:
   `financials-v1` for the three statements, prompts unchanged, and a new `certificates-v1` for the two certificates. Both are off unless switched on.
3. **A statement that does not add up gives no figure**, only the reason. Assets equal liabilities, income less expenses is the net profit, the
   capital account closes, the computation runs from net profit to total income.
4. **Every line goes under a standard head** (sales, debtors, bank borrowing and so on) or is marked "not sorted" for the officer.
   A head is for the officer to see; only the names `appraisal/financials.py` already knew enter any total or ratio.
5. **The documents are compared by code** (`appraisal/business_docs.py`): profit, turnover and depreciation across accounts, computation and
   return; the financial year; the accountant's signature; opening capital against last year's closing; the PAN inside the GST number; the names; constitution against the
   form of return; validity of a temporary GST registration; the date business began against the accounts; the size on the Udyam
   certificate against turnover. Turnover may differ by 1% (DB-BL-003, draft policy).
6. **Any disagreement, and any document that could not be read, refers the case** until an officer looks. What could not be compared is
   said as "not compared", so that silence is never taken for agreement.
7. **What a certificate cannot show is said.** A GST certificate does not show a later cancellation: every one comes with "check the status
   on the GST portal". A Udyam number has no check character; only its form is checked.
8. **The GST number's last character is recomputed** from the other fourteen; a wrong one refers. On a scan a number OCR did not get cleanly
   is "check it by eye", never "wrong".
9. **Names, PAN, registration numbers and addresses are compared in memory** and appear in no answer. On a digital page everything
   is blacked out except what the reader is asked for: the statement's title, years, unit, table and accountant, or the certificate's labels and six values. If no name is
   found to cover, the page is not sent. **A scanned page is sent whole**: synthetic documents only.
10. **Social category, gender and disability** are printed on a Udyam certificate. No reader is asked for them, no rule looks for them, and
    they are blacked out with the rest on digital pages (DB-BL-016, draft policy).
11. **Several files can be read together** (`POST /pdf/read-together`, up to 10 files and 20 MB in all). No page goes to a model until every
    file has opened. Nothing is kept: an application has no place for business documents until the case manager (phase 4).
12. **Own switches**: `KILL_SWITCH_BUSINESS_TEXT_READER` and `KILL_SWITCH_CERTIFICATE_READER`; `KILL_SWITCH_FINANCIALS_READER` as before.

## Sources
Form GST REG-06: rule 10(1) of the CGST Rules, 2017, read from a published copy ([taxguru](https://taxguru.in/goods-and-service-tax/gst-registration-certificate-form-gst-reg-06.html)).
Udyam certificate: the labels of the [Udyam portal's print page](https://udyamregistration.gov.in/PrintUdyamApplication.aspx). Turnover limits: Ministry of MSME, S.O. 1364(E) of 21 March 2025, from 1 April 2025
([gazette](https://egazette.gov.in/writeReadData/2025/261838.pdf)): micro Rs 10 crore, small Rs 100 crore, medium Rs 500 crore. GST check character: worked out as in the open-source [tk120404/gst](https://www.github.com/tk120404/gst) and
checked on three example numbers. The form of a Udyam number is the known one; no official specification of it was found.

## Results (synthetic, offline, 26 Dec 2026)
As in phase 1, the rules were frozen in a commit, new layouts were drawn, and the first score was kept (`business_pdfs/RESULTS.md`). Text rules alone:

| Rules | New layouts | Right | Wrong | Blank |
|---|---|---|---|---|
| v1 | set 1 | 135 of 211 (64%) | 0 | 76 |
| v2 | set 2 | 186 of 220 (85%) | 0 | 34 |
| v3 | set 3 | 121 of 173 (70%) | 0 | 52 |
| v4 | set 4 | 134 of 182 (74%) | 0 | 48 |
| v6 | set 5 | 126 of 182 (69%) | 0 | 56 |
| v7 | set 6 | 128 of 182 (70%) | 0 | 54 |

- **The rules alone have not met the bar** (0 wrong, at least 95% of every field) on any set. They were never wrong; they leave blank a
  wording they don't know, and because a statement must add up, one line missed blanks the whole statement. In set 6 every value on a page
  the rules recognised was right, and every blank is on a computation over two pages, which they did not know as one.
- **The bar is judged on both readings together** (ADR-029 decision 18). **The first live run missed it** (Anurag, 26 Dec 2026, set 4, three times, USD 0.049):
  both readers together 711 of 732 right (97%), 0 wrong, 21 blank; the model alone 615 of 732 (84%), 0 wrong, 117 blank. Four of the five kinds were 100% right.
  The balance sheet's two year fields were right 12 times of 18, and nine more of its fields 17 of 18, all on scans of one layout of two pages.
- **The cause was the code that joins pages, not the model's reading.** The model copied "As at 31.03.2026" from one page and "31.03.2026" from the next, or
  "(Rupees)" and "Rupees", and the code took them to disagree. v6 compares what the pages mean. With those wordings taken as the same, every one of the 117
  comes back from the recorded answers, which is a diagnosis and not a score.
- Set 5 was drawn to prove that fix. Before any paid run it showed that accounts over two pages were often not put together or not sent, so the rules
  learnt from it (v7) and set 6 was drawn. Set 6 was kept for the second live run.
- **The second live run met the bar** (Anurag, 26 Dec 2026, set 6, three times, rules v8, USD 0.064): the model alone and both readers together each got
  750 of 750 values right, 0 wrong, 0 blank. It was the model's first run on set 6. All documents are synthetic; no real one has been read.
- **The figure for both together is not from fully unseen pages.** Two things were learnt from set 6 before that run (v8): how to recognise a page of a computation, and to leave one heading uncovered. Set 4 taught v5 one such
  thing before the first run. No rule that reads a value was changed in either case.
- **Planted mismatches: 23 of 23 refer the case for the reason planted; none of the 4 files with nothing wrong refers.** These files use
  the layouts the rules were written on, so they test the checks and not the reading.

## Limits
- **No real document has been tried.** The layouts are Claude's, drawn from the published forms. Accountants' own layouts vary far more.
- A name inside a line of the accounts (a lender, a relative) is not blacked out on a digital page.
- Two statements printed on one page are not split: the page is left unsorted. Accounts with a net loss are left for the officer.
- One proprietor only. A partnership's or company's accounts have other lines (partners' capital, share capital) and were not built.
- Investment, the other half of the MSME size test, and exports, which are left out of turnover, are not in these documents.
- Whoever alters every document alike passes every comparison here. That needs checks at the source: the GST portal, the Udyam portal, the return's
  acknowledgement number.

## Acceptance
**Decision: accepted** (Anurag, 26 Dec 2026: "accept ADR-031, push and merge phase 2"), after the second live run met the bar.

**Nothing is switched on by this.** The model readers stay off by default and the officer confirms every field.

**Not settled by accepting:** every document is synthetic; no independent validation; business limits R1 to R8 are still open.
