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
                                                    "U08": ["check:vehicle.ex_showroom"]}   # not road tax as well:
                                                    # with the price in doubt, its shares add nothing (see below)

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

# ----------------------------------------------------------------- the second set (ADR-022 addendum, 21 Dec 2026)
# Anurag's choice from the list of 25 pairs. Each rule is tested at its line and just inside it, on a golden file.
import datetime, json
from types import SimpleNamespace

def golden(gid, **changes):
    lf = json.load(open(f"golden/{gid}.json"))["file"]
    for path, v in changes.items():                                 # "property__cost" -> lf["property"]["cost"]
        *head, last = path.split("__")
        node = lf
        for k in head:
            node = node[int(k)] if k.isdigit() else node[k]
        node[int(last) if last.isdigit() else last] = v
    return lf

def checks(lf, documents=()):
    return [f["check"] for f in C.findings(SimpleNamespace(loan_file=lf, documents=list(documents)))]

def test_no_golden_file_trips_the_second_set():
    import glob
    for f in glob.glob("golden/*.json"):
        if "file" in (d := json.load(open(f))):
            assert checks(d["file"]) == [], f

@pytest.mark.parametrize("field, line", [("insurance_first_year", 525000), ("road_tax", 525000),
                                         ("registration", 210000), ("accessories", 525000),
                                         ("extended_warranty", 525000)])
def test_car_charges_fire_above_their_share_of_the_price(field, line):   # F08: ex-showroom Rs 10.5 lakh
    assert checks(golden("F08", **{f"vehicle__{field}": line})) == []
    assert len(checks(golden("F08", **{f"vehicle__{field}": line + 1}))) == 1

def test_with_the_price_in_doubt_only_the_price_is_flagged():
    lf = golden("F08", vehicle__ex_showroom=105000)                    # a digit lost: road tax is now 95% of it
    assert checks(lf) == ["price_vs_loan"]

@pytest.mark.parametrize("sd, fires", [(160000, False), (159999, True), (1600000, False), (1600001, True), (0, False)])
def test_stamp_duty_between_2_and_20_percent_of_cost_and_none_is_not_checked(sd, fires):   # F01: cost Rs 80 lakh
    assert checks(golden("F01", property__stamp_duty_registration=sd)) == (["stamp_duty_vs_cost"] if fires else [])

@pytest.mark.parametrize("amount, fires", [(45000000, True), (44999999, False)])
def test_lap_loan_five_times_the_value(amount, fires):                   # F38: market value Rs 90 lakh
    assert ("lap_loan_vs_value" in checks(golden("F38", loan__amount=amount))) == fires

@pytest.mark.parametrize("value, fires", [(1100000, True), (1100001, False), (27500000, True), (27499999, False)])
def test_plot_and_construction_against_value(value, fires):             # F49: plot + construction Rs 55 lakh
    lf = golden("F49", property__market_value=value)
    assert ("plot_vs_value" in checks(lf)) == fires

def test_a_building_under_construction_has_no_age():
    assert checks(golden("F53")) == []                                    # under construction, age 0
    assert checks(golden("F53", property__building_age_years=12)) == ["age_under_construction"]

@pytest.mark.parametrize("life, fires", [(50, False), (65, False), (66, True)])
def test_age_and_residual_life_over_100_years(life, fires):              # F01 with a 35-year-old building
    lf = golden("F01", property__building_age_years=35, property__residual_life_years=life)
    assert checks(lf) == (["building_life"] if fires else [])

@pytest.mark.parametrize("rent, fires", [(375000, False), (375001, True)])
def test_a_years_rent_above_half_the_value(rent, fires):                 # F41: market value Rs 90 lakh
    assert checks(golden("F41", property__rental_income_monthly=rent)) == (["rent_vs_value"] if fires else [])

@pytest.mark.parametrize("age, fires", [(17, True), (18, False), (35, False)])
def test_joining_before_the_14th_birthday_only_when_sure(age, fires):
    s = copy.deepcopy(build.SETS["U09"])                                 # joined 11 Jul 2022; file of 15 Jan 2027
    s["file"]["applicants"][0]["age"] = age
    got = [f for f in C.findings(build.application("U09", s)) if f["check"] == "joined_before_14"]
    assert [f["item"] for f in got] == (["check:applicants[0].age"] if fires else [])
    # age 18: born 16 Jan 2008 to 15 Jan 2009, so the 14th birthday may fall before or after the joining date

@pytest.mark.parametrize("field, line, check", [("existing_emis", 600000, "emis_vs_income"),
                                                ("card_outstanding", 600000, "card_vs_income")])
def test_emis_and_card_only_at_a_digit_error(field, line, check):       # F01: take-home Rs 1.2 lakh a month
    assert checks(golden("F01", **{f"applicants__0__{field}": line - 1})) == []
    assert checks(golden("F01", **{f"applicants__0__{field}": line})) == [check]
    assert checks(golden("F01", applicants__0__existing_emis=100000)) == []   # 83% of income: FOIR's to judge

def test_self_employed_income_is_the_return_over_twelve():
    lf = golden("F13")                                                    # annual income from the return
    monthly = lf["applicants"][0]["annual_income_itr"] / 12
    assert checks(golden("F13", applicants__0__card_outstanding=int(5 * monthly) + 1)) == ["card_vs_income"]

@pytest.mark.parametrize("vintage, fires", [(22, False), (22.5, True)])
def test_business_started_before_18(vintage, fires):                     # F13: age 40
    assert ("business_vs_age" in checks(golden("F13", applicants__0__business_vintage_years=vintage))) == fires

@pytest.mark.parametrize("itrs, fires", [(6, False), (7, True)])
def test_more_returns_than_years_in_business(itrs, fires):               # F13: business of 5 years
    assert checks(golden("F13", applicants__0__itr_years=itrs)) == (["itr_years_vs_business"] if fires else [])

def test_loan_emi_only_at_five_times_all_counted_income():
    assert checks(golden("F01")) == []
    big = golden("F01", loan__amount=60000000)                            # Rs 6 crore: EMI about 4.3 times income
    assert checks(big) == []
    lf = golden("F01", loan__amount=100000000)                            # Rs 10 crore: about 7.2 times
    assert checks(lf) == ["loan_emi_vs_income"] and "a digit added?" in C.findings(
        SimpleNamespace(loan_file=lf, documents=[]))[0]["text"]
