# Consistency checks (21 Dec 2026, ADR-022): three fixed rules for two facts that can't both be right, written for the
# disagreements the completeness agent missed (ADR-020 decision 34). Each rule fires at its line and not below, blocks the
# pre-check until the officer corrects the figure or clears it with a reason, and comes back if the figures change.
import copy
import pytest
from fastapi.testclient import TestClient
from agent import build
from precheck import application as A, consistency as C
from precheck.api import create_app

def app_of(sid, **file_changes):
    s = copy.deepcopy(build.SETS[sid])
    for k, v in file_changes.items():
        s["file"][k] = {**s["file"][k], **v}
    return build.application(sid, s)

def items(app):
    return [f["item"] for f in A.open_checks(app)]

# ----------------------------------------------------------------- the three rules
def test_each_rule_fires_on_its_scenario_and_nowhere_else_in_the_set():
    hits = {sid: items(build.application(sid, s)) for sid, s in build.SETS.items()}
    assert {k: v for k, v in hits.items() if v} == {"U03": ["check:1:same_documents"],
                                                    "U04": ["check:property.market_value"],
                                                    "U08": ["check:vehicle.ex_showroom"]}

@pytest.mark.parametrize("value, fires", [(1600000, True), (1600001, False), (40000000, True), (39999999, False)])
def test_value_against_cost_fires_at_five_times_either_way(value, fires):
    a = app_of("U10", property={"market_value": value})                 # cost Rs 80 lakh
    assert items(a) == (["check:property.market_value"] if fires else [])

@pytest.mark.parametrize("price, fires", [(200000, True), (200001, False), (5000000, False)])
def test_loan_against_price_fires_one_way_only(price, fires):
    a = app_of("U12", vehicle={"ex_showroom": price})                    # loan Rs 10 lakh; a big down payment is fine
    assert items(a) == (["check:vehicle.ex_showroom"] if fires else [])

def test_same_documents_only_when_every_figure_matches():
    assert items(build.application("U09", build.SETS["U09"])) == []      # spouses at one employer, own pay and dates
    s = copy.deepcopy(build.SETS["U03"])
    s["docs"][1][2] = build.slip("2026-12", net=120001)                  # one rupee apart on the December slip
    assert items(build.application("U03", s)) == ["check:1:same_documents"]   # October and November still repeat
    for k in range(3):
        s["docs"][1][k] = build.slip(build.THREE[k], net=120001)
    assert items(build.application("U03", s)) == []

def test_texts_hold_figures_and_document_ids_never_a_name():
    for sid in ("U03", "U04", "U08"):
        f = A.open_checks(build.application(sid, build.SETS[sid]))[0]
        assert build.EMPLOYER not in f["text"]
    assert "Rs 8,20,000" in A.open_checks(build.application("U04", build.SETS["U04"]))[0]["text"]

# ----------------------------------------------------------------- the officer's step, and the gate
def test_blocks_the_pre_check_until_cleared_then_comes_back_if_the_figures_change():
    a = build.application("U04", build.SETS["U04"])
    with pytest.raises(A.Refused, match="check:property.market_value"):
        A.move(a, "ready_for_precheck")
    with pytest.raises(A.Refused, match="agent"):
        A.clear_check(a, "check:property.market_value", "valuer confirmed", by="agent-completeness-v1")
    with pytest.raises(A.ApplicationError):
        A.clear_check(a, "check:property.market_value", "ok")            # a reason of 5 characters or more
    with pytest.raises(A.ApplicationError, match="no open"):
        A.clear_check(a, "check:vehicle.ex_showroom", "not on this file")
    b = A.clear_check(a, "check:property.market_value", "valuer's report seen: distressed sale, value right")
    assert items(b) == [] and b.events[-1].kind == "check_cleared"
    assert A.move(b, "ready_for_precheck").state == "ready_for_precheck"
    lf = copy.deepcopy(b.loan_file)
    lf["property"]["market_value"] = 810000                              # a new figure: checked again
    assert items(A.update_file(b, lf)) == ["check:property.market_value"]

def test_correcting_the_figure_settles_it():
    a = build.application("U08", build.SETS["U08"])
    lf = copy.deepcopy(a.loan_file)
    lf["vehicle"]["ex_showroom"] = 1050000
    assert items(A.update_file(a, lf)) == []

def test_routes():
    a = build.application("U08", build.SETS["U08"])
    store = A.Store()
    store.save(a, 0)
    c = TestClient(create_app(store, users={}, readers={}))
    aid = a.application_id
    got = c.get(f"/applications/{aid}/checks").json()
    assert [f["item"] for f in got["open"]] == ["check:vehicle.ex_showroom"] and got["ratio"] == C.RATIO
    r = c.post(f"/applications/{aid}/state", json={"version": 1, "to": "ready_for_precheck"})
    assert r.status_code == 409 and "ex-showroom" in r.json()["detail"]
    r = c.post(f"/applications/{aid}/checks/clear", json={"version": 1, "item": "check:vehicle.ex_showroom",
                                                           "reason": "invoice seen: demo price for a used car"})
    assert r.status_code == 200 and r.json()["cleared_checks"][0]["by"] == "officer"
    assert c.get(f"/applications/{aid}/checks").json()["open"] == []
    assert c.post(f"/applications/{aid}/state", json={"version": 2, "to": "ready_for_precheck"}).status_code == 200
    store.close()
