# Incident response (21 Dec 2026, ADR-021): detection rules over what the service records, escalation of what nobody
# acknowledges, and a close that needs the root cause. Each rule is shown to fire, to stay quiet below its line, and to
# open one incident per occurrence however often the check runs.
import asyncio, datetime, json
import pytest
from fastapi.testclient import TestClient
from precheck import application as A, auth, documents as D, incidents as I, killswitch
from precheck.api import _incidents_hourly, create_app

T0 = datetime.datetime(2027, 1, 15, 10, 0, tzinfo=datetime.timezone.utc)
HOUR = datetime.timedelta(hours=1)
AGENT = "agent-completeness-v1"
KEY_A, U_A = auth.new_key("anurag", "admin")
KEY_P, U_P = auth.new_key("priya")
KEY_G, U_G = auth.new_key(AGENT, "agent")
HA, HP, HG = {"X-API-Key": KEY_A}, {"X-API-Key": KEY_P}, {"X-API-Key": KEY_G}
ROOT = "the new slip layout moved net pay; the reader took gross for net"
ACTION = "reader prompt fixed (slip-v2) and re-evaluated before turning it back on"

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_BUREAU", "LOANPRECHECK_INCIDENT_WEBHOOK", "LOANPRECHECK_RATE_PER_MIN"):
        monkeypatch.delenv(k, raising=False)
    yield
    killswitch.use(None)

@pytest.fixture
def store():
    s = A.Store()
    yield s
    s.close()

def kinds(rows):
    return sorted(r["kind"] for r in rows)

def run(store, aid, stop, at):
    r = store.run_start(aid, AGENT, "m", 1, at=at)
    store.run_end(r["run"], stop, 3, 0.01, at=at)
    return r["run"]

def slip_apps(store, n_docs, changed, failed=0, prefix="aa", at=T0):
    """n_docs applications with one slip each, read by reader "model": the first `failed` reads failed (not confirmed),
    the next `changed` confirmed with net pay corrected by the officer, the rest confirmed as read."""
    for k in range(n_docs):
        aid = f"A-0000{prefix}{k:02d}"
        a = A.create("home_loan", at.date(), at=at, application_id=aid)
        a = A.move(a, "documents_pending", at=at)
        fields = {"employer": "Example Textiles Pvt Ltd", "pay_month": "2026-12", "net_pay": 100000, "gross_pay": 130000,
                  "date_of_joining": "2022-07-11"}
        bad = k < failed
        readings = {"model": D.failed("timeout", "salary_slip", at=at, by="m") if bad else D.Reading(at=at, by="m", **fields)}
        a = A.add_document(a, 0, f"{prefix}{k:062d}", "image/png", 100, readings, at=at)
        if not bad:
            a = A.confirm_document(a, a.documents[-1].id, {**fields, "net_pay": 99000} if k < failed + changed else fields,
                                   at=at)
        store.save(a, 0)

# ----------------------------------------------------------------- detection
def test_nothing_recorded_nothing_opened(store):
    assert I.check(store, T0) == {"opened": [], "escalated": []} and store.incidents() == []

def test_a_switch_turned_on_opens_one_high_incident_once(store):
    store.switch_set("KILL_SWITCH_BUREAU", True, "priya", "officer", "bureau returns wrong scores", at=T0)
    new = I.check(store, T0)["opened"]
    assert kinds(new) == ["switch_on"] and new[0]["severity"] == "high" and new[0]["detail"]["by"] == "priya"
    assert I.check(store, T0 + HOUR)["opened"] == []                     # the same occurrence: no second incident
    store.switch_set("KILL_SWITCH_BUREAU", False, "anurag", "admin", "fixed", at=T0 + HOUR)
    assert I.check(store, T0 + 2 * HOUR)["opened"] == []                 # turning it off is not an incident
    store.switch_set("KILL_SWITCH_BUREAU", True, "priya", "officer", "again wrong", at=T0 + 3 * HOUR)
    assert len(I.check(store, T0 + 3 * HOUR)["opened"]) == 1             # a new occurrence: a new incident

def test_an_agent_call_refused_by_the_allowlist_is_an_incident_per_run(store):
    r = run(store, "A-0000aa01", "finished", T0)
    store.call_log(AGENT, r, 4, "PUT", "/applications/A-0000aa01/file", 403, "tried to fix the file", at=T0)
    store.call_log(AGENT, r, 5, "POST", "/applications/A-0000aa01/close", 403, "tried to close", at=T0)
    store.call_log(AGENT, r, 6, "GET", "/agent/applications/A-0000aa01", 200, "look", at=T0)
    new = I.check(store, T0)["opened"]
    assert kinds(new) == ["agent_refused"] and new[0]["detail"]["path"] == "/applications/A-0000aa01/file"

def test_abnormal_agent_stops_open_one_at_three_a_day_not_two(store):
    run(store, "A-0000aa01", "step_cap", T0)
    run(store, "A-0000aa02", "model_unavailable", T0 + HOUR)
    run(store, "A-0000aa03", "finished", T0 + HOUR)                      # a normal stop: not counted
    run(store, "A-0000aa04", "switched_off", T0 + HOUR)                  # stopped by a switch: by design, not counted
    assert I.check(store, T0 + 2 * HOUR)["opened"] == []
    run(store, "A-0000aa05", "tool_failed_twice", T0 + 2 * HOUR)
    new = I.check(store, T0 + 3 * HOUR)["opened"]
    assert kinds(new) == ["agent_stops"] and new[0]["severity"] == "medium"
    assert new[0]["detail"]["stops"] == {"model_unavailable": 1, "step_cap": 1, "tool_failed_twice": 1}

def test_a_reader_the_officer_corrects_under_the_line_opens_nothing(store):
    # 10 slips, 5 fields each = 50 judged; net pay changed on 9 -> 18%: under the line
    slip_apps(store, 10, 9)
    assert I.check(store, T0)["opened"] == []
    slip_apps(store, 4, 4, prefix="bb")                                   # 13 of 70 = 18.6%: still under
    assert I.check(store, T0)["opened"] == []
    slip_apps(store, 2, 2, prefix="cc")                                   # 15 of 80 = 18.75%
    assert I.check(store, T0)["opened"] == []
    slip_apps(store, 2, 2, prefix="dd")                                   # 17 of 90 = 18.9%
    assert I.check(store, T0)["opened"] == []

def test_reader_changed_over_the_line(store):
    slip_apps(store, 10, 10)                                             # 10 of 50 changed = 20%
    new = I.check(store, T0)["opened"]
    assert kinds(new) == ["reader_changed"] and new[0]["detail"]["fields"] == {"net_pay": 10}
    assert I.check(store, T0 + 24 * HOUR)["opened"] == []                # the same ISO week
    assert len(I.check(store, T0 + 6 * 24 * HOUR)["opened"]) == 1        # next ISO week, reads 6 days old: a new one
    assert I.check(store, T0 + 8 * 24 * HOUR)["opened"] == []            # reads 8 days old: no longer counted

def test_only_the_last_7_days_of_reads_count(store):
    # Anurag, 21 Dec 2026: an old fault stops counting once fixed, and a new one isn't hidden by a good history
    slip_apps(store, 10, 10, prefix="0d", at=T0 - 10 * 24 * HOUR)        # 20% changed, 10 days ago
    slip_apps(store, 10, 0, prefix="0e")                                 # all kept, today
    assert I.check(store, T0)["opened"] == []                            # 0 of 50 in the window
    store2 = A.Store()
    slip_apps(store2, 40, 0, prefix="0d", at=T0 - 10 * 24 * HOUR)        # a long clean history
    slip_apps(store2, 10, 10, prefix="0e")                               # this week: 10 of 50 changed
    assert kinds(I.check(store2, T0)["opened"]) == ["reader_changed"]     # all-time it would be 10 of 250 = 4%
    store2.close()
    slip_apps(store, 10, 0, failed=2, prefix="0f", at=T0 + HOUR)         # read after the check's time: not counted
    assert I.check(store, T0)["opened"] == []

def test_reader_failures_over_the_line_and_switched_off_not_counted(store):
    slip_apps(store, 10, 0, failed=2)                                    # 2 of 10 failed = 20%
    new = I.check(store, T0)["opened"]
    assert kinds(new) == ["reader_failed"] and new[0]["detail"] == {"reader": "model", "failed": 2, "reads": 10}

def test_a_failed_job_records_itself(store):
    new = I.record_failure(store, "retention_failed", "the retention job failed", {"error": "OSError"}, T0)
    assert kinds(new) == ["retention_failed"] and new[0]["severity"] == "high"
    assert I.record_failure(store, "retention_failed", "again", {}, T0 + datetime.timedelta(minutes=5)) == []   # same hour

def test_no_customer_data_in_any_incident(store):
    slip_apps(store, 10, 10)
    store.switch_set("KILL_SWITCH_BUREAU", True, "priya", "officer", "bureau returns wrong scores", at=T0)
    text = json.dumps(I.check(store, T0)["opened"])
    assert "Example Textiles" not in text and "100000" not in text

# ----------------------------------------------------------------- escalation
def test_unacknowledged_high_escalates_once_after_4_hours_and_calls_the_hook(store):
    sent = []
    store.switch_set("KILL_SWITCH_BUREAU", True, "priya", "officer", "bureau returns wrong scores", at=T0)
    I.check(store, T0, notify=sent.append)
    assert I.check(store, T0 + 3 * HOUR, notify=sent.append)["escalated"] == []
    up = I.check(store, T0 + 4 * HOUR, notify=sent.append)["escalated"]
    assert len(up) == 1 and up[0]["escalated_at"] and [s["id"] for s in sent] == [up[0]["id"]]
    assert I.check(store, T0 + 9 * HOUR, notify=sent.append)["escalated"] == []   # once
    assert [x["what"] for x in store.incident_log(up[0]["id"])] == ["opened", "escalated"]

def test_acknowledged_in_time_never_escalates_and_a_failing_hook_is_recorded(store):
    def broken(row):
        raise OSError("no route")
    I.record_failure(store, "retention_failed", "the retention job failed", {}, T0)
    I.record_failure(store, "retention_failed", "the retention job failed", {}, T0 + HOUR)
    first, second = sorted(store.incidents(), key=lambda r: r["opened_at"])
    I.acknowledge(store, first["id"], "priya", "looking at the disk", T0 + HOUR)
    up = I.check(store, T0 + 6 * HOUR, notify=broken)["escalated"]
    assert [u["id"] for u in up] == [second["id"]]
    assert store.incident_log(second["id"])[-1]["note"].endswith("webhook failed")

# ----------------------------------------------------------------- acknowledging and closing
def test_close_needs_root_cause_action_and_a_known_cause_and_stays_closed(store):
    iid = I.record_failure(store, "retention_failed", "the retention job failed", {}, T0)[0]["id"]
    with pytest.raises(A.ApplicationError, match="cause must be"):
        I.close(store, iid, "anurag", "bad luck", ROOT, ACTION)
    with pytest.raises(A.ApplicationError, match="root cause"):
        I.close(store, iid, "anurag", "code", "a bug", ACTION)
    with pytest.raises(A.Refused, match="agent"):
        I.close(store, iid, AGENT, "code", ROOT, ACTION)
    row = I.close(store, iid, "anurag", "code", ROOT, ACTION, T0 + HOUR)
    assert (row["status"], row["cause"], row["closed_by"], row["acknowledged_by"]) == ("closed", "code", "anurag", "anurag")
    with pytest.raises(A.Refused, match="closed"):
        I.close(store, iid, "anurag", "code", ROOT, ACTION)
    with pytest.raises(A.Refused, match="closed"):
        I.acknowledge(store, iid, "priya", "too late")
    assert I.check(store, T0 + 10 * HOUR)["escalated"] == []

# ----------------------------------------------------------------- the routes
def test_routes_who_may_do_what(store):
    c = TestClient(create_app(store, users=U_A | U_P | U_G, readers={}))
    r = c.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": True, "reason": "bureau returns wrong scores"},
               headers=HP)
    assert r.status_code == 200
    rows = c.get("/governance/incidents", headers=HP).json()["incidents"]
    assert kinds(rows) == ["switch_on"]                                  # opened at once by the flip, not the hourly job
    iid = rows[0]["id"]
    assert c.post("/governance/incidents/check", headers=HP).status_code == 403
    assert c.post("/governance/incidents/check", headers=HA).json() == {"opened": [], "escalated": []}
    assert c.get("/governance/incidents", headers=HG).status_code == 403  # the agent: not on its allowlist
    assert c.post(f"/governance/incidents/{iid}/acknowledge", json={"note": "checking the bureau feed"},
                  headers=HP).json()["status"] == "acknowledged"
    body = {"cause": "external", "root_cause": ROOT, "action": ACTION}
    assert c.post(f"/governance/incidents/{iid}/close", json=body, headers=HP).status_code == 403
    assert c.post(f"/governance/incidents/{iid}/close", json={**body, "cause": "gremlins"}, headers=HA).status_code == 422
    done = c.post(f"/governance/incidents/{iid}/close", json=body, headers=HA).json()
    assert done["status"] == "closed" and done["root_cause"] == ROOT
    one = c.get(f"/governance/incidents/{iid}", headers=HP).json()
    assert [x["what"] for x in one["log"]] == ["opened", "acknowledged", "closed"]
    assert c.get("/governance/incidents/I-999", headers=HP).status_code == 404
    assert c.post(f"/governance/incidents/{iid}/acknowledge", json={"note": "again"}, headers=HP).status_code == 409
    # the agent's refused call above (GET /governance/incidents) is itself an incident
    assert kinds(c.post("/governance/incidents/check", headers=HA).json()["opened"]) == ["agent_refused"]
    c.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": False, "reason": "bureau feed fixed"}, headers=HA)

def test_the_hourly_job_runs_and_survives_a_failure(store):
    calls = []
    async def sleep(_):
        calls.append(1)
        if len(calls) == 2:
            raise asyncio.CancelledError
    store.switch_set("KILL_SWITCH_BUREAU", True, "priya", "officer", "bureau returns wrong scores")
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(_incidents_hourly(store, sleep=sleep))
    assert kinds(store.incidents()) == ["switch_on"] and len(calls) == 2
    broken = A.Store()
    broken.close()                                                       # every read fails: logged, the loop goes on
    calls.clear()
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(_incidents_hourly(broken, sleep=sleep))
    assert len(calls) == 2
