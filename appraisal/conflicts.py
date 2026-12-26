# Cross-source conflict checks for the Appraisal copilot (Project 2C session 8, ADR-024 decision 21).
#
# The officer has confirmed what each reader proposed (ADR-009); this code, never the model, then sets the documents
# against each other and against the loan file, and lists every place two sources disagree:
#   - salary slip net pay against the salary credited that month in the bank statement (DB-HL-040)
#   - the bureau's EMIs against the EMI debits in the statement (DB-HL-039: a statement-only EMI is listed, not counted)
#   - the valuer's market value against the property cost (DB-HL-009: the LTV is on the lower) and against the value,
#     property type and building age entered in the file
#   - the legal report's conditions (DB-HL-035: met before any disbursement)
#   - a self-employed applicant's profit and loss account, balance sheet and computation of income against each other and
#     against the returns (appraisal/financials.py, combined plan step 3, ADR-026), when they are given
#   - anything that stops the statement being used at all (it does not add up) and bounced payments
# Each conflict names both sources, both values, the rule and what follows. It also hands the rulebook the facts the
# documents give (salary credits per slip month, statement-only EMIs, the legal report, the valuation date), so the
# recommendation rests on the documents as confirmed. The agent (session 9) explains conflicts; it never finds or
# clears one: only the officer resolves a salary mismatch or clears a check, with a reason on the record. Until the
# officer does, a check or correction refers the case (Anurag, 24 Dec 2026, ADR-024 decision 21).
import datetime
from dataclasses import dataclass, field
from itertools import combinations

from precheck.schema import LoanFile
from appraisal.eligibility import SlipMonth
from precheck.engine import _rupees as _rs
from appraisal.rulebook import _SUBJECT_TO, LegalReport
from appraisal.statement import Summary, summarise
from appraisal import financials as FN

REFER, LOWER, LISTED, CONDITION, CORRECT, CHECK = (
    "refer", "the lower value is used", "listed in the note, not counted", "a condition before any disbursement",
    "the officer corrects the file or the reading", "the officer checks it")

# kinds that stop a document being used at all: only a usable document, not a clearance, ends them
UNUSABLE = ("statement_missing", "statement_does_not_add_up", "financials_missing", "financials_do_not_add_up",
            "computation_missing", "computation_does_not_add_up", "return_missing")

@dataclass(frozen=True)
class Conflict:
    kind: str
    rule: str | None
    a: tuple[str, object]          # (source, value)
    b: tuple[str, object]
    note: str
    effect: str
    cleared_by: str | None = None  # the officer who looked and cleared it (checks and corrections only), reason on record

@dataclass
class CrossCheck:
    conflicts: list[Conflict] = field(default_factory=list)
    slips: tuple[SlipMonth, ...] = ()          # the primary applicant's slips with the statement's credit
    statement_only_emis: tuple[int, ...] = ()
    legal: LegalReport | None = None
    valuation_date: datetime.date | None = None

    @property
    def refer_notes(self) -> tuple[str, ...]:
        """For the rulebook (Facts.refer_notes): the statement could not be used, or a check or correction is still
        open. A salary mismatch refers through DB-HL-040 itself, and a missing legal or valuation report through the
        rulebook's own checks, so they are not repeated here."""
        return tuple(c.note for c in self.conflicts
                     if c.kind in UNUSABLE
                     or (c.effect in (CHECK, CORRECT) and c.cleared_by is None))

    def kinds(self) -> list[str]:
        return [c.kind for c in self.conflicts]

def _bureau_lines(lines: list[dict], bureau: int) -> list[dict] | None:
    """The statement EMI lines that make up the bureau's total: the smallest set that adds up to it exactly, or None."""
    for k in range(len(lines) + 1):
        for combo in combinations(lines, k):
            if sum(e["monthly"] for e in combo) == bureau:
                return list(combo)
    return None

def check_financials(docs: dict, returns: list[dict], cleared: dict[str, str] | None = None) -> CrossCheck:
    """The financial statements against each other and the confirmed returns, on their own."""
    out = CrossCheck()
    for c in FN.compare(docs, returns, Conflict, refer=REFER, check=CHECK):
        if c.effect == CHECK and c.note in (cleared or {}):
            c = Conflict(c.kind, c.rule, c.a, c.b, c.note, c.effect, cleared[c.note])
        out.conflicts.append(c)
    return out

def _from_figures(v: dict) -> Summary:
    """A PDF statement's figures (appraisal/statement_pdf.figures, already in rupees): its rows are not kept, so there is nothing to add up again."""
    return Summary(**{k: v[k] for k in Summary.__dataclass_fields__ if k in v})

def check(f: LoanFile, *, valuation: dict | None, legal: dict | None, statement: dict | None,
          slips: list[tuple[str, int]] = (), resolved: dict[str, str] | None = None,
          cleared: dict[str, str] | None = None, financials: dict | None = None,
          returns: list[dict] = ()) -> CrossCheck:
    """valuation, legal, statement: the readers' values as the officer confirmed them (appraisal/readers.py,
    appraisal/statement.py statement_values); slips: the primary applicant's confirmed (month, net pay); resolved:
    month -> the officer who resolved that month's salary mismatch; cleared: a check's or correction's note -> the
    officer who looked into it and cleared it. Until then each one refers the case. financials, returns: the
    self-employed primary applicant's statements and returns as confirmed (check_financials); None = not checked, and
    nothing here says so: the caller decides whether they are due."""
    out, resolved, cleared = CrossCheck(), resolved or {}, cleared or {}
    def add(c: Conflict):
        if c.effect in (CHECK, CORRECT) and c.note in cleared:
            c = Conflict(c.kind, c.rule, c.a, c.b, c.note, c.effect, cleared[c.note])
        out.conflicts.append(c)
    a0, pr = f.applicants[0], f.property

    # the bank statement: usable at all?
    s = None if not statement else _from_figures(statement) if "ready" in statement else summarise(statement)
    if s is None:
        add(Conflict("statement_missing", None, ("bank_statement", None), ("file", "bank_statement_6m"),
                     "no confirmed bank statement", REFER))
    elif not s.ready:
        add(Conflict("statement_does_not_add_up", None, ("bank_statement", "; ".join(s.problems)), ("bank_statement", None),
                     "the statement as read does not add up, so no figure is taken from it: " + "; ".join(s.problems),
                     REFER))
        s = None
    usable = s is not None

    # salary slips against salary credits (DB-HL-040)
    months = []
    for month, net in slips:
        credit = s.salary_credits.get(month) if usable else None
        months.append(SlipMonth(month, net, credit, resolved.get(month)))
        if not usable:
            continue
        if credit is None:
            add(Conflict("salary_credit_missing", "DB-HL-040", ("salary_slip", net), ("bank_statement", None),
                         f"{month}: slip net pay {_rs(net)}, no salary credit in the statement", REFER))
        elif credit != net:
            who = resolved.get(month)
            add(Conflict("salary_credit_differs", "DB-HL-040", ("salary_slip", net), ("bank_statement", credit),
                         f"{month}: slip net pay {_rs(net)}, salary credit {_rs(credit)}"
                         + (f"; resolved by {who}, the lower figure is used" if who else ""),
                         LOWER if who else REFER))
    out.slips = tuple(months)

    # bureau EMIs against the statement's EMI debits (DB-HL-039)
    if usable:
        bureau = int(a0.existing_emis or 0)
        lines = s.emi_debits
        mine = _bureau_lines(lines, bureau)
        if mine is None:
            add(Conflict("bureau_emis_not_in_statement", "DB-HL-039", ("bureau", bureau),
                         ("bank_statement", sum(e["monthly"] for e in lines)),
                         f"the bureau shows EMIs of {_rs(bureau)} a month; no set of the statement's EMI debits "
                         f"({', '.join(_rs(e['monthly']) for e in lines) or 'none'}) adds up to it", CHECK))
        else:
            seen = {id(e) for e in mine}
            for e in lines:
                if id(e) not in seen:
                    out.statement_only_emis += (e["monthly"],)
                    add(Conflict("emi_not_in_bureau", "DB-HL-039", ("bank_statement", e["monthly"]), ("bureau", None),
                                 f"{e['narration']}: {_rs(e['monthly'])} a month in the statement, not in the bureau",
                                 LISTED))
        span = s.months
        for e in lines:
            if len(e["months"]) < len(span):
                add(Conflict("emi_not_every_month", None, ("bank_statement", len(e["months"])),
                             ("bank_statement", len(span)),
                             f"{e['narration']}: debited in {len(e['months'])} of {len(span)} months", CHECK))
        for b in s.bounces:
            add(Conflict("bounced_payment", None, ("bank_statement", b["amount"]), ("bank_statement", b["date"]),
                         f"{b['date']}: {b['narration']} ({_rs(b['amount'])})", CHECK))

    # the valuer's report against the property cost and the file (DB-HL-009)
    if valuation is None:
        add(Conflict("valuation_missing", "DB-HL-036", ("valuation_report", None), ("file", None),
                     "no confirmed valuation report", REFER))
    else:
        if valuation.get("report_date"):
            out.valuation_date = datetime.date.fromisoformat(valuation["report_date"])
        mv = valuation.get("market_value")
        if mv is not None and pr.cost is not None and mv < pr.cost:
            add(Conflict("value_below_cost", "DB-HL-009", ("valuation_report", mv), ("file", pr.cost),
                         f"market value {_rs(mv)} is below the cost {_rs(pr.cost)}; the LTV is on the market value",
                         LOWER))
        for fld, mine, theirs in (("market_value", mv, pr.market_value),
                                  ("property_type", valuation.get("property_type"), pr.type),
                                  ("building_age_years", valuation.get("building_age_years"), pr.building_age_years)):
            if mine is not None and theirs is not None and mine != theirs:
                add(Conflict("file_differs_from_valuation", None, ("valuation_report", mine), ("file", theirs),
                             f"{fld}: the valuer's report says {mine}, the file says {theirs}", CORRECT))

    # the legal report's conditions (DB-HL-035); whether the opinion is acceptable is the rulebook's test
    if legal is None:
        add(Conflict("legal_missing", "DB-HL-035", ("legal_report", None), ("file", None),
                     "no confirmed legal scrutiny report", REFER))
    elif legal.get("opinion") is None or legal.get("years_searched") is None:
        add(Conflict("legal_incomplete", "DB-HL-035", ("legal_report", legal.get("opinion")),
                     ("legal_report", legal.get("years_searched")), "the opinion or the years searched were not confirmed",
                     REFER))
    else:
        docs = tuple(legal.get("documents_to_deposit") or ())
        out.legal = LegalReport(legal["opinion"], legal["years_searched"], docs)
        for d in docs:
            add(Conflict("title_condition", "DB-HL-035", ("legal_report", d), ("file", None), d, CONDITION))
        m = _SUBJECT_TO.match(legal["opinion"])          # the rulebook's own reading of a conditional opinion
        if m:
            add(Conflict("title_subject_to", "DB-HL-035", ("legal_report", legal["opinion"]), ("file", None),
                         f"the opinion is conditional: {m.group(1).strip().rstrip('.')}", CONDITION))

    # a self-employed applicant's statements against the returns (ADR-026)
    if financials is not None:
        out.conflicts += check_financials(financials, list(returns), cleared).conflicts
    return out
