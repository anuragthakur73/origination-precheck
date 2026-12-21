# Consistency checks: two facts on an application that can't both be right (21 Dec 2026, ADR-022). Fixed rules, no model.
# Written for the three disagreements the completeness agent missed in two or three of three runs (ADR-020 decision 34);
# Anurag chose rules over another agent version. Each finding is the officer's: correct a figure, or mark the finding
# checked with a reason (application.clear_check). Until then the application can't go to its pre-check, as with an
# undecided bureau report.
#   same_documents     an applicant's confirmed slip or return repeats another applicant's, figure for figure
#   value_vs_cost      the property's market value and its cost differ RATIO times or more (a digit lost or added)
#   price_vs_loan      the loan is RATIO times the vehicle's ex-showroom price or more
# RATIO is Claude's first proposal, for Anurag to confirm: a missing digit is ten times; RATIO 5 catches it and leaves room
# for real valuation gaps (the golden files and the U10 control differ by 12% or less).
import hashlib, json
from precheck.report import rupees

RATIO = 5

def _fp(*values) -> str:
    """What a clearance was given for: if any of these values changes, the finding is new."""
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()[:16]

def findings(app) -> list[dict]:
    """Every finding on the application as it stands: {item, check, where, text, fingerprint}. Figures in the text are
    the file's own; no names (employers are never quoted)."""
    out, lf = [], app.loan_file
    confirmed = [d for d in app.documents if d.confirmed is not None]
    flagged = set()
    for d in confirmed:                                              # later applicant against earlier ones
        for e in confirmed:
            if e.applicant < d.applicant and e.type == d.type and d.applicant not in flagged \
                    and e.confirmed.model_dump(mode="json") == d.confirmed.model_dump(mode="json"):
                flagged.add(d.applicant)
                out.append({"item": f"check:{d.applicant}:same_documents", "check": "same_documents",
                            "where": [d.id, e.id],
                            "text": f"applicant {d.applicant}'s {d.type.replace('_', ' ')} {d.id} repeats applicant "
                                    f"{e.applicant}'s {e.id} figure for figure: the same document twice?",
                            "fingerprint": _fp(d.id, e.id, d.confirmed.model_dump(mode="json"))})
    prop = lf.get("property") or {}
    cost, value = prop.get("cost"), prop.get("market_value")
    if cost and value and max(cost, value) >= RATIO * min(cost, value):
        out.append({"item": "check:property.market_value", "check": "value_vs_cost",
                    "where": ["property.market_value", "property.cost"],
                    "text": f"market value {rupees(value)} against a cost of {rupees(cost)}: {max(cost, value) / min(cost, value):.0f} "
                            "times apart; a digit lost or added?",
                    "fingerprint": _fp(cost, value)})
    price, amount = (lf.get("vehicle") or {}).get("ex_showroom"), (lf.get("loan") or {}).get("amount")
    if price and amount and amount >= RATIO * price:
        out.append({"item": "check:vehicle.ex_showroom", "check": "price_vs_loan",
                    "where": ["vehicle.ex_showroom", "loan.amount"],
                    "text": f"loan {rupees(amount)} against an ex-showroom price of {rupees(price)}: {amount / price:.0f} times "
                            "the price; a digit lost?",
                    "fingerprint": _fp(price, amount)})
    return out
