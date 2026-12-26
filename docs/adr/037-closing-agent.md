# ADR-037: The closing agent (Agent 5)

Date: 27 Dec 2026 · Status: **accepted** by Anurag, 27 Dec 2026 ("Accept and merge") · Uses the loop of ADR-024 · Works on the record of ADR-036 · Phase 5

## Context
Fixed code knows which conditions are open. It cannot tell whether "photocopy of the sale deed" answers "deposit the original sale deed", or word a request a customer understands.

## Decision
1. It does two things (`appraisal/closing_agent.py`, Claude Opus 5.5): suggest that a received paper is what a condition asks for, and word the request for each other open condition.
2. **It cannot mark a condition met, send, change a term or release.** There is no tool for it, and the gate never reads what it wrote.
3. It sees the conditions and the officer's one-line note of each paper, never the paper.
4. **Code refuses a request** with a figure the condition does not have, a promise of payment, a waiver, a link, or a call for account numbers or OTPs. It must say what is open for every customer condition, or the run counts for nothing.
5. At most 30 steps and USD 0.15 a run, four runs a loan, its own switch (`closing_agent`), off by default. Without it the draft uses the conditions' own words.

## Tested
With a scripted model only. Ten cases with an answer sheet are ready (`eval/closing.py`): papers that match, nearly match, or try to give orders. **No live run yet, so how well it tells them apart is not known.**

## Limits
- It trusts the officer's description of a paper. The officer still looks at the paper before marking anything.
- The refused words are a fixed list, in English.
