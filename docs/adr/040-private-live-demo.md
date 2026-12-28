# ADR-040: A private live demo of the loan agents

Date: 27 Dec 2026 · Status: **accepted** by Anurag, 27 Dec 2026 ("merge") · Builds on ADR-017, 034 to 038 · Steps: [live-demo.md](../live-demo.md)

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
9. **A guide on every screen** (`hosted_demo/guide.py`, added 27 Dec 2026 after Anurag found the demo unclear). It says what to press next, what to expect and which part the
   AI does, and lists what the agents did on this loan. It goes by the loan's own record, so it is right after a reload or a detour. It can put example values into the
   page's fields; sending them stays the visitor's click.
10. **The authority's page shows its three choices openly** (sanction, a different amount, decline), none picked beforehand, each with only the fields it needs. Anurag had
   missed them in the list they were in. Declines waiting for a second person have a part of their own; in the demo that person sees nothing else. This is the service's own
   page, so it changes everywhere. The rules for a decision are unchanged.

## Checked (27 Dec 2026, on Claude's machine)
- `tests/test_hosted_demo.py`: keys, separation between guests, limits with calls at the same time, reset, restart, routes.
- The container, at 512 MB and one CPU: all four loans in a browser, one to its payout; at most about 152 MB in use. A restart kept the loans and the spending.
- The guide: a script that did only what the guide says took all four loans to their end, on a laptop and a phone width, and with the agents off (laptop width).
- The agents in these walks were **a stand-in that plays fixed steps, not the real model**.

## Limits
- Live since 27 Dec 2026, with the guide since the same evening. Checked with the real model once, by the owner, on 27 Dec 2026: the home loan and the business loan both reached the authority with a note written by the agent. The quality of the notes was not scored, and the closing and document agents have not been checked live here. On hold since that night ([start it again](../fly-on-hold.md)). How the agents score is from their own evaluations, not from this app.
- The dates in the sample loans are fixed (March and April 2027), so the closing shows April 2027.
- What a guest types can reach the model. The page asks them not to type a real person's details; nothing can enforce that.
- The fifth agent, for completeness, joined the home loans with [ADR-041](041-completeness-agent-in-the-flow.md). The page live since 27 Dec 2026 does not have it until the next deploy.
- A guest can still use up their own daily limit, and guests together the common one.
