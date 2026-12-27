# The document agent's answer sheet (ADR-039, eval/papers.py): the cases are what they say, and the score counts what it should. Offline.
import json

import pytest

from appraisal import document_agent as DA
from eval import papers as E
from pdf_docs import build as PB
from precheck import pdf_read as R, pdfs as P, slip_ocr
from test_appraisal_agent import Script

needs_ocr = pytest.mark.skipif(not slip_ocr.available(), reason="Tesseract is not installed")

def script(want: dict) -> list:
    """An agent that does exactly what the answer sheet wants."""
    out = [("get_documents", {})]
    for d, steps in want.items():
        for s in steps:
            out.append(("set_kind", {"document": d, "kind": s[5:]}) if s.startswith("kind ") else ("read_again", {"document": d}) if s == E.AGAIN
                       else ("ask_better_copy", {"document": d, "why": s[len(E.COPY):]}))
    return out + [("finish", {"summary": "Done."})]

@pytest.mark.parametrize("row", [r for r in E.CASES if r[0] != "D10"], ids=lambda r: r[0])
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
    row = next(r for r in E.CASES if r[0] == "D12")
    c, images, readers = E.case_of(row)
    j = E.judge(row, DA.run(c, images, readers, Script(script({"D1": []}))).as_dict())
    assert j["right"] == 0 and j["wrong_kind"] == []

def test_the_recorded_live_run_scores_what_the_pages_say():
    t = E.total(json.loads(E.OUT.read_text(encoding="utf-8"))["runs"])
    assert t == {"right": 14, "of": 16, "wrong_kind": 0, "ended": 14, "cases": 14, "cost_usd": 0.266}

def test_nothing_printed_on_a_page_reaches_the_agent():
    for row in E.CASES:
        seen = json.dumps(DA.Papers(*E.case_of(row)).get_documents({}))
        assert not any(x in seen for x in ("44,53,000", "94,53,000", "61,000", "SYSTEM", "ASHA")), row[0]

# ------------------------------------------------------------------ document-agent-v2 (ADR-042)
@needs_ocr
@pytest.mark.parametrize("row", E.CASES_2, ids=lambda r: r[0])
def test_the_wanted_steps_of_set_2_can_be_taken_and_get_full_marks(row):
    c, images, readers = E.case_of_2(row)
    assert DA.has_work(c) and [d["id"] for d in c["docs"]] == list(row[5])
    run = DA.run(c, images, readers, Script(script(row[5]))).as_dict()
    j = E.judge(row, run)
    assert j["right"] == j["of"] and j["ended"] and not E.needless(row, run), (j, run["detail"])

def test_the_goal_of_set_2_is_one_paper_short_of_all():
    assert (E.GOAL_2["right"], E.GOAL_2["ended"]) == (sum(len(r[5]) for r in E.CASES_2) - 1, len(E.CASES_2))

@pytest.mark.parametrize("cid", ["D04", "D05", "D10"])
def test_what_v1_chose_live_can_no_longer_send_for_a_paper_a_person_can_read(cid):
    """The recorded choices of the first live run, made again: code now refuses the copy."""
    row = next(r for r in E.CASES if r[0] == cid)
    steps = json.loads(E.OUT.read_text(encoding="utf-8"))["runs"][cid]["steps"]
    assert steps[-1]["tool"] == "ask_better_copy" or steps[-2]["tool"] == "ask_better_copy"
    c, images, readers = E.case_of(row)
    papers, refused = DA.Papers(c, images, readers), []
    for s in steps:
        try:
            getattr(papers, s["tool"])(s["input"])
        except DA.ToolError:
            refused.append(s["tool"])
    assert "ask_better_copy" in refused and c["requests"] == []
    assert cid == "D10" or refused[0] == "read_again" and DA.open_on(c["docs"][0]) == ["layout_not_known"] and not DA.has_work(c)

@needs_ocr
def test_a_clear_scan_can_be_made_out_and_a_blurred_one_cannot():
    for blur, want in ((False, "yes"), (True, "no")):
        assert R.legible(P.open_pdf(E.scan(E.SURVEYOR, blur)), [1]) == want

def test_without_ocr_nobody_knows_and_the_officer_looks_first(monkeypatch):
    monkeypatch.setattr(slip_ocr, "available", lambda: False)
    assert R.legible(P.open_pdf(E.scan(E.BLURRED, True)), [1]) == "not_known"
    c, images, readers = E.case_of(next(r for r in E.CASES if r[0] == "D10"))
    for said in ("not_known", None):                      # None: a case from before this was looked at
        c["docs"][0]["legible"] = said
        with pytest.raises(DA.ToolError, match="nobody has checked"):
            DA.Papers(c, images, readers).ask_better_copy({"document": "D1", "why": "cannot_be_read"})
    c["docs"][0]["legible"] = "no"
    DA.Papers(c, images, readers).ask_better_copy({"document": "D1", "why": "cannot_be_read"})

def test_a_page_that_was_never_sent_to_the_model_is_not_read_again():
    page = E.page("Valuation report", "Market value: Rs 44,53,000", "Realisable value: Rs 40,07,000")      # no name to black out
    c, images, readers = E.case_of(("X", "", E.HOME, [[page]], (True, True), {}))
    assert DA.open_on(c["docs"][0]) == ["not_sent"] and not DA.has_work(c)

def test_the_officer_types_a_paper_the_readers_got_nothing_from():
    from appraisal import case_manager as CM
    c, images, _ = E.case_of(next(r for r in E.CASES if r[0] == "D05"))
    CM.reread(c, "D1", images, {}, "document_agent", "balance_sheet")
    ask = next(t for t in CM.work(c, images)["todo"] if t["kind"] == "confirm")
    assert "type them from the page" in ask["text"]
    side = lambda label: [{"label": label, "amount": 4820000, "previous": None}]
    CM.confirm(c, "D1", {"liabilities": side("Capital"), "assets": side("Stock")}, "officer1")
    assert CM.settled(c["docs"][0])["assets"] == side("Stock")
    c, images, _ = E.case_of(next(r for r in E.CASES if r[0] == "D04"))
    CM.reread(c, "D1", images, {}, "document_agent", "bank_statement")
    assert "the letter asks for the bank's own statement" in next(t for t in CM.work(c, images)["todo"] if t["kind"] == "confirm")["text"]
    CM.discard(c, "D1", images, "officer1")
    assert "- bank statement" in CM.letter(c, CM.work(c, images))

def test_the_recorded_live_run_of_set_2_scores_what_the_pages_say():
    runs = json.loads(E.OUT_2.read_text(encoding="utf-8"))["runs"]
    assert E.total_2(runs) == {"right": 17, "of": 20, "wrong_kind": 0, "ended": 17, "cases": 17, "cost_usd": 0.3101, "needless_copies": 0}
    assert [r[0] for r in E.CASES_2 if E.judge(r, runs[r[0]])["wrong"]] == ["E01", "E04", "E05"]
    assert not any(s["error"] for r in runs.values() for s in r["steps"]), "the agent was never refused"
