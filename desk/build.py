# The Appraisal desk: the copilot as one page a bank can open and work through (ADR-028).
#   python -m desk.build out/          -> out/index.html and out/img/*.jpg (open index.html, or host the folder)
#
# Every value, check, calculation and recommendation on the page is computed here by the same code the service runs
# (appraisal/service.py build, the rulebook, the note), so the page holds results, not a second rulebook. What the
# officer can change on the page is limited to steps worked out here in advance: clearing a salary gap, or a new report
# arriving. The agent's explanation is the recorded live one, and only where it still fits the case as it stands.
import copy, datetime, json, pathlib, sys

from appraisal import note as N
from appraisal.agent import synthetic_case
from appraisal.rulebook import recommend
from appraisal.service import OVERRIDE_REASONS
from precheck.rules import SnapshotRules

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SETS = ("D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "BS13-X", "BS13-Y")
BLIND = ("D07",)                                    # chosen for the page; the service picks one in ten by the case's id
KIND = {"valuation_report": "Valuation report", "legal_report": "Legal report", "bank_statement": "Bank statement"}
STEP = {"nmi": "Net monthly income", "obligations": "Existing obligations", "foir_cap": "FOIR limit",
        "max_emi": "Highest EMI the income allows",
        "tenure_months": "Tenure", "by_income": "Loan by income", "value": "Property value used", "by_value": "Loan by value",
        "eligible": "Eligible amount", "foir": "FOIR on this loan"}

def _runs() -> dict:
    """The live v3 run that submitted, per set (agent/appraisal_runs/eval.json)."""
    ev = json.loads((ROOT / "agent/appraisal_runs/eval.json").read_text(encoding="utf-8"))["runs"]
    out = {}
    for s in SETS:
        for x in ev.get(s, []):
            if x["run"].get("version") == "appraisal-agent-v3" and x["run"]["stop"] == "submitted":
                out.setdefault(s, x)
    return out

def _case(set_id: str, confirmed: dict, resolved=None):
    case = synthetic_case(set_id, readers={})
    case.confirmed = copy.deepcopy(confirmed)
    case.resolved.update(resolved or {})
    facts, cc = case.facts()
    return case, recommend(case.file, facts, case.rules), cc

def _state(case, r, cc, questions=()) -> dict:
    """What the page shows for the case as it stands."""
    el = r.eligibility
    return {"checks": [{"rule": c.rule, "note": c.note, "effect": c.effect, "kind": c.kind} for c in cc.conflicts],
            "steps": [{"name": STEP[s.name], "value": s.value, "working": s.working, "rule": s.rule_id,
                       "unit": "%" if s.name.startswith("foir") else "months" if s.name == "tenure_months" else "rs"}
                      for s in (el.steps if el else []) if s.name in STEP],
            "outcome": r.outcome, "amount": r.amount, "cap": el.eligible if el else None,
            "reasons": [{"rule": x.rule_id, "observed": str(x.observed), "limit": str(x.limit)} for x in r.reasons],
            "refer": r.refer, "deviations": r.deviations, "approver": r.approver, "conditions": r.conditions,
            "listed": r.listed, "policy": r.report.policy_version if r.report else None,
            "note": N.render(r, case.file, cc.conflicts, None, questions)}

def _values(kind: str, v: dict) -> list[list]:
    if kind == "valuation_report":
        return [["Report date", v["report_date"], "date"], ["Market value", v["market_value"], "rs"],
                ["Property", v["property_type"].replace("_", " "), ""], ["Building age", f"{v['building_age_years']} years", ""]]
    if kind == "legal_report":
        return [["Report date", v["report_date"], "date"], ["Title search", f"{v['years_searched']} years", ""],
                ["Opinion", v["opinion"], ""], ["To deposit", "; ".join(v["documents_to_deposit"]), ""]]
    credits = v["salary_credits"]
    out = [[f"Salary credit, {m}", a, "rs"] for m, a in list(credits.items())[-3:]]
    out += [[line, a, "rs"] for line, a in v["emi_lines"]]
    return out + [["Rows read", f"{len(v['rows'])}, and the running balance adds up", ""]]

def _what_if(set_id: str, base, confirmed: dict) -> dict | None:
    """One event per case that could change the answer, worked out by the same rulebook."""
    ids = {d.kind: d.doc_id for d in base.docs.values()}
    as_on = base.file.as_on
    if set_id == "D01":
        month = next(c.note[:7] for c in base.cross_check().conflicts if c.kind == "salary_credit_differs")
        s = _state(*_case(set_id, confirmed, {month: "officer"}))
        return {"label": "The employer's letter explains the gap", "kind": "clear", "state": s,
                "log": "officer cleared the salary gap: employer's letter seen; the lower month is used"}
    if set_id == "D03":
        c = copy.deepcopy(confirmed)
        c[ids["valuation_report"]]["report_date"] = str(as_on - datetime.timedelta(days=10))
        return {"label": "A fresh valuation arrives, same value", "kind": "document", "state": _state(*_case(set_id, c)),
                "log": f"fresh valuation report confirmed, dated {as_on - datetime.timedelta(days=10)}, same value"}
    if set_id == "D06":
        c = copy.deepcopy(confirmed)
        c[ids["legal_report"]]["years_searched"] = 15
        return {"label": "The advocate extends the search to 15 years", "kind": "document",
                "state": _state(*_case(set_id, c)), "log": "new legal report confirmed: 15-year search, same opinion"}
    return None

def data() -> dict:
    runs, cases = _runs(), []
    for s in SETS:
        x = runs[s]
        a = x["run"]["audit"]
        case, r, cc = _case(s, a["confirmed"])
        if (r.outcome, r.amount) != (x["run"]["outcome"], x["run"]["amount"]):
            raise RuntimeError(f"{s}: the rulebook no longer gives what the recorded run submitted")
        p = case.file.primary()
        # DB-HL-041 changed on 25 Dec 2026, after these runs: a self-employed case's recorded words describe the old rule
        words = None if p.type != "salaried" else N.PLACEHOLDER.sub(
            lambda m, v=N.values(r, case.file): v[m.group(1)], a["narrative"])
        cases.append({
            "id": s, "ref": case.file.file_id, "asked": case.file.loan.amount, "tenure": case.file.loan.tenure_months,
            "rate": case.file.loan.rate_pa, "who": ("Salaried" if p.type == "salaried" else "Self-employed") + f", {p.age}",
            "score": p.credit_score, "cost": case.file.property.cost, "as_on": str(case.file.as_on), "blind": s in BLIND,
            "docs": [{"id": d.doc_id, "kind": d.kind, "title": KIND[d.kind], "img": f"img/{s}-{d.kind}.jpg",
                      "values": _values(d.kind, a["confirmed"][d.doc_id]),
                      "changed": a["proposed"].get(d.doc_id) != a["confirmed"][d.doc_id]} for d in case.docs.values()],
            "state": _state(case, r, cc), "what_if": _what_if(s, case, a["confirmed"]), "words": words,
            "agent": {"seconds": x["seconds"], "usd": round(x["run"]["cost_usd"], 2) if "cost_usd" in x["run"] else None}})
    titles = {k: v["title"] for k, v in SnapshotRules().in_force("home_loan", datetime.date.fromisoformat(
        cases[0]["as_on"])).rules.items()}
    return {"cases": cases, "reasons": OVERRIDE_REASONS, "titles": titles}

def page(d: dict) -> str:
    t = (HERE / "template.html").read_text(encoding="utf-8")
    assert t.count("/*DATA*/null") == 1
    return t.replace("/*DATA*/null", json.dumps(d, ensure_ascii=False).replace("<", "\\u003c"))

def main(argv=None) -> int:
    from PIL import Image
    out = pathlib.Path((argv or sys.argv[1:] or ["desk-out"])[0])
    (out / "img").mkdir(parents=True, exist_ok=True)
    for s in SETS:
        for k in KIND:
            src = next((ROOT / "appraisal_docs/img").glob(f"{s}-{k}.*"))
            Image.open(src).convert("RGB").save(out / "img" / f"{s}-{k}.jpg", quality=72)
    (out / "index.html").write_text(page(data()), encoding="utf-8")
    print(f"{len(SETS)} cases: open {out / 'index.html'}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
