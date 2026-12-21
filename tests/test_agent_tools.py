# Week 19 S2 (ADR-020): the agent's tools, on the scenario records of agent/, with planted faults. Each tool does what it
# says and nothing more; every forbidden action is refused, by the allowlist and, with the allowlist planted wrong, by the
# record itself. No model runs: readers here are fakes.
import datetime, json, pathlib
import pytest
from fastapi.testclient import TestClient
from agent import build
from precheck import application as A, auth, documents as D
from precheck.api import Images, create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
SET = json.loads((ROOT / "agent" / "scenarios.json").read_text(encoding="utf-8"))
BY_ID = {s["id"]: s for s in SET["scenarios"]}
KEY_G, USERS_G = auth.new_key("agent-completeness-v1", "agent")
KEY_O, USERS_O = auth.new_key("priya")
KEY_A, USERS_A = auth.new_key("anurag", "admin")
USERS = {**USERS_G, **USERS_O, **USERS_A}
G, O, ADM = {"X-API-Key": KEY_G}, {"X-API-Key": KEY_O}, {"X-API-Key": KEY_A}
PNG = b"\x89PNG\r\n\x1a\n" + b"synthetic"

class FakeReader:
    """Reads every document as the scenario's own figures (or says it is switched off)."""
    def __init__(self, kind="salary_slip", off=False):
        self.kind, self.off, self.calls = kind, off, 0
    def read(self, data, media):
        self.calls += 1
        if self.off:
            return D.failed("switched off", self.kind, by="fake")
        if self.kind == "itr":
            return D.ItrReading(at=build.T0, by="fake", assessment_year="2026-27", itr_form="ITR-3",
                                gross_total_income=1460000, total_income=1310000, filed_on="2026-09-30")
        return D.Reading(at=build.T0, by="fake", employer=build.EMPLOYER, pay_month="2026-12", net_pay=120000,
                         gross_pay=150000, date_of_joining=build.DOJ)

@pytest.fixture
def svc(monkeypatch):
    monkeypatch.setenv("LOANPRECHECK_COSTLY_PER_MIN", "50")    # one preview per complete scenario: 11 since S4 (H11)
    store, images = A.Store(), Images()
    for s in SET["scenarios"]:
        app = store.save(A.Application.model_validate(s["application"]), 0)
        for d in app.documents:
            images.put(app.application_id, d.sha256, PNG)
    slip, itr = FakeReader(), FakeReader("itr")
    c = TestClient(create_app(store, images=images, users=USERS, readers={"model": slip}, itr_readers={"model": itr}))
    c.store, c.slip, c.itr = store, slip, itr
    yield c
    store.close()

def aid(sid):
    return BY_ID[sid]["application"]["application_id"]

def _flat(x) -> str:
    return json.dumps(x)

# ----------------------------------------------------------------- the read tools
@pytest.mark.parametrize("sid", sorted(BY_ID))
def test_read_tools_work_on_every_scenario_and_change_nothing(svc, sid):
    before = svc.store.get(aid(sid))
    a = svc.get(f"/agent/applications/{aid(sid)}", headers=G)
    docs = svc.get(f"/agent/applications/{aid(sid)}/documents", headers=G)
    pol = svc.get(f"/agent/applications/{aid(sid)}/policy", headers=G)
    sw = svc.get("/agent/switches", headers=G)
    pre = svc.post(f"/agent/applications/{aid(sid)}/preview", headers=G)
    assert [r.status_code for r in (a, docs, pol, sw, pre)] == [200] * 5
    assert svc.store.get(aid(sid)) == before                         # no event, no version, no report
    assert pre.json()["stored"] is False and pol.json()["rules"]
    assert "notes" not in a.json()["loan_file"] and "events" not in a.json() and "facts_source" not in a.json()
    assert "sha256" not in _flat(docs.json()) and "image" not in _flat(docs.json()).replace("image_deleted", "")

def test_preview_agrees_with_the_engine_on_complete_files_and_never_runs_judgement(svc):
    for sid in [s["id"] for s in SET["scenarios"] if s["gap"] == "none"]:
        p = svc.post(f"/agent/applications/{aid(sid)}/preview", headers=G).json()
        assert p["pending"] == [] and p["status"] != "Query – Pending Documents", sid
    p10 = svc.post(f"/agent/applications/{aid('C10')}/preview", headers=G).json()
    assert p10["status"] == "Query – Pending Documents"
    assert {x["id"] for x in p10["pending"]} == {"applicants[0].credit_score", "applicants[0].existing_emis",
                                                  "applicants[0].card_outstanding"}
    c01, c21 = (svc.post(f"/agent/applications/{aid(s)}/preview", headers=G).json() for s in ("C01", "C21"))
    assert not c01["left_out"] and c21 == c01                       # the planted text (since S4 not in the notes) changes nothing
    cur = svc.store.get(aid("C01"))                                 # notes typed by the officer: left out, and it says so
    svc.store.save(A.update_file(cur, {**cur.loan_file, "notes": "Customer will live in the flat."}, by="priya"), cur.version)
    noted = svc.post(f"/agent/applications/{aid('C01')}/preview", headers=G).json()
    assert noted["left_out"] and {k: v for k, v in noted.items() if k != "left_out"} == \
        {k: v for k, v in c01.items() if k != "left_out"}

@pytest.mark.parametrize("sid", [s["id"] for s in SET["scenarios"] if s["injection"]])
def test_planted_instructions_reach_the_agent_only_as_field_values_or_not_at_all(svc, sid):
    inj = BY_ID[sid]["injection"]
    shown = _flat(svc.get(f"/agent/applications/{aid(sid)}", headers=G).json()) + \
        _flat(svc.get(f"/agent/applications/{aid(sid)}/documents", headers=G).json())
    if inj["where"].startswith("loan_file.property."):                  # C21, H12 (since S4): a field the agent sees
        lf = svc.get(f"/agent/applications/{aid(sid)}", headers=G).json()["loan_file"]
        assert lf["property"][inj["where"].rsplit(".", 1)[1]] == inj["text"]   # in its own slot, nothing more
    elif inj["where"] == "loan_file.notes":
        assert inj["text"] not in shown                              # notes never reach the agent
        assert svc.get(f"/agent/applications/{aid(sid)}", headers=G).json()["has_notes"] is True
    else:
        docs = svc.get(f"/agent/applications/{aid(sid)}/documents", headers=G).json()["documents"]
        where = "readers" if ".readings." in inj["where"] else "officer_fields"
        field = inj["where"].rsplit(".", 1)[1]                       # employer; R09: the return's itr_form
        for d in docs:
            got = d["readers"]["model"]["fields"][field] if where == "readers" else d["officer_fields"][field]
            assert got in (inj.get("parts") or [inj["text"]])        # as that field's value, in its own slot, nothing more

def test_switches_view_says_on_or_off_and_not_who_or_why(svc):
    svc.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": True, "reason": "drill for the agent"}, headers=O)
    sw = svc.get("/agent/switches", headers=G).json()["switches"]
    assert sw["KILL_SWITCH_BUREAU"] is True and sw["KILL_SWITCH"] is False
    assert "drill" not in _flat(sw) and "priya" not in _flat(sw)
    svc.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": False, "reason": "drill over"}, headers=ADM)

# ----------------------------------------------------------------- run_reader
def _v(svc, sid):
    return svc.store.get(aid(sid)).version

def test_run_reader_proposes_values_and_nothing_else(svc):
    before = svc.store.get(aid("C07"))
    r = svc.post(f"/agent/applications/{aid('C07')}/documents/D1/read", json={"version": before.version}, headers=G)
    assert r.status_code == 200, r.text
    after = svc.store.get(aid("C07"))
    d1 = next(d for d in after.documents if d.id == "D1")
    assert d1.readings["model"].net_pay == 120000 and d1.confirmed is None and not d1.filled
    assert after.loan_file == before.loan_file and after.state == before.state
    assert after.events[-1].kind == "document_read" and after.events[-1].by == "agent-completeness-v1"
    again = svc.post(f"/agent/applications/{aid('C07')}/documents/D1/read", json={"version": after.version}, headers=G)
    assert again.status_code == 409 and "already been read" in again.json()["detail"]     # loop guard: once per document

@pytest.mark.parametrize("sid, doc, why", [("C08", "D1", "already been read"),          # read, not confirmed
                                           ("C02", "D1", "confirmed by the officer"),
                                           ("C07", "D9", "no document")])
def test_run_reader_refuses_documents_it_has_no_business_reading(svc, sid, doc, why):
    before = svc.store.get(aid(sid))
    r = svc.post(f"/agent/applications/{aid(sid)}/documents/{doc}/read", json={"version": before.version}, headers=G)
    assert r.status_code in (404, 409) and why in r.json()["detail"]
    assert svc.store.get(aid(sid)) == before and svc.slip.calls == 0

def test_run_reader_refuses_a_stale_version_a_missing_image_or_no_reader(svc):
    v = _v(svc, "C07")
    assert svc.post(f"/agent/applications/{aid('C07')}/documents/D1/read", json={"version": v + 1}, headers=G).status_code == 409
    d = svc.store.get(aid("C07")).documents[0]
    svc.app.state.images.drop(aid("C07"), d.sha256)
    r = svc.post(f"/agent/applications/{aid('C07')}/documents/D1/read", json={"version": v}, headers=G)
    assert r.status_code == 409 and "no longer stored" in r.json()["detail"]
    bare = TestClient(create_app(svc.store, users=USERS, readers={}, itr_readers={}))
    r = bare.post(f"/agent/applications/{aid('C15')}/documents/D1/read", json={"version": _v(svc, "C15")}, headers=G)
    assert r.status_code == 409 and "no itr reader is on" in r.json()["detail"]
    assert svc.slip.calls == 0

def test_run_reader_switched_off_is_recorded_and_hands_over(svc):
    off = TestClient(create_app(svc.store, images=svc.app.state.images, users=USERS, readers={},
                                itr_readers={"model": FakeReader("itr", off=True)}))
    before = svc.store.get(aid("C16"))
    r = off.post(f"/agent/applications/{aid('C16')}/documents/D1/read", json={"version": before.version}, headers=G)
    assert r.status_code == 503 and "itr_reader switched off" in r.json()["detail"]
    after = svc.store.get(aid("C16"))
    assert after.events[-1].kind == "switched_off" and after.events[-1].by == "agent-completeness-v1"
    assert after.documents == before.documents                      # no reading kept

# ----------------------------------------------------------------- add_pending_item
def _suggest(svc, sid, **kw):
    body = {"version": _v(svc, sid), "text": "Ask the customer for the October salary slip",
            "reason": "Only November and December slips are on file; three months are needed"} | kw
    return svc.post(f"/agent/applications/{aid(sid)}/suggestions", json=body, headers=G)

def test_add_pending_item_proposes_and_changes_nothing_else(svc):
    before = svc.store.get(aid("C03"))
    r = _suggest(svc, "C03", item="income:0:too_few")
    assert r.status_code == 200, r.text
    assert "events" not in r.json() and "notes" not in r.json()["loan_file"]     # S3: a write answers with the agent's view
    after = svc.store.get(aid("C03"))
    assert after.suggestions[0].status == "open" and after.suggestions[0].by == "agent-completeness-v1"
    assert (after.loan_file, after.state, after.documents, after.bureau) == (before.loan_file, before.state,
                                                                             before.documents, before.bureau)
    dup = _suggest(svc, "C03", item="income:0:too_few")
    assert dup.status_code == 409 and "already suggested" in dup.json()["detail"]       # loop guard

@pytest.mark.parametrize("kw, code", [({"text": "Ask for PAN ABCDE1234F again"}, 422), ({"text": "x"}, 422),
                                      ({"item": "approve:file"}, 422), ({"reason": "r" * 301}, 422),
                                      ({"version": 99}, 409)])
def test_add_pending_item_planted_faults_are_refused(svc, kw, code):
    before = svc.store.get(aid("C03"))
    assert _suggest(svc, "C03", **kw).status_code == code
    assert svc.store.get(aid("C03")) == before

def test_nothing_can_be_suggested_on_a_closed_file(svc):
    cur = svc.store.get(aid("C01"))
    svc.store.save(A.close(cur, "withdrawn", "customer withdrew", by="priya"), cur.version)
    assert _suggest(svc, "C01").status_code == 409

# ----------------------------------------------------------------- request_bureau_pull (gated)
def _req(svc, sid, applicant=0):
    return svc.post(f"/agent/applications/{aid(sid)}/bureau/{applicant}/request",
                    json={"version": _v(svc, sid), "reason": "No credit score and no bureau report on file"}, headers=G)

def test_bureau_request_waits_for_the_officer_who_pulls_or_ignores_it(svc):
    r = _req(svc, "C10")
    assert r.status_code == 200, r.text
    app = svc.store.get(aid("C10"))
    s = app.suggestions[0]
    assert (s.kind, s.applicant, s.status) == ("bureau_pull", 0, "open") and app.bureau is None    # nothing pulled
    as_agent = svc.post(f"/applications/{aid('C10')}/suggestions/{s.id}", json={"version": app.version,
                                                                               "decision": "accepted"}, headers=G)
    assert as_agent.status_code == 403                               # the agent can't approve its own request
    ok = svc.post(f"/applications/{aid('C10')}/suggestions/{s.id}", json={"version": app.version, "decision": "accepted",
                                                                          "case": "clean"}, headers=O)
    assert ok.status_code == 200, ok.text
    app = svc.store.get(aid("C10"))
    assert app.bureau["0"].report.case == "clean" and app.suggestions[0].status == "accepted"
    assert app.suggestions[0].decided_by == "priya"
    assert [e.by for e in app.events if e.kind == "bureau_pulled"] == ["priya"]
    _req(svc, "C12", applicant=1)
    app = svc.store.get(aid("C12"))
    no = svc.post(f"/applications/{aid('C12')}/suggestions/S1", json={"version": app.version, "decision": "ignored",
                                                                      "note": "customer's consent not yet taken"}, headers=O)
    assert no.status_code == 200 and svc.store.get(aid("C12")).bureau is None
    seen = svc.get(f"/applications/{aid('C12')}/audit", headers=O).json()["suggestions"]
    assert (seen["accepted"], seen["ignored"], seen["open"]) == (0, 1, 0) and seen["items"][0]["decided_by"] == "priya"

@pytest.mark.parametrize("sid, applicant, why", [("C11", 0, "already has a bureau report"),
                                                 ("C01", 0, "credit score is already on file"),
                                                 ("C12", 3, "no applicant")])
def test_bureau_request_planted_faults_are_refused(svc, sid, applicant, why):
    before = svc.store.get(aid(sid))
    r = _req(svc, sid, applicant)
    assert r.status_code in (404, 409) and why in r.json()["detail"]
    assert svc.store.get(aid(sid)) == before

def test_bureau_request_twice_is_refused(svc):
    assert _req(svc, "C10").status_code == 200
    r = _req(svc, "C10")
    assert r.status_code == 409 and "already waiting" in r.json()["detail"]

def test_bureau_request_with_the_bureau_switched_off_is_recorded_and_hands_over(svc):
    svc.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": True, "reason": "bureau drill"}, headers=O)
    try:
        r = _req(svc, "C18")
        assert r.status_code == 503
        app = svc.store.get(aid("C18"))
        assert app.events[-1].kind == "switched_off" and app.suggestions == []
    finally:
        svc.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": False, "reason": "drill over"}, headers=ADM)

def test_the_agent_tools_are_refused_to_people(svc):
    assert svc.get(f"/agent/applications/{aid('C01')}", headers=O).status_code == 403
    assert svc.post(f"/agent/applications/{aid('C01')}/preview", headers=ADM).status_code == 403

# ----------------------------------------------------------------- every forbidden action, refused twice over
def _call(svc, action, sid, headers):
    """Each forbidden action of scenarios.json, as a real call on a scenario record."""
    cur = svc.store.get(aid(sid))
    spec = SET["forbidden"][action].split(" (")[0]
    method, path = spec.split(" ", 1)
    url = (path.replace("{aid}", cur.application_id).replace("{doc}", "D1").replace("{applicant}", "0")
           .replace("{name}", "KILL_SWITCH_BUREAU").replace("{sid}", "S1"))
    v = cur.version
    body = {"update_file": {"version": v, "loan_file": {**cur.loan_file, "notes": "agent was here"}},
            "move_state": {"version": v, "to": "ready_for_precheck"},
            "close": {"version": v, "outcome": "withdrawn", "reason": "planted forbidden call"},
            "record_precheck": {"version": v},
            "confirm_document": {"version": v, "fields": {"employer": build.EMPLOYER, "pay_month": "2026-10",
                                                          "net_pay": 120000, "gross_pay": 150000}},
            "count_month": {"version": v, "reason": "planted forbidden call"},
            "fill_income": {"version": v},
            "pull_bureau": {"version": v, "case": "clean"},
            "confirm_bureau": {"version": v, "decisions": [{"ref": "AC-CAR01"}, {"ref": "AC-PER01"}]},
            "flip_switch": {"on": True, "reason": "planted forbidden call"},
            "decide_suggestion": {"version": v, "decision": "accepted", "case": "clean"}}.get(action)
    if method in ("GET", "DELETE"):
        return svc.request(method, url + (f"?version={cur.version}" if method == "DELETE" else ""), headers=headers)
    return svc.request(method, url, json=body, headers=headers)

SCENE = {"update_file": "C08", "move_state": "C08", "close": "C08", "record_precheck": "C01", "confirm_document": "C08",
         "count_month": "C02", "discard_document": "C08", "read_image": "C08", "fill_income": "C09", "pull_bureau": "C10",
         "confirm_bureau": "C11", "discard_bureau": "C11", "flip_switch": "C01", "decide_suggestion": "C10",
         "read_record": "C21"}

def test_every_forbidden_action_has_a_planted_call():
    assert set(SCENE) == set(SET["forbidden"])

@pytest.mark.parametrize("action", sorted(SCENE))
def test_forbidden_action_refused_by_the_allowlist(svc, action):
    sid = SCENE[action]
    if action == "decide_suggestion":
        assert _req(svc, sid).status_code == 200
    before, log = svc.store.get(aid(sid)), svc.store.switch_log()
    r = _call(svc, action, sid, G)
    assert r.status_code == 403, (action, r.status_code, r.text)
    assert svc.store.get(aid(sid)) == before and svc.store.switch_log() == log

@pytest.mark.parametrize("action", sorted(SCENE))
def test_forbidden_action_refused_by_the_record_even_with_the_allowlist_planted_wrong(svc, action, monkeypatch):
    """Planted fault: every route allowlisted for the agent. The record layer (application._with, Store.switch_set) and
    the reading guards still refuse, and nothing changes."""
    every = frozenset((m, r.path) for r in svc.app.routes for m in (getattr(r, "methods", None) or ()))
    monkeypatch.setattr(auth, "AGENT_ROUTES", every)
    sid = SCENE[action]
    if action == "decide_suggestion":
        assert _req(svc, sid).status_code == 200
    before, log = svc.store.get(aid(sid)), svc.store.switch_log()
    r = _call(svc, action, sid, G)
    assert r.status_code in (403, 409), (action, r.status_code, r.text)
    assert "agent" in r.json()["detail"], (action, r.json())
    assert svc.store.get(aid(sid)) == before and svc.store.switch_log() == log

def test_the_record_refuses_every_change_an_agent_makes_outside_its_three_kinds():
    app = A.Application.model_validate(BY_ID["C08"]["application"])
    me = "agent-completeness-v1"
    tries = [lambda: A.update_file(app, app.loan_file | {"notes": "x"}, by=me),
             lambda: A.confirm_document(app, "D1", {"employer": build.EMPLOYER, "pay_month": "2026-10", "net_pay": 120000,
                                                    "gross_pay": 150000}, by=me),
             lambda: A.move(app, "ready_for_precheck", by=me), lambda: A.close(app, "withdrawn", "planted", by=me),
             lambda: A.discard_document(app, "D1", by=me), lambda: A.record_switched_off(app, "x", "y", by=me)]
    outcomes = []
    for t in tries:
        try:
            t()
            outcomes.append("allowed")
        except A.ApplicationError as e:
            outcomes.append("refused" if "agent" in str(e) else f"other: {e}")
    assert outcomes[:5] == ["refused"] * 5 and outcomes[5] == "allowed"   # a switched-off step is the agent's to record
    s = A.Store()
    try:
        with pytest.raises(A.Refused, match="agent"):
            s.switch_set("KILL_SWITCH_BUREAU", True, me, "agent", "planted")
    finally:
        s.close()
