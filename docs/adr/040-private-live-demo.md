# ADR-040: A private live demo of the loan agents

Date: 27 Dec 2026 · Status: **proposed** · Builds on ADR-017, 034 to 038 · Steps: [live-demo.md](../live-demo.md)

## Context
The [agent gallery](https://anuragthakur73.github.io/origination-precheck/gallery/) replays recorded runs. In an interview a person should be able to work a
loan and see the agents choose their steps. The hosted service (ADR-017) runs no loan agent, and its keys are for named users who share one database. An open
page with live agents would let anyone spend the API credit.

## Decision
1. **A second Fly app from the same image**, `loan-agents-demo` (`fly.demo.toml`), with a front of its own (`hosted_demo/app.py`) before the unchanged service.
   It stops when nobody uses it.
2. **One key per guest, with a last day.** The guest plays the officer, the authority and the releaser, and to the service those are three people, so the rules
   that keep them apart still hold. Only the key's SHA-256 is stored.
3. **Each guest has loans of their own**, in a database of their own, with a reset. They are deleted at the first start after the key has ended.
4. **Four made-up loans** (`hosted_demo/samples.py`), one or more for each of four agents.
5. **Only the demo's own papers can be added.** A file is compared by SHA-256 before it is opened, so a real customer's paper is refused unread.
6. **Spending limits before every paid call** (`hosted_demo/spend.py`): USD 2 a day for all guests, 1 a day for one, 10 a month, days in India. The highest
   possible cost of a call is set aside first. At a limit the agent stops and the officer goes on without it, as when the model can't be reached.
7. **Live agents, stored readings.** The four agents call the model. The AI readings of the papers are stored: recorded from the live model for the business papers
   and the two reports, made up from the printed figures for the salary slips, the statement and the odd notes. The start page says so.
8. **A list of allowed routes.** The switches, the retention job and everything else of the service is refused.

## Checked (27 Dec 2026, on Claude's machine)
- `tests/test_hosted_demo.py`: keys, separation between guests, limits with calls at the same time, reset, restart, routes.
- The container, at 512 MB and one CPU: all four loans in a browser, one to its payout; at most about 152 MB in use. A restart kept the loans and the spending.
- The agents in that walk were **a stand-in that plays fixed steps, not the real model**.

## Limits
- Not deployed, and no paid run in this app yet. The agents' scores are from their own evaluations.
- The dates in the sample loans are fixed (March and April 2027), so the closing shows April 2027.
- What a guest types can reach the model. The page asks them not to type a real person's details; nothing can enforce that.
- The fifth agent, for completeness, is not here: it runs from the owner's machine (ADR-020).
- A guest can still use up their own daily limit, and guests together the common one.
