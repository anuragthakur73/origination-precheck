# The Appraisal desk page (ADR-028): it holds the engine's results and nothing of its own.
import json
from appraisal.agent import synthetic_case
from appraisal.rulebook import recommend
from desk import build as B

D = B.data()
BY = {c["id"]: c for c in D["cases"]}

def test_every_case_shows_the_rulebooks_answer():
    for s in B.SETS:
        case = synthetic_case(s, readers={})
        case.confirmed = {d.doc_id: case.officer.truth[d.kind] for d in case.docs.values()}
        r = recommend(case.file, case.facts()[0], case.rules)
        assert (BY[s]["state"]["outcome"], BY[s]["state"]["amount"]) == (r.outcome, r.amount), s

def test_what_would_change_the_answer():
    got = {s: (c["state"]["outcome"], c["what_if"]["state"]["outcome"], c["what_if"]["state"]["amount"])
           for s, c in BY.items() if c["what_if"]}
    assert got == {"D01": ("refer", "sanction", 2340000), "D03": ("refer", "sanction", 4260000),
                   "D06": ("decline", "sanction", 2380000)}

def test_twins_differ_in_nothing_that_decides():
    assert BY["BS13-X"]["state"] == BY["BS13-Y"]["state"]

def test_explanations_of_the_old_income_rule_are_not_shown():
    for c in D["cases"]:
        assert (c["words"] is None) == c["who"].startswith("Self-employed")
        assert "{" not in (c["words"] or "")

def test_no_applicant_name_is_in_the_data():
    text = json.dumps(D, ensure_ascii=False)
    for s in B.SETS:
        assert synthetic_case(s, readers={}).officer.truth["legal_report"]["applicant_name"] not in text

def test_page_builds_with_its_pictures(tmp_path):
    assert B.main([str(tmp_path)]) == 0
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "/*DATA*/" not in page and all((tmp_path / d["img"]).exists() for c in D["cases"] for d in c["docs"])
