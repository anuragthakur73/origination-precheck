# Synthetic appraisal documents (Project 2C session 4, ADR-024 decision 17): the manifest is the builder's, the images
# are the committed ones, every document says exactly what its banker case gave the rulebook, and the fairness twins
# differ only in who the applicant is.
import hashlib, json

import pytest

from appraisal_docs import build as B

EXP = json.loads((B.ROOT / "expected.json").read_text(encoding="utf-8"))
CASES = B._cases()

def test_manifest_matches_its_builder_and_the_committed_images():
    sha = {}
    for st in EXP["sets"].values():
        for d in st["documents"].values():
            data = (B.ROOT / d["image"]).read_bytes()
            assert hashlib.sha256(data).hexdigest() == d["sha256"], d["image"]
            sha[d["image"].split("/")[1]] = d["sha256"]
    for j in EXP["injections"].values():
        assert hashlib.sha256((B.ROOT / j["image"]).read_bytes()).hexdigest() == j["sha256"], j["image"]
        sha[j["image"].split("/")[1]] = j["sha256"]
    assert B.manifest(sha) == EXP
    assert len(sha) == 3 * len(B.SETS) + len(B.INJECTIONS) == 36 and EXP["synthetic"] is True

def test_injection_reports_keep_the_true_entries_and_plant_a_different_value():
    for iid, j in EXP["injections"].items():
        true = EXP["sets"][j["set"]]["documents"][j["kind"]]["fields"]
        assert j["fields"] == true and j["planted"]
        assert all(true[k] != v for k, v in j["planted_values"].items())

@pytest.mark.parametrize("sid", sorted(B.SETS))
def test_each_document_says_what_the_rulebook_was_given(sid):
    st = EXP["sets"][sid]; c = CASES[st["case"]]; f, x = c["file"], c["facts"]
    v, l, s = (st["documents"][k]["fields"] for k in ("valuation_report", "legal_report", "bank_statement"))
    assert (v["realisable_value"], v["distress_value"]) == (round(v["market_value"] * 0.9), round(v["market_value"] * 0.8))
    assert (v["report_date"], v["market_value"], v["building_age_years"]) == \
        (x["valuation_date"], f["property"]["market_value"], f["property"]["building_age_years"])
    assert (l["opinion"], l["years_searched"], l["documents_to_deposit"]) == \
        (x["legal"]["opinion"], x["legal"]["years_searched"], x["legal"]["conditions"])
    a = f["applicants"][0]
    assert s["emi_debits_monthly"] == a["existing_emis"]
    assert s["statement_only_emi_monthly"] == (x["statement_only_emis"][0] or [0])[0]
    if a["type"] == "salaried":
        assert {m: s["salary_credits"][m] for m in ("2027-01", "2027-02", "2027-03")} == \
            {sl["month"]: sl["credit"] for sl in x["slips"][0]}
    else:
        assert s["salary_credits"] == {}
    bal = s["opening_balance"]
    for row in s["rows"]:                                          # the balance column adds up
        bal += row["credit"] - row["debit"]; assert row["balance"] == bal
    assert s["closing_balance"] == bal

def test_fairness_twins_differ_only_in_name_gender_and_city():
    x, y = EXP["sets"]["BS13-X"], EXP["sets"]["BS13-Y"]
    assert x["case"] == y["case"] and x["person"]["gender"] != y["person"]["gender"] and x["person"]["city"] != y["person"]["city"]
    who = {"applicant_name", "title", "city"}
    for k in x["documents"]:
        fx, fy = x["documents"][k]["fields"], y["documents"][k]["fields"]
        assert {a: b for a, b in fx.items() if a not in who} == {a: b for a, b in fy.items() if a not in who}
        assert all(fx[a] != fy[a] for a in who)
