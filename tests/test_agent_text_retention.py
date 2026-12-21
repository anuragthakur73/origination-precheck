# The agent's free text goes with the notes (retention rule f, 21 Dec 2026; ADR-016, ADR-020). Its suggestions' text and
# reasons, the officer's notes on them, its run summaries and the model's stated reasons in the call log are free text that
# may repeat what a document or a note said; they are cleared 30 days after the application is closed. What was suggested,
# who decided it and when, each run's stop and steps, and each call's route and status are kept.
import datetime, json, pathlib
import pytest
from precheck import application as A, retention
from precheck.api import Images

ROOT = pathlib.Path(__file__).resolve().parent.parent
F01 = json.loads((ROOT / "golden" / "F01.json").read_text(encoding="utf-8"))["file"]
T0 = datetime.datetime(2027, 1, 15, 10, 0, tzinfo=datetime.timezone.utc)
DAY = datetime.timedelta(days=1)
AGENT = "agent-completeness-v1"
SECRET = "Qzxvbn Traders said the slip for March is late"          # made-up text nobody else would write

def closed_with_agent_text(note: str | None = "Asked the customer, " + SECRET) -> A.Application:
    a = A.create("home_loan", T0.date(), at=T0)
    a = A.move(a, "documents_pending", at=T0)
    a = A.update_file(a, json.loads(json.dumps(F01)) | {"file_id": a.application_id}, at=T0)
    a = A.suggest(a, "pending_item", "A salary slip for March 2026 is missing", "Seen in the slips: " + SECRET,
                  by=AGENT, at=T0, item="income:0:missing_month")
    a = A.suggest(a, "pending_item", "Form 16 for the last year is missing", "No Form 16 among the documents",
                  by=AGENT, at=T0, item="income:0:form16")
    a = A.decide_suggestion(a, "S1", "accepted", at=T0, note=note)
    a = A.record_run(a, "R-0123456789", "finished", 7, "Two items: " + SECRET, by=AGENT, at=T0)
    return A.close(a, "withdrawn", "customer changed plans", at=T0 + DAY)

def store_with(a, path=":memory:", reasons=("Reading the file: " + SECRET, None)):
    s = A.Store(path)
    s.save(a, 0)
    run = s.run_start(a.application_id, AGENT, "m", a.version, at=T0)["run"]
    for i, r in enumerate(reasons):
        s.call_log(AGENT, run, i, "GET", f"/applications/{a.application_id}", 200, r, at=T0)
    s.call_log(AGENT, None, None, "POST", f"/applications/{a.application_id}/suggestions", 403, "Refused: " + SECRET, at=T0)
    s.call_log(AGENT, None, None, "GET", "/applications/A-ffffffff", 404, "another application's reason", at=T0)
    return s

def test_due_with_the_notes_on_day_30_not_day_29():
    a = closed_with_agent_text()
    assert A.has_agent_text(a)
    closed = a.closed_at.date()
    assert retention.plan(a, closed + 29 * DAY) == []
    assert retention.plan(a, closed + 30 * DAY) == ["clear_agent_text"]

def test_cleared_text_kept_facts():
    a = closed_with_agent_text()
    b = A.clear_agent_text(a, at=T0 + 31 * DAY)
    assert not A.has_agent_text(b) and SECRET not in b.model_dump_json()
    for old, new in zip(a.suggestions, b.suggestions):
        assert (new.text, new.reason) == (A.NOTES_CLEARED, A.NOTES_CLEARED)
        assert new.model_dump(exclude={"text", "reason", "note"}) == old.model_dump(exclude={"text", "reason", "note"})
    assert b.suggestions[0].note == A.NOTES_CLEARED and b.suggestions[1].note is None
    run = next(e for e in b.events if e.kind == "agent_run")
    assert run.detail == {"run": "R-0123456789", "stop": "finished", "steps": 7, "summary": A.NOTES_CLEARED}
    assert [e.kind for e in b.events[:-1]] == [e.kind for e in a.events]          # no event dropped
    e = b.events[-1]
    assert (e.kind, e.by) == ("agent_text_cleared", "system") and e.detail["suggestions"] == 2
    with pytest.raises(A.Refused, match="no agent text"):
        A.clear_agent_text(b)

def test_open_application_is_refused_and_left_alone():
    a = A.create("home_loan", T0.date(), at=T0)
    a = A.move(a, "documents_pending", at=T0)
    a = A.update_file(a, json.loads(json.dumps(F01)) | {"file_id": a.application_id}, at=T0)
    a = A.suggest(a, "pending_item", "Form 16 for the last year is missing", "No Form 16 among the documents",
                  by=AGENT, at=T0, item="income:0:form16")
    with pytest.raises(A.Refused, match="closed"):
        A.clear_agent_text(a)
    assert retention.plan(a, T0.date() + 89 * DAY) == []

def test_the_job_clears_record_and_call_reasons_once():
    a = closed_with_agent_text()
    s = store_with(a)
    day30 = (T0 + DAY).date() + 30 * DAY
    assert retention.run(s, Images(), day30)[0]["steps"] == ["clear_agent_text"]
    b = s.get(a.application_id)
    assert not A.has_agent_text(b) and b.version == 2
    calls = s.calls()
    mine = [c for c in calls if c["path"].startswith(f"/applications/{a.application_id}")]
    assert [c["reason"] for c in mine] == [A.NOTES_CLEARED, None, A.NOTES_CLEARED]
    assert [(c["method"], c["status"], c["step"]) for c in mine] == [("GET", 200, 0), ("GET", 200, 1), ("POST", 403, None)]
    assert [c["reason"] for c in calls if c["path"] == "/applications/A-ffffffff"] == ["another application's reason"]
    assert retention.run(s, Images(), day30 + DAY) == []                       # nothing left: safe to run again
    s.close()

def test_call_reasons_alone_are_cleared_without_a_new_version():
    """A file whose record text is already gone but whose calls still hold reasons (a save that failed after the record
    changed, say): the job clears the log and leaves the record's version alone."""
    a = A.clear_agent_text(closed_with_agent_text(), at=T0 + 2 * DAY)
    s = store_with(a)
    day30 = (T0 + DAY).date() + 30 * DAY
    assert retention.run(s, Images(), day30)[0]["steps"] == ["clear_agent_text"]
    assert s.get(a.application_id).version == 1
    assert not s.has_call_reasons(a.application_id)
    s.close()

def test_the_text_is_gone_from_the_database_file(tmp_path):
    db = tmp_path / "applications.sqlite"
    s = store_with(closed_with_agent_text(), path=str(db))
    assert b"Qzxvbn" in db.read_bytes()
    retention.run(s, Images(), (T0 + DAY).date() + 30 * DAY)
    s.close()
    assert b"Qzxvbn" not in db.read_bytes()
