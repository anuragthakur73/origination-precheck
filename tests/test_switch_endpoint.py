# Week 17 S2 (ADR-018): kill switches through the service. Anyone signed in can turn one on; only an admin can turn it back
# off; every change is kept with who, role, when and why; a switch set by environment or file is not undone here.
import json, threading
import pytest
from fastapi.testclient import TestClient
from precheck import application as A, auth, killswitch
from precheck.api import create_app

KEY_A, U_A = auth.new_key("anurag", "admin")
KEY_P, U_P = auth.new_key("priya")
USERS = U_A | U_P
HA, HP = {"X-API-Key": KEY_A}, {"X-API-Key": KEY_P}
WHY = "reader misreads net pay on new layout"

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_BUREAU", "KILL_SWITCH_MODEL_READER", "LOANPRECHECK_RATE_PER_MIN"):
        monkeypatch.delenv(k, raising=False)

@pytest.fixture
def store():
    s = A.Store()
    yield s
    s.close()

def client(store, users=USERS):
    return TestClient(create_app(store, users=users, readers={}))

def flip(c, name, on, h=HA, reason=WHY):
    return c.post(f"/governance/switches/{name}", json={"on": on, "reason": reason}, headers=h)

def component(c, switch, h=HA):
    return next(x for x in c.get("/governance/switches", headers=h).json()["components"] if x["switch"] == switch)

# ----------------------------------------------------------------- who may do what
def test_an_officer_turns_one_on_and_it_takes_effect_at_once(store):
    c = client(store)
    assert not killswitch.off("bureau")
    r = flip(c, "KILL_SWITCH_BUREAU", True, HP)
    assert r.status_code == 200 and r.json()["on_now"] is True and r.json()["sources"] == ["service"]
    ch = r.json()["change"]
    assert (ch["by"], ch["role"], ch["reason"], ch["turned_on"]) == ("priya", "officer", WHY, True)
    assert killswitch.off("bureau") and not killswitch.off("model_reader")        # only that component
    x = component(c, "KILL_SWITCH_BUREAU")
    assert x["off"] is True and x["sources"] == ["service"] and x["last_change_in_service"]["by"] == "priya"
    # a real call is refused, and the refusal is on the application's record (ADR-015), by the caller
    a = c.post("/applications", json={"product": "home_loan", "as_on": "2027-01-15"}, headers=HA).json()
    r = c.post(f"/applications/{a['application_id']}/bureau/0", json={"version": 1}, headers=HA)
    assert r.status_code == 503
    ev = c.get(f"/applications/{a['application_id']}", headers=HA).json()["events"][-1]
    assert (ev["kind"], ev["detail"]["component"], ev["by"]) == ("switched_off", "bureau", "anurag")

def test_only_an_admin_turns_it_back_off(store):
    c = client(store)
    flip(c, "KILL_SWITCH_BUREAU", True, HP)
    r = flip(c, "KILL_SWITCH_BUREAU", False, HP)
    assert r.status_code == 403 and "only an admin" in r.json()["detail"]
    assert killswitch.off("bureau")                                               # still off
    r = flip(c, "KILL_SWITCH_BUREAU", False, HA, "layout fixed and retested")
    assert r.status_code == 200 and r.json()["on_now"] is False and not killswitch.off("bureau")
    log = c.get("/governance/switches/log", headers=HP).json()["changes"]
    assert [(x["by"], x["turned_on"]) for x in log] == [("anurag", False), ("priya", True)]     # newest first

def test_the_global_switch_stops_everything(store):
    c = client(store)
    assert flip(c, "KILL_SWITCH", True, HP).status_code == 200
    assert all(killswitch.off(s) for s in ("bureau", "model_reader", "itr_reader", "ocr_reader", "masking",
                                          "judgement_checks"))
    body = c.get("/governance/switches", headers=HA).json()
    assert body["all_off"] is True and body["all"]["sources"] == ["service"]
    assert all(x["off"] for x in body["components"])

# ----------------------------------------------------------------- refusals
def test_twice_the_same_way_is_refused(store):
    c = client(store)
    assert flip(c, "KILL_SWITCH_BUREAU", False).status_code == 409             # not on in the service
    assert flip(c, "KILL_SWITCH_BUREAU", True, HP).status_code == 200
    r = flip(c, "KILL_SWITCH_BUREAU", True, HA)
    assert r.status_code == 409 and "already on" in r.json()["detail"]
    assert len(c.get("/governance/switches/log", headers=HA).json()["changes"]) == 1

def test_a_switch_set_by_environment_is_not_undone_here(store, monkeypatch):
    c = client(store)
    monkeypatch.setenv("KILL_SWITCH_BUREAU", "1")
    assert component(c, "KILL_SWITCH_BUREAU")["sources"] == ["environment"]
    r = flip(c, "KILL_SWITCH_BUREAU", False)
    assert r.status_code == 409 and "environment" in r.json()["detail"] and "operator" in r.json()["detail"]
    assert killswitch.off("bureau")
    assert flip(c, "KILL_SWITCH_BUREAU", True, HP).status_code == 200           # both now; the admin undoes only his
    r = flip(c, "KILL_SWITCH_BUREAU", False, HA)
    assert r.status_code == 200 and r.json()["on_now"] is True and r.json()["sources"] == ["environment"]

def test_a_switch_set_by_file_is_shown(store, tmp_path):
    (tmp_path / "KILL_SWITCH_MASKING").touch()
    assert killswitch.sources("KILL_SWITCH_MASKING", tmp_path) == ["file"]

@pytest.mark.parametrize("name, reason, code", [
    ("KILL_SWITCH_NOPE", WHY, 404), ("bureau", WHY, 404), ("KILL_SWITCH_BUREAU", "no", 422),
    ("KILL_SWITCH_BUREAU", "    x    ", 422), ("KILL_SWITCH_BUREAU", "x" * 201, 422),
    ("KILL_SWITCH_BUREAU", "customer PAN ABCDE1234F misread", 422),
    ("KILL_SWITCH_BUREAU", "aadhaar 2345 6789 0123 in a note", 422)])
def test_bad_requests(store, name, reason, code):
    c = client(store)
    assert flip(c, name, True, HP, reason).status_code == code
    assert c.get("/governance/switches/log", headers=HA).json()["changes"] == []

def test_signed_out_callers_get_nothing(store):
    c = client(store)
    assert c.post("/governance/switches/KILL_SWITCH", json={"on": True, "reason": WHY}).status_code == 401
    assert c.get("/governance/switches/log").status_code == 401
    assert not killswitch.global_off()

# ----------------------------------------------------------------- it lasts, and it stays its own
def test_a_switch_survives_a_restart(tmp_path):
    db = str(tmp_path / "applications.sqlite")
    s = A.Store(db)
    flip(client(s), "KILL_SWITCH_MODEL_READER", True, HP)
    s.close()
    s2 = A.Store(db)                                                              # a new machine, same volume
    c = client(s2)
    assert killswitch.off("model_reader") and component(c, "KILL_SWITCH_MODEL_READER")["last_change_in_service"]["by"] == "priya"
    s2.close()

def test_another_store_does_not_inherit_it(store):
    flip(client(store), "KILL_SWITCH_BUREAU", True, HP)
    other = A.Store()
    client(other)
    assert not killswitch.off("bureau")
    other.close()

def test_two_people_at_once_one_wins(store, monkeypatch):
    monkeypatch.setenv("LOANPRECHECK_RATE_PER_MIN", "1000")
    c = client(store)
    codes = []
    ts = [threading.Thread(target=lambda h=h: codes.append(flip(c, "KILL_SWITCH_BUREAU", True, h).status_code))
          for h in (HA, HP) * 5]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(codes) == [200] + [409] * 9
    assert len(store.switch_log()) == 1

def test_without_auth_local_runs_can_flip_both_ways(store):
    c = client(store, users={})
    assert flip(c, "KILL_SWITCH_BUREAU", True, {}).json()["change"]["by"] == "officer"
    assert flip(c, "KILL_SWITCH_BUREAU", False, {}).status_code == 200

def test_the_log_is_append_only_in_the_code():
    """Nothing in the package updates or deletes a switch change."""
    import pathlib, re
    src = "\n".join(p.read_text(encoding="utf-8") for p in (pathlib.Path(A.__file__).parent).glob("*.py"))
    assert not re.search(r"(UPDATE|DELETE FROM)\s+switch_events", src, re.I)

def test_reads_and_writes_from_many_threads_never_break(store):
    """Found 19 Dec 2026: the store's one sqlite connection gave broken rows when threads read it at once (every model call
    now reads the switches). 8 threads read switches and applications while 2 write; nothing may fail or come back wrong."""
    a = A.create("home_loan", None)
    store.save(a, 0)
    errors, stop = [], threading.Event()
    def reader():
        while not stop.is_set():
            try:
                assert isinstance(store.switches_on(), set)
                assert store.get(a.application_id).application_id == a.application_id
                assert all("turned_on" in r for r in store.switch_log())
            except Exception as e:                                                    # pragma: no cover - reported
                errors.append(repr(e))
    def writer(name):
        for i in range(40):
            try:
                store.switch_set(name, i % 2 == 0, "anurag", "admin", "stress test flip")
            except Exception as e:                                                    # pragma: no cover - reported
                errors.append(repr(e))
    rs = [threading.Thread(target=reader) for _ in range(8)]
    ws = [threading.Thread(target=writer, args=(n,)) for n in ("KILL_SWITCH_BUREAU", "KILL_SWITCH_MASKING")]
    [t.start() for t in rs + ws]
    [t.join() for t in ws]
    stop.set()
    [t.join() for t in rs]
    assert errors == [] and len(store.switch_log(1000)) == 80 and store.switches_on() == set()
