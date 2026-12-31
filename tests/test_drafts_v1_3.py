# The 15 draft test files for home loan policy v1.3 (drafts/home_loan_v1_3, 31 Dec 2026): the files are what build.py writes, their figures agree with the
# expected results and with the present calculator where both can work them out, and "today" is what the engine really says.
import json, math, pathlib
import pytest
from appraisal.kfs import instalment
from drafts.home_loan_v1_3 import build as B
from precheck.engine import run
from precheck.rules import SnapshotRules
from precheck.schema import LoanFile
from tests.test_appraisal_rulebook import facts, recommend

DIR = pathlib.Path(B.__file__).parent
T = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((DIR / "files").glob("*.json"))}

def test_the_files_are_what_build_writes():
    built = list(B.files())
    assert [t["test_id"] for t in built] == sorted(T) and len(T) == 15
    assert built == [T[k] for k in sorted(T)] and (DIR / "README.md").read_text(encoding="utf-8") == B.readme(built)

@pytest.mark.parametrize("tid", sorted(T))
def test_expected_result_agrees_with_its_own_figures(tid):
    t, n, e = T[tid], T[tid]["numbers"], T[tid]["expected"]
    l = t["file"]["loan"]
    assert n["emi"] == instalment(l["amount"], l["rate_pa"], l["tenure_months"])                      # the Key Facts Statement's own
    if e["recommendation"].startswith("sanction"):
        over = float(n["foir_pct"]) - n["foir_limit_pct"]
        assert float(n["ltv_pct"]) <= n["ltv_limit_pct"] and over <= 5
        assert (over > 0) == ("DB-HL-011" in e["deviations"])
        assert l["amount"] <= n.get("highest_with_foir_deviation", n["highest_amount"])
        assert not e["needed"]
        want = B.BCM if l["amount"] <= 3000000 else B.RCH if l["amount"] <= 15000000 else B.HOCC
        assert e["authority"] == (B.RCH if e["deviations"] and want == B.BCM else want)
    if e["file_result"] == "incomplete":
        assert e["needed"] and e["authority"] is None and e["recommendation"].startswith("none")
    if e["recommendation"] == "decline":
        assert float(n["ltv_pct"]) > n["ltv_limit_pct"] and all(set(r) == {"rule", "text", "can_correct", "how"} for r in e["decline_reasons"])

@pytest.mark.parametrize("tid", ["T03", "T09", "T10", "T11", "T13"])
def test_the_present_calculator_gives_the_same_highest_amount_before_rounding(tid):
    f = LoanFile.model_validate(T[tid]["file"])
    el = recommend(f, facts(f)).eligibility
    n = T[tid]["numbers"]
    assert el.step("nmi") == n["nmi"] and min(n["highest_amount"], f.loan.amount) in (int(el.eligible) // 1000 * 1000, f.loan.amount)

def test_t13_is_an_emi_that_rounds_down_today():
    l = T["T13"]["file"]["loan"]
    x = B.exact_emi(l["amount"], l["rate_pa"], l["tenure_months"])
    assert round(x) == math.floor(x) == T["T13"]["numbers"]["emi"] - 1

@pytest.mark.parametrize("tid", sorted(T))
def test_today_is_what_the_engine_says(tid):
    r = run(LoanFile.model_validate(T[tid]["file"]), SnapshotRules())
    assert (r.policy_version, r.status) == (T[tid]["today"]["policy_version"], T[tid]["today"]["status"])
