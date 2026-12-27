# ADR-035: The document agent (Agent 4)

Date: 26 Dec 2026 · Status: **accepted** by Anurag, 26 Dec 2026 ("Accept and merge") · Uses the loop of ADR-024 · Called by the case manager (ADR-034) · Phase 4 · Changed by [ADR-042](042-a-new-copy-only-when-nobody-could-read-the-page.md) (proposed)

## Context
Fixed rules sort almost every document and read it. A few papers are left: a page whose title the rules do not know, or one a reader failed on.

## Decision
1. It runs only when such a paper exists, and decides three things: the kind of an unsorted paper, whether to read a failed one once more, and whether
   to ask for a better copy (`appraisal/document_agent.py`, Claude Opus 5.5).
2. **It never sees a figure, a page or a page's text.** It sees kinds, page counts, names of blank fields, and which of a fixed list of title words are on
   an unsorted page. A sentence planted in a PDF cannot reach it.
3. **A kind it named costs the shortcut:** every field of that document goes to an officer.
4. **It may not read again because two readings differ.** That would be asking until they agree.
5. At most 14 steps and USD 0.10 a run, its own switch (`document_agent`), off by default. If it stops, the officer sorts the paper.

## Tested
With a scripted model only: a kind set, a refused second read, a stop, planted text. **No live run yet, so how well it sorts real titles is not known.**

## Limits
- A title made only of words outside its list is left to the officer.
- It asks for a better copy only from the customer; for the bank's own valuer and advocate the officer does it.
