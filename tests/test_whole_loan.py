# Whole loans from upload to the end (ADR-038), through the service's routes. Offline.
import pytest

from eval import whole_loan as W

@pytest.mark.parametrize("i", range(len(W.LOANS)), ids=lambda i: W.LOANS[i]["id"])
def test_a_loan_ends_where_it_should(i):
    r = W.results()[i]
    assert r["end"] == W.LOANS[i]["end"] and r["wrong"] == [], r

def test_the_results_page_says_what_the_code_does_now():
    assert (W.ROOT / "docs" / "full-test.md").read_text(encoding="utf-8") == W.page(), "run python -m eval.whole_loan --write"

def test_a_statements_balance_is_confirmed_in_rupees_and_is_no_correction():
    from appraisal.case_service import in_paise
    assert in_paise({"opening_balance": 85000.5, "closing_balance": 10, "net_pay": 5, "rows": True}) == {"opening_balance": 8500050, "closing_balance": 1000, "net_pay": 5, "rows": True}
    with W.env():
        b = W.home_bank()
        c = b.officer(W.home_case(b, sample=True), W.truth_of())
        d = next(d for d in c["documents"] if d["kind"] == "bank_statement")
        assert d["confirmed"]["opening_balance"] == d["values"]["opening_balance"] == 85000
        assert b.must("officer", "GET", "/cases/stats")["kinds"]["bank_statement"]["corrected"] == 0
        b.close()
