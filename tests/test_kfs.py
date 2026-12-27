# The Key Facts Statement's arithmetic (phase 5, ADR-036), against RBI's own worked example and against itself.
import datetime, re

import pytest

from appraisal import kfs as K
from precheck.rules import SnapshotRules

P = SnapshotRules().in_force("home_loan", datetime.date(2027, 4, 15)).params
GIVEN = {"legal": {"amount": 3500, "basis": "actual"}, "valuation": {"amount": 3000, "basis": "actual"}, "property_insurance": {"amount": 0, "basis": "actual"},
         "stamp_duty": {"amount": 9000, "basis": "upper_limit"}}
TERMS = {"amount": 3_000_000, "tenure_months": 240, "rate_pa": 8.5, "policy_version": "1.2.0"}

def test_rbis_own_example_in_paragraph_348():
    """Rs 20,000, 24 months, 15%, charges Rs 400: instalment 969.73 (shown as 970), interest 3,274, net 19,600, APR 17.07%."""
    rows = K.schedule(20_000, 15, 24, 96_973)
    assert K.instalment(20_000, 15, 24) == 970 and len(rows) == 24 and rows[-1]["closing"] == 0
    assert round(sum(r["interest"] for r in rows) / 100) == 3274
    assert K.apr((20_000 - 400) * 100, [r["instalment"] for r in rows]) == 17.07

@pytest.mark.parametrize("amount,rate,months", [(300_000, 8.3, 60), (2_990_000, 8.3, 360), (7_420_000, 8.4, 240), (50_000_000, 11.95, 360), (1, 12, 2)])
def test_a_schedule_always_closes_the_loan_and_no_instalment_is_above_the_emi(amount, rate, months):
    emi = K.instalment(amount, rate, months)
    rows = K.schedule(amount, rate, months, emi * 100)
    assert rows[-1]["closing"] == 0 and sum(r["principal"] for r in rows) == amount * 100
    assert all(r["instalment"] == r["principal"] + r["interest"] <= emi * 100 for r in rows)
    assert all(a["closing"] == b["opening"] for a, b in zip(rows, rows[1:]))

def test_with_no_charges_the_apr_is_the_rate_and_each_charge_raises_it():
    rows = K.schedule(3_000_000, 8.5, 240, K.instalment(3_000_000, 8.5, 240) * 100)
    pays = [r["instalment"] for r in rows]
    got = [K.apr(300_000_000 - c * 100, pays) for c in (0, 10_000, 20_000, 60_000)]
    assert got[0] == 8.5 and got == sorted(set(got))

def test_the_charges_come_from_the_policy_and_the_officers_list():
    k = K.build(TERMS, GIVEN, 5.9, P)
    by = {c["key"]: c for c in k["charges"]}
    assert (by["processing_fee"]["amount"], by["processing_fee"]["gst"]) == (1_200_000, 216_000)              # 0.40% and 18%
    assert by["cersai"]["amount"] == 10_000 and "property_insurance" not in by and by["stamp_duty"]["gst"] == 0
    assert k["net"] == 300_000_000 - k["charges_bank"] - k["charges_third_party"] == 300_000_000 - 1_416_000 - 1_678_800
    assert k["benchmark"]["spread"] == 2.6 and k["apr"] > 8.5 and k["deposit"] == 2500
    assert k["net"] + 250_000 not in (k["net"], 0) and "deposit" not in by                                     # shown, and not a charge

@pytest.mark.parametrize("amount,fee", [(500_000, 3_000), (750_000, 3_000), (3_000_000, 12_000), (5_000_000, 20_000), (9_000_000, 20_000)])
def test_the_processing_fee_has_its_floor_and_its_cap(amount, fee):
    assert K.charges(amount, GIVEN, P)[0]["amount"] == fee * 100

@pytest.mark.parametrize("change,why", [({"legal": {"amount": 5000, "basis": "actual"}}, "together"), ({"legal": {"amount": -1, "basis": "actual"}}, "whole rupees"),
                                        ({"legal": {"amount": 1.5, "basis": "actual"}}, "whole rupees"), ({"stamp_duty": {"amount": 1, "basis": "guess"}}, "upper limit"), ({"other": {"amount": 1, "basis": "actual"}}, "every charge")])
def test_a_wrong_charge_is_refused(change, why):
    with pytest.raises(K.KfsError, match=why):
        K.charges(3_000_000, GIVEN | change, P)

def test_a_charge_left_out_is_refused():
    with pytest.raises(K.KfsError, match="every charge"):
        K.charges(3_000_000, {k: v for k, v in GIVEN.items() if k != "stamp_duty"}, P)

def test_the_statement_has_rbis_rows_and_the_whole_schedule():
    k = K.build(TERMS, GIVEN, 5.9, P)
    t = K.text(k, {"number": "KFS-1", "issued_on": "2027-04-15", "valid_until": "2027-04-20"})
    for want in ("Proposal number KFS-1", "ANNUAL PERCENTAGE RATE", "Charges payable to the bank", "Charges payable to others", "reset every 3 months", "Net amount you keep", "an upper limit", "No charge, at any time"):
        assert want in t
    assert t.count(" | ") == 4 * 241

def test_the_statement_has_every_row_of_the_apr_sheet_and_of_part_2():
    """Paragraph 348(3)(i) has eleven rows, with 2a to 2d, 6A and 6B; Part 2 has six. A row with nothing to say says so."""
    k = K.build(TERMS, GIVEN, 5.9, P)
    t = K.text(k, {"number": "KFS-1", "issued_on": "2027-04-15", "valid_until": "2027-04-20"})
    part1, rest = t.split("PART 2: OTHER INFORMATION")
    part2, rest = rest.split("HOW THE APR IS WORKED OUT")
    sheet = rest.split("REPAYMENT SCHEDULE")[0]
    rows = lambda s: re.findall(r"^ *(\d+[AB]?|[a-dAB])\. ", s, re.M)
    assert rows(part1) == ["1", "2", "3", "4", "5", "6", "7", "8A", "8B", "9", "10"]
    assert rows(part2) == ["1", "2", "3", "4", "5", "6"]
    assert rows(sheet) == ["1", "2", "a", "b", "c", "d", "3", "4", "5", "6", "A", "B", "7", "8", "9", "10", "11"]
    sub = lambda s: re.findall(r"\(([ivx]+)\)", s)
    a, b = part1.split("8B. ")[0].split("8A. ")[1], part1.split("8B. ")[1].split("9. ANNUAL")[0]
    assert set(sub(a)) == set(sub(b)) == {"i", "ii", "iii", "iv"} and sub(part1.split("10. Charges")[1]) == ["i", "ii", "iii", "iv", "v", "v"]      # Annex XIII, rows 8 and 10
    assert "(ii) Insurance charges: none" in b.replace("(i) Processing fees, ", "") and "(ii) Other penal charges: none" in part1
    assert k["total"] == k["amount"] * 100 + k["interest"] and k["net"] == k["amount"] * 100 - k["charges_bank"] - k["charges_third_party"]      # rows 8 and 7

def test_the_statement_says_what_the_deposit_is_used_for_why_a_penalty_is_charged_and_that_receipts_come():
    t = K.text(K.build(TERMS, GIVEN, 5.9, P), {"number": "KFS-1", "issued_on": "2027-04-15", "valid_until": "2027-04-20"})
    for want in ("Each dishonour charge is taken from it", "because the EMI was not paid by its due date", "you get the receipt", "the spread is not reset"):
        assert want in t

def test_insurance_bought_through_the_bank_is_in_its_own_row_and_entries_without_rows_are_listed_as_they_come():
    about = {"number": "KFS-1", "issued_on": "2027-04-15", "valid_until": "2027-04-20"}
    k = K.build(TERMS, GIVEN | {"property_insurance": {"amount": 8000, "basis": "actual"}}, 5.9, P)
    assert "(ii) Property insurance bought through the bank: Rs 8,000, once" in K.text(k, about)
    assert "   - Late payment: 3% a year" in K.text(k | {"contingent": [["Late payment", "3% a year", "DB-BL-022"]]}, about)

def test_another_product_brings_its_own_words_and_a_loan_without_a_deposit_has_no_line_on_one():
    about = {"number": "KFS-1", "issued_on": "2027-04-15", "valid_until": "2027-04-20"}
    k = K.build(TERMS, GIVEN, 5.9, P)
    t = K.text(k | {"loan_type": "business term loan", "disbursal": "to the seller of the machine", "insurance_note": "Insure the machine with any insurer.", "deposit": 0}, about)
    assert "Type of loan: business term loan" in t and t.count("Disbursal: to the seller of the machine") == 2 and "with any insurer" in t
    assert "home loan" not in t and "deposit" not in t and "life cover" not in t

def test_the_same_input_gives_the_same_statement_and_any_change_another():
    a = K.build(TERMS, GIVEN, 5.9, P)["hash"]
    assert a == K.build(dict(TERMS), dict(GIVEN), 5.9, P)["hash"]
    assert len({a, K.build(TERMS | {"amount": 3_000_001}, GIVEN, 5.9, P)["hash"], K.build(TERMS | {"rate_pa": 8.51}, GIVEN, 5.9, P)["hash"], K.build(TERMS, GIVEN, 5.8, P)["hash"]}) == 4

@pytest.mark.parametrize("start,days,end", [("2027-04-15", 3, "2027-04-19"), ("2027-04-08", 3, "2027-04-13"), ("2027-01-25", 1, "2027-01-27"), ("2027-08-13", 2, "2027-08-17")])
def test_working_days_leave_out_sundays_two_saturdays_and_national_holidays(start, days, end):
    # 15 Apr 2027 is a Thursday: Friday, the third Saturday, Monday; 10 Apr 2027 is a second Saturday
    assert K.after(datetime.date.fromisoformat(start), days).isoformat() == end
