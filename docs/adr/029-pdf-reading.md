# ADR-029: Reading PDFs: salary slips, returns and bank statements

Date: 25 Dec 2026 · Status: **accepted** by Anurag, 26 Dec 2026 (see Acceptance, at the end) · Builds on ADR-009 (the officer confirms), ADR-010 and ADR-013 (model readers), ADR-011 (OCR), ADR-024
decision 20 (bank statements) · Phase 1 of the multi-agent plan

## Context
Uploads took one PNG or JPEG of one page. Customers send PDFs: several pages, several documents in one file, often locked,
sometimes digitally signed. A digital PDF also carries its own text, which code can read without a model and without
sending anything out.

## Decision
1. **The file is parsed in a separate process** (`precheck/pdf_worker.py`), one per call, with a 60 second limit and, on Linux, a
   memory limit. A PDF is untrusted input to a C++ library (PDFium); a file that crashes it ends that process, not the
   service. At most 20 MB and 100 pages (Claude's defaults).
2. **The password is used once.** It comes in a header, never in a URL, and is never stored, logged or put on a command line.
   What is kept is an unlocked copy of each document's own pages; the record keeps the SHA-256 of the file as received.
3. **The digital signature is checked before anything else is done**: unchanged, changed after signing, added to after
   signing, or not checkable. *Who* signed is not checked: that needs the root certificates of India's Controller of Certifying
   Authorities, which this service does not hold. The result is shown; it stops nothing by itself.
4. **Each page is digital or a scan.** A page more than half covered by one picture is a scan, whatever text it carries: that
   text is somebody else's OCR.
5. **The page's text must be what the page shows.** Text that is invisible, white on white or painted over, or two words printed over
   each other, stops the text rules for that document. An edited PDF often looks like this.
6. **Pages are sorted into documents** by fixed rules: kind, person, account, year or month, page number. PAN, name and
   account number are compared in memory and never kept; people come out as "person 1", "person 2". Scans are sorted with
   Tesseract on this machine; no figure is taken from it. A page the rules can't place is left for the officer.
7. **Two independent readings.** Fixed rules read the page's text (`precheck/pdf_text.py`). The existing model readers, prompts
   unchanged, read a picture of the same page. For each field the record says whether they agree, differ, or only one read it.
8. **Name, PAN and account number are blacked out before a digital page goes to the model.** If no name is found to black
   out, the page is not sent. **A scanned page is sent whole**, as images always were: synthetic documents only. Names inside
   a statement's narrations are not hidden. **The covering can miss**: on 3 of the 20 layouts, where labels stand above their
   values, it first covered the next label and left the name showing, until a test caught it. An unseen layout could do the
   same, so this lowers what leaves the service and does not make real documents safe to send.
9. **Figures that must tie, or none.** Gross less deductions is net pay; gross total income less deductions is total income; every running
   balance of a statement, with paise, over all its pages. If they don't tie, the figures are left blank. A figure printed
   twice with two values is blank.
10. **Nothing enters the file unconfirmed**, exactly as before (ADR-009). ADR-030 says how that is to change later.
11. **Where each value was read** (page and box) is on the record, so a screen can point at it.
12. **A bank statement is read and checked but not kept.** The application has no place for one until the case manager (phase 4).
13. **Own switch.** `KILL_SWITCH_PDF_TEXT_READER` stops the rules and the sorting; the officer says what the file is and types the values.

14. **A statement page has its own prompt** (`statement-page-v2`): the reader sees one page and is told so, gives the period and the
    balances only where the page prints them as such, and leaves the cheque number out of the narration. The Appraisal copilot's
    `statement-v1` was measured on whole one-page statements and is unchanged. When the pages are joined, a page's own months
    or last balance never pass for the statement's.
15. **An amount the model put in the wrong column is moved, and the statement still gives no figures.** Only if the row's printed
    balance moved by exactly that amount the other way, and every balance then adds up from the opening to the closing one. The rows
    are then right as proposals, but a page altered to say credit for debit looks the same, so the officer must look at the row;
    another reading that adds up by itself still gives the figures. Nothing else is ever worked out: a blank opening balance stays
    blank, because one computed from the first row would hide a missing row.
16. **Narrations are scored apart from the bar** (Anurag, 26 Dec 2026). The bar, no wrong figure and 95% of every field, covers dates,
    amounts and balances; how many narrations are exactly as printed is shown beside it. Salary credits and EMIs are found by the words of a
    narration, so that score still matters. Scores kept from before the change are not rewritten.

17. **`statement-page-v2`, measured live on 26 Dec 2026, misses the bar on set 5 by one field.** Set 4 had shown v1 leaving out an
    opening balance printed as a line of the table, putting one amount in the wrong column, and dropping the number at the end of some
    narrations. v2 speaks to all three. On set 5, drawn after v2 was committed: 309 of 315 right, 0 wrong, 6 blank, all six the opening
    balance of the one layout that prints it as the last line, newest transaction first (12 of 18, 67%). No amount was in the wrong
    column in any set. Narrations exactly as printed: 1,040 of 1,296 (80%), the number at the end still dropped. Set 3 and the first
    layouts were not in this run. The text rules read that opening balance on the digital pages; a scan has the model alone.

18. **The bar is judged on the two readings together** (Anurag, 26 Dec 2026: "score both readers together"), because the officer is shown both.
    Where they differ nothing is settled, and that counts as blank. This was decided after the model alone had missed the bar on set 5, so
    the results show both scores. A scan has only the model's reading.

## Libraries
pypdfium2 (BSD-3-Clause or Apache-2.0) to open, draw and split; pyHanko (MIT) for signatures; ReportLab (BSD) draws the synthetic
files. PyMuPDF was not used: it is AGPL or a paid licence.

## Results (synthetic, offline, 25 Dec 2026)
Four rounds, then set 5 (26 Dec 2026), drawn for the model's `statement-page-v2`. Each time the rules were frozen in a commit, new layouts were drawn, and the first score was kept
(`pdf_docs/RESULTS.md`):

| Rules | New layouts | Right | Wrong | Blank |
|---|---|---|---|---|
| v1 | set 1 | 93 of 115 (81%) | 0 | 22 |
| v2 | set 2 | 87 of 95 (92%) | 2 | 6 |
| v3 | set 3 | 62 of 95 (65%) | 6 | 27 |
| v5 | set 4 | 95 of 95 (100%) | 0 | 0 |
| v5 | set 5 | 88 of 95 (93%) | 0 | 7 |

- **The bar (0 wrong, at least 95% of every field, on layouts not seen before) was missed three times by the rules alone and met on set 4.**
  One pass on six layouts, drawn by the same author, is weak evidence: v4 and v5 had learnt from three sets by then, and real layouts vary more.
- The two wrong in set 2 were statement tables with some amounts missing; the running balance refused both, so no figure came
  out. The six in set 3 were the label "Company Name" read as the employer. No pay, income or balance figure was read wrong.
- In set 3 one statement layout prints the end of a long narration over the amount beside it. That was a drawing accident; the
  overprint check refused the statement, as decision 5 says it should, and it was left in.
- **The model's first live run on PDF pages missed the bar** (Anurag, 26 Dec 2026, three runs; `pdf_docs/model_runs.json`): 82% right on the
  layouts the rules were written on, then 79%, 87% and 87%; 38 values wrong, all on statements; 193 blank. What the recording showed:

| Cause | Values | Whose | What was done |
|---|---|---|---|
| The four scanned files were never sent: the pages could not be sorted on the machine that ran it | 180 blank | ours | the live run now stops before the first call if a scan can't be sorted |
| The blacking-out covered the period and balances of one statement layout, and the label "Assessment Year" on two return layouts | 14 wrong, 13 blank | ours | identity is covered; the next field's label and the head of a statement stay readable; a test checks every layout |
| One page's last balance or months taken for the whole statement's | 6 wrong, and part of the 14 above | ours and the model's | the joining rule in decision 14, and the new prompt |
| "+71,980.00" not accepted as an amount | 6 wrong | ours | accepted |
| The cheque number copied into the narration, no figure affected | 6 wrong | the model's | the new prompt |
| An amount overprinted by its narration (the drawing accident in set 3) | 6 wrong | the drawing's | nothing: the balance check refuses the statement, as it should |

- **The second live run, 26 Dec 2026, missed the bar on set 4**: 305 of 315 right, 8 wrong, 2 blank, all on statements (decisions 15 to 17). Written before it: prompt and code have now learnt from sets 1 to 3, so set 4, drawn after both were frozen, is the fair
  test. Its pictures did show, before any paid call, that balances printed under their labels were still covered; the covering was corrected for
  that, so on this one point set 4 is no longer new: `python -m eval.pdfs --record --repeat 3 --env ..\bank-policy-qa\.env`.
- **The third live run, 26 Dec 2026**, read sets 1, 2, 4 and 5 with `statement-page-v2` (USD 0.37). The model alone: 0 wrong in any of them, and the bar
  missed on sets 4 and 5 by blank opening balances (decision 17). Both readers together (decision 18): every value right on sets 4 and 5.

## Limits
- All layouts are Claude's own and tidier than real ones, and one author wrote the rules and drew the tests.
- A narration that starts above its transaction's date line is joined to the row before; the amounts are not affected.
- "Tax year" (Income-tax Act 2025) is flagged, not converted: the assessment year is left for the officer.
- The turnover, profit, depreciation and interest of a return are shown, not stored. Balance sheets are phase 2.
- An unlocked copy loses the digital signature; the original file is not kept unless it was one unlocked document.
- On a scanned statement that prints its opening balance as the last line, newest transaction first, the model will probably leave it blank. No
  such scan is in the sets.

## Acceptance
**Decision: accepted** (Anurag, 26 Dec 2026: "score both readers together and close the PDF test. Accept the two design records"). Phase 1's test is
closed on the two readings together. The defaults marked as Claude's (20 MB, 100 pages) are accepted with the record.

**Nothing is switched on by this.** The model readers stay off by default and the officer confirms every field.

**Not settled by accepting:** the model alone has not met the bar on statements; every document is synthetic; no independent validation.
