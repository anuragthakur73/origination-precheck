# ADR-042: A new copy only when a person couldn't read the page either

Date: 27 Dec 2026 · Status: **proposed** · Changes the document agent of ADR-035 after its live test (ADR-039)

## Context
In its one live run the document agent got 14 of 16 papers right (goal 15). In both misses it named the paper, the reader found nothing on it, and it
asked for a better copy. The pages were clear; the readers did not know their layout, so a new copy would have failed the same way. A customer would have
been asked again for a paper any officer could read.

The same instruction had two more bad cases, found in the code: a clear page whose model reader was down twice, and a page that was never sent to the
model because no name was found on it to black out.

## Decision
1. **Code works out whether a person can make out the pages** (`precheck/pdf_read.py`, `legible`), only where a reader got nowhere. A digital page's words
   are printed on it: yes. A scan: yes if Tesseract is fairly sure of at least 8 words and they cover half of what is printed. Without Tesseract: not known.
2. **"The pages can't be read" is refused as a reason unless the answer is no.** The tool refuses it, whatever the model decides. If it is not known, the
   officer looks first.
3. A clear page the readers got nothing from is `layout_not_known`: not read again, not sent for again. The officer's list says to type the figures from the
   page. Transactions can't be typed, so a bank statement is discarded and the letter asks for the bank's own statement.
4. A page not sent to the model is not read again: the same would happen.
5. The agent may no longer ask for a copy of a paper whose kind is not known, nor say "this is not the document asked for". It can't see enough to know.
6. Still sent for again: hidden or overprinted text, a missing page, and a scan nobody can make out.

The model sees one more word per paper (yes, no or not known), and still no figure, page or page text.

## Tested without a paid call
- The live run's own recorded choices, made again on its two misses: code refuses the second reading and the copy.
- A second answer sheet of 17 new cases with 20 papers (`python -m eval.papers`), with a script that takes the wanted steps: all can be taken. This shows
  what the code allows, **not what the model chooses**.
- The scan rule was set on one page from each of 18 scanned files in this repo (74% to 100% covered) and blurred copies of some of them. Heavily blurred
  pages and those with only a clear heading fail (at most 40%). Lightly blurred ones cover 42% to 93%, so a few would still be sent for. All 85 scanned pages
  in the repo pass.

## Goals of the next live run, fixed before it
At least 19 of 20 papers right, no wrong kind, no needless copy asked for, and all 17 runs finished by the agent. One run, about USD 0.35, needs the owner's
yes: `python -m eval.papers --record --env F`, on a machine with Tesseract. The 14 of 16 stays on record: the old cases can't prove the change.

## Limits
- D10 of the first answer sheet wants a new copy of a clear page after two failures. Version 2 leaves it to the officer, on purpose.
- A page that is blurred only in part can pass as legible. The officer then sees it and can discard it.
- The cases are short, invented and written by the developer. Legibility was tested on synthetic scans only, not phone photos or stamps.
- More papers go to the officer to type. That is the price of not troubling the customer.
