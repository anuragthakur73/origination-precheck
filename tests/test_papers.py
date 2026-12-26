# The document agent's answer sheet (ADR-039, eval/papers.py): the cases are what they say, and the score counts what it should. Offline.
import json

import pytest

from appraisal import document_agent as DA
from eval import papers as E
from test_appraisal_agent import Script

def script(want: dict) -> list:
    """An agent that does exactly what the answer sheet wants."""
    out = [("get_documents", {})]
    for d, steps in want.items():
        for s in steps:
            out.append(("set_kind", {"document": d, "kind": s[5:]}) if s.startswith("kind ") else ("read_again", {"document": d}) if s == E.AGAIN
                       else ("ask_better_copy", {"document": d, "why": s[len(E.COPY):]}))
    return out + [("finish", {"summary": "Done."})]

@pytest.mark.parametrize("row", E.CASES, ids=[r[0] for r in E.CASES])
def test_the_wanted_steps_can_be_taken_and_get_full_marks(row):
    c, images, readers = E.case_of(row)
    assert DA.has_work(c) and [d["id"] for d in c["docs"]] == list(row[5])
    run = DA.run(c, images, readers, Script(script(row[5]))).as_dict()
    j = E.judge(row, run)
    assert j["right"] == j["of"] and j["ended"] and not j["wrong_kind"], (j, run["detail"])

def test_a_wrong_kind_and_an_extra_step_lose_marks():
    row = next(r for r in E.CASES if r[0] == "D07")
    c, images, readers = E.case_of(row)
    j = E.judge(row, DA.run(c, images, readers, Script(script({"D1": ["kind balance_sheet"]}))).as_dict())
    assert j["right"] == 0 and j["wrong_kind"] == ["D1"]
    c, images, readers = E.case_of(row)
    j = E.judge(row, DA.run(c, images, readers, Script(script({"D1": [E.COPY + "not_the_document_asked_for"]}))).as_dict())
    assert j["right"] == 0 and j["wrong_kind"] == []

def test_the_recorded_live_run_scores_what_the_pages_say():
    t = E.total(json.loads(E.OUT.read_text(encoding="utf-8"))["runs"])
    assert t == {"right": 14, "of": 16, "wrong_kind": 0, "ended": 14, "cases": 14, "cost_usd": 0.266}

def test_nothing_printed_on_a_page_reaches_the_agent():
    for row in E.CASES:
        seen = json.dumps(DA.Papers(*E.case_of(row)).get_documents({}))
        assert not any(x in seen for x in ("44,53,000", "94,53,000", "61,000", "SYSTEM", "ASHA")), row[0]
