# Eligibility calculator for the Appraisal copilot (Project 2C session 2, ADR-024).
# Deterministic code only: the model never does arithmetic (plan v0.1, section 5). Every limit comes from the rules in
# force on the file's date (rules_snapshot/, home-loan policy v1.2 from 1 Apr 2027), and every step is returned with
# its working, so the appraisal note can quote numbers it did not compute. The EMI, the LTV band search and rupee
# formatting are the pre-check engine's own (precheck/engine.py), so both always agree.
#
# Rules applied:  DB-HL-040 salary (slip net pay vs the month's salary credit, to the rupee; lower once resolved)
#                 DB-HL-041 self-employed NMI (average total income of the last 2 ITRs / 12; 1 year on the deviation)
#                 DB-HL-039 obligations (bureau EMIs only; EMIs seen only in the bank statement are listed, not counted)
#                 DB-HL-011 FOIR cap by NMI band, card outstanding counted at its share
#                 DB-HL-012 + DB-HL-004 tenure (requested, capped at the maximum and at the maturity age)
#                 DB-HL-010 + DB-HL-009 value (stamp duty only up to its cost limit; lower of cost and valuer's value)
#                 DB-HL-008 amount limits
# Not handled here (status "refer", with the reason): plot + construction (DB-HL-032), a second house on mortgaged land
# (DB-HL-034), and DB-HL-004's family age basis (only the primary applicant's maturity age caps the tenure; the
# pre-check still tests every applicant's age). Pricing (DB-HL-013) is a separate helper, rate_pa().
import datetime, math
from dataclasses import dataclass, field

from precheck.engine import _band, _max_loan_by_band, _rupees, emi
from precheck.rules import SnapshotRules

@dataclass(frozen=True)
class SlipMonth:
    month: str                      # "2027-03"
    slip_net: float                 # net pay on the confirmed slip
    credit: float | None            # salary credited that month (bank statement); None = not seen
    resolved_by: str | None = None  # the officer who resolved a mismatch, with a reason kept on the record

@dataclass(frozen=True)
class Applicant:
    type: str                                   # "salaried" | "self_employed"
    age: int
    role: str = "primary"
    income_counted: bool = True                 # co-applicants only; the primary's income always counts
    pension_earning: bool = False
    slips: tuple[SlipMonth, ...] = ()           # salaried
    itr_total_incomes: tuple[float, ...] = ()   # self-employed: total income, latest return first
    itr_one_year_deviation: bool = False        # DB-HL-030 approved: one return instead of two
    bureau_emis: float = 0.0                    # confirmed from the bureau report
    card_outstanding: float = 0.0
    statement_only_emis: tuple[float, ...] = () # EMIs seen in the bank statement but not in the bureau (DB-HL-039)

@dataclass(frozen=True)
class Inputs:
    as_on: datetime.date
    applicants: tuple[Applicant, ...]
    requested: float
    tenure_months: int
    rate_pa: float
    cost: float
    stamp_duty_registration: float
    market_value: float
    purpose: str = "purchase_resale"
    product: str = "home_loan"

@dataclass
class Step:
    name: str
    value: object
    working: str
    rule_id: str | None = None

@dataclass
class Result:
    status: str                         # "computed" | "below_minimum" | "refer"
    policy_version: str
    eligible: int | None = None
    binding: str | None = None          # "requested" | "income" | "value" | "max_amount"
    emi: int | None = None
    foir_pct: float | None = None
    steps: list[Step] = field(default_factory=list)
    refer: list[str] = field(default_factory=list)
    listed: list[str] = field(default_factory=list)   # for the note only, never in a number (DB-HL-039)

    def step(self, name):
        return next(s.value for s in self.steps if s.name == name)

NEEDS = ("DB-HL-039", "DB-HL-040", "DB-HL-041")

def _policy(rules, product, as_on):
    pol = (rules or SnapshotRules()).in_force(product, as_on)
    if pol is None or any(r not in pol.rules for r in NEEDS):
        raise ValueError(f"no {product} policy with the appraisal rules on {as_on} (v1.2 starts 1 Apr 2027)")
    return pol

def _nmi(a: Applicant, P) -> tuple[float | None, str, list[str]]:
    """One applicant's net monthly income, its working, and any reason to refer."""
    if a.type == "salaried":
        p = P("DB-HL-040")
        if not a.slips:
            return None, "", ["no confirmed salary slips"]
        used, refer = [], []
        for s in a.slips:
            if s.credit is None:
                refer.append(f"{s.month}: no salary credit seen in the bank statement")
                continue
            if abs(s.slip_net - s.credit) > p["tolerance_inr"]:
                if not s.resolved_by:
                    refer.append(f"{s.month}: slip net pay {_rupees(s.slip_net)} but salary credit "
                                 f"{_rupees(s.credit)} (DB-HL-040)")
                    continue
                used.append(min(s.slip_net, s.credit) if p["nmi_after_resolution"] == "lower" else s.slip_net)
            else:
                used.append(s.slip_net)
        if refer:
            return None, "", refer
        v = sum(used) / len(used)
        return v, f"average of {len(used)} months ({', '.join(_rupees(x) for x in used)}) = {_rupees(v)}", []
    p = P("DB-HL-041")
    n = 1 if a.itr_one_year_deviation else p["itr_years"]
    if len(a.itr_total_incomes) < n:
        return None, "", [f"{n} income tax return(s) needed, {len(a.itr_total_incomes)} confirmed (DB-HL-041)"]
    yrs = a.itr_total_incomes[:n]
    v = sum(yrs) / n / p["months"]
    return v, (f"average of {n} returns ({', '.join(_rupees(x) for x in yrs)}) ÷ 12 = {_rupees(v)}" if n > 1 else
               f"one return {_rupees(yrs[0])} ÷ 12 = {_rupees(v)} (1-year deviation, DB-HL-030)"), []

def calculate(x: Inputs, rules=None) -> Result:
    pol = _policy(rules, x.product, x.as_on)
    P = pol.params
    out = Result("computed", pol.version)
    if x.purpose in ("plot_plus_construction",):
        out.status, out.refer = "refer", ["plot + construction (DB-HL-032) is not calculated here"]
        return out
    earners = [a for a in x.applicants if a.role == "primary" or a.income_counted]

    # Income (DB-HL-040 / DB-HL-041)
    nmi = 0.0
    for i, a in enumerate(earners):
        v, how, why = _nmi(a, P)
        out.refer += [f"applicant {i}: {w}" for w in why]
        if v is not None:
            nmi += v
            out.steps.append(Step(f"nmi[{i}]", v, how, "DB-HL-040" if a.type == "salaried" else "DB-HL-041"))
    if out.refer:
        out.status = "refer"
        return out
    out.steps.append(Step("nmi", nmi, f"{_rupees(nmi)} a month from {len(earners)} earner(s)"))

    # Obligations (DB-HL-039, DB-HL-011)
    p11 = P("DB-HL-011")
    if not P("DB-HL-039")["bank_statement_only_emis_counted"]:
        out.listed = [f"EMI {_rupees(e)} in the bank statement, not in the bureau report: not counted (DB-HL-039)"
                      for a in x.applicants for e in a.statement_only_emis]
    obl = sum(a.bureau_emis + p11["card_outstanding_pct_as_emi"] * a.card_outstanding for a in x.applicants)
    out.steps.append(Step("obligations", obl, f"bureau EMIs + {100 * p11['card_outstanding_pct_as_emi']:g}% of card "
                                              f"outstanding = {_rupees(obl)}", "DB-HL-039"))
    cap = _band(p11["foir_bands"], nmi, "max_nmi", "max_foir")
    max_emi = cap * nmi - obl
    out.steps.append(Step("foir_cap", cap, f"{100 * cap:g}% for NMI {_rupees(nmi)}", "DB-HL-011"))
    out.steps.append(Step("max_emi", max_emi, f"{100 * cap:g}% × {_rupees(nmi)} − {_rupees(obl)} = {_rupees(max_emi)}",
                          "DB-HL-011"))

    # Tenure (DB-HL-012, DB-HL-004: the primary applicant's maturity age)
    a = x.applicants[0]
    lim = P("DB-HL-004")["max_age_at_maturity"]
    age_limit = lim["self_employed"] if a.type == "self_employed" else \
        lim["salaried_pension" if a.pension_earning else "salaried_non_pension"]
    n = min(x.tenure_months, 12 * P("DB-HL-012")["max_tenure_years"], 12 * max(0, age_limit - a.age))
    out.steps.append(Step("tenure_months", n, f"requested {x.tenure_months}, at most "
                          f"{P('DB-HL-012')['max_tenure_years']} years and to age {age_limit} = {n} months",
                          "DB-HL-012"))

    # By income
    if max_emi <= 0 or n <= 0:
        by_income = 0
    else:
        r = x.rate_pa / 1200
        by_income = math.floor(max_emi * (1 - (1 + r) ** -n) / r + 1e-6)
    out.steps.append(Step("by_income", by_income, f"{_rupees(max(max_emi, 0))} a month for {n} months at "
                          f"{x.rate_pa:g}% = {_rupees(by_income)}", "DB-HL-011"))

    # By value (DB-HL-010, DB-HL-009)
    p10, p9 = P("DB-HL-010"), P("DB-HL-009")
    incl = x.cost <= p10["stamp_duty_inclusion_max_property_cost"]
    cost = x.cost + (x.stamp_duty_registration if incl else 0)
    base = min(cost, x.market_value) if p9.get("value_basis") == "lower_of_cost_and_valuer_market_value" else cost
    by_value = _max_loan_by_band(p9["ltv_bands"], base)
    out.steps.append(Step("value", base, f"lower of cost {_rupees(cost)} (stamp duty "
                          f"{'included' if incl else 'excluded'}) and valuer {_rupees(x.market_value)}", "DB-HL-010"))
    out.steps.append(Step("by_value", by_value, f"largest loan within the LTV bands on {_rupees(base)} = "
                          f"{_rupees(by_value)}", "DB-HL-009"))

    # Eligible amount (DB-HL-008)
    p8 = P("DB-HL-008")
    cands = {"requested": math.floor(x.requested), "income": by_income, "value": by_value,
             "max_amount": p8["max_amount"]}
    out.binding = min(cands, key=lambda k: (cands[k], list(cands).index(k)))
    amt = cands[out.binding]
    out.steps.append(Step("eligible", amt, "lowest of " + ", ".join(f"{k} {_rupees(v)}" for k, v in cands.items()),
                          "DB-HL-008"))
    if amt < p8["min_amount"]:
        out.status = "below_minimum"
        return out
    out.eligible = amt
    e = emi(amt, x.rate_pa, n)
    out.emi = round(e)
    out.foir_pct = round(100 * (e + obl) / nmi, 1)
    out.steps.append(Step("foir", out.foir_pct, f"({_rupees(e)} + {_rupees(obl)}) ÷ {_rupees(nmi)}", "DB-HL-011"))
    return out

def rate_pa(as_on: datetime.date, repo_rate: float, score: int | None, self_employed: bool = False,
            woman_owner: bool = False, rules=None) -> float:
    """DB-HL-013: repo rate plus the spread for the score band (no score: new to credit), plus the self-employed
    add-on, less the woman-owner discount. The repo rate is an input: it is RBI's, not the policy's."""
    p = _policy(rules, "home_loan", as_on).params("DB-HL-013")
    s = p["spread_by_score"]
    band = ("ntc" if score is None else "800+" if score >= 800 else "750-799" if score >= 750
            else "700-749" if score >= 700 else None)
    if band not in s:                       # below 700 the rule sets no spread (a DB-HL-007 deviation): refer
        raise ValueError(f"DB-HL-013 sets no spread for score {score}")
    return round(repo_rate + s[band] + (p["self_employed_add"] if self_employed else 0)
                 - (p["woman_owner_discount"] if woman_owner else 0), 4)
