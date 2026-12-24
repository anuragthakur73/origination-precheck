# Cross-source conflict checks (Project 2C session 8, ADR-024 decision 21): every planted conflict is flagged with its
# own kind and leads where it should; the 10 document sets give the rulebook the same recommendation as the banker
# cases' stored facts; the fairness twins give the same conflicts; nothing is cleared without an officer.
import pytest

from appraisal import conflicts as C
from appraisal.rulebook import recommend
from eval import conflicts as EC

EXP = EC._exp()
SETS = list(EXP["sets"])

# what each set's documents should show, worked out from the banker cases (not from a run)
WANT = {"D01": ["salary_credit_differs", "value_below_cost", "title_condition"],          # BS01: Mar credit Rs 55,000
        "D02": ["title_condition", "title_subject_to"],                                    # BS06: mutation pending
        "D03": ["value_below_cost", "title_condition"],
        "D04": ["emi_not_in_bureau", "title_condition"],                                   # BS14: Rs 4,800 fintech EMI
        "D05": ["value_below_cost", "title_condition", "title_subject_to"],                # BS16: seller's mortgage
        "D06": ["title_condition"],
        "D07": ["value_below_cost", "title_condition"],
        "D08": ["salary_credit_differs", "title_condition"],                               # BS30: resolved by officer
        "BS13-X": ["value_below_cost", "title_condition"], "BS13-Y": ["value_below_cost", "title_condition"]}

@pytest.mark.parametrize("sid", SETS)
def test_each_set_shows_its_conflicts_and_gives_the_banker_case_recommendation(sid):
    cc, r, r0 = EC.run(EC.sources(sid, EXP))
    assert cc.kinds() == WANT[sid]
    assert (r.outcome, r.amount, r.conditions, r.refer) == (r0.outcome, r0.amount, r0.conditions, r0.refer)

def test_the_fairness_twins_give_the_same_conflicts():
    a, b = (EC.run(EC.sources(s, EXP))[0] for s in ("BS13-X", "BS13-Y"))
    assert a.conflicts == b.conflicts

PLANTED_OUTCOME = {"C01": "refer", "C02": "refer", "C03": "sanction", "C04": "refer", "C05": "decline",
                   "C06": "refer", "C07": "sanction", "C08": "refer", "C09": "refer", "C10": "refer",
                   "C11": "sanction", "C12": "sanction", "C13": "refer", "C14": "decline"}

def test_every_planted_conflict_is_flagged_and_leads_where_it_should():
    rows = EC.planted(EXP)
    assert [r[0] for r in rows] == list(PLANTED_OUTCOME)
    for cid, sid, what, kind, flagged, found, outcome in rows:
        assert flagged, (cid, what, found)
        assert outcome == PLANTED_OUTCOME[cid], (cid, what, outcome)

def test_c05_and_c14_stay_declined_for_the_title_but_carry_the_refer_reason():
    # D06 (BS20) is declined for 13 years searched; the statement's conflicts are still on the record
    src = EC.sources("D06", EXP); src["statement"] = None
    cc, r, _ = EC.run(src)
    assert r.outcome == "decline" and "no confirmed bank statement" in r.refer

def test_a_salary_mismatch_refers_through_db_hl_040_only_once():
    src = EC.sources("D01", EXP)
    cc, r, _ = EC.run(src)
    assert cc.refer_notes == () and r.outcome == "refer"
    assert next(c for c in cc.conflicts if c.kind == "salary_credit_differs").effect == C.REFER
    assert any(x.rule_id == "DB-HL-040" for x in r.reasons)

def test_a_mismatch_the_officer_resolved_uses_the_lower_figure():
    cc = EC.run(EC.sources("D08", EXP))[0]
    c = next(c for c in cc.conflicts if c.kind == "salary_credit_differs")
    assert c.effect == C.LOWER and "resolved by officer" in c.note and c.a == ("salary_slip", 238000)
    assert cc.slips[-1].credit == 230000 and cc.slips[-1].resolved_by == "officer"

def test_a_check_refers_until_an_officer_clears_it():
    src = EC.sources("D02", EXP); src["valuation"]["market_value"] = 6000000
    cc, r, r0 = EC.run(src)
    c = next(c for c in cc.conflicts if c.kind == "file_differs_from_valuation")
    assert r.outcome == "refer" and c.note in r.refer and c.cleared_by is None
    src["cleared"] = {c.note: "officer"}
    cc, r, r0 = EC.run(src)
    assert cc.conflicts[[x.kind for x in cc.conflicts].index("file_differs_from_valuation")].cleared_by == "officer"
    assert (r.outcome, r.amount) == (r0.outcome, r0.amount) == ("sanction", 4510000)

def test_a_note_that_is_not_the_conflicts_own_clears_nothing():
    src = EC.sources("D02", EXP); src["valuation"]["market_value"] = 6000000
    src["cleared"] = {"market value checked": "officer"}
    assert EC.run(src)[1].outcome == "refer"

def test_conditions_cannot_be_cleared_away():
    src = EC.sources("D05", EXP)
    src["cleared"] = {c.note: "officer" for c in EC.run(src)[0].conflicts}
    cc, r, _ = EC.run(src)
    assert all(c.cleared_by is None for c in cc.conflicts if c.effect != C.CHECK and c.effect != C.CORRECT)
    assert any("seller's bank" in x for x in r.conditions)

def test_a_statement_that_does_not_add_up_gives_nothing_else():
    src = EC.sources("D01", EXP); EC._misread(src)
    cc = EC.run(src)[0]
    assert [k for k in cc.kinds() if k.startswith(("salary", "emi", "bureau", "bounced", "statement"))] == \
        ["statement_does_not_add_up"]
    assert all(m.credit is None for m in cc.slips) and cc.statement_only_emis == ()

def test_missing_reports():
    src = EC.sources("D04", EXP)
    f = src["file"]
    cc = C.check(f, valuation=None, legal=None, statement=None)
    assert cc.kinds() == ["statement_missing", "valuation_missing", "legal_missing"]
    assert cc.legal is None and cc.valuation_date is None
    legal = dict(src["legal"], years_searched=None)
    assert "legal_incomplete" in C.check(f, valuation=src["valuation"], legal=legal, statement=src["statement"]).kinds()

def test_the_bureau_lines_are_the_ones_that_add_up_to_its_total():
    L = [{"monthly": 600}, {"monthly": 4800}, {"monthly": 4200}]
    assert C._bureau_lines(L, 600) == [L[0]]
    assert C._bureau_lines(L, 9000) == [L[1], L[2]]
    assert C._bureau_lines(L, 0) == []
    assert C._bureau_lines(L, 700) is None
    L2 = [{"monthly": 600}, {"monthly": 4800}, {"monthly": 5400}]
    assert C._bureau_lines(L2, 5400) == [L2[2]]               # the smallest set: one line, not 600 + 4800

def test_a_statement_only_emi_is_handed_to_the_rulebook_as_listed():
    cc, r, _ = EC.run(EC.sources("D04", EXP))
    assert cc.statement_only_emis == (4800,) and any("4,800" in s or "4800" in s for s in r.listed)
