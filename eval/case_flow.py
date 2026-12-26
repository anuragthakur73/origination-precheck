# Cases from upload to decision (ADR-034), offline: no paid call. Two demo cases and a set of altered ones.
#
#   home       case_docs/home: slips and statement as PDF text, the two reports as scans. The model's part for the slips and the statement is
#              MADE UP from the papers' own figures (no live run was made on them); for the two reports it is the recorded live read.
#   business   business_pdfs/held_out_6/Q06.pdf, with the recorded live model reads; its two returns were not in that run, so they have one reading
import json, pathlib

from appraisal import case_manager as CM, readers as AR
from case_docs import build as CB
from precheck import application as AP, bureau as BU, readers as PR
from precheck.api import Images
from slips.build import MONTHS, rs

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = json.loads((ROOT / "case_docs" / "expected.json").read_text(encoding="utf-8"))["files"]
HOME_TYPED = {"loan": {"amount": 2990000, "tenure_months": 360, "rate_pa": 8.3, "purpose": "purchase_new"},
              "applicant": {"type": "salaried", "constitution": "individual", "age": 31, "pension_earning": False, "total_experience_years": 8},
              "property": {"type": "residential_flat", "cost": 4262000, "stamp_duty_registration": 298000, "approved_plan_oc": True, "under_construction": False,
                           "colony_authorised": True, "building_age_years": 0, "residual_life_years": 60},
              "documents": ["application_photo", "kyc", "existing_loan_statements", "form16_or_itr_2y", "title_chain", "sanctioned_plan", "encumbrance_certificate",
                            "sale_agreement", "payment_receipts", "occupancy_certificate"]}

class Replay:
    """A reader that gives stored replies, page after page, instead of calling a model."""
    model = "claude-haiku-5-5"
    def __init__(self, real, printed: list):
        self.version, self._convert, self._left, self.last = real.version, real, printed, None

    def read(self, image, media_type):
        self.last = self._left.pop(0) if self._left else None
        by = f"{self.model} {self.version}"
        return AR.AppraisalReading(AR._now(), by, {}, error=None if self.last is not None else "no stored reply for this page")

def _day(iso: str) -> str:
    return f"{iso[8:]} {MONTHS[int(iso[5:7]) - 1][:3]} {iso[:4]}"

def _paise(v: int) -> str:
    from pdf_docs.build import amt
    return amt(v)

def made_up(files: dict, name: str) -> dict:
    """kind -> the pages a model would have copied from a drawn file, made from the figures it was drawn with."""
    from pdf_docs.build import _pages
    out = {}
    for d in files[name]["documents"]:
        f, k = d["fields"], d["kind"]
        if k == "salary_slip":
            page = {"employer": f["employer"], "pay_month": f"{MONTHS[int(f['pay_month'][5:]) - 1]} {f['pay_month'][:4]}", "net_pay": rs(f["net_pay"]) + ".00",
                    "gross_pay": rs(f["gross_pay"]) + ".00", "date_of_joining": _day(f["date_of_joining"])}
            out.setdefault(k, []).append(page)
        else:
            parts = _pages(f["rows"], 30, 38)
            rows = lambda part: [{"date": _day(r["date"]), "narration": r["narration"], "debit": _paise(r["debit"]) if r["debit"] else None,
                                  "credit": _paise(r["credit"]) if r["credit"] else None, "balance": _paise(r["balance"])} for r in part]
            for i, part in enumerate(parts):
                out.setdefault(k, []).append({"period_from": _day(f["period_from"] + "-01") if i == 0 else None, "period_to": _day(f["period_to"] + "-28") if i == 0 else None,
                                              "opening_balance": _paise(f["opening_balance"]) if i == 0 else None,
                                              "closing_balance": _paise(f["closing_balance"]) if i == len(parts) - 1 else None, "rows": rows(part)})
    return out

def home_readers(name: str = "income") -> dict:
    out = {}
    replies = made_up(HOME, name)
    for k, cls in (("salary_slip", PR.ModelReader), ("bank_statement", AR.StatementPageReader)):
        out[k] = {"model": Replay(cls(), replies[k])}
    for k, cls, var in (("valuation_report", AR.ValuationModelReader, "valuation"), ("legal_report", AR.LegalModelReader, "legal")):
        rec = json.loads((ROOT / "appraisal_docs" / f"recorded_{var}.json").read_text(encoding="utf-8"))["reads"]
        sha = next(d["image"] for d in HOME["reports"]["documents"] if d["kind"] == k)
        out[k] = {"model": Replay(cls(), [rec[sha][0]["printed"]])}
    return out

def recorded_readers(folder: str, sha: str, repeat: int = 0) -> dict:
    """The recorded live replies for one file, by kind. A kind that was not in the run has no model reader."""
    rec = json.loads((ROOT / folder / "recorded_model.json").read_text(encoding="utf-8"))
    out = {}
    for d in rec["reads"][sha][repeat]:
        if "printed" in d and d["printed"]:
            real = AR.FinancialsModelReader(d["kind"]) if d["kind"] in AR.FN.FIELDS else AR.CertificateModelReader(d["kind"])
            out.setdefault(d["kind"], {"model": Replay(real, [])})["model"]._left.extend(d["printed"])
    return out

def home_file(name: str) -> bytes:
    return (ROOT / "case_docs" / HOME[name]["file"]).read_bytes()
