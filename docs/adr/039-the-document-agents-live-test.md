# ADR-039: The document agent's live test

Date: 27 Dec 2026 · Status: **proposed** · Tests the agent of ADR-035

## Context
The document agent is the only one of the five that has never been run with its real model. Its scripted tests show what the code allows, not what the
model chooses.

## Decision
1. Fourteen invented cases with 16 papers (`eval/papers.py`): five papers under titles the rules don't know, three that should be left to the officer, a
   reader that fails once and one that fails twice, hidden text, a missing page, an instruction planted on a page, and one case with three papers.
2. The answers were fixed before any run. A paper is right only if the agent took exactly the wanted steps on it.
3. Goals, also fixed before the run: no paper given a wrong kind, at least 15 of 16 papers right, and all 14 runs finished by the agent itself.
4. One paid run. The readers are stand-ins, so only the agent's own calls are paid.

## Limits
- The papers are short, invented and written by the developer. Real titles vary more.
- Whether D08 ("assessment year" and "total income") should be left alone is the developer's reading: both a return and a computation carry those words.
- One run of each case says little about how often the agent would differ between runs.
