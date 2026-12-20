# ADR-020: A file-completeness agent, with its own user and the narrowest key (Project 2)

Date: 20 Dec 2026 · Status: proposed (Week 19 S1 of 4; Anurag to accept before it runs on the hosted service) · Builds on
ADR-008 (application record), ADR-009 (officer confirms every field), ADR-015/018 (kill switches), ADR-017 (a key per user)

## Context
Project 2 is a workflow: the code decides every step. The agent plan (v0.1, 20 Dec 2026, a Claude Doc) adds one bounded
agent: given an application, the model decides what is still missing and which tool to run next, loops until the file is
ready for the officer or a stop condition, and hands over a short list. Four sessions after Week 18: S1 scenarios and the
agent's user and role; S2 tool wrappers and refusal tests; S3 the loop, stops, kill switch and events; S4 the eval against a
fixed checklist, the inventory entry and this ADR's acceptance.

RBI's Model Risk Management guidance (final, 3 Dec 2026) asks agentic models for limited actions, least-privilege access and
end-to-end traceability (para 54(ii)), controls against prompt injection (54(i)), a tested kill switch (56(ii), 50(ii)),
attention to automation bias (56), an inventory entry before use (20), and committee approval of generative AI (12(1)).

## Decision (S1)
1. **The agent is a named user: `agent-completeness-v1`, role `agent`.** Every event it causes names it. An agent id
   must start with `agent-`, and only an agent's may (`precheck/auth.py` refuses the users list otherwise), so an event's
   `by` always shows whether a person or the agent acted. Its key is made like anyone's:
   `python -m precheck.auth new agent-completeness-v1 --role agent`.
2. **Deny by default.** An agent key may call only the routes in `auth.AGENT_ROUTES`; any other is refused with 403
   before the route runs. In S1 that is `GET /me` alone: it can't read a record, change one, or touch a kill switch
   (`tests/test_agent_role.py` calls every route with the agent's key). S2 adds the wrappers' own routes. **A raw route
   is never added**: `GET /applications/{id}` carries the officer's unmasked notes and every reader value.
3. **The scenario set comes before the agent** (`agent/`, 36 synthetic applications after the review below). Expected missing items and first
   actions are written by hand from rules stated in `agent/README.md`. A fixed checklist (`agent/checklist.py`, no
   model) applies the same rules to the existing checks, and a test requires the two to agree on every scenario. In S1 they
   differed on one scenario (C26: the checklist put reading the slips strictly before pulling the bureau; the plan leaves
   that order to the agent). The checklist was changed.
4. **The bureau pull stays gated** (plan's suggestion, open for Anurag): `request_bureau_pull` will create a request the
   officer approves, even on the mock.

## The plan's names, checked against the code (20 Dec 2026)
| Plan | In the code | Consequence |
|---|---|---|
| user `agent:completeness-v1` | ids allow letters, digits, `-`, `_` only | `agent-completeness-v1` |
| roles (key per user) | `officer`, `admin` only | new role `agent`, deny by default |
| `get_application`, `list_documents` | both are `GET /applications/{aid}` (the whole record) | S2 wrapper must drop the notes and show only the five fields and status per document |
| `get_policy_rules`, `ask_policy` | 1A `/v1/rules`, `/v1/answer`: match. This service reads rules from `rules_snapshot/` by default; masking is 1A `/v1/mask` | wrap `SnapshotRules` and `HttpOneA.answer` |
| `get_kill_switches` | `GET /governance/switches` | read-only wrapper |
| `run_reader(doc_id)` | no route; readers run only at upload, and are off by default | new in S2 |
| `precheck_preview` | `POST /applications/{aid}/precheck` records the report and moves the state | new in S2: same graph, nothing stored |
| `add_pending_item` | nothing like it | new in S2: an "agent suggestions" list, apart from the confirm step |
| `request_bureau_pull` | `POST /applications/{aid}/bureau/{applicant}` pulls at once | new in S2: a request the officer approves |
| `finish(summary)` | the event log (`Event.kind` is a closed list) | S3 adds the agent's event kinds |
| agent kill switch | `KILL_SWITCH_<COMPONENT>`, checked against the inventory | `KILL_SWITCH_COMPLETENESS_AGENT` with the inventory entry (S3/S4) |

## Consequences
- Nothing the agent could do exists yet; S1 adds a user that can do nothing but say who it is, and a test set.
- The expected results are Claude's; Anurag reviewed the rules (below) but not each scenario one by one.

## Review (Anurag, 20 Dec 2026)
1. **Planted income gaps:** "net above gross is never the case, employer mismatch is also rare, the others are common
   problems." Kept, labelled in `frequency`: C05 (net above gross) "not seen by the banker", C06 (employer mismatch) "rare",
   one scenario each. Ten scenarios added (C27 to C36), all but one on the common gaps; 16 common-gap scenarios against 2 rare.
2. **Slips older than 3 months is the right cutoff:** yes (unchanged; `documents.OLDEST_MONTHS`, approved 17 Dec).
3. **A co-applicant whose income isn't counted still needs a bureau pull before the file is complete (C12):** yes.
4. **More car loan and LAP cases:** yes. Car loan 2 to 6, LAP 2 to 6.
5. **C26, reading slips or pulling the bureau first:** "either can be first it does not matter." The any-order rule stands.
- The agent is not in `governance/inventory.json` yet: it calls no model and has no code that runs. It must be (para 20)
  before S3's first live run.
