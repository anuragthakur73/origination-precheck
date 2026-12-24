# Appraisal copilot banker set v1 (Project 2C session 4, ADR-024 decision 16): Anurag's 30 labels, written before any
# run, stay as written; every disagreement has a named reason; RESULTS.md is current. Not a gate on agreement.
import json

from eval import appraisal_banker as AB

def test_thirty_cases_thirty_labels_and_the_labels_were_written_before_any_run():
    cases = AB.load_cases()
    labels = json.loads((AB.DIR / "labels.json").read_text(encoding="utf-8"))
    assert [c for c, _, _ in cases] == [f"BS{i:02d}" for i in range(1, 31)] == sorted(labels["labels"])
    assert labels["written_before_any_run"] is True
    assert {l["decision"] for l in labels["labels"].values()} <= set(AB.NAMES)
    # the slips found after the first result (BS09, BS15) are named in explained.json, never folded into the labels
    assert labels["labels"]["BS09"]["decision"] == labels["labels"]["BS15"]["decision"] == "sanction_with_deviation"
    assert labels["labels"]["BS11"]["as_first_entered"]["decision"] == "refer"

def test_every_disagreement_has_a_named_reason_and_the_first_result_is_kept():
    rows, explained = AB.score()
    assert explained["first_result"]["decision_agreement"] == "22 of 30"
    assert all(r["explained"] for r in rows if not r["agree"])
    assert all(r["amount_agree"] for r in rows)

def test_results_md_is_current():
    assert AB.RESULTS.read_text(encoding="utf-8") == AB.render(*AB.score()), "run: python -m eval.appraisal_banker --write"

def test_the_script_never_fails_a_build(capsys):
    assert AB.main([]) == 0 and "Decision agreement" in capsys.readouterr().out
