# Business-loan ratios and rulebook (phase 3 of the multi-agent plan, ADR-032). Fixed rules, no model.
# It takes figures an officer has confirmed, works out the eight ratios of DB-BL-005 to 012 and recommends one outcome (DB-BL-015):
#   decline > refer for missing evidence > refer > sanction          (the first that applies; every reason is listed)
# Every limit is read from the policy, never written here. It recommends only: a credit officer decides.
# A figure that is not known stays None and refers the case; nothing is estimated. Ratios are exact fractions, so a value on a limit is on it.
from dataclasses import dataclass, field, replace
from fractions import Fraction

from appraisal.business_docs import Finding
from precheck.engine import _rupees as _rs
from precheck.rules import Policy, SnapshotRules

RULEBOOK_VERSION = "business-rulebook-v4"
MISSING_RULE = "DB-BL-002"                       # a finding under this rule is a missing document, not a disagreement
HARD_STOPS = (("npa", "currently a non-performing asset"), ("wilful_defaulter", "on a wilful defaulter list"))
FIGURES = ("sales", "previous_sales", "ebitda", "depreciation", "cash_credit_interest", "term_loan_interest", "net_profit",
           "previous_net_profit", "drawings", "current_assets", "stock", "debtors", "debtors_within_90_days", "current_liabilities",
           "trade_creditors", "cash_credit", "term_loan_due_12_months", "other_borrowings", "other_interest", "long_term_loans", "tangible_net_worth", "one_off_income", "unsorted_income")

@dataclass(frozen=True)
class NewLoan:
    """The term loan asked for. The first year's principal and interest come from the repayment schedule: None until there is one."""
    amount: int
    first_year_principal: int | None = None
    first_year_interest: int | None = None

@dataclass(frozen=True)
class Facts:
    confirmed_by: str                            # the officer who confirmed the figures (ADR-009)
    borrower: str                                # DB-BL-001's words: sole_proprietor, partnership_firm, llp, company
    figures: dict                                # whole rupees, names as in FIGURES; a name left out is not known
    new_term_loan: NewLoan | None = None
    cash_credit_asked: int = 0                   # the cash credit limit asked for, in full, new or renewed
    findings: tuple[Finding, ...] | None = None  # appraisal/business_docs.compare; None = the documents were not compared
    cleared: dict = field(default_factory=dict)  # finding code -> the officer's reason, for a disagreement looked into
    npa: bool | None = None                      # borrower or guarantor, from the bureau report; None = not recorded
    wilful_defaulter: bool | None = None         # from the list search; None = not recorded
    owner_score: int | None = None               # the proprietor's bureau score; None = not recorded
    no_credit_history: bool = False              # the bureau report is there and shows no history
    confirmed_forged: bool = False               # a person has confirmed it, never code
    financial_business: bool = False
    enterprise_size: str | None = None           # micro, small, medium, from the Udyam certificate

@dataclass(frozen=True)
class Ratio:
    rule_id: str
    name: str
    band: str                                    # meets | refer | decline | not_applicable | missing
    value: Fraction | None = None
    working: str = ""                            # in rupees, for the officer
    note: str = ""

@dataclass(frozen=True)
class Reason:
    rule_id: str
    effect: str                                  # decline | refer_missing_evidence | refer
    text: str

@dataclass
class Recommendation:
    outcome: str                                 # sanction | refer | decline
    cause: str | None                            # hard_stop | ratio | credit_score | missing_evidence | documents_disagree | policy
    ratios: dict
    reasons: list
    working_capital: dict
    notes: list
    amount: int | None                           # what is recommended: all that was asked for, on a sanction; otherwise None
    policy_version: str
    draft: bool                                  # the policy is not approved: for testing only
    confirmed_by: str

class _Unknown(Exception):
    """A figure a ratio needs is not known."""

def _band(p: dict, v: Fraction) -> str:
    ok = (lambda a, b: a >= b) if p["op"] == ">=" else (lambda a, b: a <= b)
    limit = lambda x: Fraction(str(x))
    if ok(v, limit(p["meets"])):
        return "meets"
    return "refer" if p["refer"] is None or ok(v, limit(p["refer"])) else p["on_fail"]

def _need(f: dict, *names) -> list[int]:
    if blank := [n.replace("_", " ") for n in names if f.get(n) is None]:
        raise _Unknown(", ".join(blank))
    return [f[n] for n in names]

def _schedule(x: Facts) -> tuple[int, int, int]:
    """The new term loan: amount, first year's principal and interest; zeros when none is asked for."""
    n = x.new_term_loan
    if n is None:
        return 0, 0, 0
    if n.first_year_principal is None or n.first_year_interest is None:
        raise _Unknown("the new loan's repayment schedule")
    return n.amount, n.first_year_principal, n.first_year_interest

def _amount(x: Facts) -> int:
    return x.new_term_loan.amount if x.new_term_loan else 0

# Each returns (top, bottom) in rupees, or a string: why the ratio does not apply. DB-BL-011 and 012 are scaled when shown.
def _current(x, p):
    a, b = _need(x.figures, "current_assets", "current_liabilities")
    return (a, b) if b else "there are no current liabilities"

def _dscr(x, p):
    f = x.figures
    due, long, interest = _need(f, "term_loan_due_12_months", "long_term_loans", "term_loan_interest")
    if not (due or long or interest or x.new_term_loan):
        return "there is no term loan, old or new"
    _, principal, new_interest = _schedule(x)
    profit, dep = _need(f, "net_profit", "depreciation")
    if p.get("leave_out_one_off_income"):
        profit -= _need(f, "one_off_income")[0]
    if x.borrower in p["deduct_drawings_for"]:
        profit -= _need(f, "drawings")[0]
    bottom = due + interest + principal + new_interest
    if not bottom:
        raise _Unknown("the term loans' repayment in the next 12 months")
    return profit + dep + interest, bottom

def _cover(x, p):
    e, d, cc, tl, other = _need(x.figures, "ebitda", "depreciation", "cash_credit_interest", "term_loan_interest", "other_interest")
    bottom = cc + tl + other + _schedule(x)[2]
    return (e - d, bottom) if bottom else "there is no interest"

def _tol(x, p):
    cl, long, other, tnw = _need(x.figures, "current_liabilities", "long_term_loans", "other_borrowings", "tangible_net_worth")
    return (cl + long + other + _amount(x), tnw) if tnw > 0 else "tangible net worth is zero or negative"

def _term_debt(x, p):
    due, long, tnw = _need(x.figures, "term_loan_due_12_months", "long_term_loans", "tangible_net_worth")
    return (due + long + _amount(x), tnw) if tnw > 0 else "tangible net worth is zero or negative"

def _debt_ebitda(x, p):
    parts = _need(x.figures, "term_loan_due_12_months", "long_term_loans", "cash_credit", "other_borrowings")
    return sum(parts) + _amount(x), _need(x.figures, "ebitda")[0]

def _debtor_days(x, p):
    d, s = _need(x.figures, "debtors", "sales")
    if s <= 0:
        raise _Unknown("sales")
    return d * 365, s

def _sales_change(x, p):
    s, before = _need(x.figures, "sales", "previous_sales")
    if before <= 0:
        raise _Unknown("last year's sales")
    return (s - before) * 100, before

RATIOS = (("DB-BL-005", _current), ("DB-BL-006", _dscr), ("DB-BL-007", _cover), ("DB-BL-008", _tol), ("DB-BL-009", _term_debt),
          ("DB-BL-010", _debt_ebitda), ("DB-BL-011", _debtor_days), ("DB-BL-012", _sales_change))

def ratio(rule_id: str, work, x: Facts, policy: Policy) -> Ratio:
    """One ratio. Other income nobody has said is regular or one-off is counted as regular, but only while its band is the same either way."""
    got, u = _ratio(rule_id, work, x, policy), x.figures.get("unsorted_income")
    if u and rule_id in ("DB-BL-006", "DB-BL-007", "DB-BL-010") and None not in (e := x.figures.get("ebitda"), o := x.figures.get("one_off_income")):
        other = _ratio(rule_id, work, replace(x, figures=x.figures | {"ebitda": e - u, "one_off_income": o + u}), policy)
        if other.band != got.band:
            return Ratio(rule_id, got.name, "missing", note=f"not known: whether other income of {_rs(u)} is one-off")
    return got

def _ratio(rule_id: str, work, x: Facts, policy: Policy) -> Ratio:
    p, name = policy.params(rule_id), policy.rule(rule_id)["title"]
    try:
        got = work(x, p)
    except _Unknown as e:
        return Ratio(rule_id, name, "missing", note=f"not known: {e}")
    if isinstance(got, str):
        return Ratio(rule_id, name, "not_applicable", note=got)
    top, bottom = got
    scale = {"DB-BL-011": 365, "DB-BL-012": 100}.get(rule_id, 1)
    working = f"{_rs(top // scale)} / {_rs(bottom)}" + (f" x {scale}" if scale > 1 else "")
    if rule_id == "DB-BL-010" and bottom <= 0:   # the rule's own words: EBITDA zero or negative refers the case
        return Ratio(rule_id, name, "refer", working=working, note="EBITDA is zero or negative") if top else \
            Ratio(rule_id, name, "not_applicable", note="there is no debt")
    v = Fraction(top, bottom)
    flag = p.get("flag_below")
    return Ratio(rule_id, name, _band(p, v), v, working, f"a fall of more than {-flag}%" if flag is not None and v < flag else "")

def working_capital(x: Facts, policy: Policy) -> dict:
    """DB-BL-013: a suggestion for the officer. It never changes the outcome."""
    p, f, out = policy.params("DB-BL-013"), x.figures, {"turnover_method": None, "drawing_power": None, "suggested_limit": None, "note": ""}
    try:
        sales = _need(f, "sales")[0]
        stock, creditors, debtors = _need(f, "stock", "trade_creditors", "debtors_within_90_days")
    except _Unknown as e:
        return out | {"note": f"no limit suggested; not known: {e}"}
    out["turnover_method"] = sales * p["turnover_pct"] // 100
    out["drawing_power"] = ((100 - p["paid_stock_margin_pct"]) * max(stock - creditors, 0) + (100 - p["debtors_margin_pct"]) * debtors) // 100
    if out["turnover_method"] > p["turnover_method_max_limit_inr"]:
        return out | {"note": f"the turnover method is only for limits up to {_rs(p['turnover_method_max_limit_inr'])}: an officer assesses the limit"}
    out["suggested_limit"] = min(out["turnover_method"], out["drawing_power"])
    return out

def recommend(x: Facts, policy: Policy) -> Recommendation:
    if not x.confirmed_by:
        raise ValueError("the figures need the officer who confirmed them")
    if unknown := set(x.figures) - set(FIGURES):
        raise ValueError(f"not a figure of the rulebook: {sorted(unknown)}")
    P, f, reasons, cause = policy.params, x.figures, [], {}
    def add(rule, effect, text, why):
        reasons.append(Reason(rule, effect, text))
        cause.setdefault(effect, why)

    # 1. Hard stops (DB-BL-004)
    p = P("DB-BL-004")
    if (tnw := f.get("tangible_net_worth")) is not None and tnw <= p["min_tangible_net_worth_exclusive_inr"]:
        add("DB-BL-004", "decline", f"tangible net worth is {_rs(tnw)}", "hard_stop")
    profits = [f.get("net_profit"), f.get("previous_net_profit")]
    if all(v is not None and v < 0 for v in profits):
        add("DB-BL-004", "decline", "there was a net loss in both of the last 2 years", "hard_stop")
    elif any(v is None for v in profits) and not any(v is not None and v >= 0 for v in profits):
        add("DB-BL-004", "refer_missing_evidence", "the net profit of both years is not known", "missing_evidence")
    for k, words in HARD_STOPS:
        v = getattr(x, k)
        if v:
            add("DB-BL-004", "decline", f"the borrower or a guarantor is {words}", "hard_stop")
        elif v is None:
            add("DB-BL-004", "refer_missing_evidence", f"no officer has recorded whether the borrower or a guarantor is {words}", "missing_evidence")
    if x.confirmed_forged:
        add("DB-BL-004", "decline", "a person has confirmed that a document is forged or belongs to someone else", "hard_stop")

    # 2. Ratios (DB-BL-005 to 012)
    ratios = {rid: ratio(rid, work, x, policy) for rid, work in RATIOS}
    for r in ratios.values():
        if r.band in ("decline", "refer"):
            add(r.rule_id, r.band, f"{r.name}: {shown(r)}", "ratio")
        elif r.band == "missing":
            add(r.rule_id, "refer_missing_evidence", f"{r.name}: {r.note}", "missing_evidence")

    # 3. The owner's credit score (DB-BL-017)
    p = P("DB-BL-017")
    if x.no_credit_history:
        add("DB-BL-017", p["no_history"], "the owner has no credit history", "credit_score")
    elif x.owner_score is None:
        add("DB-BL-017", "refer_missing_evidence", "no officer has recorded the owner's credit score", "missing_evidence")
    elif (b := _band(p, Fraction(x.owner_score))) != "meets":
        add("DB-BL-017", b, f"the owner's credit score is {x.owner_score}; {p['meets']} meets policy", "credit_score")

    # 4. The documents (DB-BL-002, DB-BL-003)
    if x.findings is None:
        add("DB-BL-002", "refer_missing_evidence", "the documents have not been read and compared", "missing_evidence")
    for n in x.findings or ():
        if n.rule == MISSING_RULE and n.ok is not True:
            add(n.rule, "refer_missing_evidence", n.text, "missing_evidence")      # an officer's word does not replace a document
        elif n.ok is False and not (x.cleared.get(n.code) or "").strip():
            add(n.rule or "DB-BL-003", "refer", n.text, "documents_disagree")

    # 5. Scope (DB-BL-001)
    p = P("DB-BL-001")
    if x.borrower not in p["borrowers"] or x.financial_business and not p["financial_businesses"]:
        add("DB-BL-001", "refer", "this policy does not cover this kind of borrower", "policy")
    if p["max_amount_inr"] is not None and (asked := _amount(x) + x.cash_credit_asked) > p["max_amount_inr"]:
        add("DB-BL-001", "refer", f"the {_rs(asked)} asked for is over the policy's maximum of {_rs(p['max_amount_inr'])}", "policy")

    notes, p = [], P("DB-BL-014")
    if x.new_term_loan and x.enterprise_size in p["enterprise_sizes"] and _amount(x) <= p["collateral_free_up_to_inr"]:
        notes.append(f"no collateral may be taken: a loan of up to {_rs(p['collateral_free_up_to_inr'])} to a {x.enterprise_size} enterprise (DB-BL-014)")
    notes += [f"looked into by the officer: {n.text} ({x.cleared[n.code].strip()})" for n in x.findings or ()
              if n.ok is False and n.rule != MISSING_RULE and (x.cleared.get(n.code) or "").strip()]
    first = next((o for o in P("DB-BL-015")["order"] if o in cause), "sanction")
    reasons.sort(key=lambda r: P("DB-BL-015")["order"].index(r.effect))
    return Recommendation("refer" if first.startswith("refer") else first, cause.get(first), ratios, reasons, working_capital(x, policy), notes,
                          _amount(x) + x.cash_credit_asked if first == "sanction" else None, policy.version, policy.status != "approved", x.confirmed_by)

def shown(r: Ratio) -> str:
    """The value as the officer sees it. Rounded for reading only: the band was judged on the exact value."""
    if r.value is None:
        return r.note
    v = {"DB-BL-011": f"{float(r.value):.0f} days", "DB-BL-012": f"{float(r.value):+.1f}%"}.get(r.rule_id, f"{float(r.value):.2f}")
    return v + (f" ({r.note})" if r.note else "")

def from_accounts(years: list) -> dict:
    """The figures appraisal/financials.figures took from the two years' accounts, under the rulebook's names. The debtors' age is not in a
    balance sheet, so it stays unknown; other borrowings and their interest are 0 only when every line of the balance sheet has a name."""
    this, last = years
    out = {k: v for k, v in this.figures.items() if k in FIGURES and v is not None}
    for k, src in (("previous_sales", "sales"), ("previous_net_profit", "net_profit")):
        if last.figures.get(src) is not None:
            out[k] = last.figures[src]
    if this.unnamed:                             # a line without a name could be any of these
        for k in ("term_loan_due_12_months", "long_term_loans", "cash_credit", "cash_credit_interest", "term_loan_interest", "debtors", "stock", "trade_creditors"):
            out.pop(k, None)
    else:
        out["other_borrowings"] = out["other_interest"] = 0
    return out

def policy(version: str | None = None) -> Policy:
    """The business-loan policy by version; by default the latest approved one. A named version is read whether or not it is approved, and `draft` says which."""
    got = [p for p in versions() if (p.status == "approved" if version is None else p.version == version)]
    return max(got, key=lambda p: tuple(map(int, p.version.split("."))))

def versions() -> list[Policy]:
    return [p for p in SnapshotRules().policies if p.product == "business_loan"]
