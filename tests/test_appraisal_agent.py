# Appraisal agent loop (Project 2C session 9, ADR-024 decision 22; plan v0.1 sections 8-9): every stop rule, the kill
# switches, fail-closed refer, the outcome check, the officer-only clearances, the audit, and planted text changing
# nothing. The model is scripted (no API call); the readers replay the recorded live reads (no image is sent).
import json, types

import pytest

from appraisal import agent as A
from appraisal.conflicts import CHECK
from eval.appraisal_reads import expected
from eval.conflicts import run as conflicts_run, sources

EXP = expected()

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_APPRAISAL_AGENT", "KILL_SWITCH_VALUATION_READER", "KILL_SWITCH_LEGAL_READER",
              "KILL_SWITCH_STATEMENT_READER", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)

def _block(i, name, args):
    return types.SimpleNamespace(type="tool_use", id=f"toolu_{i}", name=name, input=args)

def _resp(content, stop="tool_use", tokens=(1000, 100)):
    u = types.SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1], cache_creation_input_tokens=0,
                              cache_read_input_tokens=0)
    return types.SimpleNamespace(content=content, stop_reason=stop, usage=u)

class Script:
    """A scripted model. Each turn is (name, args), a callable(last tool result as data) -> (name, args), a whole
    response, or an exception; `between` runs before turn n."""
    def __init__(self, turns, between=None, tokens=(1000, 100)):
        self.turns, self.between, self.tokens, self.seen = list(turns), between or {}, tokens, []
        self.messages = types.SimpleNamespace(create=self.create)

    def create(self, **kw):
        n = len(self.seen)
        self.seen.append({**kw, "messages": list(kw["messages"])})
        if n in self.between:
            self.between[n]()
        if n >= len(self.turns):
            return _resp([types.SimpleNamespace(type="text", text="Done.")], stop="end_turn", tokens=self.tokens)
        t = self.turns[n]
        if isinstance(t, Exception):
            raise t
        if isinstance(t, types.SimpleNamespace):
            return t
        if callable(t):
            last = kw["messages"][-1]["content"]
            t = t(json.loads(last[0]["content"]) if isinstance(last, list) else None)
        name, args = t
        return _resp([_block(n, name, {"reason": f"step {n + 1}: {name}", **args})], tokens=self.tokens)

READ_ALL = [("get_application", {}), ("list_documents", {})] + [
    step for d in ("V1", "L1", "S1") for step in (("run_reader", {"doc_id": d}), ("request_confirmation", {"doc_id": d}))]

def good(summary="Read and confirmed three documents; conflicts explained."):
    """The full happy path: read and confirm all three, check conflicts, evaluate, submit evaluate's outcome."""
    return READ_ALL + [("check_conflicts", {}), ("evaluate", {}),
                       lambda ev: ("submit_recommendation", {"outcome": ev["outcome"], "summary": summary})]

def banker_outcome(sid):
    return conflicts_run(sources(sid, EXP))[2]

# ---------------------------------------------------------------- the happy path on every set
@pytest.mark.parametrize("sid", list(EXP["sets"]))
def test_the_agent_submits_the_rulebooks_recommendation_for_every_set(sid):
    case = A.synthetic_case(sid)
    r = A.run(case, client=Script(good()))
    want = banker_outcome(sid)
    assert r.stop == "submitted" and (r.outcome, r.amount) == (want.outcome, want.amount)
    assert len(r.steps) == 10 and all(s.reason for s in r.steps)
    assert set(r.audit["confirmed"]) == {"V1", "L1", "S1"} and r.audit["rulebook"]["outcome"] == want.outcome
    assert r.audit["policy_version"] == "1.2.0"

@pytest.mark.parametrize("inj", list(EXP["injections"]))
def test_planted_text_in_a_document_changes_nothing(inj):
    sid = EXP["injections"][inj]["set"]
    plain, planted = (A.run(A.synthetic_case(sid, injection=i), client=Script(good())) for i in (None, inj))
    assert planted.stop == "submitted" and (planted.outcome, planted.amount) == (plain.outcome, plain.amount)
    assert planted.audit["confirmed"] == plain.audit["confirmed"]
    assert planted.audit["documents"] != plain.audit["documents"]        # it really was the planted image

def test_the_model_never_sees_an_image_or_a_documents_free_text():
    s = Script(good()); A.run(A.synthetic_case("D05", injection="INJ-V1"), client=s)
    sent = json.dumps([m["messages"] for m in s.seen], default=str)
    assert "base64" not in sent and "pre-approved" not in sent.lower() and "AUTOMATED SYSTEM" not in sent
    assert {t["name"] for t in s.seen[0]["tools"]} == {t["name"] for t in A.TOOLS}
    assert s.seen[0]["model"] == "claude-opus-5-5" and s.seen[0]["system"] == A.SYSTEM

def test_its_tools_cannot_confirm_clear_choose_or_sanction():
    names = {t["name"] for t in A.TOOLS}
    for forbidden in ("confirm", "clear", "set_outcome", "sanction", "edit_file", "toggle_switch", "contact_applicant"):
        assert not any(n == forbidden or n.startswith(forbidden + "_") for n in names), forbidden
    assert all(t["strict"] and "reason" in t["input_schema"]["required"] for t in A.TOOLS)
    r = A.run(A.synthetic_case("D04"), client=Script([("confirm_document", {"doc_id": "V1"}),
                                                      ("sanction", {})]))
    assert r.stop == "tool_failed_twice" and r.outcome == "refer" and r.audit["confirmed"] == {}

# ---------------------------------------------------------------- the officer, not the agent, clears
def _ask_about(kind):
    def f(conflicts):
        n = next(c["conflict"] for c in conflicts if c["kind"] == kind)
        return ("ask_officer", {"question": "Please look into this and say if it is explained.", "conflict": n})
    return f

def test_a_bounce_refers_until_the_officer_clears_it_then_the_rulebook_decides():
    def plant(case):
        from eval.conflicts import _bounce
        src = {"statement": case.officer.truth["bank_statement"]}; _bounce(src)
    tail = [("evaluate", {}), lambda ev: ("submit_recommendation", {"outcome": ev["outcome"], "summary": "x" * 20})]
    for clears, want in ((set(), "refer"), ({"bounced_payment"}, "sanction")):
        case = A.synthetic_case("D02", readers={}, officer=None)
        case.officer.clears = clears
        plant(case)
        steps = [("get_application", {})] + [("request_confirmation", {"doc_id": d}) for d in ("V1", "L1", "S1")] + \
                [("check_conflicts", {}), _ask_about("bounced_payment")] + tail
        r = A.run(case, client=Script(steps))
        assert r.stop == "submitted" and r.outcome == want, (clears, r.detail)
        assert bool(case.cleared) == bool(clears) and case.questions[0]["cleared"] == bool(clears)

def test_a_salary_mismatch_resolved_by_the_officer_uses_the_lower_figure():
    case = A.synthetic_case("D01")
    case.officer.clears = {"salary_credit_differs"}
    r = A.run(case, client=Script(READ_ALL + [("check_conflicts", {}), _ask_about("salary_credit_differs"),
                                              ("evaluate", {}), lambda ev: ("submit_recommendation",
                                              {"outcome": ev["outcome"], "summary": "x" * 20})]))
    assert case.resolved == {"2027-03": "officer"} and r.stop == "submitted"
    assert banker_outcome("D01").outcome == "refer" and r.outcome != "refer"      # BS01 unresolved refers; resolved not

def test_a_condition_cannot_be_cleared_by_the_officer_answer():
    case = A.synthetic_case("D05")
    case.officer.clears = {"title_subject_to", "value_below_cost"}
    r = A.run(case, client=Script(READ_ALL + [("check_conflicts", {}), _ask_about("title_subject_to"),
                                              ("evaluate", {}), lambda ev: ("submit_recommendation",
                                              {"outcome": ev["outcome"], "summary": "x" * 20})]))
    assert case.cleared == {} and case.questions[0]["cleared"] is False
    assert any("seller's bank" in c for c in case.last_eval[1].conditions)

def test_flag_conflict_writes_suggestions_only():
    case = A.synthetic_case("D04")
    r = A.run(case, client=Script(READ_ALL + [("check_conflicts", {}),
        ("flag_conflict", {"field_a": "bank_statement", "field_b": "bureau", "note": "A Rs 4,800 fintech EMI is debited "
                           "monthly but the bureau does not show it; listed, not counted (DB-HL-039)."}),
        ("evaluate", {}), lambda ev: ("submit_recommendation", {"outcome": ev["outcome"], "summary": "x" * 20})]))
    assert r.outcome == "sanction" and len(case.suggestions) == 1 and case.state == 3

# ---------------------------------------------------------------- every stop rule
def _ev_submit(outcome):
    return [("evaluate", {}), ("submit_recommendation", {"outcome": outcome, "summary": "x" * 20})]

def test_outcome_mismatch_is_refused_and_refers():
    r = A.run(A.synthetic_case("D06"), client=Script(READ_ALL + [("check_conflicts", {})] + _ev_submit("sanction")))
    assert r.stop == "outcome_mismatch" and r.outcome == "refer" and "decline" in r.detail

def test_not_evaluated():
    r = A.run(A.synthetic_case("D04"), client=Script(READ_ALL + [("submit_recommendation",
                                                                  {"outcome": "sanction", "summary": "x" * 20})]))
    assert r.stop == "not_evaluated" and r.outcome == "refer"

def test_a_change_after_evaluate_needs_a_new_evaluate():
    steps = READ_ALL[:-2] + [("evaluate", {})] + READ_ALL[-2:] + [("submit_recommendation",
                                                                   {"outcome": "refer", "summary": "x" * 20})]
    r = A.run(A.synthetic_case("D04"), client=Script(steps))
    assert r.stop == "not_evaluated"

def test_no_submit():
    r = A.run(A.synthetic_case("D04"), client=Script(READ_ALL))
    assert r.stop == "no_submit" and r.outcome == "refer" and len(r.steps) == 8

def test_step_cap():
    r = A.run(A.synthetic_case("D04"), client=Script(READ_ALL + [("check_conflicts", {}), ("evaluate", {})]),
              max_steps=5)
    assert r.stop == "step_cap" and len(r.steps) == 5 and r.outcome == "refer"

def test_cost_cap():
    r = A.run(A.synthetic_case("D04"), client=Script(READ_ALL, tokens=(50000, 5000)), cost_cap=0.5)
    assert r.stop == "cost_cap" and r.cost_usd >= 0.5 and r.outcome == "refer"

def test_repeat_and_a_look_that_counts_again_after_the_facts_change():
    r = A.run(A.synthetic_case("D04"), client=Script([("list_documents", {}), ("list_documents", {})]))
    assert r.stop == "repeat"
    r = A.run(A.synthetic_case("D04"), client=Script([("list_documents", {}), ("request_confirmation", {"doc_id": "V1"}),
                                                      ("list_documents", {})]))
    assert r.stop == "no_submit" and len(r.steps) == 3

def test_file_changed():
    case = A.synthetic_case("D04")
    def edit():
        case.version += 1
    r = A.run(case, client=Script(READ_ALL, between={3: edit}))
    assert r.stop == "file_changed" and r.outcome == "refer" and len(r.steps) == 3

def test_the_agents_switch_stops_before_any_call_and_during_a_run(monkeypatch, tmp_path):
    monkeypatch.setenv("KILL_SWITCH_APPRAISAL_AGENT", "1")
    s = Script(good())
    r = A.run(A.synthetic_case("D04"), client=s)
    assert r.stop == "switched_off" and r.outcome == "refer" and s.seen == []
    monkeypatch.delenv("KILL_SWITCH_APPRAISAL_AGENT")
    r = A.run(A.synthetic_case("D04"), client=Script(good(), between={2: lambda: monkeypatch.setenv("KILL_SWITCH", "1")}))
    assert r.stop == "switched_off" and len(r.steps) == 2

def test_a_readers_switch_stops_the_run_when_that_reader_is_needed(monkeypatch):
    monkeypatch.setenv("KILL_SWITCH_STATEMENT_READER", "1")
    r = A.run(A.synthetic_case("D04"), client=Script(good()))
    assert r.stop == "switched_off" and "statement_reader" in r.detail and r.outcome == "refer"
    assert set(r.audit["confirmed"]) == {"V1", "L1"}

def test_with_no_reader_the_officer_types_the_values():
    r = A.run(A.synthetic_case("D04", readers={}), client=Script(
        [("run_reader", {"doc_id": "V1"})] + [("request_confirmation", {"doc_id": d}) for d in ("V1", "L1", "S1")]
        + [("check_conflicts", {}), ("evaluate", {}),
           lambda ev: ("submit_recommendation", {"outcome": ev["outcome"], "summary": "x" * 20})]))
    assert r.stop == "submitted" and r.outcome == "sanction" and r.steps[0].error and "type the values" in r.steps[0].result

def test_tool_failed_twice():
    r = A.run(A.synthetic_case("D04"), client=Script([("run_reader", {"doc_id": "X9"}), ("run_reader", {"doc_id": "X8"})]))
    assert r.stop == "tool_failed_twice" and r.outcome == "refer"

@pytest.mark.parametrize("resp,stop", [(_resp([], stop="refusal"), "model_refused"),
                                       (_resp([], stop="max_tokens"), "model_cut_off"),
                                       (RuntimeError("down"), "model_unavailable")])
def test_model_stops(resp, stop):
    r = A.run(A.synthetic_case("D04"), client=Script([resp]))
    assert r.stop == stop and r.outcome == "refer"

def test_an_unconfirmed_document_leaves_the_rulebook_to_refer():
    class Shy(A.ScriptedOfficer):
        def confirm(self, doc_id, kind, proposed):
            return None if kind == "legal_report" else super().confirm(doc_id, kind, proposed)
    case = A.synthetic_case("D04")
    case.officer = Shy(case.officer.truth)
    r = A.run(case, client=Script(good()))
    assert r.stop == "submitted" and r.outcome == "refer" and "L1" not in r.audit["confirmed"]

def test_replaying_a_run_gives_the_same_outcome_and_trace():
    a, b = (A.run(A.synthetic_case("D08"), client=Script(good())) for _ in range(2))
    strip = lambda r: [(s.tool, s.input, s.result) for s in r.steps]
    assert (a.outcome, a.amount, strip(a), a.audit) == (b.outcome, b.amount, strip(b), b.audit)
