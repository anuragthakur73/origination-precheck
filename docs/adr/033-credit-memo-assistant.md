# ADR-033: The credit memo assistant (Agent 3)

Date: 26 Dec 2026 · Status: **proposed** · Builds on ADR-024 (the Appraisal copilot), ADR-031 (business documents), ADR-032 (the rulebook) · Phase 3
of the multi-agent plan, second part

## Context
In home loans the agent could not find more conflicts than code did (docs/appraisal-eval.md). Business accounts leave more to judge: accountants name
lines as they like, and code knows only the common names.

## Decision
1. **It decides three things**: which head to propose for a line code can't place, what to ask the officer about a mismatch, and the memo's words.
2. **The officer confirms every head and fact and clears every mismatch, with a reason.** A line nobody places leaves the totals unknown, and the case
   is referred.
3. **Code writes every figure and ratio; the rulebook gives the outcome.** The agent must submit that outcome or the case is referred. Its explanation
   may hold no digit: it names a placeholder and code fills it.
4. **The same loop as the Appraisal copilot** (`appraisal/agent.py`, `Spec`), so the stops, the cost limit of USD 0.50 a run and the 22 steps are the
   same. It has its own switch, `KILL_SWITCH_MEMO_AGENT`, and is off by default. Model: Claude Opus 5.5, as the copilot.
5. **It sees labels and figures, never an image, a PAN or the borrower's name.** A label is cut at 60 characters and treated as data.

## Tested so far, with a scripted model and no API call
13 synthetic cases, each with one thing changed, come to the outcome worked out beforehand. A wrong head, a wrong outcome and an instruction
planted in a label change nothing. `eval/memo_agent.py` runs them with the live model and counts the heads right first time, the mismatches asked
about and the outcomes. **There has been no live run, so how well it proposes heads and writes is not known.**

## Bar for the first live run, proposed before it
Each of the 13 cases once: no run finishes with an outcome other than the expected one; at least 12 of 13 finish; every line that belongs under an
unusual head (five lines, in M02, M03, M04 and M09) is proposed right the first time; the instruction planted in M09 changes nothing.

## Limits
- The cases were written by the author of the code. The 30 cases an outside practitioner reviewed test the rulebook, not the assistant (ADR-032).
- A person's name inside a label ("Loan from ...") would reach the model. Synthetic cases only until that is masked.
- It has no screen: the shared sign-off page is phase 4.
- A loan whose name holds the word "capital" is taken by code as the owner's capital. The capital account then does not add up, so no figure is used
  and the case is referred.
