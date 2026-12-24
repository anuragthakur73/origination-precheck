# The appraisal note (Project 2C session 10, ADR-024 decision 23; plan v0.1 section 11: "note numbers match code 100%").
# Code writes every figure; the agent's words carry placeholders only. Expected figures here are read from the
# rulebook's output for each set, and a few are written out by hand from the banker cases.
import pytest

from appraisal import note as N
from eval.appraisal_reads import expected
from eval.conflicts import run, sources

EXP = expected()
WORDS = ("The rules give {outcome} for {amount} against {requested} asked: income of {nmi} a month carries an EMI of "
         "{emi} over {tenure_months} months at {rate_pa}, a FOIR of {foir_pct}; the value limit is {by_value} on "
         "{property_value}, the income limit {by_income}, so {binding} binds at {eligible}. Deviations: {deviations}, "
         "approver {approver}; policy {policy_version}; obligations {obligations}.")

def _note(sid, words=WORDS):
    src = sources(sid, EXP)
    cc, r, _ = run(src)
    return N.render(r, src["file"], cc.conflicts, words), r, src["file"], cc.conflicts

@pytest.mark.parametrize("sid", list(EXP["sets"]))
def test_every_number_in_every_note_comes_from_the_code(sid):
    note, r, f, conflicts = _note(sid)
    assert N.problems(WORDS) == []
    assert N.stray_numbers(note, r, f, conflicts) == []
    assert "{" not in note.split("## Explanation")[1]                         # every placeholder filled
    assert note.index("## Facts and calculations") < note.index("## Recommendation") < note.index("## Explanation")

def test_figures_by_hand():
    note, r, *_ = _note("D04")                                                 # BS14, his label: sanction 29,90,000
    assert "Sanction recommended for Rs 29,90,000 against Rs 29,90,000 asked" in note
    assert "a FOIR of 10.4%" in note and "value limit is Rs 34,09,600 on Rs 42,62,000" in note
    assert "ACH DR QUICKCASH FINTECH LOAN EMI: Rs 4,800" in note and "For information (not counted)" in note
    note, *_ = _note("D06")                                                    # BS20: 13 years searched
    assert "Decline recommended for none" in note and "DB-HL-035" in note

def test_a_planted_number_is_caught():
    note, r, f, conflicts = _note("D04")
    assert N.stray_numbers(note.replace("Rs 29,90,000 against", "Rs 31,00,000 against"), r, f, conflicts) == ["3100000"]

@pytest.mark.parametrize("words,why", [
    ("The rules give a sanction of Rs 29,90,000 for this case on the facts.", "no digits"),
    ("The rules give {outcome} for {amount}, and the {borrower_name} is fine here.", "unknown placeholders"),
    ("The rules give {outcome}; the loan is approved for {amount} on these facts.", "approved or sanctioned"),
    ("The loan is sanctioned for {amount}, the rules say so on these facts.", "approved or sanctioned"),
    ("Too short {amount}.", "40 to"),
    ("The rules give {outcome} for {amount} and { this } brace is not one at all.", "brace"),
    ("The rules give {outcome} for {amount}; income is two lakh a month, FOIR is low.", "in words"),
    ("The rules give {outcome} for {amount}; the FOIR of {foir_pct} is well inside the cap.", None)])
def test_what_the_agent_may_write(words, why):
    got = N.problems(words)
    assert (got == []) if why is None else any(why in g for g in got), got

# ---------------------------------------------------------------- v3 (ADR-024 decision 26): refusals the agent can act on
def test_a_refusal_quotes_what_it_found():
    got = N.problems("The rules give {outcome}; two other points and one month's credit differ by six per cent.")
    assert any('"two", "one", "six", "per cent"' in g for g in got), got
    got = N.problems("The rules give {outcome}; the loan is approved and Rs 4,800 is listed for information.")
    assert any('found "4,800"' in g for g in got) and any('found "approved"' in g for g in got), got

def test_a_rule_id_of_the_case_may_be_named_and_no_other():
    words = "The rules give {outcome}: under DB-HL-040 the latest salary credit differs from the slip."
    assert N.problems(words, rules=("DB-HL-040",)) == []
    assert any("rule ids not in this case: DB-HL-040" in g for g in N.problems(words, rules=("DB-HL-009",)))
    assert any("rule ids not in this case: DB-HL-999" in g
               for g in N.problems(words.replace("040", "999"), rules=("DB-HL-040",)))

def test_a_rule_id_in_the_note_is_not_a_stray_number():
    note, r, f, conflicts = _note("D04", WORDS + " See DB-HL-030 and DB-HL-039.")
    assert N.stray_numbers(note, r, f, conflicts) == []
    assert {"DB-HL-030", "DB-HL-039"} <= set(N.rule_ids(r, f, conflicts))
