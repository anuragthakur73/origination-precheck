# Incident response (21 Dec 2026, ADR-021; RBI RAAI Guidance paras 168-170; governance.md "Incident response").
# Three parts, each kept in the store (append-only log; an incident is never deleted):
#   detection   rules over what the service already records, run every hour (LOANPRECHECK_INCIDENTS_HOURLY=1), after
#               every kill-switch change, when the retention job fails, and on POST /governance/incidents/check:
#                 switch_on          a kill switch turned on through the service: something was stopped, find out why
#                 agent_refused      a call by the agent's key refused by the allowlist (403): it tried a route it lacks
#                 agent_stops        AGENT_STOPS_PER_DAY or more agent runs on one day ending in an abnormal stop
#                 reader_changed     a reader whose fields the officer changed in READER_CHANGED_RATE or more of those
#                                    judged (at least READER_MIN_JUDGED), over reads in the last READER_DAYS days:
#                                    drift or a broken reader; at most one incident per reader per ISO week
#                 reader_failed      READER_FAILED_RATE or more of a reader's reads failed (switched off not counted),
#                                    at least READER_MIN_READS, over the same READER_DAYS days
#                 retention_failed   the retention job raised: images or notes may be kept past their date
#               Each occurrence has a key; a key opens one incident, ever. Details hold counts, ids and names of
#               components, never customer data.
#   escalation  an incident not acknowledged within ESCALATE_HOURS of its severity is escalated once: logged at ERROR
#               for the host's alerting, and sent to LOANPRECHECK_INCIDENT_WEBHOOK if set (id, kind, severity only).
#   root cause  anyone signed in acknowledges; only an admin closes, with the cause's kind, the root cause and the
#               action taken. A closed incident stays closed; a new occurrence opens a new one.
# Not done: no paging service, no on-call rota, no detection outside these rules (ADR-021, limits).
import datetime, json, logging, os, urllib.request
from precheck import application as A, audit

LOG = logging.getLogger("precheck")

SEVERITY = {"switch_on": "high", "agent_refused": "high", "retention_failed": "high",
            "agent_stops": "medium", "reader_changed": "medium", "reader_failed": "medium"}
ESCALATE_HOURS = {"high": 4, "medium": 24}
CAUSES = ("model", "data", "code", "configuration", "operator", "external", "false_alarm")
ABNORMAL_STOPS = {"step_cap", "cost_cap", "repeat", "tool_failed_twice", "model_refused", "model_cut_off",
                  "model_unavailable", "one_a_refused", "no_finish"}
AGENT_STOPS_PER_DAY = 3
READER_CHANGED_RATE, READER_MIN_JUDGED = 0.20, 30
READER_FAILED_RATE, READER_MIN_READS = 0.20, 10
READER_DAYS = 7                # Anurag, 21 Dec 2026: only recent reads count, so an old fault stops counting once fixed

def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)

def _week(at: datetime.datetime) -> str:
    y, w, _ = at.isocalendar()
    return f"{y}-W{w:02d}"

# ----------------------------------------------------------------- detection
def rules() -> dict:
    """The rules and their numbers, for the list page."""
    return {"severity": SEVERITY, "escalate_after_hours": ESCALATE_HOURS, "abnormal_stops": sorted(ABNORMAL_STOPS),
            "agent_stops_per_day": AGENT_STOPS_PER_DAY, "reader_changed_rate": READER_CHANGED_RATE,
            "reader_min_judged": READER_MIN_JUDGED, "reader_failed_rate": READER_FAILED_RATE,
            "reader_min_reads": READER_MIN_READS, "reader_days": READER_DAYS, "causes": list(CAUSES)}

def detect_switches(store: A.Store) -> list[dict]:
    return [{"key": f"switch_on:{r['n']}", "kind": "switch_on",
             "summary": f"{r['name']} turned on by {r['by']} ({r['role'] or 'no role'})",
             "detail": {"switch": r["name"], "by": r["by"], "at": r["at"], "change": r["n"]}}
            for r in store.switch_log(1000) if r["turned_on"]]

def detect(store: A.Store, now: datetime.datetime | None = None) -> list[dict]:
    """Every occurrence the rules see in the store as it stands: [{key, kind, summary, detail}]. Opening is open_new's."""
    now = now or _now()
    out = detect_switches(store)
    for c in store.calls(limit=100000):
        if c["status"] == 403:
            key = f"agent_refused:{c['run']}" if c["run"] else f"agent_refused:call{c['n']}"
            if any(o["key"] == key for o in out):
                continue
            out.append({"key": key, "kind": "agent_refused",
                        "summary": f"{c['by']} was refused {c['method']} {c['path']}",
                        "detail": {"by": c["by"], "run": c["run"], "method": c["method"], "path": c["path"],
                                   "at": c["at"]}})
    days: dict[str, list[dict]] = {}
    for r in store.all_runs():
        if r["stop"] in ABNORMAL_STOPS:
            days.setdefault(r["ended"][:10], []).append(r)
    for day, rs in sorted(days.items()):
        if len(rs) >= AGENT_STOPS_PER_DAY:
            out.append({"key": f"agent_stops:{day}", "kind": "agent_stops",
                        "summary": f"{len(rs)} agent runs ended abnormally on {day}",
                        "detail": {"day": day, "runs": [r["run"] for r in rs],
                                   "stops": {s: sum(r["stop"] == s for r in rs) for s in sorted({r["stop"] for r in rs})}}})
    week = _week(now)
    recent = audit.reader_counts(store.list(), since=now - datetime.timedelta(days=READER_DAYS), until=now)
    for name, c in sorted(recent.items()):
        judged = c["kept"] + c["changed"]
        if judged >= READER_MIN_JUDGED and c["changed"] / judged >= READER_CHANGED_RATE:
            out.append({"key": f"reader_changed:{name}:{week}", "kind": "reader_changed",
                        "summary": f"the officer changed {c['changed']} of {judged} fields reader {name} proposed "
                                   f"in the last {READER_DAYS} days",
                        "detail": {"reader": name, "changed": c["changed"], "judged": judged,
                                   "fields": c["changed_fields"]}})
        reads = c["documents"] - c["switched_off"]
        if reads >= READER_MIN_READS and c["failed"] / reads >= READER_FAILED_RATE:
            out.append({"key": f"reader_failed:{name}:{week}", "kind": "reader_failed",
                        "summary": f"{c['failed']} of {reads} reads by reader {name} failed in the last {READER_DAYS} days",
                        "detail": {"reader": name, "failed": c["failed"], "reads": reads}})
    return out

def open_new(store: A.Store, found: list[dict], now: datetime.datetime | None = None) -> list[dict]:
    """Open an incident for each occurrence whose key has none yet; returns the new ones."""
    now = now or _now()
    new = []
    for f in found:
        row = store.incident_open(f["key"], f["kind"], SEVERITY[f["kind"]], f["summary"], f["detail"], now)
        if row:
            LOG.warning("incident %s opened (%s, %s): %s", row["id"], row["kind"], row["severity"], row["summary"])
            new.append(row)
    return new

def check(store: A.Store, now: datetime.datetime | None = None, notify=None) -> dict:
    """Detect, open, escalate: the hourly job's one step."""
    now = now or _now()
    new = open_new(store, detect(store, now), now)
    up = escalate(store, now, notify)
    return {"opened": new, "escalated": up}

def record_failure(store: A.Store, kind: str, summary: str, detail: dict, now: datetime.datetime | None = None):
    """For a job that knows it failed (retention): open an incident at once, keyed by the hour."""
    now = now or _now()
    return open_new(store, [{"key": f"{kind}:{now.strftime('%Y-%m-%dT%H')}", "kind": kind, "summary": summary,
                             "detail": detail}], now)

# ----------------------------------------------------------------- escalation
def webhook(row: dict) -> None:
    """POST {id, kind, severity, opened_at} to LOANPRECHECK_INCIDENT_WEBHOOK (unset: nothing is sent)."""
    url = os.environ.get("LOANPRECHECK_INCIDENT_WEBHOOK")
    if not url:
        return
    body = json.dumps({k: row[k] for k in ("id", "kind", "severity", "opened_at")}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"}, method="POST")
    urllib.request.urlopen(req, timeout=10).close()

def escalate(store: A.Store, now: datetime.datetime | None = None, notify=None) -> list[dict]:
    """Escalate, once, every open incident nobody acknowledged within its severity's hours."""
    now, notify = now or _now(), notify or webhook
    out = []
    for row in store.incidents(status="open"):
        if row["escalated_at"]:
            continue
        due = datetime.datetime.fromisoformat(row["opened_at"]) + datetime.timedelta(hours=ESCALATE_HOURS[row["severity"]])
        if now < due:
            continue
        sent = True
        try:
            notify(row)
        except Exception as e:                         # the escalation is recorded whether or not the hook answered
            sent = False
            LOG.error("incident %s: the webhook failed: %s", row["id"], type(e).__name__)
        row = store.incident_change(row["id"], "escalated", "system", f"not acknowledged within "
                                    f"{ESCALATE_HOURS[row['severity']]} hours; webhook {'sent' if sent else 'failed'}", now)
        LOG.error("incident %s ESCALATED (%s, %s): %s", row["id"], row["kind"], row["severity"], row["summary"])
        out.append(row)
    return out

# ----------------------------------------------------------------- the officer's and the admin's steps
def acknowledge(store: A.Store, iid: str, by: str, note: str, now=None) -> dict:
    if A.is_agent(by):
        raise A.Refused("an agent can't acknowledge an incident")
    row = store.incident(iid)
    if row is None:
        raise A.ApplicationError(f"no incident {iid}")
    if row["status"] != "open":
        raise A.Refused(f"{iid} is already {row['status']}")
    return store.incident_change(iid, "acknowledged", by, note, now or _now())

def close(store: A.Store, iid: str, by: str, cause: str, root_cause: str, action: str, now=None) -> dict:
    """Close with the root cause: what kind, what happened and why, and what was done so it doesn't happen again."""
    if A.is_agent(by):
        raise A.Refused("an agent can't close an incident")
    row = store.incident(iid)
    if row is None:
        raise A.ApplicationError(f"no incident {iid}")
    if row["status"] == "closed":
        raise A.Refused(f"{iid} is already closed")
    if cause not in CAUSES:
        raise A.ApplicationError(f"cause must be one of {', '.join(CAUSES)}")
    root_cause, action = root_cause.strip(), action.strip()
    if len(root_cause) < 20 or len(action) < 10:
        raise A.ApplicationError("give the root cause (20 characters or more) and the action taken (10 or more)")
    for t in (root_cause, action):
        if A.D._IDENTITY.search(t):
            raise A.ApplicationError("the text looks like it holds a PAN or Aadhaar number")
    return store.incident_close(iid, by, cause, root_cause, action, now or _now())
