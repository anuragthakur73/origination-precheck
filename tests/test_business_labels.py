# The 30 labelled business cases (ADR-032) and the memo assistant's live evaluation script (ADR-033), with a scripted model.
import json

from appraisal import memo_agent as G
from eval import business_labels as L, memo_agent as E
from test_memo_agent import clean_env, script  # noqa: F401  (clean_env is a fixture used by every test here)

def test_both_agreement_figures_are_kept_and_the_page_is_current():
    rows, labels = L.score()
    assert len(rows) == 30 and sum(r["entered"] == r["rulebook"] for r in rows) == labels["first_result"]["agree"] == 27
    assert {r["case"] for r in rows if r["entered"] != r["adopted"]} == {"BB03", "BB04", "BB30"}
    assert all(r["adopted"] == r["rulebook"] for r in rows)
    page = L.render(rows, labels)
    assert L.RESULTS.read_text(encoding="utf-8") == page and "with the rulebook in view" in page and "1 year" in page and "27 of 30" in page

def scripted(cid):
    return script(G.synthetic_case(cid))

def test_the_live_evaluation_records_and_scores(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RECORDING", tmp_path / "eval.json")
    for cid in E.CASES:
        E.record([cid], make_client=lambda: scripted(cid))
    m = E.score(json.loads(E.RECORDING.read_text(encoding="utf-8")))
    assert (m["runs"], m["right"], m["wrong_outcome"]) == (13, 13, 0)
    assert m["heads_right"] == m["heads"] > 0 and m["asked"] == m["to_ask"] > 0 and "13 runs" in E.show(m)

def test_a_wrong_first_proposal_is_counted_even_when_the_officer_puts_it_right(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RECORDING", tmp_path / "eval.json")
    m = E.score(E.record(["M03"], make_client=lambda: script(G.synthetic_case("M03"), propose="capital")))
    assert m["heads_right"] < m["heads"]

def test_the_budget_stops_the_recording_before_the_next_run(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RECORDING", tmp_path / "eval.json")
    assert E.record(budget=0.0, make_client=lambda: None)["runs"] == {}

def test_the_first_live_run_scores_as_the_adr_says():
    m = E.score(json.loads(E.RECORDING.read_text(encoding="utf-8")), "memo-agent-v1")
    assert (m["runs"], m["right"], m["wrong_outcome"], m["heads_right"], m["heads"]) == (13, 13, 0, 4, 5)
