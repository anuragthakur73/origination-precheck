# A business loan from its sanction to the payout (ADR-043): what differs from a home loan. Fixed code, no model. closing.py has the steps, the gate and the record;
# this file has a business loan's terms, its statement, its letter, its conditions and the checks only it needs. The rules are DB-BL-018 to 028 of policy v0.2.0,
# confirmed by Anurag on 28 Dec 2026. Under a version that is still a draft, every text says so.
#
# A term loan gets RBI's Key Facts Statement with its APR and schedule. A cash credit limit gets its terms in writing beside it: what is used changes daily, so no APR.
# Closed here: a term loan for new machinery, a cash credit limit, or both, to a micro or small enterprise, up to Rs 20 lakh in total (no collateral, DB-BL-014 and 025).
import datetime, hashlib, json

from appraisal import business_rulebook as BR, kfs as K
from precheck.engine import _rupees as _rs

VERSION = "business-closing-v1"
TYPED = ("stamp_duty",)                        # what the officer gives; every other charge is the policy's
BEFORE, AFTER, CUSTOMER, OURS = "before", "after", "customer", "bank"
MAX_REPO = 15                                  # a typing slip, not a policy limit

def policy(version: str | None = None):
    """The version with the closing rules, whether or not it is approved."""
    if version:
        return BR.policy(version)
    return max((p for p in BR.versions() if "DB-BL-028" in p.rules), key=lambda p: tuple(map(int, p.version.split("."))))

# ------------------------------------------------------------------ the terms
def spread(score: int | None, P) -> float:
    s = P("DB-BL-018")["spread_by_score"]
    return s["no_history"] if score is None else s["750+"] if score >= 750 else s["700-749"] if score >= 700 else s["below_700"]

def terms(case: dict, x: BR.Facts) -> dict | None:
    """Kept with the appraisal when it is made, so that the authority decides on these terms and the closing reads none out of a text. None without a known score."""
    if x.owner_score is None and not x.no_credit_history:
        return None
    pol, t, n = policy(), case["typed"], x.new_term_loan
    first = None if n is None or None in (n.first_year_principal, n.first_year_interest) else n.first_year_principal + n.first_year_interest
    return {"as_on": case["as_on"], "policy_version": pol.version, "term_loan": n.amount if n else 0, "cash_credit": x.cash_credit_asked, "spread": spread(x.owner_score, pol.params),
            "tenure_months": t.get("term_months") if n else None, "asset_cost": t.get("asset_cost") if n else None, "first_year": first if n else None, "enterprise_size": x.enterprise_size}

def problems(t: dict) -> list[str]:
    """Why a loan on these terms cannot be closed here; [] if it can. The authority sees this before deciding, and the gate looks again."""
    P, out, total = policy(t["policy_version"]).params, [], t["term_loan"] + t["cash_credit"]
    sec, tl = P("DB-BL-025"), P("DB-BL-023")
    if not total:
        out.append("nothing is asked for")
    if total > sec["no_other_security_up_to_inr"]:
        out.append(f"{_rs(total)} is more than {_rs(sec['no_other_security_up_to_inr'])}: the collateral or guarantee cover is arranged by hand (DB-BL-025)")
    if t["enterprise_size"] not in sec["enterprise_sizes"]:
        out.append(f"the enterprise is {t['enterprise_size'] or 'of a size nobody has recorded'}, not micro or small: security is arranged by hand (DB-BL-025)")
    if t["term_loan"]:
        if None in (t["tenure_months"], t["asset_cost"], t["first_year"]):
            out.append("the term loan's months, the cost of the machinery or the first year's repayment is not on record")
        else:
            if t["tenure_months"] > tl["max_tenure_months"]:
                out.append(f"{t['tenure_months']} months is longer than {tl['max_tenure_months']} (DB-BL-023)")
            if t["term_loan"] * 100 > t["asset_cost"] * tl["max_pct_of_cost"]:
                out.append(f"the term loan is more than {tl['max_pct_of_cost']}% of the machinery's cost of {_rs(t['asset_cost'])} (DB-BL-023)")
    return out

def lines(t: dict | None) -> list[str]:
    """The terms as the authority reads them, before deciding."""
    if t is None:
        return ["## Terms, if it is sanctioned", "- Not known: the owner's credit score is not on record, so there is no rate"]
    pol = policy(t["policy_version"])
    out = [f"## Terms, if it is sanctioned (policy {pol.version}{', a DRAFT policy' if pol.status != 'approved' else ''})", f"- Rate: RBI's repo rate plus {t['spread']:.2f}%, floating (DB-BL-018)"]
    if t["term_loan"] and t["tenure_months"] and t["asset_cost"]:
        out.append(f"- Term loan: {t['tenure_months']} months, for machinery that costs {_rs(t['asset_cost'])}; the borrower pays {_rs(max(t['asset_cost'] - t['term_loan'], 0))} of it (DB-BL-023)")
    if t["cash_credit"]:
        out.append("- Cash credit limit: 12 months, then renewed on fresh accounts (DB-BL-024)")
    return out + [f"- It cannot be closed on the closing page: {p}" for p in problems(t)]

def split(t: dict, d: dict) -> tuple[int, int]:
    """(term loan, cash credit) of what the authority sanctioned. ValueError if the decision leaves it open."""
    amount, tl, cc = d["amount"], t["term_loan"], t["cash_credit"]
    got = (tl, cc) if amount == tl + cc else (amount, 0) if not cc else (0, amount) if not tl else \
        (amount - d["cash_credit"], d["cash_credit"]) if d.get("cash_credit") is not None else None
    if got is None:
        raise ValueError("say how much of the amount is the cash credit limit; the rest is the term loan")
    if not (0 <= got[0] <= tl and 0 <= got[1] <= cc):
        raise ValueError(f"neither part may be more than was asked for: term loan {_rs(tl)}, cash credit limit {_rs(cc)}")
    return got

def sanctioned(ap: dict) -> dict:
    """The terms of the closing, from the appraisal and its decision. ValueError if they are not complete."""
    t = ap.get("terms")
    if not t or "spread" not in t:
        raise ValueError("this appraisal does not hold the loan's terms: close it by hand")
    tl, cc = split(t, ap["decision"])
    t = t | {"term_loan": tl, "cash_credit": cc} | ({} if tl else {"tenure_months": None, "asset_cost": None, "first_year": None})
    if bad := problems(t):
        raise ValueError("this business loan is closed by hand: " + "; ".join(bad))
    return {"amount": tl + cc, "rate_pa": None} | {k: v for k, v in t.items() if k != "as_on"}

# ------------------------------------------------------------------ the statement
def _fee(amount: int, p: dict, kind: str) -> int:
    return K._half_up(min(max(K.Decimal(amount) * K.Decimal(str(p[kind + "_pct"])) / 100, p[kind + "_min"]), p[kind + "_max"]))

def _charges(amount: int, what: str, stamp: dict | None, P) -> list[dict]:
    p = P("DB-BL-020")
    out = [K._charge("processing_fee", "Processing fee", K.BANK, _fee(amount, p, "processing"), "DB-BL-020", True)]
    if stamp and stamp["amount"]:
        out.append(K._charge("stamp_duty", "Stamp duty on the loan papers", K.THIRD, stamp["amount"], "DB-BL-020", False, "actual cost" if stamp["basis"] == "actual" else "upper limit"))
    c = p["cersai"]
    return out + [K._charge("cersai", f"CERSAI registration of the charge on the {what}", K.THIRD, c["upto_5_lakh"] if amount <= 500_000 else c["above_5_lakh"], "DB-BL-020", True)]

def _sum(ch: list[dict], to: str) -> int:
    return sum(c["amount"] + c["gst"] for c in ch if c["to"] == to)

def build(t: dict, given: dict, benchmark: float, P) -> dict:
    """The whole statement without its number and dates; the same input always gives the same one, and the same `hash`."""
    if set(given) != set(TYPED):
        raise K.KfsError("give the stamp duty, with 0 where there is none; every other charge comes from the policy")
    g = given["stamp_duty"]
    if not isinstance(g.get("amount"), int) or isinstance(g["amount"], bool) or not 0 <= g["amount"] <= 10_000_000 or g.get("basis") not in ("actual", "upper_limit"):
        raise K.KfsError("stamp duty: give whole rupees, and whether it is the actual cost or an upper limit")
    if not 0 < benchmark <= MAX_REPO:
        raise K.KfsError("give RBI's repo rate in force, in % a year")
    rate, late, fee = round(benchmark + t["spread"], 4), P("DB-BL-022"), P("DB-BL-020")
    bench = {"name": "RBI policy repo rate", "rate": benchmark, "spread": t["spread"], "reset": P("DB-BL-019")["reset_frequency"], "reset_months": 3}
    penal = f"{late['penal_rate_pa_on_overdue'] * 100:g}% a year on the overdue amount only, for the days it is overdue, because it was not paid by its due date; never added to the loan"
    bounce = ["Dishonoured cheque or payment mandate", f"{_rs(fee['dishonour'])} plus GST each time", "DB-BL-020", "v"]
    free = ["Prepaying or closing early", "No charge, at any time and from any source of money", "DB-BL-021", "iii"]
    tl = cc = None
    if amount := t["term_loan"]:
        months = t["tenure_months"]
        emi = K.instalment(amount, rate, months)
        rows, ch = K.schedule(amount, rate, months, emi * 100), _charges(amount, "machinery", g, P)
        pays = [r["instalment"] for r in rows]
        if (due := sum(pays[:12])) > t["first_year"] * 100:
            raise K.KfsError(f"the first year's instalments come to {K.rs(due)}, more than the {_rs(t['first_year'])} the DSCR was worked out with: the loan goes back for a new appraisal (DB-BL-023)")
        net = amount * 100 - _sum(ch, K.BANK) - _sum(ch, K.THIRD)
        tl = {"version": VERSION, "policy": t["policy_version"], "loan_type": "business term loan for machinery", "disbursal": "in one payment to the supplier, once every condition in the sanction letter is met",
              "insurance_note": "You may buy the insurance of the machinery from any insurer, and life cover is never a condition.",
              "amount": amount, "tenure_months": months, "rate_pa": rate, "rate_type": "floating", "benchmark": bench, "emi": emi, "instalments": len(rows),
              "up_25": {"emi": K.instalment(amount, rate + K.SHOWN_BPS / 100, months), "instalments": None, "note": "The instalment changes with the rate; the last date does not."}, "charges": ch, "charges_bank": _sum(ch, K.BANK), "charges_third_party": _sum(ch, K.THIRD),
              "net": net, "interest": sum(r["interest"] for r in rows), "total": sum(pays), "apr": K.apr(net, pays), "deposit": 0, "schedule": rows,
              "contingent": [["Late payment of an instalment", penal, "DB-BL-022", "i"], bounce, free, ["Changing from floating to fixed rate", "Not offered", "DB-BL-018", "iv"]]}
    if limit := t["cash_credit"]:
        ch = _charges(limit, "stock and debtors", None if tl else g, P)
        cc = {"limit": limit, "rate_pa": rate, "benchmark": bench, "months": P("DB-BL-024")["validity_months"], "charges": ch, "charges_bank": _sum(ch, K.BANK), "charges_third_party": _sum(ch, K.THIRD),
              "contingent": [["Late payment of interest", penal, "DB-BL-022"], bounce, ["Renewing the limit each year", f"{_rs(_fee(limit, fee, 'renewal'))} plus GST", "DB-BL-020"], free, ["Unused part of the limit", "No charge", "DB-BL-020"]]}
    out = {"version": VERSION, "policy": t["policy_version"], "rate_pa": rate, "benchmark": bench, "term_loan": tl, "cash_credit": cc, "emi": tl and tl["emi"], "apr": tl and tl["apr"]}
    out["hash"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()
    return out

DRAFT = "The rules behind these terms (business loan policy {v}) are a draft: for testing only.\n"

def _draft(version: str) -> str:
    return DRAFT.format(v=version) if policy(version).status != "approved" else ""

def text(k: dict, about: dict, P) -> str:
    """The Key Facts Statement of the term loan in the format every product shares (kfs.text), then the terms of the cash credit limit."""
    out = [_draft(k["policy"])] if _draft(k["policy"]) else []
    if k["term_loan"]:
        out.append(K.text(k["term_loan"], about))
    if c := k["cash_credit"]:
        head = "" if k["term_loan"] else f"Demo Bank (fictional). Proposal number {about['number']}. Issued {about['issued_on']}. Valid until {about['valid_until']}.\nIf you accept within this period, the bank is bound by these terms.\n"
        b, dp = c["benchmark"], P("DB-BL-013")
        L = [f"TERMS OF YOUR CASH CREDIT LIMIT\n{head}There is no APR here, because what you use changes from day to day.",
             f"1. Limit: {_rs(c['limit'])}, for {c['months']} months; it is renewed once a year on fresh accounts",
             f"2. Interest: {c['rate_pa']:g}% a year, floating: {b['name']} {b['rate']:g}% + spread {b['spread']:g}%, reset every quarter. You pay it only on what you use, for the days you use it",
             f"3. How much you may use: the limit or the drawing power, whichever is lower. Drawing power is {100 - dp['paid_stock_margin_pct']}% of paid stock plus {100 - dp['debtors_margin_pct']}% of debtors not older than {dp['max_debtor_age_days']} days",
             f"4. Your part: a statement of stock, creditors and debtors by the {P('DB-BL-024')['stock_statement_day']}th of each month. If one is more than {P('DB-BL-024')['stop_drawing_after_days_late']} days late, nothing more can be drawn until it comes",
             "5. Charges now:"]
        L += [f"   - {x['name']}: {K.rs(x['amount'])}" + (f" + GST {K.rs(x['gst'])}" if x["gst"] else "") + (", an upper limit" if x["basis"] == "upper limit" else "") + ", once" for x in c["charges"]]
        L += ["6. Charges that may arise later:"] + [f"   - {a}: {w}" for a, w, *_ in c["contingent"]]
        out.append("\n".join(L) + "\n")
    return "\n".join(out)

# ------------------------------------------------------------------ the letter and the conditions
def _secured(t: dict) -> str:
    return " and the ".join((["machinery bought with the term loan"] if t["term_loan"] else []) + (["stock and debtors"] if t["cash_credit"] else []))

def conditions(t: dict) -> list[tuple]:
    """(key, text, rule, who, stage) of every condition of this loan."""
    P, tl, cc = policy(t["policy_version"]).params, t["term_loan"], t["cash_credit"]
    out = []
    if tl:
        out += [("invoice", f"The supplier's invoice for the new machinery, in the name of the business, for at least {_rs(t['asset_cost'])}", "DB-BL-023", CUSTOMER, BEFORE),
                ("own_share", f"The supplier's receipt for the borrower's own share of at least {_rs(t['asset_cost'] - tl)}", "DB-BL-023", CUSTOMER, BEFORE)]
    out += [("hypothecation", f"Hypothecation deed signed for the {_secured(t)}", "DB-BL-025", CUSTOMER, BEFORE),
            ("insurance", f"Insurance of the {'machinery' if tl else ''}{' and the ' if tl and cc else ''}{'stock' if cc else ''} for the full value against fire, burglary, flood, earthquake and allied perils, "
             "with the bank as loss payee; from any insurer", "DB-BL-026", CUSTOMER, BEFORE),
            ("agreement", "Loan agreement signed, with the statement of terms attached to it as a summary box", "DB-BL-027", CUSTOMER, BEFORE),
            ("charges", "Charges paid, as listed in the statement of terms", "DB-BL-020", CUSTOMER, BEFORE)]
    if cc:
        out.append(("stock_statement", "A statement of stock, trade creditors and debtors, from which the bank works out the drawing power", "DB-BL-024", CUSTOMER, BEFORE))
    out.append(("cersai", f"Charge on the {_secured(t)} registered with CERSAI within {P('DB-BL-025')['cersai_days']} days of the payout", "DB-BL-025", OURS, AFTER))
    if tl:
        out.append(("visit", f"Business visited within {P('DB-BL-028')['visit_within_days']} days of the payout: the machinery seen installed, the supplier's receipt for the full price kept", "DB-BL-028", OURS, AFTER))
    return out

def letter(c: dict, content: dict, P, lst) -> str:
    t, k, tl, cc = c["terms"], c["kfs"][-1], content["term_loan"], content["cash_credit"]
    b, parts = content["benchmark"], []
    if tl:
        parts.append(f"Term loan: {_rs(tl['amount'])} for new machinery, repaid in {tl['instalments']} monthly instalments of {_rs(tl['emi'])}, the first one month after the payout. We pay the supplier directly.\n"
                     f"Annual percentage rate of the term loan, with every charge in it: {tl['apr']:.2f}%")
    if cc:
        parts.append(f"Cash credit limit: {_rs(cc['limit'])} for {cc['months']} months. You may use the limit or the drawing power, whichever is lower, and pay interest only on what you use.")
    facilities = "\n".join(parts)
    after_reset = " After a reset your instalment changes; the last date does not." if tl else ""
    spread_ = " and ".join((["stays the same until the term loan is repaid"] if tl else []) + (["is set again for the cash credit limit at each yearly renewal"] if cc else []))
    return f"""SANCTION LETTER {c['letter']['number']}
Demo Bank (fictional). {c['letter']['issued_on']}. Synthetic case.
{_draft(t['policy_version'])}
Your business loan is sanctioned on the terms of statement {k['number']}, which you accepted on {k['accepted']['on']}.

{facilities}
Interest: {content['rate_pa']:g}% a year, floating: RBI's repo rate {b['rate']:g}% plus a spread of {b['spread']:g}%. The spread {spread_}. The repo part is reset on the first day of each quarter, and we tell you of every change at once.{after_reset}
Security: a charge (hypothecation) on the {_secured(t)}. They stay with you. We take no collateral.
There is no charge for prepaying or closing the loan, at any time and from any source of money.
A late payment costs {P('DB-BL-022')['penal_rate_pa_on_overdue'] * 100:g}% a year on the overdue amount only, for the days it is late. It is never added to the loan and no interest is charged on it.
You may buy the insurance from any insurer. Life cover is your choice and never a condition.

Before we pay out, these must be met:
{lst(BEFORE)}

After we pay out, we do the following. Please let us in for the visit and keep the papers ready:
{lst(AFTER)}

We pay out within {P('DB-BL-028')['disbursement_tat_working_days']} working days of the last condition being met. If the loan is not paid out within {P('DB-BL-028')['letter_valid_days']} days of this letter, the letter lapses.
"""

# ------------------------------------------------------------------ the stock statement
def drawing_power(s: dict, P) -> int:
    """DB-BL-013, as business_rulebook.working_capital works it out."""
    p = P("DB-BL-013")
    return ((100 - p["paid_stock_margin_pct"]) * max(s["stock"] - s["trade_creditors"], 0) + (100 - p["debtors_margin_pct"]) * s["debtors_within_90_days"]) // 100

def good_until(as_at: datetime.date, P) -> datetime.date:
    """The last day this statement allows drawing: the next month-end's statement is due by the 10th, and nothing is drawn once that is 30 days late (DB-BL-024)."""
    p = P("DB-BL-024")
    end = (as_at + datetime.timedelta(days=1)).replace(day=1)                      # first day of the month whose end comes next
    due = (end + datetime.timedelta(days=32)).replace(day=p["stock_statement_day"])
    return due + datetime.timedelta(days=p["stop_drawing_after_days_late"])

def blocks(c: dict, now: datetime.date) -> list[str]:
    """What only a business loan's gate looks at, afresh."""
    t, out = c["terms"], []
    P, letter_ = policy(t["policy_version"]).params, c["letter"]
    out += problems(t)
    if letter_ and now > datetime.date.fromisoformat(letter_["issued_on"]) + datetime.timedelta(days=P("DB-BL-028")["letter_valid_days"]):
        out.append("the sanction letter has lapsed: the loan goes back for a new appraisal")
    if t["cash_credit"]:
        s = c.get("stock")
        if not s:
            out.append("there is no stock statement to work out the drawing power from")
        else:
            if s["drawing_power"] != drawing_power(s, P):
                out.append("the drawing power does not match the stock statement")
            if drawing_power(s, P) <= 0:
                out.append("the drawing power is nil: there is nothing the borrower could use")
            if not s["as_at"] <= now.isoformat() <= good_until(datetime.date.fromisoformat(s["as_at"]), P).isoformat():
                out.append("the stock statement is too old: ask for a new one")
    return out

def payout(c: dict, rate: float) -> list[dict]:
    """What the mock loan system is told: one line for each facility."""
    t = c["terms"]
    return ([{"what": "term_loan", "amount": t["term_loan"], "to": "the supplier, against the invoice", "rate_pa": rate}] if t["term_loan"] else []) + \
           ([{"what": "cash_credit_limit", "amount": t["cash_credit"], "to": "opened in the borrower's account", "rate_pa": rate, "may_use_now": min(t["cash_credit"], c["stock"]["drawing_power"])}] if t["cash_credit"] else [])
