# Which figures may enter a case without an officer (ADR-030, built by ADR-034). Fixed rules, no model. A figure is accepted by checks only if
# all five conditions hold; anything else goes to the officer with the reason, in words:
#   1  both readers of it are the versions whose joint score met the bar on layouts new to them (MET)
#   2  the two readings are the same
#   3  the document's own totals tie, its file is as it was signed, and no failed cross-check involves the document
#   4  the figure is not close to a policy limit: with it CLOSE_PCT higher or lower, every result stays the same
#   5  the case is not in the one-in-SAMPLE sample an officer checks in full
# With the kill switch of this step, or of any reader or agent, on, the officer confirms everything. route() is worked out again whenever the
# case changes, so a figure accepted at first goes to the officer if a later document contradicts it or a ratio comes out near its limit.
import hashlib
from dataclasses import replace

from precheck import killswitch
from appraisal import business_rulebook as B, financials as FN, statement_pdf as SP
from appraisal.rulebook import recommend

VERSION = "accept-by-checks-v1"
CLOSE_PCT = 5                                          # agreed by Anurag, 26 Dec 2026 (ADR-034, decision 6)
SAMPLE = 10                                            # one case in ten (ADR-030, condition 5)


# Condition 1. The versions are written out, not taken from the code: a new prompt or rule set has to be measured before it is listed here.
# Sets and scores: pdf_docs/RESULTS.md (set 5, both readers 315 of 315) and business_pdfs/RESULTS.md (set 6, 750 of 750).
MET = {"salary_slip": ("pdf-text-v5", "slip-v1"), "itr": ("pdf-text-v5", "itr-v1"), "bank_statement": ("pdf-text-v5", "statement-page-v2"),
       "profit_and_loss": ("business-text-v8", "financials-v1"), "balance_sheet": ("business-text-v8", "financials-v1"),
       "computation": ("business-text-v8", "financials-v1"), "gst_certificate": ("business-text-v8", "certificates-v1"),
       "udyam_certificate": ("business-text-v8", "certificates-v1")}
MET_MODEL = "claude-haiku-5-5"
# ADR-030: "with any of them off, the officer confirms everything". Any reader and any agent that works on a case, and this step's own.
SWITCHES = ("accept_by_checks", "pdf_text_reader", "business_text_reader", "model_reader", "itr_reader", "statement_reader", "financials_reader", "certificate_reader",
            "valuation_reader", "legal_reader", "document_agent", "completeness_agent", "appraisal_agent", "memo_agent")

# Condition 3: the documents a failed cross-check speaks of (appraisal/business_docs.py, precheck/pdf_read.py). A code that is not here involves
# every document, so a new check can only send more to the officer.
_ACCOUNTS = ("profit_and_loss", "balance_sheet")
INVOLVES = {"gst_number": ("gst_certificate",), "gst_expired": ("gst_certificate",), "gst_temporary": ("gst_certificate",), "udyam_number": ("udyam_certificate",),
            "udyam_dates": ("udyam_certificate",), "younger_than_accounts": ("udyam_certificate", "profit_and_loss"),
            "size_differs": ("udyam_certificate", "profit_and_loss"), "constitution_differs": ("gst_certificate", "itr"),
            "turnover_differs": ("profit_and_loss", "itr"), "depreciation_not_explained": ("profit_and_loss", "computation", "itr"),
            "profit_differs_in_capital_account": _ACCOUNTS, "statements_for_different_years": _ACCOUNTS, "not_certified": _ACCOUNTS,
            "profit_differs_from_computation": ("profit_and_loss", "computation"), "turnover": ("bank_statement", "itr"),
            "salary_credit": ("bank_statement", "salary_slip")}

def sampled(case_id: str) -> bool:
    """One case in SAMPLE, by its random id: nobody chooses it, and it can be checked afterwards."""
    return int(hashlib.sha256(b"sample:" + case_id.encode()).hexdigest(), 16) % SAMPLE == 0

def switched_off() -> str | None:
    if killswitch.off("accept_by_checks"):
        return "accept_by_checks"
    return next((s for s in SWITCHES if killswitch.off(s)), None)

def _no_words(rows) -> list:
    return [r and {k: v for k, v in r.items() if k != "narration"} for r in rows or ()]

def statement_agrees(a: dict, b: dict) -> bool:
    """Two readings of a statement's rows. They agree if every date and amount does and the figures worked out from them do: the words of a
    narration may differ, but not which rows they make a salary credit, an instalment or a bounce."""
    if not a.get("rows") or _no_words(a["rows"]) != _no_words(b.get("rows")):
        return False
    fa, fb = SP.figures(a), SP.figures(b)
    key = lambda x: (x["salary_credits"], [(e["monthly"], e["months"]) for e in x["emi_debits"]], [(z["date"], z["amount"]) for z in x["bounces"]])
    return fa["ready"] and fb["ready"] and key(fa) == key(fb)

def own_problems(kind: str, v: dict) -> list[str]:
    """What does not tie inside one document."""
    if kind == "profit_and_loss":
        return FN.profit_and_loss_problems(v)
    if kind == "balance_sheet":
        return FN.balance_sheet_problems(v)
    if kind == "computation":
        return FN.computation_problems(v)
    if kind == "bank_statement":                       # worked out from the rows when the file came in; the rows are not kept
        return (v.get("figures") or {"problems": ["its transactions were not read"]})["problems"]
    if kind == "salary_slip" and None not in (v.get("net_pay"), v.get("gross_pay")) and v["net_pay"] > v["gross_pay"]:
        return ["net pay is more than gross pay"]
    if kind == "itr" and None not in (v.get("total_income"), v.get("gross_total_income")) and v["total_income"] > v["gross_total_income"]:
        return ["total income is more than gross total income"]
    return []

def failed_kinds(findings: list) -> dict[str, str]:
    """Document kind -> the first failed check that involves it. findings: business_docs.Finding, or anything with code, ok and text."""
    out = {}
    for f in findings:
        if f.ok is False:
            for k in INVOLVES.get(f.code, MET):
                out.setdefault(k, f.text)
    return out

WAITS = "waits: "                                      # not for the officer yet: another field of the document comes first

def route(doc: dict, values: dict, settled: set, *, sample: bool, failed: dict[str, str], close: dict) -> dict[str, str | None]:
    """field -> None if checks accept it, else why not. doc: a case's document (appraisal/case_manager.py); values: its values as they stand,
    the officer's over the readers'; settled: the fields an officer has confirmed; failed: a document's kind or its own id -> the check; close: (kind, field) -> the limit the figure is close to."""
    kind, why = doc["kind"], None
    ok = {k: r for k, r in doc["reads"].items() if not r["error"]}
    if kind not in MET:
        why = "this kind of document has no second reading"
    elif s := switched_off():
        why = f"switched off: {s.replace('_', ' ')}"
    elif sample:
        why = "this case is in the one-in-ten sample that an officer checks in full"
    elif doc.get("told"):
        why = f"{doc['told']} said what kind of document this is"
    elif not {"text", "model"} <= set(ok):
        why = "only one reading of this document" if ok else "no reader could read this document"
    elif ok["text"]["by"] != MET[kind][0] or ok["model"]["by"] != f"{MET_MODEL} {MET[kind][1]}":
        why = "this version of a reader has not been measured on unseen layouts"
    elif doc["signature"] not in ("none", "intact"):
        why = "the file's digital signature does not hold"
    elif doc["notes"]:
        why = "the page has something on it to look at: " + ", ".join(n.replace("_", " ") for n in doc["notes"])
    if why:
        return dict.fromkeys(doc["agree"], why)
    said = {"none": "neither reading found it", "one": "only one reading found it", "differ": "the two readings differ"}
    out = {f: said.get(a) for f, a in doc["agree"].items()}
    first = [f for f, w in out.items() if w and f not in settled]
    ties, bad = own_problems(kind, values), failed.get(doc["id"]) or failed.get(kind)
    if ties or bad:
        why = f"the document does not tie: {ties[0]}" if ties else f"a check failed: {bad}"
        if first:                                      # once these are settled the document's own checks run again, and may let the rest through
            why = WAITS + "checked again once you settle " + ", ".join(f.replace("_", " ") for f in first)
        return {f: w or why for f, w in out.items()}
    return {f: w or (f"close to a policy limit: {close[kind, f]}" if (kind, f) in close else None) for f, w in out.items()}

# ------------------------------------------------------------------ condition 4
FROM = {"sales": (("profit_and_loss", "income"),), "previous_sales": (("profit_and_loss", "income"),), "one_off_income": (("profit_and_loss", "income"),),
        "unsorted_income": (("profit_and_loss", "income"),), "depreciation": (("profit_and_loss", "expenses"),),
        "cash_credit_interest": (("profit_and_loss", "expenses"),), "term_loan_interest": (("profit_and_loss", "expenses"),), "other_interest": (("profit_and_loss", "expenses"),),
        "ebitda": (("profit_and_loss", "income"), ("profit_and_loss", "expenses"), ("profit_and_loss", "net_profit")),
        "net_profit": (("profit_and_loss", "net_profit"),), "previous_net_profit": (("profit_and_loss", "net_profit_previous"),),
        "drawings": (("balance_sheet", "drawings"),), "current_assets": (("balance_sheet", "assets"),), "stock": (("balance_sheet", "assets"),),
        "debtors": (("balance_sheet", "assets"),), "tangible_net_worth": (("balance_sheet", "liabilities"), ("balance_sheet", "assets"))} \
    | {k: (("balance_sheet", "liabilities"),) for k in ("current_liabilities", "trade_creditors", "cash_credit", "term_loan_due_12_months", "other_borrowings", "long_term_loans")}

def _judged(r) -> tuple:
    return r.outcome, tuple(v.band for v in r.ratios.values()), tuple((z.rule_id, z.effect) for z in r.reasons)

def shifts(v: int) -> tuple[int, int]:
    by = max(1, abs(v) * CLOSE_PCT // 100)
    return v - by, v + by

def close_business(facts: B.Facts, policy) -> dict:
    """(kind, field) -> the rule whose result would change if this one figure were CLOSE_PCT higher or lower. One figure at a time."""
    base, out = B.recommend(facts, policy), {}
    for k, v in facts.figures.items():
        if not v or k not in FROM:
            continue
        for w in shifts(v):
            r = B.recommend(replace(facts, figures=facts.figures | {k: w}), policy)
            if _judged(r) != _judged(base):
                rule = next((x for x in base.ratios if base.ratios[x].band != r.ratios[x].band), None) or "DB-BL-004"
                for place in FROM[k]:
                    out.setdefault(place, f"{rule}, by {k.replace('_', ' ')}")
    return out

def close_home(file, facts, rules) -> dict:
    """The same for a home loan: pay (slip and salary credit together), each return's income, months with the employer, and the statement."""
    def judged(f, x):
        r = recommend(f, x, rules)
        return r.outcome, tuple(sorted((k, v["status"]) for k, v in r.report.checks.items())), tuple(sorted(r.deviations)), len(r.refer), \
            r.eligibility.binding if r.eligibility else None
    base, out, a = judged(file, facts), {}, file.applicants[0]
    with_a = lambda **kw: file.model_copy(update={"applicants": [a.model_copy(update=kw)] + file.applicants[1:]})
    def test(f, x, places, words):
        got = judged(f, x)
        if got != base:
            old = dict(base[1])
            rule = next((k for k, s in got[1] if old.get(k) != s), None)
            for p in places:
                out.setdefault(p, f"{rule}, by {words}" if rule else words)
    if a.net_monthly_income and facts.slips:
        for w in shifts(a.net_monthly_income):
            move = lambda v: v if v is None else v + w - a.net_monthly_income
            slips = tuple(replace(m, slip_net=move(m.slip_net), credit=move(m.credit)) for m in facts.slips[0])
            test(with_a(net_monthly_income=w), replace(facts, slips=(slips,) + facts.slips[1:]), (("salary_slip", "net_pay"), ("bank_statement", "rows")), "monthly pay")
    if a.current_employer_months is not None:
        for w in shifts(a.current_employer_months):
            test(with_a(current_employer_months=max(w, 0)), facts, (("salary_slip", "date_of_joining"),), "months with the employer")
    if facts.itrs and facts.itrs[0]:
        for i, v in enumerate(facts.itrs[0]):
            for w in shifts(int(v)):
                test(file, replace(facts, itrs=(facts.itrs[0][:i] + (w,) + facts.itrs[0][i + 1:],) + facts.itrs[1:]), (("itr", "total_income"),), "a return's income")
    return out
