# The business-loan rulebook (ADR-032) against the three borrowers worked by hand before it existed (business/cases_v0_1.json), and at every edge.
import copy, json, pathlib
from dataclasses import replace
from fractions import Fraction
import pytest

from appraisal import business_rulebook as B
from appraisal.business_docs import Finding

DOC = json.loads((pathlib.Path(__file__).resolve().parent.parent / "business" / "cases_v0_1.json").read_text(encoding="utf-8"))
CASES = {c["id"]: c for c in DOC["cases"]}
POL = B.policy(DOC["policy"]["version"])

def facts(cid="BC2", **over):
    c = CASES[cid]
    fig = c["figures"] | {"previous_net_profit": 100000, "other_interest": 0, "one_off_income": 0} | over.pop("figures", {})
    return replace(B.Facts("officer-1", c["borrower"], {k: v for k, v in fig.items() if v is not None}, B.NewLoan(**c["new_term_loan"]),
                           findings=(), npa=False, wilful_defaulter=False, owner_score=750), **over)

def limits(rule, **params):
    p = copy.deepcopy(POL)
    p.rules[rule]["params"].update(params)
    return p

@pytest.mark.parametrize("cid", CASES)
def test_the_hand_worked_borrowers_match_exactly(cid):
    c, r = CASES[cid], B.recommend(facts(cid), POL)
    assert {k: (round(float(v.value), 3), v.band) for k, v in r.ratios.items()} == {k: (v["value"], v["band"]) for k, v in c["ratios"].items()}
    assert r.outcome == c["outcome"]
    for effect, want in (("decline", c["declines"]), ("refer", c["refers"])):
        assert sorted(x.rule_id for x in r.reasons if x.effect == effect) == want
    w = c["working_capital"]
    assert (r.working_capital["turnover_method"], r.working_capital["drawing_power"], r.working_capital["suggested_limit"]) == (
        w["turnover_method"]["value"], w["drawing_power"]["value"], w["suggested_limit"])
    assert not r.draft and r.policy_version == "0.1.0"

@pytest.mark.parametrize("v", DOC["variants"], ids=lambda v: v["id"])
def test_the_hand_worked_variants(v):
    x = facts(v["case"])
    if v["id"].endswith("-A"):
        x = replace(x, npa=None, wilful_defaulter=None, owner_score=None) if v["id"] != "BC1-A" else replace(x, new_term_loan=B.NewLoan(x.new_term_loan.amount))
    x = replace(x, figures=x.figures | v.get("figures", {}))
    if s := v.get("score"):
        x = replace(x, owner_score=None, no_credit_history=True) if s == "none" else replace(x, owner_score=s)
    r = B.recommend(x, POL)
    assert (r.outcome, r.cause) == (v["outcome"], v["cause"])
    effect = "refer_missing_evidence" if v["cause"] == "missing_evidence" else v["outcome"]
    if v["outcome"] != "sanction" and v["rule"] != "DB-BL-015":
        assert v["rule"] in [z.rule_id for z in r.reasons if z.effect == effect]

@pytest.mark.parametrize("assets, band", [(1_250_000, "meets"), (1_249_999, "refer"), (1_000_000, "refer"), (999_999, "decline")])
def test_a_value_on_a_limit_is_on_it_and_one_rupee_off_is_not(assets, band):
    assert B.recommend(facts(figures={"current_assets": assets, "current_liabilities": 1_000_000}), POL).ratios["DB-BL-005"].band == band

def test_limits_come_from_the_policy():
    x = facts(figures={"previous_sales": 30_300_000})                       # a fall of just under 1%
    assert B.recommend(x, POL).ratios["DB-BL-012"].band == "meets"
    assert B.recommend(x, limits("DB-BL-012", meets=0)).ratios["DB-BL-012"].band == "refer"
    y = facts(figures={"previous_sales": 34_000_000})
    assert "more than 10%" in B.recommend(y, POL).ratios["DB-BL-012"].note

def test_term_debt_is_never_more_than_all_liabilities_so_its_decline_limit_must_be_the_lower_one():
    for long in range(0, 40_000_001, 2_500_000):
        r = B.recommend(facts(figures={"long_term_loans": long}), POL).ratios
        assert r["DB-BL-009"].value <= r["DB-BL-008"].value
    assert POL.params("DB-BL-009")["refer"] < POL.params("DB-BL-008")["refer"]

@pytest.mark.parametrize("name", [n for n in B.FIGURES if n not in ("previous_net_profit", "stock", "debtors_within_90_days", "trade_creditors", "unsorted_income")])
def test_a_figure_not_known_refers_the_case_and_is_never_taken_as_zero(name):
    r = B.recommend(facts(figures={name: None}), POL)
    assert (r.outcome, r.cause) == ("refer", "missing_evidence")
    assert any(name.replace("_", " ") in z.text or "last year's sales" in z.text for z in r.reasons)

def test_the_working_shown_uses_the_accounts_own_figures():
    r = B.recommend(facts(), POL).ratios
    assert r["DB-BL-011"].working == "Rs 35,00,000 / Rs 3,00,00,000 x 365" and r["DB-BL-012"].working == "Rs 30,00,000 / Rs 2,70,00,000 x 100"

def test_drawings_are_taken_from_a_proprietors_profit_only():
    a, b = B.recommend(facts(), POL).ratios["DB-BL-006"].value, B.recommend(facts(borrower="company"), POL).ratios["DB-BL-006"].value
    assert b - a == Fraction(900_000, 710_000)
    r = B.recommend(facts(borrower="company", figures={"drawings": None}), POL)
    assert r.ratios["DB-BL-006"].value == b

def test_one_off_income_is_left_out_of_dscr():
    a, b = B.recommend(facts(), POL).ratios["DB-BL-006"].value, B.recommend(facts(figures={"one_off_income": 710_000}), POL).ratios["DB-BL-006"].value
    assert a - b == 1

def test_other_income_nobody_sorted_matters_only_if_it_could_change_a_band():
    assert B.recommend(facts(figures={"unsorted_income": 100_000}), POL).outcome == "sanction"
    r = B.recommend(facts(figures={"unsorted_income": 1_000_000}), POL)                    # DSCR 2.82 or 1.41
    assert (r.outcome, r.cause, r.ratios["DB-BL-006"].band) == ("refer", "missing_evidence", "missing")

def test_no_term_loan_and_no_interest_do_not_apply():
    none = {"term_loan_due_12_months": 0, "long_term_loans": 0, "term_loan_interest": 0, "cash_credit_interest": 0}
    r = B.recommend(facts(new_term_loan=None, figures=none), POL)
    assert r.ratios["DB-BL-006"].band == r.ratios["DB-BL-007"].band == "not_applicable" and r.outcome == "sanction"
    r = B.recommend(facts(new_term_loan=None, figures=none | {"long_term_loans": 500_000}), POL)       # a loan, but nothing due on it?
    assert r.ratios["DB-BL-006"].band == "missing" and r.outcome == "refer"

def test_ebitda_of_zero_or_less_refers_under_debt_to_ebitda():
    r = B.recommend(facts(figures={"ebitda": 0}), POL)
    assert r.ratios["DB-BL-010"].band == "refer" and r.ratios["DB-BL-007"].band == "decline" and r.outcome == "decline"

@pytest.mark.parametrize("over", [{"figures": {"tangible_net_worth": 0}}, {"figures": {"net_profit": -1, "previous_net_profit": -1}},
                                  {"npa": True}, {"wilful_defaulter": True}, {"confirmed_forged": True}])
def test_each_hard_stop_declines_even_when_evidence_is_missing(over):
    r = B.recommend(facts(findings=None, **over), POL)
    assert (r.outcome, r.cause) == ("decline", "hard_stop") and r.reasons[0].effect == "decline"

def test_a_loss_in_one_year_is_no_hard_stop():
    assert not [z for z in B.recommend(facts(figures={"previous_net_profit": -1}), POL).reasons if z.rule_id == "DB-BL-004"]

def test_documents_that_disagree_refer_until_an_officer_gives_a_reason():
    d = Finding("turnover_differs", False, "turnover differs", "DB-BL-003")
    r = B.recommend(facts(findings=(d,)), POL)
    assert (r.outcome, r.cause) == ("refer", "documents_disagree")
    assert B.recommend(facts(findings=(d,), cleared={"turnover_differs": "  "}), POL).outcome == "refer"
    r = B.recommend(facts(findings=(d,), cleared={"turnover_differs": "GST credit note seen"}), POL)
    assert r.outcome == "sanction" and "GST credit note seen" in r.notes[0]

def test_a_missing_document_cannot_be_cleared_by_a_word_and_an_open_question_does_not_refer():
    m = Finding("not_there", None, "not here: balance sheet", "DB-BL-002")
    assert B.recommend(facts(findings=(m,), cleared={"not_there": "fine"}), POL).cause == "missing_evidence"
    assert B.recommend(facts(findings=None), POL).cause == "missing_evidence"
    assert B.recommend(facts(findings=(Finding("gst_status", None, "check the portal"),)), POL).outcome == "sanction"

def test_missing_evidence_comes_before_a_disagreement():
    r = B.recommend(facts(npa=None, findings=(Finding("name_differs", False, "names differ", "DB-BL-003"),)), POL)
    assert r.cause == "missing_evidence" and [z.effect for z in r.reasons] == ["refer_missing_evidence", "refer"]

def test_scope_and_maximum_amount():
    assert B.recommend(facts(financial_business=True), POL).cause == "policy"
    assert {B.recommend(facts(borrower=b), POL).cause for b in ("company", "partnership_firm", "trust")} == {"policy"}
    assert B.recommend(facts(cash_credit_asked=49_000_000), POL).outcome == "sanction"          # with the Rs 10 lakh term loan: 5 crore
    assert B.recommend(facts(cash_credit_asked=49_000_001), POL).cause == "policy"

@pytest.mark.parametrize("score, outcome", [(700, "sanction"), (699, "refer"), (680, "refer"), (679, "decline")])
def test_the_owners_credit_score(score, outcome):
    assert B.recommend(facts(owner_score=score), POL).outcome == outcome

def test_the_working_capital_limit_is_only_a_suggestion():
    r = B.recommend(facts(figures={"debtors_within_90_days": None}), POL)
    assert r.working_capital["suggested_limit"] is None and "90 days" in r.working_capital["note"] and r.outcome == "sanction"
    big = B.recommend(facts(figures={"sales": 300_000_000}), POL).working_capital
    assert big["suggested_limit"] is None and "turnover method" in big["note"]
    paid = B.recommend(facts(figures={"stock": 1_000_000}), POL).working_capital          # creditors are more than the stock
    assert paid["drawing_power"] == 3_500_000 * 75 // 100

def test_no_collateral_on_a_small_loan_to_a_small_enterprise():
    assert "no collateral" in B.recommend(facts(enterprise_size="micro"), POL).notes[0]
    assert B.recommend(facts(enterprise_size="medium"), POL).notes == []

def test_it_refuses_figures_nobody_confirmed_or_it_does_not_know():
    with pytest.raises(ValueError, match="officer"):
        B.recommend(facts(confirmed_by=""), POL)
    with pytest.raises(ValueError, match="religion"):
        B.recommend(facts(figures={"religion": 1}), POL)

def test_from_accounts_leaves_what_a_balance_sheet_does_not_show_unknown():
    from appraisal.financials import Year
    base = {k: 1 for k in ("sales", "net_profit", "stock", "debtors", "long_term_loans", "tangible_net_worth")}
    got = B.from_accounts([Year("2026-03-31", base), Year("2025-03-31", base)])
    assert got["previous_sales"] == 1 and got["other_borrowings"] == 0 and "debtors_within_90_days" not in got
    odd = B.from_accounts([Year("2026-03-31", base | {"tangible_net_worth": None}, ["Loan from a friend"]), Year("2025-03-31", base)])
    assert not {"other_borrowings", "long_term_loans", "tangible_net_worth"} & set(odd) and odd["sales"] == 1
