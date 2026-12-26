# Sanction rulebook for the Appraisal copilot (Project 2C session 3, ADR-024 decisions 11-14).
# Fixed rules, no model (RBI MRM guidance, para 7, Illustration 3). It takes the pre-check's report for the file
# (precheck/engine.py, unchanged), the eligibility calculation (appraisal/eligibility.py) and the confirmed facts of
# the legal report, the valuation report and the bureau history, and recommends one outcome:
#   decline  > refer  > sanction_with_deviation  > sanction      (the strongest finding wins; all are listed)
# with every reason tied to a rule. It recommends only: the sanctioning authority decides (ADR-024 decision 2).
import datetime
import re
from dataclasses import dataclass, field

from precheck import engine
from precheck.rules import SnapshotRules
from precheck.schema import LoanFile
from appraisal import eligibility as E
from appraisal.reasons import BY_RULE, Reason

ORDER = ("sanction", "sanction_with_deviation", "refer", "decline")
OPINIONS = {"clear_marketable_free_from_encumbrance": "clear, marketable and free from encumbrance"}
CONDITIONAL = {"clear_and_marketable_subject_to_conditions": "clear and marketable"}   # Anurag, 24 Dec 2026
_SUBJECT_TO = re.compile(r"\s*clear\s+and\s+marketable\s*(?:[,;]?\s*subject\s+to\s+|;\s*)(.+)$", re.I | re.S)

def _norm(s: str) -> str:
    return " ".join(s.lower().split()).rstrip(".")

@dataclass(frozen=True)
class LegalReport:
    opinion: str                        # the advocate's conclusion, as confirmed by the officer
    years_searched: int
    conditions: tuple[str, ...] = ()    # documents to deposit and other conditions: pre-disbursement conditions
    subject_to: tuple[str, ...] = ()    # what the opinion is subject to ("clear and marketable, subject to ..."); if
                                        # empty, read from the opinion's own words (see _title)

def _title(legal: LegalReport, p: dict) -> list[str] | None:
    """DB-HL-035's opinion test. [] = the required words; [conditions] = clear and marketable subject to conditions,
    each met before disbursement (v1.2 as amended 24 Dec 2026); None = anything else (decline)."""
    o = _norm(legal.opinion)
    if o == OPINIONS[p["required_opinion"]]:
        return []
    base = CONDITIONAL.get(p.get("conditional_opinion") or "")
    if not base or not p.get("conditions_before_disbursement") or not o.startswith(base):
        return None
    if legal.subject_to:
        return list(legal.subject_to) if o == base else None
    m = _SUBJECT_TO.match(legal.opinion)
    return [m.group(1).strip().rstrip(".").strip()] if m and m.group(1).strip(" ,;:.") else None

@dataclass(frozen=True)
class Account:
    """One loan or card on an applicant's bureau report."""
    name: str
    dpd: tuple[tuple[datetime.date, int], ...] = ()    # (month, days past due) as the report shows them
    written_off_or_settled_on: datetime.date | None = None

@dataclass(frozen=True)
class Facts:
    confirmed_by: str                                   # the officer who confirmed these facts (ADR-009)
    legal: LegalReport | None = None
    valuation_date: datetime.date | None = None
    bureau_date: datetime.date | None = None            # date of the bureau report; the file's date if not given
    accounts: tuple[tuple[Account, ...], ...] = ()      # per applicant, in the file's order
    slips: tuple[tuple[E.SlipMonth, ...], ...] = ()     # per applicant (salaried)
    itrs: tuple[tuple[float, ...], ...] = ()            # per applicant (self-employed): total income, latest first
    statement_only_emis: tuple[tuple[float, ...], ...] = ()
    refer_notes: tuple[str, ...] = ()                   # cross-source conflicts that stop the documents being used
                                                        # (appraisal/conflicts.py, session 8): each refers the case

@dataclass
class Recommendation:
    outcome: str
    amount: int | None
    reasons: list[Reason] = field(default_factory=list)     # appraisal rules DB-HL-035 to 041
    precheck: list[dict] = field(default_factory=list)      # the pre-check's failing, deviating or pending checks
    refer: list[str] = field(default_factory=list)
    deviations: list[str] = field(default_factory=list)
    approver: str | None = None
    conditions: list[str] = field(default_factory=list)
    listed: list[str] = field(default_factory=list)         # for the note only (DB-HL-039)
    eligibility: E.Result | None = None
    report: engine.Report | None = None

def _months_after(d: datetime.date, months: int) -> datetime.date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return datetime.date(y, m, day)
        except ValueError:
            continue

def _inputs(f: LoanFile, x: Facts) -> E.Inputs:
    apps = []
    for i, a in enumerate(f.applicants):
        get = lambda t, default=(): t[i] if i < len(t) else default
        apps.append(E.Applicant(
            "salaried" if a.type == "salaried" else "self_employed", a.age, role=a.role,
            income_counted=bool(a.role == "primary" or a.income_counted), pension_earning=bool(a.pension_earning),
            slips=get(x.slips), itr_total_incomes=get(x.itrs),
            itr_one_year_deviation=a.type != "salaried" and (a.itr_years or 2) < 2,
            bureau_emis=a.existing_emis or 0, card_outstanding=a.card_outstanding or 0,
            statement_only_emis=get(x.statement_only_emis)))
    L, pr = f.loan, f.property
    return E.Inputs(f.as_on, tuple(apps), L.amount, L.tenure_months, L.rate_pa, pr.cost,
                    pr.stamp_duty_registration or 0, pr.market_value, L.purpose or "")

def _with_confirmed_returns(f: LoanFile, x: Facts) -> LoanFile:
    """The file with each self-employed applicant's income as the confirmed returns give it, so the pre-check below and
    the calculator work from the same figures (ADR-024 decision 27)."""
    apps = []
    for i, a in enumerate(f.applicants):
        its = x.itrs[i] if i < len(x.itrs) else ()
        if a.type != "salaried" and its:
            y = [int(v) for v in its[:3]] + [None] * 3
            a = a.model_copy(update={"annual_income_itr": y[0], "previous_itr_income": y[1], "third_itr_income": y[2]})
        apps.append(a)
    return f.model_copy(update={"applicants": apps})

def recommend(f: LoanFile, x: Facts, rules=None) -> Recommendation:
    rules = rules or SnapshotRules()
    pol = rules.in_force(f.product, f.as_on)
    if f.product != "home_loan" or pol is None or "DB-HL-035" not in pol.rules:
        raise ValueError(f"the Appraisal copilot covers home loans under policy v1.2 (from 1 Apr 2027); "
                         f"got {f.product} on {f.as_on}")
    f = _with_confirmed_returns(f, x)
    P, rep = pol.params, engine.run(f, rules)
    rec = Recommendation("sanction", None, report=rep)
    worst = ["sanction"]
    def hit(outcome):
        if ORDER.index(outcome) > ORDER.index(worst[0]):
            worst[0] = outcome
    def reason(rid, observed, limit, doc, fld):
        c = BY_RULE[rid]
        rec.reasons.append(Reason(c.code, rid, pol.version, pol.rule(rid)["effective_from"], observed, limit, doc,
                                  fld, x.confirmed_by))
        return c

    # 1. The pre-check (DB-HL-001 to 034): not eligible -> decline; something missing -> refer; deviations carried
    rec.precheck = [{"rule_id": k, "status": v["status"], "note": v["note"], "fix": v["fix"]}
                    for k, v in rep.checks.items() if v["status"] != "pass"]
    if rep.status == engine.NE:
        hit("decline")
    elif rep.status == engine.Q:
        rec.refer.append("the pre-check is waiting for documents or the officer's answers")
        hit("refer")
    rec.deviations += rep.deviations
    for n in x.refer_notes:
        rec.refer.append(n); hit("refer")

    # 2. Title (DB-HL-035)
    p = P("DB-HL-035")
    if x.legal is None:
        rec.refer.append("no confirmed legal scrutiny report"); hit("refer")
    else:
        subject = _title(x.legal, p)
        if subject is None or x.legal.years_searched < p["min_title_search_years"]:
            reason("DB-HL-035", f"{x.legal.opinion}; {x.legal.years_searched} years searched",
                   f"clear, marketable and free from encumbrance (or clear and marketable subject to conditions met "
                   f"before disbursement); {p['min_title_search_years']} years", "legal_report", "opinion")
            hit("decline")
        else:
            rec.conditions += [f"Title (DB-HL-035): {c}; to be met before any disbursement" for c in subject]
        rec.conditions += list(x.legal.conditions)

    # 3. Valuation report age (DB-HL-036)
    p = P("DB-HL-036")
    if x.valuation_date is None:
        rec.refer.append("no confirmed valuation report date"); hit("refer")
    elif f.as_on > _months_after(x.valuation_date, p["deviation_max_age_months"]):
        reason("DB-HL-036", x.valuation_date.isoformat(), f"{p['deviation_max_age_months']} months",
               "valuation_report", "date"); hit("refer")
    elif f.as_on > _months_after(x.valuation_date, p["max_age_months"]):
        reason("DB-HL-036", x.valuation_date.isoformat(), f"{p['max_age_months']} months; deviation",
               "valuation_report", "date")
        rec.deviations.append("DB-HL-036")

    # 4. Bureau history (DB-HL-037, DB-HL-038), every applicant
    bdate = x.bureau_date or f.as_on
    p37, p38 = P("DB-HL-037"), P("DB-HL-038")
    since37 = _months_after(bdate, -p37["lookback_months"])
    for i, accs in enumerate(x.accounts):
        for acc in accs:
            bad = [(m, d) for m, d in acc.dpd if m > since37 and d > p37["max_dpd"]]
            if bad:
                m, d = max(bad, key=lambda t: t[1])
                reason("DB-HL-037", f"{acc.name}: {d} days past due in {m:%b %Y}", f"under 30 days in "
                       f"{p37['lookback_months']} months", f"bureau:{i}", acc.name); hit("decline")
            w = acc.written_off_or_settled_on
            if w is not None and w > _months_after(bdate, -p38["lookback_months"]):
                reason("DB-HL-038", f"{acc.name}: written off or settled {w:%d %b %Y}",
                       f"none in {p38['lookback_months']} months", f"bureau:{i}", acc.name); hit("decline")

    # 5. Eligibility (DB-HL-039 to 041 and the amount)
    blank = [n for n, v in (("loan amount", f.loan.amount), ("tenure", f.loan.tenure_months), ("interest rate", f.loan.rate_pa),
                            ("applicant's age", f.applicants[0].age), ("property cost", f.property and f.property.cost),
                            ("valuer's market value", f.property and f.property.market_value)) if v is None]
    # a file sent on with one of these still blank (ADR-034): no amount can be worked out, and a person appraises it
    el = E.Result("refer", pol.version, refer=[f"the eligible amount is not worked out: {', '.join(blank)} not known"]) if blank else E.calculate(_inputs(f, x), rules)
    rec.eligibility, rec.listed = None if blank else el, list(el.listed)
    for s in el.listed:
        reason("DB-HL-039", s, "not counted", "bank_statement", "emis")
    if el.status == "refer":
        rec.refer += el.refer
        if any("DB-HL-040" in r for r in el.refer):
            reason("DB-HL-040", "; ".join(r for r in el.refer if "DB-HL-040" in r), "equal to the rupee",
                   "bank_statement", "salary_credits")
        hit("refer")
    elif el.status == "below_minimum":
        hit("decline")
    elif el.eligible < f.loan.amount and (rep.status == engine.OK or (          # a deviation was judged on the file's
            rep.status == engine.DEV and el.step("nmi") < (engine._income(f, engine.itr_rule(pol)) or 0) - 1)):  # income
        rec.refer.append(f"the pre-check passed but the calculator allows {engine._rupees(el.eligible)} "
                         f"({el.binding}): the two disagree")
        hit("refer")
    se = [a for a in f.applicants if (a.role == "primary" or a.income_counted) and a.type != "salaried"]
    if se and el.status != "refer" and all((a.itr_years or 2) >= 2 for a in se):   # the 1-year case is a deviation
        reason("DB-HL-041", el.step("nmi"), "latest return; average of the last 3 if income changed by more than 30%",
               "itr", "total_income")

    # 6. Deviations: the pre-check's plus the valuation's, at most DB-HL-030's limit
    g = P("DB-HL-030")
    if rec.deviations:
        if len(rec.deviations) > g["max_deviations_per_loan"]:
            rec.precheck.append({"rule_id": "DB-HL-030", "status": "fail",
                                 "note": f"{len(rec.deviations)} deviations; at most {g['max_deviations_per_loan']}",
                                 "fix": None})
            hit("decline")
        else:
            hit("sanction_with_deviation")
            rec.approver = g["approver"]
    rec.outcome = worst[0]
    if rec.outcome in ("sanction", "sanction_with_deviation"):
        rec.amount = int(f.loan.amount)
    return rec
