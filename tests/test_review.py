# Sanction review (ADR-027). Three checks that do not lean on each other: the banker-reviewed golden files through the
# CSV and back; the sample book against a key worked out without the engine; and faults planted one at a time.
import csv, io, json, pathlib
import pytest
from precheck.engine import DEV, NE, OK, Q
from precheck.rules import SnapshotRules
from precheck.schema import LoanFile
from review import sample
from review.__main__ import html, main, register
from review.book import COLUMNS, BadExport, read, to_row, write
from review.check import (APPROVER, BREACH, CLEAN, EXCEPTIONS, MISMATCH, UNREAD, UNRECORDED, UNVERIFIED, review,
                          sample as sampling)

RULES = SnapshotRules()
DATA = pathlib.Path("review/data")
RCH = "regional_credit_head"

def _golden():
    for p in sorted(pathlib.Path("golden").glob("F*.json")):
        g = json.loads(p.read_text(encoding="utf-8"))
        f = g["file"]
        if f["product"] == "home_loan" and not f.get("notes") and len(f["applicants"]) <= 2:
            for e in g["expected"]:
                yield pytest.param({**f, "as_on": e["as_on"]}, e, id=f"{g['golden_id']}@{e['as_on']}")

GOLDEN = list(_golden())

def _one(row: dict):
    r = review(read(write([row])), RULES)
    return r["loans"][0]

def test_golden_set_is_not_empty():
    assert len(GOLDEN) >= 20

@pytest.mark.parametrize("f,e", GOLDEN)
def test_golden_files_give_the_reviewed_result(f, e):
    lf = LoanFile.model_validate(f)
    x = _one(to_row(lf, "B1"))                                        # nothing recorded at sanction
    want = {NE: BREACH, Q: UNVERIFIED, DEV: UNRECORDED, OK: CLEAN}[e["status"]]
    if want == UNVERIFIED and e["deviations"]:
        want = UNRECORDED                                             # already sanctioned: the missing approval comes first
    if want == CLEAN and "needs_judgement" in e["checks"].values():
        want = UNVERIFIED                                             # no credit history: credit's call, not in the export
    assert x["outcome"] == want
    assert {y["rule_id"] for y in x["findings"] if y["kind"] == BREACH} == {k for k, v in e["checks"].items() if v == "fail"}
    if e["status"] == DEV and "needs_judgement" not in e["checks"].values():
        assert _one(to_row(lf, "B1", e["deviations"], RCH))["outcome"] == CLEAN
        assert _one(to_row(lf, "B1", e["deviations"], "branch_head"))["outcome"] == APPROVER

def test_sample_files_match_their_builder():
    text, key = sample.build()
    assert (DATA / "sample_book.csv").read_text(encoding="utf-8") == text
    assert json.loads((DATA / "sample_key.json").read_text(encoding="utf-8")) == key

@pytest.mark.parametrize("seed", [27, 1, 2, 3, 4])
def test_planted_exceptions_all_found_and_nothing_else(seed):
    text, key = sample.build(seed)
    r = review(read(text), RULES)
    got = {x["ref"]: (x["outcome"], {f["rule_id"] for f in x["findings"]},
                      next((f["earlier_version"] for f in x["findings"] if f["earlier_version"]), None)) for x in r["loans"]}
    assert got == {k: (v["outcome"], set(v["rules"]), v.get("earlier")) for k, v in key.items()}
    assert r["exceptions"] == 29 and r["earlier_policy"] == 12

def _clean() -> dict:
    text, key = sample.build()
    rows = list(csv.DictReader(io.StringIO(text)))
    return next(r for r in rows if key[r["loan_ref"]]["planted"] == "clean" and r["sanction_date"] > "2027-04-01"
                and r["type"] == "salaried")

def test_clean_loan_then_one_fault_at_a_time():
    row = _clean()
    assert _one(row)["outcome"] == CLEAN
    for change, want in (({"credit_score": "650"}, BREACH), ({"credit_score": "690"}, UNRECORDED),
                         ({"credit_score": "690", "recorded_deviations": "DB-HL-007", "approved_by": ""}, APPROVER),
                         ({"credit_score": "690", "recorded_deviations": "DB-HL-007", "approved_by": RCH}, CLEAN),
                         ({"credit_score": "650", "recorded_deviations": "DB-HL-007", "approved_by": RCH}, BREACH),
                         ({"recorded_deviations": "DB-HL-007", "approved_by": RCH}, MISMATCH),
                         ({"credit_score": ""}, UNVERIFIED), ({"credit_score": "-1"}, UNVERIFIED),
                         ({"credit_score": "seven hundred"}, UNREAD), ({"colony_authorised": ""}, UNVERIFIED),
                         ({"colony_authorised": "no"}, BREACH), ({"sanction_date": "2020-01-01"}, UNVERIFIED),
                         ({"sanction_date": ""}, UNREAD), ({"documents": ""}, UNVERIFIED),
                         ({"co_age": "30"}, UNREAD)):
        assert _one({**row, **change})["outcome"] == want, change

@pytest.mark.parametrize("col", [c for c in COLUMNS if c not in ("loan_ref", "branch", "recorded_deviations", "approved_by")])
def test_a_blank_never_turns_an_exception_into_a_pass_or_crashes(col):
    text, key = sample.build()
    for r in csv.DictReader(io.StringIO(text)):
        if key[r["loan_ref"]]["outcome"] in EXCEPTIONS and r[col]:
            assert _one({**r, col: ""})["outcome"] != CLEAN, (r["loan_ref"], col)

def test_bad_rows_are_reported_not_dropped():
    row = _clean()
    r = review(read(write([row, row, {**row, "loan_ref": "X1", "age": "abc"}])), RULES)
    assert r["total"] == 3 and r["counts"][UNREAD] == 2
    assert "also on line 2" in r["loans"][1]["findings"][0]["text"] and "age" in r["loans"][2]["findings"][0]["text"]

@pytest.mark.parametrize("head,word", [("pan", "customer-identity"), ("co_name", "customer-identity"), ("colour", "unknown")])
def test_unwanted_columns_refuse_the_export(head, word):
    lines = write([_clean()]).splitlines()
    with pytest.raises(BadExport, match=word):
        read(f"{lines[0]},{head}\n{lines[1]},x\n")

def test_missing_and_repeated_columns_refuse_the_export():
    with pytest.raises(BadExport, match="missing"):
        read("loan_ref,branch\nA,B\n")
    with pytest.raises(BadExport, match="twice"):
        read(",".join([*COLUMNS, "age"]) + "\n")

def test_indian_commas_and_excel_mark_are_read():
    row = _clean()
    amount = int(row["loan_amount"])
    text = "\ufeff" + write([{**row, "loan_amount": f"{amount:,}"}])
    assert read(text)[0].amount == amount

def test_sampling_arithmetic():
    s = sampling(300, 29)
    assert s["size"] == 30 and s["expected_found"] == 2.9 and 0.03 < s["chance_of_none"] < 0.05
    assert sampling(10, 0)["chance_of_none"] == 1 and sampling(0, 0)["size"] == 0

def test_rules_the_export_cannot_test_are_named():
    r = review(read(write([_clean()])), RULES)
    assert "DB-HL-035" in r["not_tested"] and "DB-HL-037" in r["not_tested"]
    assert review(read(write([{**_clean(), "sanction_date": "2027-02-01"}])), RULES)["not_tested"] == {}

def test_report_and_register_treat_the_export_as_text(tmp_path):
    row = {**_clean(), "branch": "</script><b>x", "approved_by": "=1+1", "credit_score": "690", "recorded_deviations": "DB-HL-007"}
    r = review(read(write([row])), RULES)
    assert "</script><b>x" not in html(r, "t")
    register(r, tmp_path / "e.csv")
    assert ",=1+1" not in (tmp_path / "e.csv").read_text(encoding="utf-8-sig")

def test_command_line(tmp_path, capsys):
    assert main(["--sample", "--out", str(tmp_path)]) == 0
    assert "300 loans, 29 exceptions, 12 within" in capsys.readouterr().out
    assert (tmp_path / "review.html").exists() and (tmp_path / "exceptions.csv").exists()
    (tmp_path / "bad.csv").write_text("name\nx\n")
    assert main([str(tmp_path / "bad.csv"), "--out", str(tmp_path)]) == 2
