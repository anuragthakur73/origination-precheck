# The sanctioning authority's routes and page (Project 2C session 10, ADR-024 decision 23; plan v0.1 section 7):
# facts first and the recommendation on request, the blind sample, overrides with a reason, the calculator's cap, a
# second person on every decline, roles, the replay check on an agent run, and the page's headers.
import json, pathlib, re

import pytest
from fastapi.testclient import TestClient

from appraisal import service as S
from precheck import application as A, auth
from precheck.api import Images, create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEYS, USERS = {}, {}
for name, role in (("priya", "officer"), ("rca", "authority"), ("rcb", "authority"), ("anurag", "admin"),
                   ("agent-appraisal-v1", "agent")):
    KEYS[name], u = auth.new_key(name, role)
    USERS.update(u)
H = {n: {"X-API-Key": k} for n, k in KEYS.items()}
D04_RUN = json.loads((ROOT / "agent" / "appraisal_runs" / "D04-2026-12-24.json").read_text(encoding="utf-8"))["run"]

@pytest.fixture
def api():
    store = A.Store()
    c = TestClient(create_app(store, images=Images(), users=USERS, readers={}, itr_readers={}, onea=None))
    yield c
    store.close()

def _new(api, set_id="D04", run=None, who="priya"):
    r = api.post("/appraisals", json={"set": set_id, **({"run": run} if run else {})}, headers=H[who])
    assert r.status_code == 201, r.text
    return r.json()["id"]

def _first_seen(api, set_id="D04"):
    """A case that is not in the blind sample (ids are numbered; AP-0003 is the only blind one of the first ten)."""
    while True:
        aid = _new(api, set_id)
        if not S.blind(aid):
            return aid

def test_the_blind_sample_is_one_in_ten_and_fixed_by_the_id():
    ids = [f"AP-{n:04d}" for n in range(1, 1001)]
    assert 80 <= sum(map(S.blind, ids)) <= 120 and S.blind("AP-0003") == S.blind("AP-0003")

def test_facts_first_and_the_recommendation_only_when_asked(api):
    aid = _first_seen(api)
    a = api.get(f"/appraisals/{aid}", headers=H["rca"]).json()
    text = json.dumps(a)
    assert "Facts and calculations" in a["facts"][0] and a["recommendation_shown"] is False
    assert "Sanction recommended" not in text and "recommendation" not in {k for k in a if k != "recommendation_shown"}
    assert api.post(f"/appraisals/{aid}/decision", json={"decision": "sanction"}, headers=H["rca"]).status_code == 409
    r = api.post(f"/appraisals/{aid}/reveal", headers=H["rca"]).json()
    assert r["recommendation"]["outcome"] == "sanction" and r["recommendation"]["amount"] == 2990000
    assert r["note"].index("## Facts") < r["note"].index("## Recommendation")
    assert api.get(f"/appraisals/{aid}", headers=H["rca"]).json()["recommendation_shown"] is True

def test_agreeing_needs_no_reason_and_is_on_record(api):
    aid = _first_seen(api)
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    r = api.post(f"/appraisals/{aid}/decision", json={"decision": "sanction"}, headers=H["rca"])
    assert r.status_code == 200 and r.json() == {"status": "sanctioned", "agrees": True, "recommendation": None}
    a = api.get(f"/appraisals/{aid}", headers=H["rca"]).json()
    assert a["decision"]["by"] == "rca" and a["decision"]["amount"] == 2990000
    assert [e["what"] for e in a["events"]] == ["created", "revealed", "decided"]
    assert api.post(f"/appraisals/{aid}/decision", json={"decision": "decline"}, headers=H["rca"]).status_code == 409

def test_an_override_needs_a_reason_code_and_a_line(api):
    aid = _first_seen(api)
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    url = f"/appraisals/{aid}/decision"
    assert api.post(url, json={"decision": "modify", "amount": 2500000}, headers=H["rca"]).status_code == 422
    assert api.post(url, json={"decision": "modify", "amount": 2500000, "reason_code": "AMOUNT_REDUCED",
                               "text": "short"}, headers=H["rca"]).status_code == 422
    assert api.post(url, json={"decision": "modify", "amount": 2500000, "reason_code": "I_FELT_LIKE_IT",
                               "text": "No reason from the list at all."}, headers=H["rca"]).status_code == 422
    assert api.post(url, json={"decision": "sanction", "amount": 2500000}, headers=H["rca"]).status_code == 422
    assert api.post(url, json={"decision": "modify", "amount": 2500000, "reason_code": "AMOUNT_REDUCED",
                               "text": "PAN ABCDE1234F on file"}, headers=H["rca"]).status_code == 422
    r = api.post(url, json={"decision": "modify", "amount": 2500000, "reason_code": "AMOUNT_REDUCED",
                            "text": "Undisclosed fintech EMI; smaller loan until it is closed."}, headers=H["rca"])
    assert r.json()["status"] == "sanctioned_modified" and r.json()["agrees"] is False
    st = api.get("/appraisals/stats", headers=H["anurag"]).json()
    assert st["overrides"] == 1 and st["override_reasons"] == {"AMOUNT_REDUCED": 1}

def test_no_amount_above_what_the_calculator_allows(api):
    aid = _first_seen(api)
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    r = api.post(f"/appraisals/{aid}/decision", json={"decision": "sanction", "amount": 3000000,
                 "reason_code": "OTHER", "text": "Asked for a little more by the branch."}, headers=H["rca"])
    assert r.status_code == 422 and "more than the calculator allows (Rs 29,90,000)" in r.text

@pytest.mark.parametrize("decision", ["sanction", "modify"])
def test_no_amount_is_sanctioned_when_the_calculator_gave_none(api, decision):
    aid = _first_seen(api, "D01")                                            # BS01: a salary mismatch nobody resolved, so refer
    rec = api.post(f"/appraisals/{aid}/reveal", headers=H["rca"]).json()["recommendation"]
    assert rec["outcome"] == "refer" and rec["eligible"] is None
    url, why = f"/appraisals/{aid}/decision", {"reason_code": "OWN_APPRAISAL_OF_A_REFER", "text": "Appraised by hand from the papers."}
    for amount in (100000, 500000000):
        r = api.post(url, json={"decision": decision, "amount": amount, **why}, headers=H["rca"])
        assert r.status_code == 422 and "gave no amount" in r.text
    a = api.get(f"/appraisals/{aid}", headers=H["rca"]).json()
    assert a["status"] == "awaiting_sanction" and a["decision"] is None
    assert api.post(url, json={"decision": "decline", **why}, headers=H["rca"]).status_code == 200      # a decline needs no amount

def test_a_decline_waits_for_a_second_person(api):
    aid = _first_seen(api, "D06")                                            # BS20: decline recommended
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    r = api.post(f"/appraisals/{aid}/decision", json={"decision": "decline"}, headers=H["rca"])
    assert r.json() == {"status": "decline_awaiting_review", "agrees": True, "recommendation": None}
    url = f"/appraisals/{aid}/review"
    assert api.post(url, json={"agree": True, "text": "Agreed."}, headers=H["rca"]).status_code == 409   # same person
    assert api.post(url, json={"agree": True, "text": "Agreed."}, headers=H["priya"]).status_code == 403  # officer
    assert api.post(url, json={"agree": True, "text": "Title searched 13 years; agree."}, headers=H["rcb"]).json() == \
        {"status": "declined"}

def test_a_review_that_disagrees_sends_the_decline_back(api):
    aid = _first_seen(api, "D06")
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    api.post(f"/appraisals/{aid}/decision", json={"decision": "decline"}, headers=H["rca"])
    assert api.post(f"/appraisals/{aid}/review", json={"agree": False, "text": "Ask for a 15-year search first."},
                    headers=H["rcb"]).json() == {"status": "awaiting_sanction"}
    a = api.get(f"/appraisals/{aid}", headers=H["rca"]).json()
    assert a["decision"] is None and a["review"]["by"] == "rcb"

def test_a_decline_sent_back_keeps_its_reason_and_both_people(api):
    aid = _first_seen(api)
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    url = f"/appraisals/{aid}"
    for n, text in enumerate(("The sale deed looks doubtful to me.", "Still doubtful after a second look."), 1):    # sent back twice
        api.post(f"{url}/decision", json={"decision": "decline", "reason_code": "DOCUMENT_ISSUE", "text": text}, headers=H["rca"])
        api.post(f"{url}/review", json={"agree": False, "text": f"Review {n}: the deed is in order."}, headers=H["rcb"])
    assert api.post(f"{url}/decision", json={"decision": "sanction"}, headers=H["rca"]).json()["status"] == "sanctioned"
    a = api.get(url, headers=H["rca"]).json()
    assert [(x["decision"]["text"], x["decision"]["by"], x["review"]["by"]) for x in a["earlier"]] == [
        ("The sale deed looks doubtful to me.", "rca", "rcb"), ("Still doubtful after a second look.", "rca", "rcb")]
    assert a["earlier"][0]["decision"]["reason_code"] == "DOCUMENT_ISSUE" and a["earlier"][1]["review"]["text"].startswith("Review 2")
    assert a["decision"]["decision"] == "sanction"

def test_a_blind_decline_sent_back_does_not_give_the_recommendation_away(api):
    aid = _new(api)
    while not S.blind(aid):
        aid = _new(api)
    url = f"/appraisals/{aid}"
    why = {"reason_code": "DOCUMENT_ISSUE", "text": "The sale deed looks doubtful to me."}
    api.post(f"{url}/decision", json={"decision": "decline", **why}, headers=H["rca"])
    api.post(f"{url}/review", json={"agree": False, "text": "The deed is in order."}, headers=H["rcb"])
    d = api.get(url, headers=H["rcb"]).json()["earlier"][0]["decision"]
    assert d["text"] == why["text"] and "recommendation" not in d and "agrees" not in d

def test_a_blind_case_is_decided_before_its_recommendation_is_seen(api):
    aid = _new(api)
    while not S.blind(aid):                                                # AP-0009 is the first blind id
        aid = _new(api)
    assert aid == "AP-0009" and api.get(f"/appraisals/{aid}", headers=H["rca"]).json()["blind"] is True
    assert api.post(f"/appraisals/{aid}/reveal", headers=H["rca"]).status_code == 409
    r = api.post(f"/appraisals/{aid}/decision", json={"decision": "sanction", "amount": 2990000}, headers=H["rca"])
    assert r.json()["agrees"] is True and r.json()["recommendation"]["outcome"] == "sanction"
    assert api.post(f"/appraisals/{aid}/reveal", headers=H["rca"]).status_code == 200
    assert api.get("/appraisals/stats", headers=H["rca"]).json()["agreement_pct_blind"] == 100.0

def test_deviations_need_the_approver_named(api):
    # none of the 10 synthetic sets has a deviation; the stored recommendation is given one (DB-HL-036, a valuation
    # 7 to 12 months old) to test the check
    aid = _first_seen(api)
    db = api.app.state.appraisals
    ap = db.appraisal_get(aid)
    rec = ap["recommendation"]
    rec["outcome"], rec["deviations"], rec["approver"] = "sanction_with_deviation", ["DB-HL-036"], "Regional Credit Head"
    db.appraisal_put(ap)
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    url = f"/appraisals/{aid}/decision"
    r = api.post(url, json={"decision": "sanction"}, headers=H["rca"])
    assert r.status_code == 422 and "name who approved them (Regional Credit Head)" in r.text
    r = api.post(url, json={"decision": "sanction", "deviation_approved_by": "RCH West"}, headers=H["rca"])
    assert r.json()["agrees"] is True

def test_roles(api):
    aid = _first_seen(api)
    assert api.post(f"/appraisals/{aid}/reveal", headers=H["priya"]).status_code == 403       # officer
    api.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    assert api.post(f"/appraisals/{aid}/decision", json={"decision": "sanction"}, headers=H["priya"]).status_code == 403
    assert api.post("/appraisals", json={"set": "D04"}, headers=H["rca"]).status_code == 403  # authority makes none
    for method, path in (("GET", "/appraisals"), ("POST", f"/appraisals/{aid}/reveal"),
                         ("POST", f"/appraisals/{aid}/decision")):
        assert api.request(method, path, json={}, headers=H["agent-appraisal-v1"]).status_code == 403
    assert api.get("/appraisals", headers={}).status_code == 401

def test_the_agents_live_run_is_replayed_and_taken(api):
    aid = _new(api, "D04", D04_RUN)
    a = api.get(f"/appraisals/{aid}", headers=H["rca"]).json()
    assert a["source"] == "agent run (appraisal-agent-v1, claude-opus-5-5)"
    assert any("QUICKCASH" in line for line in a["facts"])

def test_a_run_that_does_not_replay_or_did_not_submit_is_not_taken(api):
    bad = json.loads(json.dumps(D04_RUN)); bad["amount"] = 3100000
    r = api.post("/appraisals", json={"set": "D04", "run": bad}, headers=H["priya"])
    assert r.status_code == 409 and "replaying the run gives sanction 2990000" in r.text
    bad = json.loads(json.dumps(D04_RUN)); bad["stop"] = "step_cap"
    assert api.post("/appraisals", json={"set": "D04", "run": bad}, headers=H["priya"]).status_code == 422
    bad = json.loads(json.dumps(D04_RUN)); bad["audit"]["confirmed"]["V1"]["market_value"] = 9000000
    assert api.post("/appraisals", json={"set": "D04", "run": bad}, headers=H["priya"]).status_code == 409
    assert api.post("/appraisals", json={"set": "Z99"}, headers=H["priya"]).status_code == 404

def test_the_page_holds_no_data_and_allows_nothing_from_elsewhere(api):
    for path in ("/appraisal/ui", "/appraisal/ui/app.js"):
        r = api.get(path)
        assert r.status_code == 200 and "default-src 'self'" in r.headers["content-security-policy"]
        assert r.headers["cache-control"] == "no-store"
    js = api.get("/appraisal/ui/app.js").text
    assert "innerHTML" not in js and "localStorage" not in js and "sessionStorage" not in js

def test_the_page_offers_every_decision_openly_and_picks_none(api):
    page = api.get("/appraisal/ui").text
    options = re.findall(r'<input type="radio" name="decision" value="(\w+)"([^>]*)>', page)
    assert options == [("sanction", ""), ("modify", ""), ("decline", "")]
    js = api.get("/appraisal/ui/app.js").text
    assert {f'"{x}"' in js for x in S.SANCTION} == {True}                        # what counts as the recommended sanction is the service's own list
    assert set(re.findall(r'\$\("#([a-z]+)"\)', js)) <= set(re.findall(r'id="([a-z]+)"', page))

def test_appraisals_and_decisions_outlive_a_restart(tmp_path):
    # Project 2C S12: kept in the applications database, not in memory
    path = str(tmp_path / "apps.db")
    s1 = A.Store(path)
    c1 = TestClient(create_app(s1, images=Images(), users=USERS, readers={}, itr_readers={}, onea=None))
    aid = _first_seen(c1)
    c1.post(f"/appraisals/{aid}/reveal", headers=H["rca"])
    c1.post(f"/appraisals/{aid}/decision", json={"decision": "sanction"}, headers=H["rca"])
    s1.close()
    s2 = A.Store(path)
    c2 = TestClient(create_app(s2, images=Images(), users=USERS, readers={}, itr_readers={}, onea=None))
    a = c2.get(f"/appraisals/{aid}", headers=H["rca"]).json()
    assert a["status"] == "sanctioned" and a["decision"]["by"] == "rca"
    assert [e["what"] for e in a["events"]] == ["created", "revealed", "decided"]
    assert _new(c2) == f"AP-{int(aid[3:]) + 1:04d}"                      # numbering carries on
    s2.close()
