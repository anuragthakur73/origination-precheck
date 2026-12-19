# ADR-018: Kill switches through the service, with who, when and why (Project 2)

Date: 19 Dec 2026 · Status: accepted (Anurag, 20 Dec 2026; Week 17 S2) · Builds on ADR-015 (a switch per model), ADR-017 (hosting, a key per user)

## Context
ADR-015 gave every model its own kill switch, set by environment variable or file. Hosted on Fly.io (ADR-017), that means
a Fly secret and a machine restart, and only Fly's activity log says who did it. Week 16 left the gap open ("who turned a
switch on is not recorded"; `docs/governance.md`, gap 5). Decision C (Anurag, 18 Dec): an authenticated switch endpoint
that writes an event with the user. RBI's final model-risk guidance (3 Dec 2026, para 56) asks for a kill switch; the
voluntary RAAI Guidance (10 Dec 2026, paras 162-164) for suspension with a tested fallback; both expect it to be
accountable.

## Decision
1. **A third way to set a switch:** `POST /governance/switches/{name}` with `{"on": true|false, "reason": "..."}`.
   Names: `KILL_SWITCH` (everything) and `KILL_SWITCH_<COMPONENT>` for each inventoried component with a switch; anything
   else is 404. It takes effect on the next call that reads the switch: no restart.
2. **Anyone signed in can turn a switch on; only an admin can turn it back off** (403 otherwise). Stopping a model must
   never wait for a supervisor; restoring one should. (Claude's proposal; confirmed by Anurag, 20 Dec 2026.) With auth off (local
   runs), both are allowed, by "officer".
3. **A reason is required**: 5 to 200 characters, refused if it looks like a PAN or Aadhaar number.
4. **Append-only log** (`switch_events` in the applications database, on the volume): who, role, when, why, on or off.
   The state is the latest row per switch, so it survives restarts and redeploys. Nothing in the code updates or deletes a
   row (a test reads the source). Turning a switch to the state it already has is refused (409), so two people pressing at
   once leave one row.
5. **Environment and file stay the operator's switches.** The service shows them (`sources`: environment, file, service)
   but cannot undo them: an admin turning off the service's switch while the environment still holds it gets the
   service's switch off and the answer "still on, by environment".
6. `GET /governance/switches` adds, per switch, its sources and the last change made through the service;
   `GET /governance/switches/log` lists every change, newest first. Each change is also logged ("kill switch ... turned
   on by ..."), so it is in Fly's logs.
7. **Found while building, fixed:** the store's single SQLite connection was read by several request threads at once
   without the lock; with every model call now reading the switches, concurrent reads returned broken rows and let two
   "on" changes through. Every read and write in the store now takes the (re-entrant) lock; a test runs 8 reading and 2
   writing threads.

## Consequences
- The refusals a switch causes stay on each application's record (ADR-015), now naming the caller (ADR-017); the change
  itself is in the switch log. Together: who stopped a model, why, and which work it stopped.
- Still a gap: **nothing alerts** when a switch is turned on (no email or message); someone must look. RAAI paras 168-170
  (incidents) remain a gap.
- Every model call reads the switch log (one small query); with one machine and demo traffic this is negligible.
- One shared connection behind one lock serialises database access; enough for one machine, not for many.
