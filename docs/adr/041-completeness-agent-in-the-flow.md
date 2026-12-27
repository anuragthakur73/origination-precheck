# ADR-041: The completeness agent in the upload-to-decision flow

Date: 27 Dec 2026 · Status: **accepted** by Anurag, 28 Dec 2026 ("Merge it") · Joins [ADR-020](020-completeness-agent.md) and [ADR-034](034-case-manager.md)

## Context
The completeness agent (agent-v5) worked only on the earlier pre-check's loan files. The case manager of ADR-034 never called it, and the demo page, the gallery and
the case study said so. On 27 Dec 2026 Anurag asked for it to be connected.

ADR-020 measured what it is good for. It finds the same missing items as the fixed checklist, which costs nothing. Beyond the list, it found five of eight kinds of
contradiction between facts in all three runs, with no false alarm in 108 scenario runs. That was below the bar set before the run (six of eight).

## Decision
1. **It takes the last look, not the first.** The fixed checks list what is missing, as before. When they have nothing left for the officer, the agent looks once at the
   finished file, before the Appraisal copilot writes its note. A run on a file with known gaps would pay for a list that code already gives.
2. **The agent is unchanged:** the same prompt, tools, model, stops and version. `appraisal/completeness_agent.py` gives it a copy of the case in the shape it knows, and
   answers its tools with the same functions as the service's `/agent/` routes. Any other call is refused. Only its points and the record of the run come back.
3. **Its points go on the officer's list.** The officer corrects a figure, or keeps the file as it is with a reason. The authority's note names the place, the officer and
   the reason, and never repeats the agent's words.
4. **When a fact changes, open points end and the agent looks again,** at most four times on one case. An earlier answer on the same place is shown, not applied.
5. **An unanswered point can't be skipped quietly.** The officer may send the case on, and the rules then refer it, as with any open point (ADR-034 decision 10).
6. **If it stops early, is out of budget or is switched off, the case goes on without it.** What it had asked by then stays on the list, and the note says it did not finish.
   Its switch also sends every figure to the officer, because ADR-034 decision 8 says so for any agent.
7. **Home loans only.** The agent was never given the rules or papers of a business loan, so a business case doesn't call it.
8. **Off by default,** with the other agents of a case (`LOANPRECHECK_CASE_AGENTS=on`).

## Checked
`tests/test_completeness_in_flow.py`, with a scripted stand-in for the model: nothing to ask, a point kept, a point corrected, a case sent on, three ways of stopping, the
switch, the limit of four, and a taken-over agent that tries every tool. In the last, no figure and no outcome changed.

## Limits
- **Not yet run with the real model in this flow.** Its scores are from the pre-check's own files.
- It sees the loan file and the fields of the slips or returns. It does not see the bank statement, the bureau report's loans or the two reports' words; fixed checks compare those.
- It is told "confirmed by the officer" for a figure that checks accepted, because its tools know only that word.
- A point is the agent's own text and can be wrong or misleading. The officer's page says so.
- A home loan costs one more agent run. On the pre-check's files a run cost about USD 0.05 to 0.09 and took about 16 seconds.
