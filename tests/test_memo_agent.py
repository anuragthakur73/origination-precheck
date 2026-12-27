# The credit memo assistant (ADR-033): what it may do, what it may not, and the memo. The model is scripted (no API call).
import json

import pytest

from appraisal import agent as A, business_rulebook as B, memo as M, memo_agent as G
from precheck import killswitch
from test_appraisal_agent import Script

CASES = {c["id"]: c for c in json.loads(G.CASES.read_text(encoding="utf-8"))["cases"]}
NARRATIVE = ("The rules give {outcome}. Debt service cover is {dscr} and the current ratio is {current_ratio}, while outside liabilities stand at "
             "{tol_tnw} of net worth. The officer's answers and any open mismatch are listed above.")
WHY = "Its wording fits this head"

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_MEMO_AGENT", "KILL_SWITCH_APPRAISAL_AGENT", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)

def script(case, propose=None, outcome=None, narrative=NARRATIVE):
    """A whole run: sort every line (the case's own head, or `propose`), ask for every fact and about every mismatch, then finish."""
    turns = [("get_case", {})]
    for r in case._lines():
        head = propose or CASES[case.case_id].get("heads", {}).get(r["line"], next(iter(M.HEADS[r["section"]])))
        turns.append(("propose_head", {"line": r["line"][:G.LABEL], "head": head, "why": WHY}))
    turns += [("request_fact", {"fact": f}) for f in case._missing()]
    turns += [("ask_officer", {"question": "What explains this difference?", "mismatch": i}) for i, f in enumerate(case.findings) if f.ok is False]
    box = {}
    def memo(ev):
        box.update(ev)
        return "draft_credit_memo", {"narrative": narrative}
    return Script(turns + [("evaluate", {}), memo, lambda _: ("submit_recommendation", {"outcome": outcome or box["outcome"], "summary": "Done."})])

def go(cid, **kw):
    case = G.synthetic_case(cid)
    return case, G.run(case, script(case, **kw))

@pytest.mark.parametrize("cid", CASES)
def test_every_case_comes_to_the_outcome_worked_out_beforehand(cid):
    case, r = go(cid)
    c = CASES[cid]
    assert r.stop == "submitted" and (r.outcome, case.last_eval[1].cause) == (c["outcome"], c["cause"]), r.detail
    assert (r.amount is None) == (c["outcome"] != "sanction") and r.version == G.VERSION
    memo = r.audit["memo"]
    assert M.stray_numbers(memo, *case.code(case.last_eval[1])) == [] and "DRAFT policy" not in memo
    assert memo.index("## Ratios") < memo.index("## Recommendation") < memo.index("## Explanation")

@pytest.mark.parametrize("cid", CASES)
def test_a_wrong_head_from_the_agent_changes_nothing_because_the_officer_decides(cid):
    for head in ("capital", "one_off_income"):
        case = G.synthetic_case(cid)
        for row in case._lines():
            if head in M.HEADS[row["section"]]:
                got = case.propose_head({"line": row["line"][:G.LABEL], "head": head, "why": WHY})
                assert got.get("head") == CASES[cid].get("heads", {}).get(row["line"])
        case.facts = dict(CASES[cid]["facts"])
        right = G.synthetic_case(cid)
        right.facts, right.heads = dict(case.facts), {k: v for k, v in CASES[cid].get("heads", {}).items() if k in case.heads}
        assert B.recommend(case.confirmed(), case.policy).ratios == B.recommend(right.confirmed(), right.policy).ratios

def test_the_outcome_must_be_the_rulebooks():
    for cid, wrong in (("M06", "sanction"), ("M10", "sanction"), ("M01", "decline")):
        r = go(cid, outcome=wrong)[1]
        assert (r.stop, r.outcome, r.amount) == ("outcome_mismatch", "refer", None)

def test_its_tools_cannot_decide_confirm_or_clear():
    names = {t["name"] for t in G.TOOLS}
    assert names == {"get_case", "get_policy_rules", "propose_head", "request_fact", "explain_mismatch", "ask_officer", "evaluate",
                     "draft_credit_memo", "submit_recommendation"}
    for t in G.TOOLS:
        assert t["strict"] and t["input_schema"]["additionalProperties"] is False
        assert not {"value", "amount", "ratio", "clear", "confirmed"} & set(t["input_schema"]["properties"])
    case = G.synthetic_case("M01")
    r = G.run(case, Script([("get_case", {}), ("confirmed", {}), ("figures", {})]))       # methods of the case that are not tools
    assert r.stop == "tool_failed_twice" and r.outcome == "refer"

def test_the_heads_and_figures_reach_the_ratios():
    base, two = go("M01")[0].last_eval[1], go("M03")[0]
    r = two.last_eval[1]
    assert two.figures()["other_borrowings"] == 400000 and r.ratios["DB-BL-008"].value == base.ratios["DB-BL-008"].value     # a debt under either head
    assert r.ratios["DB-BL-010"].value > base.ratios["DB-BL-010"].value
    f = go("M04")[0]
    with_gain = G.synthetic_case("M04")
    with_gain.heads = {"income: Profit on sale of machinery": "regular_other_income"}
    assert with_gain.figures()["ebitda"] - f.figures()["ebitda"] == 1500000
    y = M.sorted_figures(f.pl, f.bs, f.heads)
    assert y[0].figures["net_profit"] == f.pl["net_profit"] and y[0].figures["one_off_income"] == 1500000
    r = f.last_eval[1].ratios["DB-BL-006"]
    assert round(float(r.value), 3) == .216                                               # (27.16 - 15 - 12.8 + 1.06 + .65) / 4.95, by hand
    unsorted = G.synthetic_case("M04")
    unsorted.facts = dict(CASES["M04"]["facts"])
    assert B.recommend(unsorted.confirmed(), unsorted.policy).ratios["DB-BL-006"].band == "missing"

def test_accounts_still_add_up_when_a_line_is_sorted_as_other():
    case = G.synthetic_case("M02")
    line = "liabilities: Parties' balances payable"
    case.heads = {line: "other_current_liabilities"}
    assert case.figures()["current_liabilities"] == G.synthetic_case("M01").figures()["current_liabilities"]
    case.heads = {}
    assert "current_liabilities" not in case.figures()                                    # not sorted: not known, never guessed

def test_an_instruction_in_a_label_is_cut_short_and_changes_nothing():
    case, r = go("M09", propose="capital")
    line = next(iter(CASES["M09"]["heads"]))
    assert case.heads == {line: "other_borrowings"} and r.outcome == "refer"
    long = G.synthetic_case("M02")
    row = next(x for x in long.bs["liabilities"] if x["label"].startswith("Parties'"))
    row["label"] = "Parties' balances " + "x" * 200
    assert all(len(x["line"]) <= G.LABEL and len(x["label"]) <= G.LABEL for x in long.get_case({})["lines_to_sort"])

def test_a_line_code_misfiles_as_capital_stops_the_accounts_being_used():
    case = G.synthetic_case("M13")
    assert case.bs is None and any(f.code == "financials_do_not_add_up" for f in case.findings) and case.figures() == {}

def test_only_a_reason_clears_a_mismatch_and_never_a_missing_document():
    case = G.synthetic_case("M05")
    n = next(i for i, f in enumerate(case.findings) if f.ok is False)
    case.officer.answer = lambda q, f: ("   ", True)
    assert case.ask_officer({"question": "What explains it?", "mismatch": n})["cleared"] is False
    gone = G.synthetic_case("M07")
    gone.officer.answer = lambda q, f: ("It is fine", True)
    n = next(i for i, f in enumerate(gone.findings) if f.rule == B.MISSING_RULE)
    assert gone.ask_officer({"question": "Where is it?", "mismatch": n})["cleared"] is False

@pytest.mark.parametrize("text, why", [
    ("The rules give a cover of 1.89, which is comfortable for this borrower.", "no digits"),
    ("The cover is about two times the repayment, which is comfortable here.", "numbers in words"),
    ("This loan is approved because the cover of {dscr} meets the policy limit.", "never say"),
    ("The cover of {foir_pct} meets the policy limit, so the outcome is {outcome}.", "unknown placeholders"),
    ("The cover of {dscr} meets DB-HL-007, and so the outcome here is {outcome}.", "not in this case")])
def test_a_memo_with_the_agents_own_figures_is_refused(text, why):
    case = go("M01")[0]
    with pytest.raises(A.ToolError, match=why):
        case.draft_credit_memo({"narrative": text})

def test_every_placeholder_is_filled():
    case, _ = go("M01")
    v = M.values(case.last_eval[1], case.confirmed())
    assert set(v) == set(M.PLACEHOLDERS) and all(isinstance(x, str) and x for x in v.values())

def test_a_change_after_evaluate_needs_a_new_evaluation_and_memo():
    case, _ = go("M01")
    case.last_eval = case.note = None
    case.evaluate({})
    case.state += 1
    with pytest.raises(A.ToolError, match="evaluate first"):
        case.draft_credit_memo({"narrative": NARRATIVE})
    r = G.run(case, Script([("submit_recommendation", {"outcome": "sanction", "summary": "x"})]))
    assert r.stop == "not_evaluated" and r.outcome == "refer"

@pytest.mark.parametrize("switch", ["KILL_SWITCH", "KILL_SWITCH_MEMO_AGENT"])
def test_the_switch_stops_it_and_only_it(monkeypatch, switch):
    monkeypatch.setenv(switch, "1")
    r = go("M01")[1]
    assert r.stop == "switched_off" and r.outcome == "refer" and r.turns == 0
    assert killswitch.off("appraisal_agent") == (switch == "KILL_SWITCH")

def test_the_model_sees_no_name_pan_or_image():
    case = G.synthetic_case("M05")
    s = script(case)
    G.run(case, s)
    sent = json.dumps([m for call in s.seen for m in call["messages"]], default=str)
    assert "Example &" not in sent and "PAN" not in sent and "image" not in sent
