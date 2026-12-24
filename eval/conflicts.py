# Cross-source conflict checks (Project 2C session 8, ADR-024 decision 21), offline, no model:
#
#   python -m eval.conflicts
#
# 1. The 10 synthetic document sets (appraisal_docs/expected.json), taken as the officer would confirm them, with the
#    banker case's own file and slips: the conflicts found, and whether the rulebook's recommendation from the
#    documents is the one it gives from the banker case's stored facts (it must be, for all 10).
# 2. Planted conflicts: each takes one set and changes one source the way a real file goes wrong; each must be flagged
#    with its own kind (plan v0.1, section 11: "each planted conflict flagged").
import copy, json

from appraisal.conflicts import check
from appraisal.rulebook import Facts, recommend
from appraisal_docs.build import SETS
from eval.appraisal_banker import load_cases

def _exp():
    from eval.appraisal_reads import expected
    return expected()

def sources(sid: str, exp: dict | None = None) -> dict:
    """The set's documents as confirmed, the banker case's file and stored facts, and the slips."""
    exp = exp or _exp()
    case = SETS[sid]["case"]
    f, x = {c: (f, x) for c, f, x in load_cases()}[case]
    d = exp["sets"][sid]["documents"]
    s = d["bank_statement"]["fields"]
    first = x.slips[0] if x.slips else ()
    return {"case": case, "file": f, "facts": x, "valuation": copy.deepcopy(d["valuation_report"]["fields"]),
            "legal": copy.deepcopy(d["legal_report"]["fields"]),
            "statement": {"period_from": s["period_from"], "period_to": s["period_to"],
                          "opening_balance": s["opening_balance"], "closing_balance": s["closing_balance"],
                          "rows": copy.deepcopy(s["rows"])},
            "slips": [(m.month, m.slip_net) for m in first],
            "resolved": {m.month: m.resolved_by for m in first if m.resolved_by}}

def run(src: dict):
    cc = check(src["file"], valuation=src["valuation"], legal=src["legal"], statement=src["statement"],
               slips=src["slips"], resolved=src["resolved"], cleared=src.get("cleared"))
    x = src["facts"]
    facts = Facts(x.confirmed_by, cc.legal, cc.valuation_date, x.bureau_date, x.accounts,
                  ((cc.slips,) + x.slips[1:]) if x.slips else (), x.itrs,
                  (cc.statement_only_emis,) + x.statement_only_emis[1:], cc.refer_notes)
    return cc, recommend(src["file"], facts), recommend(src["file"], x)

def _rebalance(st):
    bal = st["opening_balance"]
    for r in st["rows"]:
        bal += r["credit"] - r["debit"]; r["balance"] = bal
    st["closing_balance"] = bal

def _salary(src, month, amount):
    for r in src["statement"]["rows"]:
        if r["date"].startswith(month) and "SALARY" in r["narration"]:
            r["credit"] = amount
    _rebalance(src["statement"])

def _drop(src, word, month=None):
    src["statement"]["rows"] = [r for r in src["statement"]["rows"]
                                if not (word in r["narration"] and (month is None or r["date"].startswith(month)))]
    _rebalance(src["statement"])

def _bounce(src):
    rows = src["statement"]["rows"]
    i = next(i for i, r in enumerate(rows) if r["date"].startswith("2027-02") and "EMI" in r["narration"])
    rows.insert(i + 1, {"date": rows[i]["date"], "narration": "ACH DR RETURN INSUFFICIENT FUNDS CHG",
                        "debit": 590, "credit": 0})
    _rebalance(src["statement"])

def _misread(src):
    src["statement"]["rows"][3]["balance"] += 1000        # one balance digit wrong, nothing rebalanced

def _set(part, key, value):
    def f(src):
        src[part][key] = value
    return f

# id -> (set, what goes wrong, change, the kind that must be flagged)
PLANTED = {
    "C01": ("D03", "February's salary credit is Rs 1,000 short of the slip", lambda s: _salary(s, "2027-02", s["slips"][1][1] - 1000), "salary_credit_differs"),
    "C02": ("D05", "no salary credit in January", lambda s: _drop(s, "SALARY", "2027-01"), "salary_credit_missing"),
    "C03": ("D04", "an EMI in the statement that the bureau does not show", None, "emi_not_in_bureau"),
    "C04": ("D07", "the bureau's home-loan EMI is not in the statement", lambda s: _drop(s, "EMI"), "bureau_emis_not_in_statement"),
    "C05": ("D06", "the auto-loan EMI stops after four months", lambda s: _drop(s, "EMI", "2027-03") or _drop(s, "EMI", "2027-02"), "emi_not_every_month"),
    "C06": ("D02", "a bounced EMI", _bounce, "bounced_payment"),
    "C07": ("D05", "the valuer's value is below the cost", None, "value_below_cost"),
    "C08": ("D02", "the file's market value differs from the valuer's report", _set("valuation", "market_value", 6000000), "file_differs_from_valuation"),
    "C09": ("D04", "the valuer calls it an independent house; the file says a flat", _set("valuation", "property_type", "independent_house"), "file_differs_from_valuation"),
    "C10": ("D08", "the valuer's building age differs from the file", _set("valuation", "building_age_years", 25), "file_differs_from_valuation"),
    "C11": ("D05", "the title opinion is subject to a condition", None, "title_subject_to"),
    "C12": ("D02", "the title opinion carries a condition after a semicolon", None, "title_subject_to"),
    "C13": ("D01", "the statement as read does not add up", _misread, "statement_does_not_add_up"),
    "C14": ("D06", "no bank statement confirmed", lambda s: s.update(statement=None), "statement_missing"),
}

def planted(exp=None):
    """[(id, set, what, kind, flagged, kinds found, the rulebook's outcome from the changed documents)]"""
    exp, out = exp or _exp(), []
    for cid, (sid, what, change, kind) in PLANTED.items():
        src = sources(sid, exp)
        before = check(src["file"], valuation=src["valuation"], legal=src["legal"], statement=src["statement"],
                       slips=src["slips"], resolved=src["resolved"]).kinds()
        if change:
            change(src)
        cc, r, _ = run(src)
        found = cc.kinds()
        new = found.count(kind) > (before.count(kind) if change else 0)
        out.append((cid, sid, what, kind, new, found, r.outcome))
    return out

def main():
    exp = _exp()
    print("Cross-source conflicts on the 10 synthetic document sets (as the officer would confirm them)")
    same = 0
    for sid in exp["sets"]:
        src = sources(sid, exp)
        cc, r, r0 = run(src)
        ok = (r.outcome, r.amount, r.conditions) == (r0.outcome, r0.amount, r0.conditions)
        same += ok
        print(f"  {sid:<7} {src['case']}  {r.outcome:<24} {'same as the banker case' if ok else 'DIFFERS from ' + r0.outcome}")
        for c in cc.conflicts:
            print(f"      {c.rule or '':<10} {c.note}  ->  {c.effect}")
    print(f"  recommendation from the documents = from the case facts: {same} of {len(exp['sets'])}")
    rows = planted(exp)
    print(f"\nPlanted conflicts flagged: {sum(r[4] for r in rows)} of {len(rows)}")
    for cid, sid, what, kind, ok, _, outcome in rows:
        print(f"  {cid} {sid:<4} {'flagged' if ok else 'MISSED '}  {kind:<30} {outcome:<24} {what}")

if __name__ == "__main__":
    main()
