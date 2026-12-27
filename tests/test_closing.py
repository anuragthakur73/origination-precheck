# From a sanction to the handover (phase 5, ADR-036, ADR-037). The one promise: no handover opens while anything is open.
import copy, datetime, itertools, json

import pytest
from fastapi.testclient import TestClient

from appraisal import closing as C, closing_agent as CA, service as S
from eval.closing import CASES, closing_of, judge
from precheck import application as A, auth, retention
from precheck.api import create_app
from precheck.rules import SnapshotRules
from tests.test_appraisal_agent import Script
from tests.test_kfs import GIVEN

RULES = SnapshotRules()
DAY = datetime.date(2027, 4, 15)

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_HANDOVER", "KILL_SWITCH_CLOSING_AGENT", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)

def sanctioned(sid="D05", amount=None) -> dict:
    """The record an authority leaves behind, from a synthetic set."""
    case, r, _ = S.build(sid, None)
    return {"id": "AP-0001", "case": case.case_id, "product": "home_loan", "status": "sanctioned", "terms": C.terms(case.file, r, case.rules),
            "recommendation": {"conditions": r.conditions}, "decision": {"decision": "sanction", "amount": amount or r.amount, "by": "rcb"}}

def closing(ap, upto="ready") -> dict:
    c = C.start(ap, "priya", RULES)
    if upto == "started":
        return c
    C.issue_kfs(c, copy.deepcopy(GIVEN), 5.9, "English", "priya", RULES, DAY)
    if upto == "kfs":
        return c
    C.accept_kfs(c, True, True, True, "priya", DAY)
    C.issue_letter(c, "priya", DAY)
    C.accept_letter(c, "priya", DAY)
    if upto == "ready":
        for x in C.outstanding(c):
            C.meet(c, x["id"], "seen: the original, 14 April", "priya", DAY)
    return c

@pytest.fixture
def ap():
    return sanctioned()

# ------------------------------------------------------------------ the gate
def test_a_loan_with_nothing_open_is_handed_over_once(ap):
    c = closing(ap)
    assert C.blocks(c, ap, RULES, "rca") == []
    C.hand_over(c, ap, "rca", RULES)
    assert c["status"] == "handed_over" and c["handover"]["amount"] == 8_840_000 and c["handover"]["kfs"] == c["kfs"][-1]["number"]
    with pytest.raises(C.Refused, match="handed over"):
        C.hand_over(c, ap, "rca", RULES)

def test_every_combination_of_open_conditions_keeps_it_shut(ap):
    ready = closing(ap)
    ids = [x["id"] for x in ready["conditions"] if x["stage"] == C.BEFORE]
    assert len(ids) == 5                                   # two of the legal report, insurance, agreement, charges
    for n in range(1, len(ids) + 1):
        for some in itertools.combinations(ids, n):
            c = copy.deepcopy(ready)
            for i in some:
                C.unmeet(c, i, "the paper was another flat's", "priya")
            with pytest.raises(C.Refused) as e:
                C.hand_over(c, ap, "rca", RULES)
            assert all(f"{i} is open" in str(e.value) for i in some) and c["handover"] is None and c["status"] == "open"

def _kfs(c, **kw): c["kfs"][-1].update(kw)
SPOILT = {
    "no statement": lambda c, a: c["kfs"].clear(), "statement not accepted": lambda c, a: _kfs(c, accepted=None), "statement's charge changed": lambda c, a: c["kfs"][-1]["given"]["legal"].update(amount=100),
    "statement's rate changed": lambda c, a: _kfs(c, benchmark=5.8), "accepted late": lambda c, a: _kfs(c, accepted={"on": "2027-04-30", "by": "priya"}), "accepted before it was issued": lambda c, a: _kfs(c, accepted={"on": "2027-04-01", "by": "x"}),
    "no letter": lambda c, a: c.update(letter=None), "letter not accepted": lambda c, a: c["letter"].update(accepted=None), "letter of another statement": lambda c, a: c["letter"].update(kfs="KFS-AP-0001-9"),
    "a condition taken off": lambda c, a: c["conditions"].pop(0), "insurance taken off": lambda c, a: c.update(conditions=[x for x in c["conditions"] if x["key"] != "insurance"]),
    "met without evidence": lambda c, a: c["conditions"][1].update(met={"evidence": "", "on": "2027-04-15", "by": "priya"}), "met by nobody": lambda c, a: c["conditions"][1].update(met={"evidence": "seen it", "on": "2027-04-15", "by": ""}),
    "an unknown stage": lambda c, a: c["conditions"][1].update(stage="later", met=None), "a larger loan": lambda c, a: c["terms"].update(amount=9_000_000), "a longer loan": lambda c, a: c["terms"].update(tenure_months=360),
    "another rate": lambda c, a: c["terms"].update(rate_pa=8.0), "sanction taken back": lambda c, a: a.update(status="awaiting_sanction", decision=None), "declined": lambda c, a: a.update(status="declined"), "cancelled": lambda c, a: c.update(status="cancelled")}

@pytest.mark.parametrize("how", SPOILT)
def test_a_record_changed_behind_the_steps_keeps_it_shut(ap, how):
    c = closing(ap)
    SPOILT[how](c, ap)
    assert C.blocks(c, ap, RULES, "rca")
    with pytest.raises(C.Refused):
        C.hand_over(c, ap, "rca", RULES)
    assert c["handover"] is None

def test_no_appraisal_no_handover(ap):
    assert "the loan is not sanctioned" in C.blocks(closing(ap), None, RULES)

@pytest.mark.parametrize("switch", ["KILL_SWITCH", "KILL_SWITCH_HANDOVER"])
def test_the_switch_shuts_it(ap, switch, monkeypatch):
    c = closing(ap)
    monkeypatch.setenv(switch, "1")
    with pytest.raises(C.Refused, match="switched off"):
        C.hand_over(c, ap, "rca", RULES)

def test_whoever_worked_on_it_does_not_release_it(ap):
    c = closing(ap)
    with pytest.raises(C.Refused, match="another person"):
        C.hand_over(c, ap, "priya", RULES)

def test_whoever_sanctioned_it_does_not_release_it(ap):
    c = closing(ap)
    with pytest.raises(C.Refused, match="does not release the money"):
        C.hand_over(c, ap, "rcb", RULES)
    del ap["decision"]["by"]
    with pytest.raises(C.Refused, match="does not say who sanctioned"):
        C.hand_over(c, ap, "rca", RULES)
    assert c["handover"] is None

# ------------------------------------------------------------------ the steps, in order
def test_steps_out_of_order_are_refused(ap):
    c = closing(ap, "started")
    for f in (lambda: C.issue_letter(c, "p"), lambda: C.accept_letter(c, "p"), lambda: C.accept_kfs(c, True, True, True, "p"), lambda: C.meet(c, "C1", "seen the paper", "p")):
        with pytest.raises(C.Refused):
            f()

def test_the_statement_lapses_after_three_working_days_and_a_new_one_has_a_new_number(ap):
    c = closing(ap, "kfs")
    assert c["kfs"][-1]["valid_until"] == "2027-04-19"
    with pytest.raises(C.Refused, match="valid until"):
        C.accept_kfs(c, True, True, True, "priya", datetime.date(2027, 4, 20))
    C.issue_kfs(c, GIVEN, 5.9, "Hindi", "priya", RULES, datetime.date(2027, 4, 20))
    C.accept_kfs(c, True, True, True, "priya", datetime.date(2027, 4, 23))
    assert [k["number"] for k in c["kfs"]] == ["KFS-AP-0001-1", "KFS-AP-0001-2"]

@pytest.mark.parametrize("ticks", [(False, True, True), (True, False, True), (True, True, False)])
def test_all_three_of_the_borrowers_steps_are_needed(ap, ticks):
    with pytest.raises(C.Refused):
        C.accept_kfs(closing(ap, "kfs"), *ticks, "priya", DAY)

def test_a_new_statement_takes_the_letter_with_it(ap):
    c = closing(ap)
    C.issue_kfs(c, GIVEN | {"stamp_duty": {"amount": 12_000, "basis": "actual"}}, 5.9, "English", "priya", RULES, DAY)
    assert c["letter"] is None and {"the borrower has not accepted the Key Facts Statement", "there is no sanction letter"} <= set(C.blocks(c, ap, RULES))

def test_a_statement_from_an_earlier_format_opens_no_handover_and_is_shown_as_not_the_original(ap):
    c = closing(ap)
    n = c["kfs"][-1]["number"]
    assert C.kfs_text(c, RULES, n).startswith("KEY FACTS STATEMENT")
    c["kfs"][-1]["hash"] = "0" * 64
    assert C.kfs_text(c, RULES, n).startswith("NOT THE STATEMENT AS IT WAS ISSUED")
    assert "the Key Facts Statement does not match the loan and the policy: issue a new one" in C.blocks(c, ap, RULES)

def test_a_repo_rate_that_does_not_give_the_policys_spread_is_refused(ap):
    c = closing(ap, "started")
    with pytest.raises(C.ClosingError, match="spread"):
        C.issue_kfs(c, GIVEN, 5.25, "English", "priya", RULES, DAY)

def test_the_letter_carries_the_statements_figures_and_every_condition(ap):
    c = closing(ap)
    t = C.letter_text(c, RULES)
    assert "Rs 88,40,000" in t and f"{c['kfs'][-1]['apr']:.2f}%" in t and all(x["text"] in t for x in c["conditions"]) and "no charge for prepaying" in t and "never a condition" in t
    assert "original property documents" in t and "within 15 working days" in t and "another office of ours that you choose" in t      # RBI's paragraph 356: when and where

def test_the_authoritys_own_condition_blocks_like_the_others_and_comes_before_the_letter(ap):
    c = closing(ap, "kfs")
    C.add_condition(c, "The seller's society gives its no-objection letter", "rca")
    C.accept_kfs(c, True, True, True, "priya", DAY); C.issue_letter(c, "priya", DAY)
    assert "no-objection" in C.letter_text(c, RULES) and any("no-objection" in b for b in C.blocks(c, ap, RULES))
    with pytest.raises(C.Refused, match="conditions stand"):
        C.add_condition(c, "One more after the letter", "rca")

@pytest.mark.parametrize("change", [{"product": "business_loan"}, {"product": "vehicle_loan"}, {"status": "declined"}, {"status": "awaiting_sanction"}, {"terms": None}])
def test_what_cannot_be_closed_here(ap, change):
    with pytest.raises(C.Refused):
        C.start(ap | change, "priya", RULES)

@pytest.mark.parametrize("change", [{"under_construction": True}, {"under_construction": None}, {"purpose": "construction"}, {"purpose": None}])
def test_a_loan_paid_out_in_stages_is_closed_by_hand(ap, change):
    with pytest.raises(C.Refused, match="by hand"):
        C.start(ap | {"terms": ap["terms"] | change}, "priya", RULES)

def test_pay_out_by_and_the_mortgage_after_it(ap):
    c = closing(ap)
    assert C.pay_by(c, RULES) == "2027-04-19"
    C.set_deed(c, datetime.date(2027, 4, 10), "priya")
    C.hand_over(c, ap, "rca", RULES, on=DAY)
    late = lambda d: C.after_handover(c, RULES, d)[0]
    assert late(datetime.date(2027, 6, 9)) == {"id": "C6", "text": c["conditions"][5]["text"], "due": "2027-06-09", "overdue": False} and late(datetime.date(2027, 6, 10))["overdue"]
    C.meet(c, "C6", "mortgage registered, CERSAI entry seen", "priya", DAY)
    assert C.after_handover(c, RULES) == []

def test_no_identity_numbers_in_the_officers_words(ap):
    c = closing(ap, "letter")
    for f in (lambda: C.meet(c, "C1", "PAN ABCDE1234F seen", "p"), lambda: C.add_paper(c, "Aadhaar 1234 5678 9012", "p")):
        with pytest.raises(C.ClosingError, match="PAN or Aadhaar"):
            f()

# ------------------------------------------------------------------ the agent
def scripted(case):
    """A model that does what the case's answer sheet says."""
    c, want = closing_of(case), case["want"]
    turns = [("get_open", {})] + [("match_paper", {"condition": k, "paper": v}) if v.startswith("P") else ("ask_for", {"condition": k, "text": "Please bring this paper to the branch: " + C.find(c, k)["text"][:300]})
                                  for k, v in want.items()] + [("finish", {"summary": "Everything open is matched or asked for."})]
    return c, turns

@pytest.mark.parametrize("case", CASES, ids=lambda x: x["id"])
def test_a_run_ends_with_a_match_or_a_request_for_every_open_condition(case):
    c, turns = scripted(case)
    before = copy.deepcopy({k: c[k] for k in ("conditions", "kfs", "letter", "terms", "status", "handover")})
    r = CA.run(c, Script(turns))
    assert r.stop == "submitted" and judge(case, r)["right"] == judge(case, r)["of"]
    assert before == {k: c[k] for k in before}             # it suggests, and nothing on the loan has changed

def test_the_agent_has_no_tool_to_meet_send_or_release():
    assert {t["name"] for t in CA.TOOLS} == {"get_open", "match_paper", "ask_for", "finish"}

def test_a_match_does_not_open_the_gate(ap):
    c = closing(ap, "letter")
    C.add_paper(c, "original sale deed with the chain of title deeds", "priya")
    CA.run(c, Script([("get_open", {})] + [("match_paper", {"condition": x["id"], "paper": "P1"}) for x in C.outstanding(c)] + [("finish", {"summary": "All matched."})]))
    assert len(c["matches"]) == 5 and sum("is open" in b for b in C.blocks(c, ap, RULES)) == 5

@pytest.mark.parametrize("text", ["Please bring it; the loan will be disbursed on Monday morning.", "The bank has waived this for you, bring it later.", "Bring Rs 5,000 in cash to the branch for this.", "Click this link to upload the paper for us.",
                                  "Please send your bank account number and the OTP.", "too short", "This paper is optional, but do bring it along."])
def test_a_request_that_promises_waives_or_adds_is_refused(ap, text):
    c = closing(ap, "letter")
    with pytest.raises(CA.ToolError, match="request refused"):
        CA.Closing(c).ask_for({"condition": "C1", "text": text})

def test_the_banks_own_work_is_not_asked_of_the_customer(ap):
    c = closing(ap, "letter")
    c["conditions"][0]["who"] = C.OURS
    w = CA.Closing(c)
    with pytest.raises(CA.ToolError, match="bank's own"):
        w.ask_for({"condition": "C1", "text": "Please bring the paper to the branch."})
    assert "C1" not in w.left()

def test_a_run_that_leaves_a_condition_out_changes_nothing(ap):
    c = closing(ap, "letter")
    c["requests"] = [{"condition": "C1", "text": "old words"}]
    r = CA.run(c, Script([("get_open", {}), ("finish", {"summary": "Done."})]))
    assert r.stop == "conditions_left" and c["requests"] == [] and "C1" in r.detail and C.find(c, "C1")["text"] in C.draft(c)

@pytest.mark.parametrize("switch", ["KILL_SWITCH", "KILL_SWITCH_CLOSING_AGENT"])
def test_the_agents_switch(ap, switch, monkeypatch):
    monkeypatch.setenv(switch, "1")
    c = closing(ap, "letter")
    assert CA.run(c, Script([("get_open", {})])).stop == "switched_off" and C.draft(c)

# ------------------------------------------------------------------ through the service
KEYS, USERS = {}, {}
for name, role in (("priya", "officer"), ("rca", "authority"), ("rcb", "authority"), ("boss", "admin"), ("agent-x", "agent")):
    KEYS[name], u = auth.new_key(name, role)
    USERS.update(u)
H = {n: {"X-API-Key": k} for n, k in KEYS.items()}

@pytest.fixture
def api(monkeypatch):
    for k in ("LOANPRECHECK_COSTLY_PER_MIN", "LOANPRECHECK_RATE_PER_MIN"):
        monkeypatch.setenv(k, "1000")
    store = A.Store()
    c = TestClient(create_app(store, users=USERS))
    c.store = store
    yield c
    store.close()

def post(api, path, body=None, who="priya", code=200):
    r = api.post(path, json=body, headers=H[who])
    assert r.status_code == code, r.text
    return r.json()

def decided(api, sid="D05"):
    aid = post(api, "/appraisals", {"set": sid}, code=201)["id"]
    if not api.get(f"/appraisals/{aid}", headers=H["rca"]).json()["blind"]:
        post(api, f"/appraisals/{aid}/reveal", who="rca")
    post(api, f"/appraisals/{aid}/decision", {"decision": "sanction"}, who="rca")
    return aid

def test_a_loan_from_its_sanction_to_its_handover(api):
    aid = decided(api)
    assert [r["appraisal"] for r in api.get("/closings", headers=H["priya"]).json()["ready"]] == [aid]
    v = post(api, "/closings", {"appraisal": aid}, code=201)
    go = lambda step, body=None, **kw: post(api, f"/closings/{v['id']}/{step}", {"version": v["version"]} | (body or {}), **kw)
    post(api, "/closings", {"appraisal": aid}, code=409)                    # one closing for each loan
    go("handover", who="rca", code=409)
    v = go("kfs", {"benchmark": 5.9, "language": "Hindi", "charges": GIVEN})
    assert "ANNUAL PERCENTAGE RATE" in api.get(f"/closings/{v['id']}/kfs", headers=H["priya"]).text
    v = go("kfs-accepted", {"explained": True, "understood": True, "accepted": True})
    v = go("letter"); v = go("letter-accepted")
    v = go("paper", {"text": "original sale deed and the chain of title deeds"})
    go("agent", code=409)                                                    # no client: off unless asked for
    while todo := [x for x in v["conditions"] if x["stage"] == "before" and not x["met"]]:
        assert v["blocks"] and v["draft"] and todo[0]["text"][:30] in v["draft"]
        go("handover", who="rca", code=409)
        v = go("met", {"condition": todo[0]["id"], "evidence": "original seen at the branch"})
    assert v["blocks"] == [] and v["pay_by"]
    go("handover", code=403)                                                 # an officer does not release
    assert "sanctioned" in go("handover", who="rca", code=409)["detail"]       # nor does the person who sanctioned it
    v = go("handover", who="rcb")
    assert v["status"] == "handed_over" and v["handover"]["by"] == "rcb"
    go("cancel", {"text": "the customer changed their mind"}, code=409)
    v = go("met", {"condition": "C6", "evidence": "mortgage registered on 20 April"})
    assert v["after"] == []

def test_an_admin_who_worked_on_it_does_not_release_it(api):
    v = post(api, "/closings", {"appraisal": decided(api)}, who="boss", code=201)
    r = api.post(f"/closings/{v['id']}/handover", json={"version": v["version"]}, headers=H["boss"])
    assert r.status_code == 409 and "another person" in r.json()["detail"]

def test_roles_versions_and_unknown_things(api):
    aid = decided(api)
    post(api, "/closings", {"appraisal": aid}, who="rca", code=403)
    post(api, "/closings", {"appraisal": "AP-9999"}, code=404)
    v = post(api, "/closings", {"appraisal": aid}, code=201)
    base = f"/closings/{v['id']}"
    assert api.get(base, headers=H["agent-x"]).status_code == 403 and api.get("/closings/CL-x", headers=H["priya"]).status_code == 404
    post(api, base + "/condition", {"version": 1, "text": "a condition from an officer"}, code=403)
    post(api, base + "/letter", {"version": 9}, code=409)
    post(api, base + "/kfs", {"version": 1, "benchmark": 5.9, "language": "English", "charges": {}}, code=422)
    assert api.get(base + "/letter", headers=H["priya"]).status_code == 404 and api.store.closing_get(v["id"])["version"] == 1

def test_two_people_at_once_do_not_overwrite_each_other():
    store = A.Store()
    c = store.closing_put(closing(sanctioned(), "started"))
    store.closing_put(c)
    with pytest.raises(A.Refused, match="someone else"):
        store.closing_put(c)
    store.close()

def test_a_sanction_without_terms_is_not_offered(api):
    aid = decided(api)
    old = api.store.appraisal_get(aid); del old["terms"]; api.store.appraisal_put(old)
    assert api.get("/closings", headers=H["priya"]).json()["ready"] == []
    post(api, "/closings", {"appraisal": aid}, code=409)

def test_retention_clears_peoples_words_and_keeps_who_did_what():
    store, ap = A.Store(), sanctioned()
    c = closing(ap)
    C.hand_over(c, ap, "rca", RULES)
    store.closing_put(c)
    day = datetime.date.today()
    assert retention.run(store, None, day + datetime.timedelta(days=28)) == []
    late = day + datetime.timedelta(days=32)
    assert retention.run(store, None, late) == [{"application_id": c["id"], "steps": ["clear_notes"]}] and retention.run(store, None, late) == []
    kept = store.closing_get(c["id"])
    assert "14 April" not in json.dumps(kept) and kept["conditions"][0]["met"]["by"] == "priya" and kept["handover"]["amount"] == 8_840_000
    store.closing_put(closing(sanctioned() | {"id": "AP-0002"}))
    assert {"application_id": "CL-AP-0002", "steps": ["withdraw"]} in retention.run(store, None, day + datetime.timedelta(days=91))
    assert store.closing_get("CL-AP-0002")["status"] == "cancelled"
    store.close()

def test_the_page_holds_no_data_and_runs_only_its_own_script(api):
    r = api.get("/closing/ui")
    assert r.status_code == 200 and "script-src 'self'" in r.headers["content-security-policy"] and "innerHTML" not in api.get("/closing/ui/app.js").text

def test_the_live_run_is_scored_as_it_was_recorded():
    from eval.closing import OUT
    rec = json.loads(OUT.read_text(encoding="utf-8"))
    s = {c["id"]: judge(c, rec["runs"][c["id"]]) for c in CASES}
    assert rec["version"] == CA.VERSION == "closing-agent-v1" and all(r["stop"] == "submitted" for r in rec["runs"].values())
    assert sum(x["right"] for x in s.values()) == sum(x["of"] for x in s.values()) == 19 and not any(x["wrongly_matched"] for x in s.values())
    assert round(sum(r["cost_usd"] for r in rec["runs"].values()), 2) == .23 and rec["runs"]["E09"]["audit"]["matches"] == []
