# Project 2C session 2 (ADR-024): the eligibility calculator against cases computed by hand. Every expected figure
# below was worked out with the plain formulas (EMI, present value of the EMI, LTV band) outside the repo's code and
# written in as a number; none is read from the code under test. All files are dated 15 Apr 2027 (policy v1.2).
import datetime
import pytest
from appraisal.eligibility import Applicant, Inputs, SlipMonth, calculate, rate_pa

D = datetime.date(2027, 4, 15)

def slips(*pairs, resolved=()):
    months = ("2027-01", "2027-02", "2027-03")
    return tuple(SlipMonth(m, s, c, "anurag" if m in resolved else None) for m, (s, c) in zip(months, pairs))

def sal(net, *, age=35, emis=0, card=0, credits=None, resolved=(), **kw):
    credits = credits or (net, net, net)
    return Applicant("salaried", age, slips=slips(*zip((net,) * 3, credits), resolved=resolved),
                     bureau_emis=emis, card_outstanding=card, **kw)

def inputs(applicants, *, requested, tenure=240, rate=8.5, cost, stamp=0, market, purpose="purchase_resale"):
    return Inputs(D, tuple(applicants), requested, tenure, rate, cost, stamp, market, purpose)

def test_a_f01_figures_requested_amount_binds():
    # F01: NMI 1,20,000; other EMIs 15,000; 60% band -> max EMI 57,000; 240 months at 8.5% -> Rs 65,68,157.
    # Cost 80 lakh (stamp duty excluded, cost above Rs 10 lakh), valuer 82 lakh -> 80 lakh; a 64 lakh loan is in the
    # 30-75 lakh band at 80% -> by value Rs 64,00,000. Requested 60 lakh binds. EMI 52,069; FOIR 55.9%.
    # (Plan v0.1 section 5 said "75% -> 60 lakh": it took the band from the cost, not the loan. The band is by loan.)
    r = calculate(inputs([sal(120000, emis=15000)], requested=6000000, cost=8000000, stamp=560000, market=8200000))
    assert (r.status, r.policy_version) == ("computed", "1.2.0")
    assert r.step("nmi") == 120000 and r.step("foir_cap") == 0.60 and r.step("max_emi") == pytest.approx(57000)
    assert r.step("by_income") == 6568157 and r.step("value") == 8000000 and r.step("by_value") == 6400000
    assert (r.eligible, r.binding, r.emi, r.foir_pct) == (6000000, "requested", 52069, 55.9)

def test_b_salary_mismatch_not_resolved_refers():
    r = calculate(inputs([sal(100000, credits=(100000, 95000, 100000))], requested=3000000, cost=4500000,
                         market=4000000))
    assert r.status == "refer" and r.eligible is None
    assert r.refer == ["applicant 0: 2027-02: slip net pay Rs 1,00,000 but salary credit Rs 95,000 (DB-HL-040)"]

def test_b2_a_one_rupee_difference_still_refers():
    r = calculate(inputs([sal(100000, credits=(100000, 99999, 100000))], requested=3000000, cost=4500000,
                         market=4000000))
    assert r.status == "refer"

def test_b3_no_credit_seen_refers():
    r = calculate(inputs([sal(100000, credits=(100000, None, 100000))], requested=3000000, cost=4500000,
                         market=4000000))
    assert r.status == "refer" and "no salary credit" in r.refer[0]

def test_c_mismatch_resolved_uses_the_lower_figure_value_binds():
    # NMI (1,00,000 + 95,000 + 1,00,000) / 3 = 98,333.33; 55% band; EMIs 10,000 + 5% of card 40,000 = 12,000;
    # max EMI 42,083.33. Age 50, salaried, no pension -> to 65 = 15 years = 180 months (requested 240) at 9%:
    # Rs 41,49,139. Value lower of 45 lakh and 40 lakh = 40 lakh: 90% = 36 lakh is above the 30 lakh band top, so
    # 80% -> Rs 32,00,000. Eligible 32 lakh (value).
    a = sal(100000, age=50, emis=10000, card=40000, credits=(100000, 95000, 100000), resolved=("2027-02",))
    r = calculate(inputs([a], requested=5000000, rate=9.0, cost=4500000, market=4000000))
    assert r.status == "computed"
    assert r.step("nmi") == pytest.approx(98333.3333) and r.step("foir_cap") == 0.55
    assert r.step("obligations") == 12000 and r.step("tenure_months") == 180
    assert r.step("by_income") == 4149139 and r.step("by_value") == 3200000
    assert (r.eligible, r.binding) == (3200000, "value")

def test_d_self_employed_latest_return_statement_emi_not_counted():
    # ITR 9,00,000 after 12,00,000: 25% down, within 30% -> latest, / 12 = 75,000; 55% band -> 41,250 (bank-statement
    # EMI of 8,000 not counted). Age 45, self-employed -> to 70 = 25 years: 300 months (30 requested) at 8.9% ->
    # Rs 49,55,793.
    # Cost 9 lakh + stamp 60,000 (cost up to Rs 10 lakh: included) = 9,60,000; valuer 10 lakh -> 9,60,000;
    # 90% -> Rs 8,64,000. Requested 9 lakh. Eligible 8,64,000 (value).
    a = Applicant("self_employed", 45, itr_total_incomes=(900000, 1200000), statement_only_emis=(8000,))
    r = calculate(inputs([a], requested=900000, tenure=360, rate=8.9, cost=900000, stamp=60000, market=1000000))
    assert r.step("nmi") == 75000 and r.step("obligations") == 0 and r.step("max_emi") == pytest.approx(41250)
    assert r.step("tenure_months") == 300 and r.step("by_income") == 4955793
    assert r.step("value") == 960000 and r.step("by_value") == 864000
    assert (r.eligible, r.binding) == (864000, "value")
    assert r.listed == ["EMI Rs 8,000 in the bank statement, not in the bureau report: not counted (DB-HL-039)"]

def test_e_one_year_itr_deviation_uses_that_year():
    a = Applicant("self_employed", 40, itr_total_incomes=(720000,), itr_one_year_deviation=True)
    r = calculate(inputs([a], requested=2000000, cost=4000000, market=4000000))
    assert r.step("nmi") == 60000

def test_e2_one_itr_without_the_deviation_refers():
    a = Applicant("self_employed", 40, itr_total_incomes=(720000,))
    r = calculate(inputs([a], requested=2000000, cost=4000000, market=4000000))
    assert r.status == "refer" and "2 income tax return(s) needed, 1 confirmed" in r.refer[0]

def test_f_below_the_minimum_loan():
    # NMI 30,000 -> 50% = 15,000 - EMIs 12,000 = 3,000 a month; 240 months at 8.5% -> Rs 3,45,692 < Rs 5 lakh.
    r = calculate(inputs([sal(30000, emis=12000)], requested=1500000, cost=2000000, market=2000000))
    assert r.step("by_income") == 345692 and r.status == "below_minimum" and r.eligible is None

def test_g_income_binds():
    # NMI 60,000 -> 55% = 33,000 - 5,000 = 28,000; 240 months at 8.5% -> Rs 32,26,463. Value 60 lakh -> 80% = 48 lakh.
    # Requested 40 lakh. Eligible 32,26,463 (income); EMI 28,000; FOIR (28,000 + 5,000) / 60,000 = 55.0%.
    r = calculate(inputs([sal(60000, emis=5000)], requested=4000000, cost=6000000, market=6000000))
    assert (r.eligible, r.binding, r.emi, r.foir_pct) == (3226463, "income", 28000, 55.0)

def test_h_co_applicant_income_and_emis():
    # Two salaried earners 70,000 + 50,000 = 1,20,000 -> 60%; EMIs 15,000 (on the co-applicant) -> 57,000, as F01.
    p, co = sal(70000), sal(50000, emis=15000, role="co_applicant")
    r = calculate(inputs([p, co], requested=6000000, cost=8000000, stamp=560000, market=8200000))
    assert r.step("nmi") == 120000 and r.step("by_income") == 6568157 and r.eligible == 6000000
    off = Applicant("salaried", 33, role="co_applicant", income_counted=False, bureau_emis=15000)
    r = calculate(inputs([sal(120000), off], requested=6000000, cost=8000000, stamp=560000, market=8200000))
    assert r.step("nmi") == 120000 and r.step("obligations") == 15000      # her EMIs count, her income does not

def test_i_pension_earning_runs_to_70():
    r = calculate(inputs([sal(120000, age=50, pension_earning=True)], requested=6000000, tenure=360,
                         cost=8000000, market=8000000))
    assert r.step("tenure_months") == 240

def test_composite_is_referred_not_guessed():
    r = calculate(inputs([sal(120000)], requested=6000000, cost=8000000, market=8000000,
                         purpose="plot_plus_construction"))
    assert r.status == "refer" and "DB-HL-032" in r.refer[0]

def test_before_v1_2_is_refused():
    with pytest.raises(ValueError, match="v1.2 starts 1 Apr 2027"):
        calculate(Inputs(datetime.date(2027, 1, 15), (sal(120000),), 6000000, 240, 8.5, 8000000, 0, 8000000))

@pytest.mark.parametrize("score,se,woman,want", [
    (760, False, False, 8.5), (810, False, False, 8.3), (720, True, True, 8.85), (None, False, False, 8.8)])
def test_rate_from_db_hl_013(score, se, woman, want):
    # repo 5.90: 750-799 +2.60 = 8.50 (F01's rate); 800+ +2.40 = 8.30; 700-749 +2.90 +0.10 -0.05 = 8.85; NTC +2.90
    assert rate_pa(D, 5.90, score, se, woman) == want

def test_rate_below_700_has_no_spread():
    with pytest.raises(ValueError, match="no spread"):
        rate_pa(D, 5.90, 690)
