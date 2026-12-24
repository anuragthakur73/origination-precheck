# Project 2C session 1 (ADR-024): the reason codes against home-loan policy v1.2 as saved from 1A. Expected outcomes
# and deviability are written here from Anurag's 22 Dec 2026 answers, not read from the code under test.
import json, pathlib
import pytest
from appraisal import reasons as R

SNAP = json.loads((pathlib.Path(__file__).resolve().parent.parent / "rules_snapshot" / "home_loan_1.2.0.json")
                  .read_text(encoding="utf-8"))
RULES = {r["rule_id"]: r for r in SNAP["rules"]}

def test_snapshot_is_v1_2_from_april():
    assert (SNAP["product"], SNAP["version"], SNAP["status"]) == ("home_loan", "1.2.0", "approved")
    assert SNAP["effective_from"] == "2027-04-01" and SNAP["effective_to"] is None
    assert len(RULES) == 41

def test_one_code_per_appraisal_rule():
    appraisal = sorted(rid for rid, r in RULES.items() if r["section"] == "appraisal")
    assert appraisal == [f"DB-HL-0{n}" for n in range(35, 42)]
    assert sorted(R.BY_RULE) == appraisal and len(R.BY_CODE) == len(R.CODES) == 7

def test_outcomes_as_decided():
    want = {"DB-HL-035": "decline", "DB-HL-036": "refer", "DB-HL-037": "decline", "DB-HL-038": "decline",
            "DB-HL-039": "information", "DB-HL-040": "refer", "DB-HL-041": "information"}
    assert {rid: c.outcome for rid, c in R.BY_RULE.items()} == want
    assert all(c.outcome in R.OUTCOMES for c in R.CODES)

def test_deviability_matches_db_hl_030():
    p = RULES["DB-HL-030"]["params"]
    assert {"DB-HL-035", "DB-HL-037", "DB-HL-038"} <= set(p["prohibited_rule_ids"])
    assert p["allowed"]["valuation_age_months"] == 12 == RULES["DB-HL-036"]["params"]["deviation_max_age_months"]
    assert [c.rule_id for c in R.CODES if c.deviable] == ["DB-HL-036"]
    for c in R.CODES:
        if c.rule_id in p["prohibited_rule_ids"]:
            assert not c.deviable, c.rule_id

def test_letter_lines_match_the_rules():
    assert R.BY_RULE["DB-HL-039"].letter is None                   # not counted, so nothing to tell the customer
    assert "6 months" in R.BY_RULE["DB-HL-036"].letter and RULES["DB-HL-036"]["params"]["max_age_months"] == 6
    assert "30 or more days" in R.BY_RULE["DB-HL-037"].letter and RULES["DB-HL-037"]["params"]["max_dpd"] == 29
    assert "12 months" in R.BY_RULE["DB-HL-037"].letter and RULES["DB-HL-037"]["params"]["lookback_months"] == 12
    assert "36 months" in R.BY_RULE["DB-HL-038"].letter and RULES["DB-HL-038"]["params"]["lookback_months"] == 36
    p41 = RULES["DB-HL-041"]["params"]
    assert "last three returns" in R.BY_RULE["DB-HL-041"].letter and p41["variation_itr_years"] == 3
    assert "more than 30%" in R.BY_RULE["DB-HL-041"].letter and p41["yoy_variation_pct"] == 30
    assert "clear, marketable and free from encumbrance" in R.BY_RULE["DB-HL-035"].letter
    for c in R.CODES:                                              # no letter names a rule id or code
        assert c.letter is None or ("DB-HL" not in c.letter and c.code not in c.letter)

def test_reason_record():
    ok = R.Reason("DPD_30_12M", "DB-HL-037", "1.2.0", "2027-04-01", observed=45, limit=29,
                  source_document="bureau:0", source_field="accounts[1].dpd_max_12m", confirmed_by="anurag")
    assert ok.limit == RULES["DB-HL-037"]["params"]["max_dpd"]
    with pytest.raises(ValueError):
        R.Reason("DPD_30_12M", "DB-HL-038", "1.2.0", "2027-04-01", 1, 0, "bureau:0", "x", "anurag")
    with pytest.raises(ValueError):
        R.Reason("TITLE_NOT_CLEAR", "DB-HL-035", "1.2.0", "2027-04-01", "not clear", "clear", "D4", "opinion", "")
