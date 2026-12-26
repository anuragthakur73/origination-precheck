# The three hand-worked business borrowers (ADR-025, step 2 of the combined plan), checked before the calculator exists:
# each working comes to the value written beside it, uses only that case's figures, and falls in the band the draft
# policy's limits give. When a limit changes in bank-policy-qa, the cases it moves fail here.
import ast, json, operator, pathlib, re
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOC = json.loads((ROOT / "business" / "cases_v0_1.json").read_text(encoding="utf-8"))
SNAP = json.loads((ROOT / "rules_snapshot" / "business_loan_0.1.0.json").read_text(encoding="utf-8"))
P = {r["rule_id"]: r["params"] for r in SNAP["rules"]}
CASES = {c["id"]: c for c in DOC["cases"]}
RATIOS = [f"DB-BL-{n:03d}" for n in range(5, 13)]
LAKH = 100000
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

def work(s: str) -> float:
    def go(n):
        return OPS[type(n.op)](go(n.left), go(n.right)) if isinstance(n, ast.BinOp) else n.value
    return go(ast.parse(s, mode="eval").body)

def band(p: dict, v: float) -> str:
    ok = operator.ge if p["op"] == ">=" else operator.le
    if ok(v, p["meets"]):
        return "meets"
    return "refer" if p["refer"] is None or ok(v, p["refer"]) else p["on_fail"]

def test_the_policy_is_still_a_draft_and_the_cases_unchecked_by_a_banker():
    assert SNAP["status"] == DOC["policy"]["status"] == "draft" and SNAP["version"] == DOC["policy"]["version"]
    assert DOC["checked_by"] is None
    agreed = {r["rule_id"] for r in SNAP["rules"] if r["review"] == "ok"}                  # by Anurag, 26 Dec 2026
    assert agreed == {"DB-BL-001", *RATIOS, "DB-BL-015", "DB-BL-017"}

@pytest.mark.parametrize("cid", CASES)
def test_the_figures_hang_together(cid):
    c = CASES[cid]
    f = c["figures"]
    assert f["stock"] + f["debtors"] <= f["current_assets"] and f["debtors_within_90_days"] <= f["debtors"]
    assert f["trade_creditors"] + f["cash_credit"] + f["term_loan_due_12_months"] <= f["current_liabilities"]
    before_tax = f["ebitda"] - f["depreciation"] - f["cash_credit_interest"] - f["term_loan_interest"]
    assert f["net_profit"] == before_tax if c["borrower"] == "sole_proprietor" else f["net_profit"] < before_tax
    assert (f["drawings"] > 0) == (c["borrower"] in P["DB-BL-006"]["deduct_drawings_for"])

@pytest.mark.parametrize("cid", CASES)
def test_each_working_gives_its_value_and_band(cid):
    c = CASES[cid]
    known = {v / LAKH for v in (*c["figures"].values(), *c["new_term_loan"].values())}
    assert list(c["ratios"]) == RATIOS
    for rid, x in c["ratios"].items():
        assert round(work(x["working"]), 3) == x["value"], rid
        assert {float(n) for n in re.findall(r"\d+(?:\.\d+)?", x["working"])} <= known | {365.0, 100.0}, rid
        assert band(P[rid], work(x["working"])) == x["band"], rid

@pytest.mark.parametrize("cid", CASES)
def test_the_working_capital_limit(cid):
    w, p, f = CASES[cid]["working_capital"], P["DB-BL-013"], CASES[cid]["figures"]
    for k in ("turnover_method", "drawing_power"):
        assert round(work(w[k]["working"]) * LAKH) == w[k]["value"]
    assert w["turnover_method"]["value"] * 100 == p["turnover_pct"] * f["sales"]
    assert w["drawing_power"]["value"] * 100 == (100 - p["paid_stock_margin_pct"]) * max(
        f["stock"] - f["trade_creditors"], 0) + (100 - p["debtors_margin_pct"]) * f["debtors_within_90_days"]
    assert w["suggested_limit"] == min(w["turnover_method"]["value"], w["drawing_power"]["value"])

@pytest.mark.parametrize("cid", CASES)
def test_the_outcome_follows_the_bands(cid):
    c = CASES[cid]
    by = lambda b: [r for r, x in c["ratios"].items() if x["band"] == b]
    scope = [] if c["borrower"] in P["DB-BL-001"]["borrowers"] else ["DB-BL-001"]
    assert (c["declines"], c["refers"]) == (by("decline"), scope + by("refer"))
    assert c["outcome"] == ("decline" if c["declines"] else "refer" if c["refers"] else "sanction")

def test_all_three_outcomes_are_covered_and_a_decline_comes_before_missing_evidence():
    assert {c["outcome"] for c in CASES.values()} == {"sanction", "refer", "decline"}
    assert P["DB-BL-015"]["order"][:2] == ["decline", "refer_missing_evidence"]
    for v in DOC["variants"]:
        if "figures" in v or "score" in v:                 # worked in words; the calculator's test runs them
            assert v["rule"] in P
            continue
        want = ("decline", "ratio") if CASES[v["case"]]["declines"] else ("refer", "missing_evidence")
        assert (v["outcome"], v["cause"]) == want and v["rule"] in P, v["id"]
