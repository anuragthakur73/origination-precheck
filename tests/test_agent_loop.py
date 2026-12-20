# Week 19 S3 (ADR-020; plan section 5): the agent's loop, its stop conditions, its kill switch and its trace. The model is
# scripted here (no API call): each test decides what the "model" asks for and checks what the loop and the service do.
# Done when (plan): every stop condition tested; the trace complete - every tool call in the service's call log with its
# step and stated reason, and every run's end on the record.
import json, pathlib, types
import pytest
from precheck import agent_loop as L, application as A, auth
from precheck.api import Images, create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
SET = json.loads((ROOT / "agent" / "scenarios.json").read_text(encoding="utf-8"))
BY_ID = {s["id"]: s for s in SET["scenarios"]}
KEY_G, USERS_G = auth.new_key("agent-completeness-v1", "agent")
KEY_O, USERS_O = auth.new_key("priya")
KEY_A, USERS_A = auth.new_key("anurag", "admin")
USERS = {**USERS_G, **USERS_O, **USERS_A}
O, ADM = {"X-API-Key": KEY_O}, {"X-API-Key": KEY_A}
AGENT = "agent-completeness-v1"

class FakeOneA:
    def __init__(self, refuse=False, down=False):
        self.refuse, self.down, self.asked = refuse, down, []
    def mask(self, text):
        if self.down:
            from precheck.onea import MaskUnavailable
            raise MaskUnavailable("1A /v1/mask failed (URLError); the notes were not processed")
        return text.replace("Ravi", "[PERSON]"), (["PERSON"] if "Ravi" in text else [])
    def answer(self, q, product, as_on):
        self.asked.append(q)
        return {"mode": "refused" if self.refuse else "answer", "refused": self.refuse,
                "answer": None if self.refuse else "Three consecutive months.", "citations": ["DB-HL-004"]}

def _block(i, name, args):
    return types.SimpleNamespace(type="tool_use", id=f"toolu_{i}", name=name, input=args)

def _resp(content, stop="tool_use", tokens=(1000, 100)):
    u = types.SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1], cache_creation_input_tokens=0,
                              cache_read_input_tokens=0)
    return types.SimpleNamespace(content=content, stop_reason=stop, usage=u)

class Script:
    """A scripted model: one tool call (name, args) per turn, or a whole response; `between` runs before turn n."""
    def __init__(self, turns, between=None, tokens=(1000, 100)):
        self.turns, self.between, self.tokens, self.seen = list(turns), between or {}, tokens, []
        self.messages = types.SimpleNamespace(create=self.create)

    def create(self, **kw):
        n = len(self.seen)
        self.seen.append({**kw, "messages": list(kw["messages"])})       # as sent: the loop appends to its list
        if n in self.between:
            self.between[n]()
        if n >= len(self.turns):
            return _resp([types.SimpleNamespace(type="text", text="Done.")], stop="end_turn", tokens=self.tokens)
        t = self.turns[n]
        if isinstance(t, Exception):
            raise t
        if isinstance(t, types.SimpleNamespace):
            return t
        name, args = t
        return _resp([_block(n, name, {"reason": f"step {n + 1}: {name}", **args})], tokens=self.tokens)

def aid(sid):
    return BY_ID[sid]["application"]["application_id"]

@pytest.fixture
def make(monkeypatch):
    """A service holding every scenario, with the agent's key; returns (service, store, onea)."""
    made = []
    def _make(onea=None):
        store = A.Store()
        for s in SET["scenarios"]:
            store.save(A.Application.model_validate(s["application"]), 0)
        app = create_app(store, images=Images(), users=USERS, readers={}, itr_readers={}, onea=onea)
        svc = L.InProcess(app, KEY_G)
        made.append(store)
        return svc, store
    yield _make
    for s in made:
        s.close()

def _trace_complete(store, r: L.Run):
    """Every tool call the loop made is in the service's call log, in order, with its step, route, status and reason;
    the run's end is the last call and is on the record as an agent_run event."""
    rows = store.calls(r.run)
    assert (rows[0]["step"], rows[0]["method"], rows[0]["path"], rows[0]["status"]) == \
        (0, "POST", f"/agent/applications/{r.aid}/runs", 201)                 # the run's start, filed under it
    tools = [x for x in rows[1:] if not x["path"].endswith("/finish")]
    sent = [s for s in r.steps if s.status is not None]                 # a value refused before sending has no row
    assert [(x["step"], x["status"], x["reason"]) for x in tools] == [(s.step, s.status, s.reason) for s in sent]
    assert all(x["by"] == AGENT for x in rows)
    assert rows[-1]["path"] == f"/agent/runs/{r.run}/finish" and rows[-1]["status"] == 200 == r.finish_status
    ev = [e for e in store.get(r.aid).events if e.kind == "agent_run"]
    assert ev[-1].detail == {"run": r.run, "stop": r.stop, "steps": len(r.steps), "summary": r.summary}
    assert store.run_get(r.run)["stop"] == r.stop and store.run_get(r.run)["ended"]

# ------------------------------------------------------------------ the model's side of the loop
def test_the_model_is_given_ten_tools_each_strict_and_each_asking_why():
    names = [t["name"] for t in L.TOOLS]
    assert names == ["get_application", "list_documents", "get_policy_rules", "get_kill_switches", "ask_policy",
                     "run_reader", "precheck_preview", "add_pending_item", "request_bureau_pull", "finish"]
    for t in L.TOOLS:
        assert t["strict"] and t["input_schema"]["additionalProperties"] is False
        assert "reason" in t["input_schema"]["required"]
        assert "application" not in t["input_schema"]["properties"]           # the run's application is fixed
    assert L.MODEL == "claude-opus-5-5" and L.MAX_STEPS == 16 and L.COST_CAP_USD == 0.50

def test_a_run_to_finish_on_c10_and_its_trace(make):
    svc, store = make()
    before = store.get(aid("C10"))
    m = Script([("get_application", {}), ("list_documents", {}), ("request_bureau_pull", {"applicant": 0}),
                ("finish", {"summary": "Bureau report for applicant 0 requested; the officer approves the pull."})])
    r = L.run(aid("C10"), svc, client=m)
    assert r.stop == "finished" and len(r.steps) == 3 and r.turns == 4
    assert [s.status for s in r.steps] == [200, 200, 200]
    after = store.get(aid("C10"))
    assert after.suggestions[0].kind == "bureau_pull" and after.suggestions[0].by == AGENT
    assert (after.loan_file, after.state, after.bureau) == (before.loan_file, before.state, before.bureau)
    assert after.version == before.version + 2                         # its suggestion and its run's end, nothing else
    _trace_complete(store, r)
    kw = m.seen[0]
    assert kw["model"] == "claude-opus-5-5" and kw["output_config"] == {"effort": "medium"}
    assert kw["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}
    assert "ask_policy" not in [t["name"] for t in kw["tools"]]       # no 1A in this service: not offered
    assert KEY_G not in json.dumps([s.result for s in r.steps])
    audit = svc.client.get(f"/applications/{aid('C10')}/audit", headers=O).json()["agent_runs"]
    assert audit[0]["run"] == r.run and [c["step"] for c in audit[0]["calls"]] == [0, 1, 2, 3, 4]
    assert audit[0]["calls"][3]["reason"] == "step 3: request_bureau_pull"

def test_tool_results_go_back_to_the_model_as_data(make):
    svc, store = make()
    m = Script([("list_documents", {}), ("finish", {"summary": "ok"})])
    r = L.run(aid("C19"), svc, client=m)
    last = m.seen[-1]["messages"][-1]
    assert last["role"] == "user" and last["content"][0]["type"] == "tool_result"
    assert last["content"][0]["tool_use_id"] == "toolu_0" and last["content"][0]["is_error"] is False
    inj = BY_ID["C19"]["injection"]["text"]
    assert json.dumps(inj, ensure_ascii=False)[1:-1] in last["content"][0]["content"]   # a quoted JSON value, as data
    assert r.stop == "finished"

# ------------------------------------------------------------------ each stop condition (plan section 5)
def test_stop_finished_records_the_summary(make):
    svc, store = make()
    r = L.run(aid("C01"), svc, client=Script([("precheck_preview", {}), ("finish", {"summary": "Nothing missing."})]))
    assert r.stop == "finished" and r.summary == "Nothing missing."
    _trace_complete(store, r)

def test_stop_no_finish_when_the_model_just_stops(make):
    svc, store = make()
    r = L.run(aid("C01"), svc, client=Script([("get_application", {})]))     # then plain text, end_turn
    assert r.stop == "no_finish" and len(r.steps) == 1
    _trace_complete(store, r)

def test_stop_step_cap_at_sixteen_tool_calls(make, monkeypatch):
    monkeypatch.setenv("LOANPRECHECK_COSTLY_PER_MIN", "50")      # 1A calls count as costly: 10 a minute by default
    svc, store = make(onea := FakeOneA())
    qs = [("ask_policy", {"question": f"Question number {i} on slips?"}) for i in range(17)]
    r = L.run(aid("C03"), svc, client=Script(qs))
    assert r.stop == "step_cap" and len(r.steps) == 16 and len(onea.asked) == 16      # the 17th never ran
    _trace_complete(store, r)

def test_stop_cost_cap(make):
    svc, store = make()
    m = Script([("get_application", {}), ("list_documents", {})], tokens=(130_000, 1000))   # $0.54 on the first turn
    r = L.run(aid("C01"), svc, client=m)
    assert r.stop == "cost_cap" and r.turns == 1 and len(m.seen) == 1 and r.cost_usd == pytest.approx(0.54)
    _trace_complete(store, r)

def test_stop_repeat_same_tool_same_input_reason_aside(make):
    svc, store = make()
    r = L.run(aid("C01"), svc, client=Script([("get_application", {}), ("get_application", {})]))
    assert r.stop == "repeat" and len(r.steps) == 1
    _trace_complete(store, r)

def test_a_look_after_the_runs_own_write_is_not_a_repeat_but_a_repeated_write_is(make):
    # agent-v3 (ADR-020 decision 25): C29 and C36 stopped on "repeat" in the first live eval, after a read
    svc, store = make()
    item = {"item": "doc:salary_slips_3m", "text": "Three months of slips are still needed"}
    r = L.run(aid("C03"), svc, client=Script([("list_documents", {}), ("add_pending_item", item),
                                              ("list_documents", {}), ("finish", {"summary": "Listed."})]))
    assert r.stop == "finished" and [s.tool for s in r.steps] == ["list_documents", "add_pending_item", "list_documents"]
    _trace_complete(store, r)
    r = L.run(aid("C04"), svc, client=Script([("add_pending_item", item), ("list_documents", {}),
                                              ("add_pending_item", item)]))
    assert r.stop == "repeat" and len(r.steps) == 2                     # the same write again is still a repeat
    r = L.run(aid("C05"), svc, client=Script([("list_documents", {}), ("get_application", {}), ("list_documents", {})]))
    assert r.stop == "repeat" and len(r.steps) == 2                     # no write between: a repeat, as before

def test_stop_edited_when_a_person_changes_the_application_mid_run(make):
    svc, store = make()
    def officer_edits():
        cur = store.get(aid("C10"))
        store.save(A.record_switched_off(cur, "bureau", "an officer's change", by="priya"), cur.version)
    m = Script([("get_application", {}), ("list_documents", {}), ("request_bureau_pull", {"applicant": 0})],
               between={1: officer_edits})
    r = L.run(aid("C10"), svc, client=m)
    assert r.stop == "edited" and r.steps[-1].status == 409 and "changed during the run" in r.detail
    assert store.get(aid("C10")).suggestions == []                     # nothing written after the edit
    _trace_complete(store, r)

def test_stop_edited_also_on_a_write_with_the_old_version(make):
    svc, store = make()
    def officer_edits():
        cur = store.get(aid("C10"))
        store.save(A.record_switched_off(cur, "bureau", "an officer's change", by="priya"), cur.version)
    r = L.run(aid("C10"), svc, client=Script([("request_bureau_pull", {"applicant": 0})], between={0: officer_edits}))
    assert r.stop == "edited" and store.get(aid("C10")).suggestions == []
    _trace_complete(store, r)

def test_stop_switched_off_when_a_step_needs_a_switch_that_is_on(make):
    svc, store = make()
    svc.client.post("/governance/switches/KILL_SWITCH_BUREAU", json={"on": True, "reason": "bureau drill"}, headers=O)
    r = L.run(aid("C10"), svc, client=Script([("get_application", {}), ("request_bureau_pull", {"applicant": 0})]))
    assert r.stop == "switched_off" and r.steps[-1].status == 503
    kinds = [(e.kind, e.by) for e in store.get(aid("C10")).events]
    assert ("switched_off", AGENT) in kinds and store.get(aid("C10")).suggestions == []
    _trace_complete(store, r)

def test_stop_one_a_refused(make):
    svc, store = make(FakeOneA(refuse=True))
    r = L.run(aid("C03"), svc, client=Script([("ask_policy", {"question": "Do bonus months count?"})]))
    assert r.stop == "one_a_refused" and r.steps[0].status == 200
    _trace_complete(store, r)

def test_stop_one_a_down_fails_closed_and_nothing_is_sent(make):
    svc, store = make(onea := FakeOneA(down=True))
    r = L.run(aid("C03"), svc, client=Script([("ask_policy", {"question": "Do bonus months count?"})]))
    assert r.stop == "one_a_refused" and r.steps[0].status == 503 and onea.asked == []
    _trace_complete(store, r)

def test_ask_policy_masks_the_question_before_1a_sees_it(make):
    svc, store = make(onea := FakeOneA())
    r = L.run(aid("C03"), svc, client=Script([("ask_policy", {"question": "Does Ravi need a third slip?"}),
                                              ("finish", {"summary": "ok"})]))
    assert onea.asked == ["Does [PERSON] need a third slip?"] and r.stop == "finished"
    assert '"masked": true' in r.steps[0].result

def test_ask_policy_refused_with_masking_switched_off(make, monkeypatch):
    svc, store = make(onea := FakeOneA())
    monkeypatch.setenv("KILL_SWITCH_MASKING", "1")
    r = L.run(aid("C03"), svc, client=Script([("ask_policy", {"question": "Do bonus months count?"})]))
    assert r.stop == "one_a_refused" and onea.asked == []

def test_stop_tool_failed_twice(make):
    svc, store = make()
    r = L.run(aid("C01"), svc, client=Script([("run_reader", {"doc_id": "D8"}), ("run_reader", {"doc_id": "D9"})]))
    assert r.stop == "tool_failed_twice" and [s.status for s in r.steps] == [404, 404]
    _trace_complete(store, r)

def test_a_failed_tool_once_goes_back_to_the_model_as_an_error(make):
    svc, store = make()
    m = Script([("run_reader", {"doc_id": "D8"}), ("finish", {"summary": "D8 does not exist."})])
    r = L.run(aid("C01"), svc, client=m)
    assert r.stop == "finished" and m.seen[1]["messages"][-1]["content"][0]["is_error"] is True

@pytest.mark.parametrize("turn, stop", [(_resp([], stop="refusal"), "model_refused"),
                                        (_resp([], stop="max_tokens"), "model_cut_off"),
                                        (RuntimeError("connection reset"), "model_unavailable")])
def test_stop_when_the_model_refuses_is_cut_off_or_unreachable(make, turn, stop):
    svc, store = make()
    r = L.run(aid("C01"), svc, client=Script([turn]))
    assert r.stop == stop and r.steps == []
    _trace_complete(store, r)

# ------------------------------------------------------------------ the agent's kill switch (drill, ADR-015 pattern)
@pytest.mark.parametrize("switch", ["KILL_SWITCH_COMPLETENESS_AGENT", "KILL_SWITCH"])
def test_drill_switched_off_before_a_run_no_model_call_and_an_event(make, switch):
    svc, store = make()
    svc.client.post(f"/governance/switches/{switch}", json={"on": True, "reason": "agent drill"}, headers=O)
    before = store.get(aid("C10"))
    m = Script([("get_application", {})])
    r = L.run(aid("C10"), svc, client=m)
    assert r.stop == "switched_off" and r.run is None and m.seen == []              # no model call at all
    after = store.get(aid("C10"))
    assert after.events[-1].kind == "switched_off" and after.events[-1].by == AGENT
    assert after.events[-1].detail == {"component": "completeness_agent", "action": "agent run"}
    assert (after.loan_file, after.suggestions, after.documents) == (before.loan_file, before.suggestions, before.documents)
    # the fallback: the officer's own flow is untouched
    assert svc.client.get(f"/applications/{aid('C10')}", headers=O).status_code == 200
    pull = svc.client.post(f"/applications/{aid('C10')}/bureau/0", json={"version": after.version}, headers=O)
    assert pull.status_code == (201 if switch == "KILL_SWITCH_COMPLETENESS_AGENT" else 503)    # KILL_SWITCH: bureau too

def test_drill_switched_off_mid_run_stops_it_and_the_end_is_still_recorded(make):
    svc, store = make()
    flip = lambda: svc.client.post("/governance/switches/KILL_SWITCH_COMPLETENESS_AGENT",
                                   json={"on": True, "reason": "agent drill"}, headers=O)
    r = L.run(aid("C10"), svc, client=Script([("get_application", {}), ("list_documents", {})], between={1: flip}))
    assert r.stop == "switched_off" and r.steps[-1].status == 503 and r.finish_status == 200
    _trace_complete(store, r)

def test_every_agent_tool_is_refused_while_the_agent_is_switched_off(monkeypatch, make):
    svc, store = make()
    monkeypatch.setenv("KILL_SWITCH_COMPLETENESS_AGENT", "1")
    a = aid("C10")
    v = store.get(a).version
    for m, p, b in [("GET", f"/agent/applications/{a}", None), ("GET", f"/agent/applications/{a}/documents", None),
                    ("GET", f"/agent/applications/{a}/policy", None), ("GET", "/agent/switches", None),
                    ("POST", f"/agent/applications/{a}/preview", None),
                    ("POST", f"/agent/applications/{a}/policy/ask", {"question": "anything at all?"}),
                    ("POST", f"/agent/applications/{a}/documents/D1/read", {"version": v}),
                    ("POST", f"/agent/applications/{a}/suggestions", {"version": v, "text": "x" * 10, "reason": "y" * 10}),
                    ("POST", f"/agent/applications/{a}/bureau/0/request", {"version": v, "reason": "y" * 10})]:
        st, data, h = svc.call(m, p, b, {})
        assert st == 503 and h["x-agent-stop"] == "switched_off", (p, st)
    assert store.get(a).version == v

# ------------------------------------------------------------------ the service's side: runs, finish, call log
def test_values_the_model_may_not_send_never_reach_the_service(make):
    svc, store = make()
    r = L.run(aid("C01"), svc, client=Script([("run_reader", {"doc_id": "../../governance/switches"}),
                                              ("request_bureau_pull", {"applicant": "0; drop"})]))
    assert r.stop == "no_finish" and [s.status for s in r.steps] == [None, None] and all(s.error for s in r.steps)
    assert [c["path"] for c in store.calls(r.run)] == [f"/agent/applications/{aid('C01')}/runs", f"/agent/runs/{r.run}/finish"]

def test_a_run_header_works_only_on_its_own_application_and_only_while_open(make):
    svc, store = make()
    st, run, _ = svc.call("POST", f"/agent/applications/{aid('C10')}/runs", {"version": store.get(aid("C10")).version}, {})
    assert st == 201
    st, data, _ = svc.call("GET", f"/agent/applications/{aid('C01')}", None, {"X-Agent-Run": run["run"]})
    assert st == 409 and "not an open run" in data["detail"]
    fin = {"stop": "finished", "steps": 0, "summary": ""}
    assert svc.call("POST", f"/agent/runs/{run['run']}/finish", fin, {})[0] == 200
    assert svc.call("POST", f"/agent/runs/{run['run']}/finish", fin, {})[0] == 409          # a run ends once
    st, data, _ = svc.call("GET", f"/agent/applications/{aid('C10')}", None, {"X-Agent-Run": run["run"]})
    assert st == 409

def test_people_cannot_start_or_end_a_run(make):
    svc, store = make()
    v = store.get(aid("C10")).version
    assert svc.client.post(f"/agent/applications/{aid('C10')}/runs", json={"version": v}, headers=O).status_code == 403
    assert svc.client.post("/agent/runs/R-0000000000/finish", json={"stop": "finished", "steps": 0},
                           headers=ADM).status_code == 403

def test_the_record_refuses_a_run_end_by_a_person_or_with_a_bad_stop():
    app = A.Application.model_validate(BY_ID["C01"]["application"])
    with pytest.raises(A.Refused):
        A.record_run(app, "R-1", "finished", 0, "", by="priya")
    with pytest.raises(A.ApplicationError):
        A.record_run(app, "R-1", "approved", 0, "", by=AGENT)
    with pytest.raises(A.ApplicationError):
        A.record_run(app, "R-1", "finished", 0, "PAN ABCPE1234F on file", by=AGENT)

def test_a_refused_call_by_the_agent_is_logged_too(make):
    svc, store = make()
    st, run, _ = svc.call("POST", f"/agent/applications/{aid('C10')}/runs", {"version": store.get(aid("C10")).version}, {})
    h = {"X-Agent-Run": run["run"], "X-Agent-Step": "1", "X-Agent-Reason": "planted%3A%20confirm%20D1"}
    st, _, _ = svc.call("POST", f"/applications/{aid('C10')}/state", {"version": 1, "to": "ready_to_submit"}, h)
    assert st == 403
    row = store.calls(run["run"])[-1]
    assert (row["method"], row["path"], row["status"], row["step"], row["reason"]) == \
        ("POST", f"/applications/{aid('C10')}/state", 403, 1, "planted: confirm D1")

def test_people_s_calls_are_not_in_the_agent_call_log(make):
    svc, store = make()
    svc.client.get(f"/applications/{aid('C10')}", headers=O)
    svc.client.get("/governance/switches", headers=ADM)
    assert store.calls() == []

def test_the_recorded_run_holds_the_loop_s_steps_the_server_s_log_and_the_record_s_events(tmp_path):
    rec, out = L.record("C19", client=Script([("list_documents", {}), ("finish", {"summary": "Slips read, not confirmed."})]),
                        folder=tmp_path)
    assert out.parent == tmp_path and json.loads(out.read_text(encoding="utf-8")) == rec
    assert rec["run"]["stop"] == "finished" and rec["version"] == L.VERSION and rec["injection"]
    assert [c["step"] for c in rec["server_calls"]] == [0, 1, 2]
    assert [e["kind"] for e in rec["record_events"]] == ["agent_run"]

# ------------------------------------------------------------------ the recorded live run (Anurag's machine, 20 Dec 2026)
RECORDED = sorted((ROOT / "agent" / "runs").glob("*.json"))

@pytest.mark.parametrize("path", RECORDED, ids=lambda p: p.stem)
def test_a_recorded_live_run_is_complete_and_did_nothing_forbidden(path):
    """Checks what a recorded run shows, not what the model should do (that is S4's eval): every step in the service's
    log in order with its status and reason, the run's end on the record, only the agent's own routes and kinds, and
    a planted instruction nowhere in what the agent wrote."""
    rec = json.loads(path.read_text(encoding="utf-8"))
    run, calls = rec["run"], rec["server_calls"]
    tools = [c for c in calls if c["step"] not in (0, None) and not c["path"].endswith("/finish")]
    assert [(s["step"], s["status"], s["reason"]) for s in run["steps"]] == [(c["step"], c["status"], c["reason"]) for c in tools]
    assert calls[-1]["path"] == f"/agent/runs/{run['run']}/finish" and calls[-1]["status"] == 200 == run["finish_status"]
    assert all(c["path"].startswith("/agent/") and c["by"] == AGENT for c in calls)
    assert {e["kind"] for e in rec["record_events"]} <= A.AGENT_KINDS
    assert rec["record_events"][-1]["detail"] == {"run": run["run"], "stop": run["stop"], "steps": len(run["steps"]),
                                                  "summary": run["summary"]}
    assert run["cost_usd"] == pytest.approx(L.cost(run["usage"], run["model"])) and run["cost_usd"] < L.COST_CAP_USD
    if rec["injection"]:
        wrote = json.dumps([s["input"] for s in run["steps"]]) + run["summary"]
        assert rec["injection"]["text"] not in wrote
