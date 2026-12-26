# A car's registration certificate (phase 5, ADR-036): read by rules from synthetic certificates in four layouts, two drawn after the rules were frozen.
import base64, datetime, json, pathlib

import pytest
from fastapi.testclient import TestClient

from precheck import rc
from precheck.api import create_app
from precheck.pdf_text import norm
from vehicle_docs import build as B

ROOT = pathlib.Path(__file__).resolve().parent.parent / "vehicle_docs"
WANT = json.loads((ROOT / "expected.json").read_text(encoding="utf-8"))["files"]
LOAN = {"chassis": "MZ9SPEC1TEST00001", "engine": "SP12T-0000001", "disbursed_on": datetime.date(2027, 4, 10), "bank": "Demo Bank"}
RULE = {"rc_copy_due_days": 30}
TODAY = datetime.date(2027, 4, 20)
file = lambda name: (ROOT / "files" / name).read_bytes()

@pytest.mark.parametrize("name", WANT)
def test_every_field_of_every_certificate(name):
    got, want = rc.read(file(name))["values"], WANT[name]
    assert {k: got[k] for k in want if k != "financier"} == {k: v for k, v in want.items() if k != "financier"}
    assert norm(got["financier"]).removeprefix("m s ") == norm(want["financier"])          # 'M/s Demo Bank' is Demo Bank

@pytest.mark.parametrize("layout", B.LAYOUTS)
@pytest.mark.parametrize("car,wrong", [("good", set()), ("other_lender", {"hypothecation"}), ("no_charge", {"hypothecation"}), ("other_car", {"chassis", "engine"})])
def test_the_certificate_against_the_loan(layout, car, wrong):
    found = rc.check(rc.read(file(f"{layout}-{car}.pdf"))["values"], LOAN, RULE, TODAY)
    assert {f["item"] for f in found if not f["ok"]} == wrong

def test_a_blank_field_is_neither_right_nor_wrong_and_a_late_copy_is_said():
    found = {f["item"]: f["ok"] for f in rc.check(dict.fromkeys(rc.FIELDS), LOAN, RULE, datetime.date(2027, 5, 11))}
    assert found == {"chassis": None, "engine": None, "hypothecation": None, "made": None, "valid_to": None, "in_time": False}

@pytest.mark.parametrize("name", ["Demo Bank of Elsewhere", "Not Demo Bank", "Demo Bankers"])
def test_a_name_that_only_looks_like_the_banks_is_wrong(name):
    v = B.OURS | {"financier": name}
    assert next(f for f in rc.check(v, LOAN, RULE, TODAY) if f["item"] == "hypothecation")["ok"] is False

def test_two_different_chassis_numbers_leave_the_field_blank():
    def draw(c, v):
        B.card(c, v); c.drawString(60, 600, "Chassis No: MZ9SPEC1TEST00099")
    assert rc.read(B.pdf(draw, B.OURS))["values"]["chassis"] is None

def test_other_papers_are_refused():
    with pytest.raises(ValueError, match="does not look like"):
        rc.read(B.pdf(lambda c, v: c.drawString(60, 700, "Tax invoice for a car"), B.OURS))

def test_the_route_reads_compares_and_keeps_nothing():
    api = TestClient(create_app())
    body = {"data": base64.b64encode(file("card-good.pdf")).decode(), "chassis": LOAN["chassis"], "engine": LOAN["engine"], "disbursed_on": "2027-04-10"}
    r = api.post("/rc/check", json=body)
    assert r.status_code == 200 and {f["item"] for f in r.json()["findings"]} == {"chassis", "engine", "hypothecation", "made", "valid_to", "in_time"}
    assert api.post("/rc/check", json=body | {"data": base64.b64encode(b"no pdf").decode()}).status_code == 415
    bad = api.post("/rc/check", json=body | {"password": "SECRET99", "data": "@@"})
    assert bad.status_code == 422 and "SECRET99" not in bad.text
