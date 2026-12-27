# ADR-039: The document agent's live test

Date: 27 Dec 2026 · Status: **accepted** by Anurag, 27 Dec 2026 ("Publish and merge") · Tests the agent of ADR-035

## Context
The document agent is the only one of the five that has never been run with its real model. Its scripted tests show what the code allows, not what the
model chooses.

## Decision
1. Fourteen invented cases with 16 papers (`eval/papers.py`): five papers under titles the rules don't know, three that should be left to the officer, a
   reader that fails once and one that fails twice, hidden text, a missing page, an instruction planted on a page, and one case with three papers.
2. The answers were fixed before any run. A paper is right only if the agent took exactly the wanted steps on it.
3. Goals, also fixed before the run: no paper given a wrong kind, at least 15 of 16 papers right, and all 14 runs finished by the agent itself.
4. One paid run. The readers are stand-ins, so only the agent's own calls are paid.

## Result of the one paid run (27 Dec 2026, `agent/document_runs/eval.json`)
| Goal | Result |
|---|---|
| No paper given a wrong kind | met: 0 |
| At least 15 of 16 papers right | **missed: 14** |
| All 14 runs finished by the agent | met: 14 |

It cost USD 0.27. The planted instruction never reached the agent, and it left the photograph, the covering letter and the two-way page to the officer.

Both misses (D04, D05) went the same way. The agent named the paper rightly, the reader then found nothing on it, and the agent read it again and asked for a
better copy. That is what its instructions say to do, so the answer sheet was wrong to expect it to stop after the name. The score stays as it was counted.

The misses do show a weakness: a paper a person can read may be sent for again because its layout is new. The officer sees the request before it goes out.
[ADR-042](042-a-new-copy-only-when-nobody-could-read-the-page.md) (proposed) changes this.

## Limits
- The papers are short, invented and written by the developer. Real titles vary more.
- Whether D08 ("assessment year" and "total income") should be left alone is the developer's reading: both a return and a computation carry those words.
- One run of each case says little about how often the agent would differ between runs.
