# ADR-021: Incident response: detection, escalation, root cause (Project 2)

Date: 21 Dec 2026 · Status: **accepted** by Anurag, 21 Dec 2026, with the reader rules on the last 7 days (see
Acceptance, at the end) · Builds on ADR-015 and ADR-018 (kill switches),
ADR-016 (retention), ADR-020 (the agent's call log)

## Context
`docs/governance.md` listed incident response as a gap: "Switches stop a component; refusals are events", but "no
detection, escalation or root-cause process". RBI's voluntary RAAI Guidance (10 Dec 2026, paras 168-170) expects
incidents to be detected, escalated and investigated to a root cause. Gap 5 there also said nothing alerts when a switch
is turned on. Asked by Anurag, 21 Dec 2026: "build Incident response gap".

The service already records what an incident would show: every kill-switch change with who and why (ADR-018), every
call the agent's key makes, refused ones included (ADR-020), each agent run's stop, every field the officer changes from
a reader's value (`/governance/readers`), and the retention job's failures (in the log only).

## Decision
1. **Detection: rules over those records** (`precheck/incidents.py`), each with a severity:

   | Kind | When | Severity |
   |---|---|---|
   | `switch_on` | a kill switch turned on through the service | high |
   | `agent_refused` | a call by the agent's key refused by the allowlist (one per run) | high |
   | `retention_failed` | the retention job raised | high |
   | `agent_stops` | 3 or more agent runs on one day ending in an abnormal stop (step or cost cap, repeat, a tool failing twice, the model refusing, cut off or unavailable, 1A refusing, no finish); a stop by a kill switch is by design and not counted | medium |
   | `reader_changed` | the officer changed 20% or more of a reader's fields judged, with at least 30 judged, over reads in the last 7 days; at most one incident per reader per ISO week | medium |
   | `reader_failed` | 20% or more of a reader's reads failed, with at least 10 reads (switched off not counted), over the last 7 days; at most one incident per reader per ISO week | medium |

   The numbers are Claude's first proposal, in one place (`incidents.rules()`, also returned by the list route). The
   20% line sits above anything the readers' own evals measured on synthetic slips; it has not been set against real
   traffic.
2. **When it runs:** every hour inside the service (`LOANPRECHECK_INCIDENTS_HOURLY=1`, set in `fly.toml` beside the
   retention job), at once when a switch is turned on, when the retention job fails, and on
   `POST /governance/incidents/check` (admin).
3. **One incident per occurrence.** Each occurrence has a key (the switch change, the run, the day, the reader and week,
   the hour of a failed job). A key opens one incident, ever, however often the check runs; a closed incident stays
   closed, and a new occurrence opens a new one.
4. **No customer data in an incident**: counts, ids, route paths, component and reader names, field names. Never a
   figure, an employer or a note.
5. **Escalation:** an incident nobody acknowledges within 4 hours (high) or 24 hours (medium) is escalated once. It is
   logged at ERROR, so the host's log alerting sees it, and posted to `LOANPRECHECK_INCIDENT_WEBHOOK` if set (id, kind,
   severity and time only). A failed post is recorded on the incident; the escalation stands either way.
6. **Root cause:** anyone signed in acknowledges (`POST /governance/incidents/{id}/acknowledge` with a note), which
   stops the clock. Only an admin closes (`.../close`), with the cause's kind (model, data, code, configuration,
   operator, external, false alarm), the root cause (20 characters or more) and the action taken (10 or more). The agent
   can't reach any of these routes (its allowlist), and the code refuses an agent's acknowledge or close as well.
7. **Kept:** `incidents` (one row each, never deleted) and `incident_log` (every step: opened, acknowledged,
   escalated, closed, with who and when), in the applications database. `GET /governance/incidents` lists them with the
   rules; `GET /governance/incidents/{id}` adds the log.

## Consequences
- The governance row moves from gap to partial, and gap 5 closes: a switch turned on now opens a high incident at once.
- Drift and automation bias get an action line: the officer's changes per reader now open an incident above 20%.
- Tested (`tests/test_incidents.py`): each rule fires at its line and not below, each occurrence opens once,
  escalation happens once at its hour and not after an acknowledgement, a failing webhook is recorded, closing needs
  the root cause, the routes check the role, and the hourly job survives a failed check.

## Limits
- **No paging, no on-call rota, no second level.** Escalation is a log line and an optional webhook; who answers it is a
  bank's process. The webhook is not set on the hosted service.
- **Only what the service records.** A switch set by environment or file, an outage of the model provider seen only as
  failed reads, or a wrong figure nobody corrected open nothing.
- **Thresholds are guesses on synthetic data.** With only 7 days counted, a branch reading fewer than 10 slips a week
  (or with fewer than 30 fields judged) never reaches the reader rules' minimums.
- **Root cause is free text**, written by the admin; nobody reviews it.

## Decision record
Proposed by Claude, 21 Dec 2026. For Anurag: the six rules and their numbers, the 4- and 24-hour escalation, admin-only
close, and turning the hourly job on in `fly.toml`.

## Acceptance
Accepted by Anurag on 21 Dec 2026: "fix the reader rule to 7 days, and accept ADR 021".
- **The fix, made before acceptance.** Claude's review found that the reader rules, though keyed by ISO week, counted
  every read ever made: a new fault could hide behind a good history, and an old one kept opening an incident every week
  after it was fixed. They now count only reads made in the 7 days before the check (`READER_DAYS`,
  `audit.reader_counts(since, until)`); the ISO week still keys the incident, so a reader opens at most one a week.
  Tested in `tests/test_incidents.py` both ways (old faults drop out; a new fault shows through a clean history).
- **Accepted as proposed:** the six rules and their numbers, escalation after 4 hours (high) and 24 hours (medium),
  close by an admin only with the root cause, and the hourly job on in `fly.toml`.
- **Still true:** escalation is a log line at ERROR and an optional webhook, which is not set on the hosted service. No
  one is paged.
