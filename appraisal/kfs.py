# The Key Facts Statement of a home loan (phase 5, ADR-036): every figure by fixed code, no model.
#
# Source of the rules, the APR sheet and the schedule: paragraph 348 of RBI's Responsible Business Conduct Directions, 2025, for commercial banks, as updated on 1 Oct 2026.
# The rows of Parts 1 and 2 follow its Annex XIII, read in full on 28 Dec 2026 (ADR-036).
# The bank's own rule is DB-HL-025; the charges are DB-HL-015, 016, 018 and 019, each read from the policy in force and never typed.
#
# APR: the yearly rate, 12 x the monthly internal rate of return, at which the instalments repay the amount left after every charge (RBI's example: Rs 20,000,
# 24 months, 15%, charges Rs 400 -> 17.07%; tests/test_kfs.py repeats that example). GST is counted in the charges, which gives the higher, more cautious APR; RBI lets a
# lender show charges without it. The refundable dishonour deposit is shown and not counted: it comes back.
import datetime, hashlib, json, math
from decimal import ROUND_HALF_UP, Decimal

from precheck.engine import _rupees, emi as _emi

VERSION = "kfs-v3"                            # v2: paragraph 348's whole APR sheet, every row of Part 2, the deposit's use; v3, 28 Dec 2026: rows 1, 8 and 10 as in Annex XIII
GST_PCT = 18                                  # financial services; a tax rate, not in the bank's policy
SHOWN_BPS = 25                                # Part 1 row 7: the effect of a 25 basis point change
BANK, THIRD = "bank", "third_party"
TYPED = ("legal", "valuation", "property_insurance", "stamp_duty")      # third-party charges the officer gives, at actual cost or as an upper limit
NAMES = {"legal": "Legal scrutiny", "valuation": "Valuation", "property_insurance": "Property insurance bought through the bank",
         "stamp_duty": "Stamp duty on the loan and mortgage papers"}

CHARGE_ROWS = (("i", "Processing fees"), ("ii", "Insurance charges"), ("iii", "Valuation fees"), ("iv", "Any other"))          # Annex XIII, row 8
CHARGE_ROW = {"processing_fee": "i", "property_insurance": "ii", "valuation": "iii"}                                              # every other charge is in (iv)
LATER_ROWS = (("i", "Penal charges for late payment"), ("ii", "Other penal charges"), ("iii", "Foreclosure charges"),              # row 10
              ("iv", "Changing between floating and fixed rate"), ("v", "Any other charges"))

class KfsError(ValueError):
    """What cannot go in a statement, in words for the officer."""

def rs(paise: int) -> str:
    """Paise as rupees, with the paise shown only when there are any."""
    whole = _rupees(abs(paise) // 100)
    return ("-" if paise < 0 else "") + whole + (f".{abs(paise) % 100:02d}" if paise % 100 else "")

def _half_up(x) -> int:
    return int(Decimal(x).quantize(Decimal(1), ROUND_HALF_UP))

def gst(rupees) -> int:
    """GST on a charge, in paise."""
    return _half_up(Decimal(str(rupees)) * GST_PCT)

# ------------------------------------------------------------------ the arithmetic
def instalment(amount: int, rate_pa: float, months: int) -> int:
    """The EMI in whole rupees, rounded up, so that the last instalment is never the larger one."""
    return math.ceil(round(_emi(amount, rate_pa, months), 6))

def schedule(amount: int, rate_pa: float, months: int, emi_paise: int) -> list[dict]:
    """Paragraph 348(3)(ii), in paise: interest on the opening balance to the nearest paisa; the last instalment closes the loan."""
    r, open_, rows = Decimal(str(rate_pa)) / 1200, amount * 100, []
    for n in range(1, months + 1):
        interest = _half_up(open_ * r)
        pay = open_ + interest if n == months or open_ + interest <= emi_paise else emi_paise
        if pay <= interest:
            raise KfsError("the instalment does not cover the interest: the loan would never be repaid")
        rows.append({"n": n, "opening": open_, "principal": pay - interest, "interest": interest, "instalment": pay, "closing": open_ + interest - pay})
        open_ = rows[-1]["closing"]
        if not open_:
            break
    return rows

def apr(net_paise: int, payments: list[int]) -> float:
    """Paragraph 348(3)(i): 12 x the monthly rate at which the payments are worth the amount the borrower keeps, to two decimals."""
    if net_paise <= 0 or sum(payments) < net_paise:
        raise KfsError("the charges leave the borrower nothing to repay from")
    lo, hi = 0.0, 1.0
    for _ in range(100):
        i = (lo + hi) / 2
        v, f = 0.0, 1.0
        for p in payments:
            f /= 1 + i
            v += p * f
        lo, hi = (i, hi) if v > net_paise else (lo, i)
    return round(1200 * lo, 2)

# ------------------------------------------------------------------ working days
def working(d: datetime.date) -> bool:
    """A bank working day: not a Sunday, a second or fourth Saturday, or one of the three national holidays. State holidays differ and are not known here."""
    return not (d.weekday() == 6 or (d.weekday() == 5 and (d.day - 1) // 7 in (1, 3)) or (d.month, d.day) in {(1, 26), (8, 15), (10, 2)})

def after(d: datetime.date, days: int) -> datetime.date:
    """The day on which this many whole working days have passed after d."""
    while days:
        d += datetime.timedelta(days=1)
        days -= working(d)
    return d

# ------------------------------------------------------------------ the charges
def _charge(key, name, to, rupees, rule, taxed, basis="fixed by the policy"):
    return {"key": key, "name": name, "to": to, "amount": rupees * 100, "gst": gst(rupees) if taxed else 0, "rule": rule, "basis": basis}

def charges(amount: int, given: dict, P) -> list[dict]:
    """Every one-time charge of the loan. `given`: {key: {"amount": rupees, "basis": "actual" | "upper_limit"}} for all of TYPED; none may be left out."""
    if set(given) != set(TYPED):
        raise KfsError("give every charge, with 0 where there is none: " + ", ".join(NAMES[k].lower() for k in TYPED))
    for k, g in given.items():
        if not isinstance(g.get("amount"), int) or isinstance(g["amount"], bool) or not 0 <= g["amount"] <= 10_000_000 or g.get("basis") not in ("actual", "upper_limit"):
            raise KfsError(f"{NAMES[k].lower()}: give whole rupees, and whether it is the actual cost or an upper limit")
    cap = P("DB-HL-016")["legal_valuation_cap"]
    if given["legal"]["amount"] + given["valuation"]["amount"] > cap:
        raise KfsError(f"legal scrutiny and valuation together may not be more than {_rupees(cap)} (DB-HL-016)")
    p, c = P("DB-HL-015"), P("DB-HL-016")["cersai"]
    fee = _half_up(min(max(Decimal(amount) * Decimal(str(p["pct"])), p["min"]), p["max"]))
    out = [_charge("processing_fee", "Processing fee", BANK, fee, "DB-HL-015", True)]
    for k in TYPED:
        if given[k]["amount"]:
            out.append(_charge(k, NAMES[k], THIRD, given[k]["amount"], {"property_insurance": "DB-HL-022", "stamp_duty": "DB-HL-025"}.get(k, "DB-HL-016"),
                               k in ("legal", "valuation"), "actual cost" if given[k]["basis"] == "actual" else "upper limit"))
    out.append(_charge("cersai", "CERSAI registration of the mortgage", THIRD, c["upto_5_lakh"] if amount <= 500_000 else c["above_5_lakh"], "DB-HL-016", True))
    return out

# ------------------------------------------------------------------ the statement
def build(terms: dict, given: dict, benchmark: float, P) -> dict:
    """The statement's content without its number and dates: the same input always gives the same statement (and the same `hash`).
    terms: amount, tenure_months, rate_pa, policy_version."""
    amount, months, rate = terms["amount"], terms["tenure_months"], terms["rate_pa"]
    if not 0 < benchmark < rate:
        raise KfsError("give RBI's repo rate, which is lower than the loan's rate")
    emi_ = instalment(amount, rate, months)
    rows, ch = schedule(amount, rate, months, emi_ * 100), charges(amount, given, P)
    pays, cost = [r["instalment"] for r in rows], {to: sum(c["amount"] + c["gst"] for c in ch if c["to"] == to) for to in (BANK, THIRD)}
    net = amount * 100 - sum(cost.values())
    up = rate + SHOWN_BPS / 100
    try:
        longer = len(schedule(amount, up, months * 2 + 120, emi_ * 100))
    except KfsError:
        longer = None                          # the EMI would not cover the interest
    d, s = P("DB-HL-019"), P("DB-HL-018")
    out = {"version": VERSION, "policy": terms["policy_version"], "amount": amount, "tenure_months": months, "rate_pa": rate, "rate_type": "floating",
           "benchmark": {"name": "RBI policy repo rate", "rate": benchmark, "spread": round(rate - benchmark, 4), "reset": "quarterly", "reset_months": 3},
           "emi": emi_, "instalments": len(rows), "up_25": {"emi": instalment(amount, up, months), "instalments": longer},
           "charges": ch, "charges_bank": cost[BANK], "charges_third_party": cost[THIRD], "net": net, "interest": sum(r["interest"] for r in rows),
           "total": sum(pays), "apr": apr(net, pays), "deposit": d["dishonour_deposit"]["amount"], "schedule": rows,
           "contingent": [["Late payment of an EMI", f"{s['penal_rate_pa_on_overdue'] * 100:g}% a year on the overdue EMI only, for the days it is overdue, because the EMI was not paid by its due date; never added to the loan", "DB-HL-018", "i"],
                          ["Dishonoured cheque or payment mandate", f"{_rupees(d['dishonour'])} plus GST each time", "DB-HL-019", "v"],
                          ["Prepaying or closing the loan early", "No charge, at any time", "DB-HL-017", "iii"],
                          ["Changing from floating to fixed rate, or back", "Not offered", "DB-HL-014", "iv"],
                          ["Moving to the bank's current spread", f"{_rupees(d['switch_fee'])} plus GST", "DB-HL-019", "v"]]}
    out["hash"] = digest(out)
    return out

def digest(content: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in content.items() if k != "hash"}, sort_keys=True).encode()).hexdigest()

def _charge_lines(k: dict, to: str) -> list[str]:
    """Row 8 for one payee: Annex XIII's four rows, the empty ones together."""
    out, none = [], []
    for row, name in CHARGE_ROWS:
        got = [c for c in k["charges"] if c["to"] == to and CHARGE_ROW.get(c["key"], "iv") == row]
        out += [f"   ({row}) {c['name']}: {rs(c['amount'])}" + (f" + GST {rs(c['gst'])}" if c["gst"] else "") + (", an upper limit" if c["basis"] == "upper limit" else "") + ", once" for c in got]
        none += [] if got else [f"({row}) {name}"]
    return out + (["   " + ", ".join(none) + ": none"] if none else [])

def _later_lines(k: dict) -> list[str]:
    """Row 10: Annex XIII's five rows. An entry is [name, words, rule, row]; content that gives no rows is listed as it comes."""
    if any(len(x) < 4 for x in k["contingent"]):
        return [f"   - {x[0]}: {x[1]}" for x in k["contingent"]]
    out = []
    for row, name in LATER_ROWS:
        out += [f"   ({row}) {x[0]}: {x[1]}" for x in k["contingent"] if x[3] == row] or [f"   ({row}) {name}: none"]
    return out

def text(k: dict, about: dict) -> str:
    """The statement as the borrower gets it, in RBI's order of rows. about: number, issued_on, valid_until, language.
    Content of another product may bring its own `loan_type`, `disbursal`, `insurance_note` and row 7's `note`; a loan without a deposit gets no line on one."""
    b, L = k["benchmark"], []
    kind, disbursal = k.get("loan_type", "home loan"), k.get("disbursal", "in one payment, once every condition in the sanction letter is met")
    line = L.append
    line(f"KEY FACTS STATEMENT\nDemo Bank (fictional). Proposal number {about['number']}. Issued {about['issued_on']}. Valid until {about['valid_until']}.")
    line("If you accept within this period, the bank is bound by these terms.\n\nPART 1: INTEREST RATE AND CHARGES")
    line(f"1. Loan proposal number: {about['number']}. Type of loan: {kind}\n2. Sanctioned amount: {_rupees(k['amount'])}\n3. Disbursal: {disbursal}")
    line(f"4. Term: {k['tenure_months']} months\n5. Instalments: {k['instalments']} monthly EMIs of {_rupees(k['emi'])} (the last one {rs(k['schedule'][-1]['instalment'])}), the first one month after disbursal")
    line(f"6. Interest rate: {k['rate_pa']:g}% a year, floating")
    line(f"7. Floating rate: {b['name']} {b['rate']:g}% + spread {b['spread']:g}% = {k['rate_pa']:g}%. The benchmark part is reset every {b['reset_months']} months, on the first day of each calendar quarter; the spread is not reset. If the rate rises by 0.25%: EMI "
         f"{_rupees(k['up_25']['emi'])} for the same term" + (f". {k['up_25']['note']}" if "note" in k["up_25"] else ", " + (f"or {k['up_25']['instalments']} instalments at the same EMI, if your maximum term allows it" if k["up_25"]["instalments"] else "and the same EMI would no longer repay the loan")))
    for n, to, name in (("8A", BANK, "Charges payable to the bank"), ("8B", THIRD, "Charges payable to others through the bank")):
        line(f"{n}. {name}:")
        L.extend(_charge_lines(k, to))
    if k.get("deposit"):
        line(f"   Refundable deposit for dishonour charges: {_rupees(k['deposit'])}. Each dishonour charge is taken from it, and you are told each time. What is left is returned when the loan closes, so the deposit is not in the APR.")
    line("   For every charge paid to others through the bank you get the receipt and the related papers.")
    line(f"9. ANNUAL PERCENTAGE RATE (APR): {k['apr']:.2f}%\n10. Charges that may arise later:")
    L.extend(_later_lines(k))
    line("No charge that is missing from this statement can be taken without your clear consent. " + k.get("insurance_note", "You may buy property insurance from any insurer, and life cover is never a condition."))
    line("\nPART 2: OTHER INFORMATION\n1. Clause of the loan agreement on recovery agents: not given. Demo Bank is fictional and has no loan agreement"
         "\n2. Clause of the loan agreement on how to complain: not given, for the same reason\n3. Phone and email of the grievance officer: not given. Demo Bank has no such officer"
         "\n4. The loan is, or may later be, transferred to another lender or securitised: no\n5. Lent together with another lender: no, so there is no partner, share or blended rate to show"
         "\n6. Digital loan: no, so there is no cooling-off period or recovery agent of a lending app to show")
    line(f"\nHOW THE APR IS WORKED OUT\n1. Sanctioned amount: {_rupees(k['amount'])}\n2. Term: {k['tenure_months']} months"
         f"\n   a. Instalments of principal, where the instalments are not equal: none\n   b. Equal instalments: monthly, {_rupees(k['emi'])} each, {k['instalments']} of them (the last one {rs(k['schedule'][-1]['instalment'])})"
         "\n   c. Instalments of capitalised interest: none\n   d. Repayment starts: one month after disbursal"
         f"\n3. Type of interest rate: {k['rate_type']}\n4. Interest rate: {k['rate_pa']:g}% a year\n5. Interest over the term, at today's rate: {rs(k['interest'])}"
         f"\n6. Charges: {rs(k['charges_bank'] + k['charges_third_party'])}\n   A. To the bank: {rs(k['charges_bank'])}\n   B. To others through the bank: {rs(k['charges_third_party'])}"
         f"\n7. Net amount you keep (1 less 6): {rs(k['net'])}\n8. Total you repay (1 plus 5): {rs(k['total'])}"
         f"\n9. APR: {k['apr']:.2f}%, the yearly rate at which the instalments repay the net amount, on the reducing balance"
         f"\n10. Disbursal: {disbursal}"
         "\n11. Due dates: the same day of each month as the disbursal, starting one month after it. The dates are fixed on the day of disbursal")
    line("\nREPAYMENT SCHEDULE\nNo. | Outstanding principal | Principal | Interest | Instalment")
    L.extend(f"{r['n']} | {rs(r['opening'])} | {rs(r['principal'])} | {rs(r['interest'])} | {rs(r['instalment'])}" for r in k["schedule"])
    return "\n".join(L) + "\n"
