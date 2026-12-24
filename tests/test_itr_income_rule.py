# DB-HL-041 as Anurag set it on 25 Dec 2026 (ADR-024 decision 27): latest ITR, or the average of the last three when the
# latest is more than 30% above or below the year before. One function serves the pre-check and the Appraisal copilot.
# Expected figures are worked out by hand from the rule, not read from the code.
import datetime, json, pathlib
import pytest
from appraisal.eligibility import SlipMonth
from appraisal.rulebook import Facts, LegalReport, recommend
from eval.appraisal_banker import load_cases
from precheck import engine, flow
from precheck import documents as D
from precheck.rules import SnapshotRules
from precheck.schema import LoanFile

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = SnapshotRules()
P41 = RULES.in_force("home_loan", datetime.date(2027, 4, 15)).params("DB-HL-041")
CASES = {c: (f, x) for c, f, x in load_cases()}

@pytest.mark.parametrize("incomes,annual", [
    ((1300000, 1000000), 1300000),                      # exactly 30% up: latest
    ((700000, 1000000), 700000),                        # exactly 30% down: latest
    ((1300001, 1000000, 900000), 3200001 / 3),          # just over, up: average of three
    ((699999, 1000000, 1000000), 2699999 / 3),          # just over, down
    ((600000, 1000000, 1000000), 2600000 / 3),          # a sharp fall: the average, above the latest (Anurag confirmed)
    ((1000000, 0, 500000), 500000),                     # any income after none is a change of more than 30%
    ((0, 0), 0),
    ((1100000, 1000000, 100000), 1100000),              # the third return is not used when the change is small
])
def test_the_rule(incomes, annual):
    assert engine.itr_income(incomes, P41)[0] == pytest.approx(annual)

def test_what_is_missing_is_said_and_never_guessed():
    assert engine.itr_income((1300001, 1000000), P41)[0] is None and "3 income tax returns" in engine.itr_income((1300001, 1000000), P41)[1]
    assert engine.itr_income((900000,), P41)[0] is None
    assert engine.itr_income((900000,), P41, one_year=True)[0] == 900000

def se_file(as_on="2027-04-15", **applicant):
    d = json.loads((ROOT / "golden" / "F30.json").read_text(encoding="utf-8"))["file"]
    d["as_on"] = as_on
    d["applicants"][0].update({"itr_years": 2, "annual_income_itr": 1800000} | applicant)
    return d

def pend(d):
    return [p["id"] for p in engine.run(LoanFile.model_validate(d)).pending]

def test_the_precheck_asks_for_the_years_it_needs_from_v1_2_only():
    prev, third = "applicants[0].previous_itr_income", "applicants[0].third_itr_income"
    assert prev in pend(se_file()) and prev not in pend(se_file(as_on="2027-01-15"))
    assert not {prev, third} & set(pend(se_file(previous_itr_income=1500000)))
    assert third in pend(se_file(previous_itr_income=1200000))
    assert not {prev, third} & set(pend(se_file(previous_itr_income=1200000, third_itr_income=1200000)))
    assert prev not in pend(se_file(itr_years=1))                         # the 1-year deviation: that year only

def test_the_officer_is_asked_and_the_answer_is_used():
    out = flow.check(se_file(previous_itr_income=1200000), RULES, None)
    q = next(q for q in out["questions"] if q["id"] == "applicants[0].third_itr_income")
    assert q["rule_id"] == "DB-HL-041" and q["type"] == "whole number"
    out = flow.check(se_file(previous_itr_income=1200000), RULES, None, {q["id"]: 900000})
    foir = out["report"]["checks"]["DB-HL-011"]                           # (18 + 12 + 9) / 3 = 13 lakh -> 1,08,333
    assert "Rs 1,08,333 a month" in foir["working"] and "average of 3 returns" in foir["working"]

def test_v1_1_still_uses_the_latest_return_as_typed():
    c = engine.run(LoanFile.model_validate(se_file(as_on="2027-01-15", previous_itr_income=100000))).checks["DB-HL-011"]
    assert "Rs 1,50,000 a month" in c["working"] and "DB-HL-041" not in c["working"]

def case(name, itrs):
    import dataclasses
    f, x = CASES[name]
    return recommend(f, dataclasses.replace(x, itrs=(itrs,)))

@pytest.mark.parametrize("name", [n for n, (f, _) in CASES.items() if f.applicants[0].type != "salaried"])
@pytest.mark.parametrize("change", [0.5, 0.69, 0.71, 1, 1.29, 1.31, 2])
def test_precheck_and_calculator_take_the_same_income(name, change):
    latest = 1500000
    f, _ = CASES[name]
    r = case(name, (latest, round(latest / change), 1000000))
    nmi = r.eligibility.step("nmi")
    assert engine._rupees(nmi) + " a month" in r.report.checks["DB-HL-011"]["working"]
    assert not any("the two disagree" in n for n in r.refer)

def test_a_big_change_with_only_two_returns_refers():
    r = case("BS06", (1240000, 1860000))                                  # 33% down
    assert r.outcome == "refer" and any("3 income tax returns needed, 2 confirmed" in n for n in r.refer)

def test_a_sharp_fall_uses_the_three_year_average_uncapped():
    r = case("BS06", (1240000, 1860000, 1700000))                         # 48 lakh / 3 = 16 lakh
    assert r.eligibility.step("nmi") == pytest.approx(1600000 / 12) and r.outcome == "sanction"

def test_a_deviation_judged_on_a_higher_income_than_the_slips_give_refers():
    # F37-style gap closed on 25 Dec 2026: the pre-check allows a FOIR deviation on the file's income, but a resolved
    # slip mismatch leaves the calculator a lower one. Before, only a plain Eligible was compared.
    d = json.loads((ROOT / "golden" / "F01.json").read_text(encoding="utf-8"))["file"]
    d["as_on"], d["applicants"][0]["net_monthly_income"] = "2027-04-15", 108000    # (52,069 + 15,000) / 1,08,000 = 62.1%
    f = LoanFile.model_validate(d)
    assert engine.run(f).status == engine.DEV
    months = ("2027-01", "2027-02", "2027-03")
    def go(credit):
        slips = tuple(SlipMonth(m, 108000, credit, "anurag") for m in months)
        return recommend(f, Facts("anurag", LegalReport("Clear, marketable and free from encumbrance.", 30),
                                  datetime.date(2027, 2, 1), None, ((),), (slips,), ((),), ((),)))
    assert go(108000).outcome == "sanction_with_deviation"
    r = go(101000)                                                        # 66.4%: past the 5-point deviation
    assert r.outcome == "refer" and "the two disagree" in r.refer[-1]

def test_confirmed_returns_fill_all_three_years():
    def doc(i, ay, ti):
        return D.Document(id=f"D{i}", type="itr", applicant=0, added_at="2027-04-01T00:00:00Z", sha256="a" * 64,
                          media_type="image/png", size=1, confirmed_by="officer",
                          confirmed={"assessment_year": ay, "itr_form": "ITR-3", "gross_total_income": ti,
                                     "total_income": ti, "filed_on": f"{ay[:4]}-09-30"})
    s = D.summarise_itr([doc(1, "2024-25", 900000), doc(2, "2026-27", 1800000), doc(3, "2025-26", 1200000)], "home_loan",
                        datetime.date(2027, 4, 15), {"type": "self_employed_professional"})
    assert s.ready and s.facts == {"itr_years": 3, "annual_income_itr": 1800000, "previous_itr_income": 1200000,
                                   "third_itr_income": 900000}

def test_a_policy_service_still_on_the_old_text_gets_the_old_rule():
    old = {"itr_years": 2, "basis": "average_total_income", "months": 12, "one_year_deviation_basis": "single_year"}
    assert engine.itr_income((1500000, 1000000), old)[0] == 1250000
