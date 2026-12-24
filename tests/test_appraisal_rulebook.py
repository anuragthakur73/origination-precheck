# Project 2C session 3 (ADR-024): the sanction rulebook's golden outcomes. Each case is a golden pre-check file
# re-dated to 15 Apr 2027 (policy v1.2; its pre-check result is unchanged, checked below) plus the confirmed facts
# of the legal report, the valuation and the bureau history. The expected outcome, amount, deviations and reason
# codes were written by hand from Anurag's rules of 22 Dec 2026, not read from the code under test.
import datetime, json, pathlib
import pytest
from precheck import engine
from precheck.schema import LoanFile
from appraisal.eligibility import SlipMonth
from appraisal.rulebook import Account, Facts, LegalReport, recommend

D = datetime.date
ASON = D(2027, 4, 15)
GOLD = pathlib.Path(__file__).resolve().parent.parent / "golden"
OK_TITLE = LegalReport("Clear, marketable and free from encumbrance.", 30, ("Deposit the original sale deed",))
CLEAN = Account("home loan, other bank", tuple((D(2026, m, 1), 0) for m in range(5, 13)))

def file(name, **loan):
    d = json.loads((GOLD / f"{name}.json").read_text(encoding="utf-8"))["file"]
    d["as_on"] = ASON.isoformat()
    d["loan"].update(loan)
    return LoanFile.model_validate(d)

def facts(f, *, legal=OK_TITLE, valuation=D(2027, 2, 1), accounts=None, credits=None, resolved=(), itrs=None,
          stmt=()):
    slips, its = [], []
    for a in f.applicants:
        net = a.net_monthly_income or 0
        cr = credits or (net, net, net)
        slips.append(tuple(SlipMonth(m, net, c, "anurag" if m in resolved else None)
                           for m, c in zip(("2027-01", "2027-02", "2027-03"), cr)))
        its.append(itrs or ((a.annual_income_itr,) * (a.itr_years or 2) if a.annual_income_itr else ()))
    return Facts("anurag", legal, valuation, None, (accounts if accounts is not None else (CLEAN,),) +
                 ((),) * (len(f.applicants) - 1), tuple(slips), tuple(its), (stmt,))

def codes(r):
    return sorted(x.code for x in r.reasons)

@pytest.mark.parametrize("name,status", [("F01", engine.OK), ("F03", engine.NE), ("F04", engine.DEV),
                                         ("F07", engine.Q), ("F30", engine.DEV), ("F37", engine.DEV)])
def test_redating_to_v1_2_keeps_the_precheck_result(name, status):
    expected = json.loads((GOLD / f"{name}.json").read_text(encoding="utf-8"))["expected"][-1]["status"]
    r = engine.run(file(name))
    assert r.policy_version == "1.2.0" and r.status == status == expected

def test_s01_clean_file_sanction_with_the_legal_conditions():
    f = file("F01"); r = recommend(f, facts(f))
    assert (r.outcome, r.amount, r.deviations, codes(r)) == ("sanction", 6000000, [], [])
    assert r.conditions == ["Deposit the original sale deed"] and r.approver is None

def test_s02_score_deviation_from_the_precheck():
    f = file("F04"); r = recommend(f, facts(f))
    assert (r.outcome, r.amount, r.deviations, r.approver) == ("sanction_with_deviation", 4000000, ["DB-HL-007"],
                                                               "regional_credit_head")

@pytest.mark.parametrize("valuation,outcome,devs,cs", [
    (D(2026, 10, 15), "sanction", [], []),                                      # exactly 6 months: within
    (D(2026, 10, 14), "sanction_with_deviation", ["DB-HL-036"], ["VALUATION_STALE"]),
    (D(2026, 4, 15), "sanction_with_deviation", ["DB-HL-036"], ["VALUATION_STALE"]),   # exactly 1 year: deviable
    (D(2026, 4, 14), "refer", [], ["VALUATION_STALE"]),                         # over 1 year: fresh valuation
])
def test_s03_valuation_age(valuation, outcome, devs, cs):
    f = file("F01"); r = recommend(f, facts(f, valuation=valuation))
    assert (r.outcome, r.deviations, codes(r)) == (outcome, devs, cs)
    assert r.amount == (6000000 if outcome != "refer" else None)

def test_s04_two_deviations_allowed():
    f = file("F04"); r = recommend(f, facts(f, valuation=D(2026, 10, 1)))
    assert (r.outcome, r.deviations) == ("sanction_with_deviation", ["DB-HL-007", "DB-HL-036"])

def test_s05_a_third_deviation_declines():
    f = file("F12", tenure_months=360)
    assert recommend(f, facts(f)).outcome == "sanction_with_deviation"          # score + FOIR: two, allowed
    r = recommend(f, facts(f, valuation=D(2026, 10, 1)))
    assert (r.outcome, r.amount, r.deviations) == ("decline", None, ["DB-HL-007", "DB-HL-011", "DB-HL-036"])
    assert any(p["rule_id"] == "DB-HL-030" and p["status"] == "fail" for p in r.precheck)

@pytest.mark.parametrize("legal", [LegalReport("Clear, marketable and free from encumbrance", 12),
                                   LegalReport("Clear and marketable, subject to mutation in the seller's name", 14),
                                   LegalReport("Clear and marketable", 30),
                                   LegalReport("Clear and marketable, subject to", 30),
                                   LegalReport("Marketable, subject to release of the seller's mortgage", 30),
                                   LegalReport("Not clear; title disputed", 30)])
def test_s07_title_not_as_required_declines(legal):
    f = file("F01"); r = recommend(f, facts(f, legal=legal))
    assert (r.outcome, codes(r)) == ("decline", ["TITLE_NOT_CLEAR"])

@pytest.mark.parametrize("opinion,condition", [
    # Anurag, 24 Dec 2026 (banker-labelled set BS16, BS06): accepted, the condition met before disbursement
    ("Clear and marketable, subject to release of the existing mortgage with the seller's bank",
     "release of the existing mortgage with the seller's bank"),
    ("Clear and marketable; mutation in the seller's name is pending with the municipality",
     "mutation in the seller's name is pending with the municipality"),
    ("clear  and MARKETABLE subject to mutation in the seller's name.", "mutation in the seller's name")])
def test_s07b_clear_and_marketable_subject_to_conditions_sanctions_with_a_pre_disbursement_condition(opinion, condition):
    f = file("F01"); r = recommend(f, facts(f, legal=LegalReport(opinion, 15, ("Deposit the original sale deed",))))
    assert (r.outcome, r.amount, codes(r), r.deviations) == ("sanction", f.loan.amount, [], [])
    assert r.conditions == [f"Title (DB-HL-035): {condition}; to be met before any disbursement",
                            "Deposit the original sale deed"]

def test_s07c_subject_to_given_separately():
    f = file("F01")
    r = recommend(f, facts(f, legal=LegalReport("Clear and marketable.", 20, subject_to=("release of mortgage",))))
    assert r.outcome == "sanction" and r.conditions[0].startswith("Title (DB-HL-035): release of mortgage")
    r = recommend(f, facts(f, legal=LegalReport("Clear, marketable and free", 20, subject_to=("release",))))
    assert r.outcome == "decline" and codes(r) == ["TITLE_NOT_CLEAR"]
    r = recommend(f, facts(f, legal=LegalReport("Clear and marketable, but title disputed", 20, subject_to=("release",))))
    assert r.outcome == "decline" and codes(r) == ["TITLE_NOT_CLEAR"]

def test_s08_no_legal_report_refers():
    f = file("F01"); r = recommend(f, facts(f, legal=None))
    assert (r.outcome, codes(r)) == ("refer", []) and "no confirmed legal scrutiny report" in r.refer

@pytest.mark.parametrize("dpd,month,outcome", [(45, D(2026, 9, 1), "decline"), (30, D(2026, 9, 1), "decline"),
                                               (29, D(2026, 9, 1), "sanction"), (60, D(2026, 4, 1), "sanction")])
def test_s09_repayment_track(dpd, month, outcome):
    # 30+ days past due in the 12 months before the bureau report (15 Apr 2027) declines; 29 does not; Apr 2026 is
    # outside the 12 months.
    f = file("F01"); r = recommend(f, facts(f, accounts=(Account("credit card", ((month, dpd),)),)))
    assert r.outcome == outcome and codes(r) == (["DPD_30_12M"] if outcome == "decline" else [])

@pytest.mark.parametrize("on,outcome", [(D(2024, 10, 15), "decline"), (D(2024, 4, 16), "decline"),
                                        (D(2024, 4, 15), "sanction"), (D(2024, 3, 15), "sanction")])
def test_s11_written_off_or_settled_in_36_months(on, outcome):
    f = file("F01"); r = recommend(f, facts(f, accounts=(Account("personal loan", (), on),)))
    assert r.outcome == outcome and codes(r) == (["WRITEOFF_SETTLED_36M"] if outcome == "decline" else [])

def test_s12_salary_mismatch_refers_and_resolved_uses_the_lower():
    f = file("F01")
    r = recommend(f, facts(f, credits=(120000, 119000, 120000)))
    assert (r.outcome, codes(r)) == ("refer", ["SALARY_CREDIT_MISMATCH"])
    r = recommend(f, facts(f, credits=(120000, 119000, 120000), resolved=("2027-02",)))
    assert r.outcome == "sanction" and r.eligibility.step("nmi") == pytest.approx(119666.6667)

def test_s13_emi_only_in_the_statement_is_listed_not_counted():
    f = file("F01"); r = recommend(f, facts(f, stmt=(8000,)))
    assert (r.outcome, codes(r)) == ("sanction", ["EMI_NOT_IN_BUREAU"])
    assert r.eligibility.step("obligations") == 15000

def test_s14_precheck_waiting_refers():
    f = file("F07"); r = recommend(f, facts(f))
    assert r.outcome == "refer" and r.amount is None

def test_s15_precheck_not_eligible_declines_with_its_fix():
    f = file("F03"); r = recommend(f, facts(f))
    assert (r.outcome, r.amount) == ("decline", None)
    ltv = next(p for p in r.precheck if p["rule_id"] == "DB-HL-009")
    assert ltv["status"] == "fail" and ltv["fix"]["to"] == 6400000

def test_s16_self_employed_one_return_on_the_deviation():
    # F30: one ITR of Rs 18,00,000 on the DB-HL-030 deviation -> NMI 1,50,000; no DB-HL-041 reason (the
    # deviation is the reason).
    f = file("F30"); r = recommend(f, facts(f))
    assert (r.outcome, r.deviations, codes(r)) == ("sanction_with_deviation", ["DB-HL-005"], [])
    assert r.eligibility.step("nmi") == 150000

def test_s17_decline_wins_and_every_finding_is_listed():
    f = file("F03")
    r = recommend(f, facts(f, legal=LegalReport("Not clear", 30), valuation=D(2026, 1, 1),
                           accounts=(Account("card", ((D(2026, 12, 1), 90),)),)))
    assert r.outcome == "decline" and codes(r) == ["DPD_30_12M", "TITLE_NOT_CLEAR", "VALUATION_STALE"]

def test_s18_every_reason_names_the_officer_and_v1_2():
    f = file("F01")
    r = recommend(f, facts(f, legal=LegalReport("Not clear", 30), stmt=(5000,)))
    assert r.reasons and all(x.confirmed_by == "anurag" and x.policy_version == "1.2.0" for x in r.reasons)

def test_only_home_loans_on_v1_2():
    d = json.loads((GOLD / "F01.json").read_text(encoding="utf-8"))["file"]
    f = LoanFile.model_validate(d)                                              # 15 Jan 2027: v1.1
    with pytest.raises(ValueError, match="v1.2"):
        recommend(f, facts(f))

def test_s19_precheck_and_calculator_disagree_refers():
    # The file says NMI 1,20,000, but a resolved month of Rs 60,000 makes the calculator's NMI 1,00,000 -> 55% ->
    # 40,000 a month after EMIs of 15,000 -> about Rs 46 lakh by income, under the 60 lakh asked. The pre-check
    # (on the file's figure) passes, so the two disagree: refer, never sanction on the higher figure.
    f = file("F01"); r = recommend(f, facts(f, credits=(120000, 60000, 120000), resolved=("2027-02",)))
    assert (r.outcome, r.eligibility.binding) == ("refer", "income")
    assert r.eligibility.step("nmi") == 100000 and "the two disagree" in r.refer[0]
