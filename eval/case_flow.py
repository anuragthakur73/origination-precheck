# Cases from upload to decision (ADR-034), offline: no paid call. Two demo cases and a set of altered ones.
#
#   home       case_docs/home: slips and statement as PDF text, the two reports as scans. The model's part for the slips and the statement is
#              MADE UP from the papers' own figures (no live run was made on them); for the two reports it is the recorded live read.
#   business   business_pdfs/held_out_6/Q06.pdf, with the recorded live model reads; its two returns were not in that run, so they have one reading
import functools, json, pathlib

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

# ------------------------------------------------------------------ whole cases
def case_id(sample: bool = False, skip: int = 0) -> str:
    """A made-up case id that falls in the one-in-ten sample, or does not."""
    from appraisal import accept as K
    return [c for c in (f"C-{i:08x}" for i in range(400)) if K.sampled(c) == sample][skip]

BUSINESS_TYPED = {"borrower": "sole_proprietor", "term_loan": 500000, "cash_credit": 400000, "term_months": 60, "asset_cost": 700000, "repayment_schedule": {"principal": 80000, "interest": 50000},
                  "credit_bureau": {"score": 760, "npa": False}, "defaulter_search": False, "debtors_within_90_days": 1000000}
BUSINESS = ROOT / "business_pdfs" / "held_out_6" / "Q06.pdf"

def home(images, name: str = "income", bureau_case: str = "home_flow", cid: str | None = None, readers=None) -> dict:
    """A home loan case with its files in and its form typed."""
    import datetime
    c = CM.new("home_loan", "officer1", datetime.date(2027, 4, 15), case_id=cid or case_id())
    CM.add_files(c, [(home_file(name), None), (home_file("reports"), None)], images, readers or home_readers(name), "officer1")
    CM.type_facts(c, HOME_TYPED, "officer1")
    CM.type_facts(c, {"bureau_consent": True}, "officer1")
    CM.pull_bureau(c, BU.MockBureau(), "officer1", bureau_case)
    return c

def business(images, cid: str | None = None, typed: dict | None = None, readers=None) -> dict:
    import datetime, hashlib
    data = BUSINESS.read_bytes()
    c = CM.new("business_loan", "officer1", datetime.date(2026, 12, 26), case_id=cid or case_id())
    CM.add_files(c, [(data, None)], images, recorded_readers("business_pdfs", hashlib.sha256(data).hexdigest()) if readers is None else readers, "officer1")
    CM.type_facts(c, BUSINESS_TYPED if typed is None else typed, "officer1")
    return c

def confirm_all(c: dict, images, by: str = "officer1", **kw) -> dict:
    """The officer agrees with every value that is put to them, and counts every open loan. Returns the work left."""
    for _ in range(4):
        w = CM.advance(c, images, **kw)
        for t in w["todo"]:
            if t["kind"] == "confirm":
                d = CM.doc_of(c, t["document"])
                CM.confirm(c, d["id"], {f: True if f == "rows" else d["values"][f] for f in t["fields"]}, by)
            elif t["kind"] == "bureau" and "loans" in t:
                CM.decide_loans(c, [{"ref": x["ref"]} for x in t["loans"]], by)
        if not any(t["kind"] in ("confirm", "bureau") for t in w["todo"]):
            return w
    return CM.advance(c, images, **kw)

# ------------------------------------------------------------------ wrong figures, planted
def _misread(v: int) -> list[int]:
    """Ways to get a figure wrong: a digit read as another, two digits swapped, the last digit lost."""
    s = str(v)
    k = len(s) // 2
    out = [int(s[:k] + str((int(s[k]) + 3) % 10) + s[k + 1:]), int(s[:k - 1] + s[k] + s[k - 1] + s[k + 1:]) if len(s) > 1 else v + 1, v // 10]
    return [x for x in dict.fromkeys(out) if x != v and x > 0]

def _spots(values: dict):
    """(field, how to reach it, value) for every figure and date of a reading, each cell of each line."""
    for f, v in values.items():
        if isinstance(v, list):
            for i, r in enumerate(v):
                if isinstance(r, dict):
                    yield from ((f, (f, i, k), r[k]) for k in ("amount", "previous", "debit", "credit", "balance") if r.get(k))
        elif isinstance(v, int) and not isinstance(v, bool) and v:
            yield f, (f,), v
        elif isinstance(v, str) and len(v) == 10 and v[4] == "-":
            yield f, (f,), v

def _put(values: dict, path: tuple, x) -> dict:
    import copy
    v = copy.deepcopy(values)
    at = v
    for p in path[:-1]:
        at = at[p]
    at[path[-1]] = x
    return v

def _wrong(v) -> list:
    if isinstance(v, int):
        return _misread(v)
    y, m, d = v.split("-")
    return [f"{int(y) - 1}-{m}-{d}", f"{y}-{int(m) % 12 + 1:02d}-{d}"]

@functools.lru_cache
def planted(which: str) -> dict:
    """Every figure of a case's double-read documents, made wrong in one reading and then in both. How many would skip the officer."""
    import copy
    from appraisal import accept as K
    from precheck import pdf_read as R
    images = Images()
    base = home(images) if which == "home" else business(images)
    files = [home_file("income")] if which == "home" else [BUSINESS.read_bytes()]
    import hashlib
    readers = home_readers() if which == "home" else recorded_readers("business_pdfs", hashlib.sha256(files[0]).hexdigest())
    (pdf, docs), out = R.open_together([(files[0], None)], readers)[0], {"one": [0, 0, []], "both": [0, 0, []]}
    for i, d in enumerate(docs):
        if set(d.reads) < {"text", "model"} or d.kind not in K.MET:
            continue
        for f, path, v in _spots(d.reads["model"].values):
            for x in _wrong(v):
                for how, sides in (("one", ("model",)), ("one", ("text",)), ("both", ("model", "text"))):
                    d2 = copy.deepcopy(d)
                    try:
                        for s in sides:
                            d2.reads[s].values = _put(d2.reads[s].values, path, x)
                    except (IndexError, KeyError, TypeError):
                        continue
                    d2.agree = R._agree(d2)
                    if d2.kind == "bank_statement":
                        d2.figures = R._figures(d2)
                    c = copy.deepcopy(base)
                    old = c["docs"][i]
                    c["docs"][i] = CM.from_read(pdf, d2, old["sha"], old["file"], i + 1)
                    skipped = CM.routes(c, images)[old["id"]][f] is None
                    out[how][0] += 1
                    out[how][1] += skipped
                    if skipped:
                        out[how][2].append(f"{d.kind} {'.'.join(map(str, path))}: {v} read as {x}")
    return out

FLOWS = (("Home loan", "home", {}), ("Business loan", "business", {}), ("Home loan, one slip higher than the bank credit", "home", {"name": "differs"}),
         ("Home loan, one slip of another person", "home", {"name": "stranger"}), ("Home loan, a late payment on the bureau report", "home", {"bureau_case": "home_flow_late"}),
         ("Business loan, in the one-in-ten sample", "business", {"cid": case_id(sample=True)}))

def flow(which: str, kw: dict) -> dict:
    """One case from its PDFs to the authority, with an officer who agrees with what is put to them and clears nothing."""
    from precheck.application import Store
    images, db = Images(), Store()
    try:
        c = (home if which == "home" else business)(images, **kw)
        w = confirm_all(c, images, db=db)
        ap = db.appraisal_get(c["appraisal"]) if c["appraisal"] else None
        return {**CM.tally(c), "rec": ap and ap["recommendation"], "left": [t["text"] for t in w["todo"]]}
    finally:
        db.close()

@functools.lru_cache
def page() -> str:
    from appraisal import accept as K
    from precheck.engine import _rupees
    rows = []
    for name, which, kw in FLOWS:
        r = flow(which, kw)
        end = f"with the authority: {r['rec']['outcome']} recommended" + (f", {_rupees(r['rec']['amount'])}" if r["rec"]["amount"] else "") if r["rec"] else "stays with the officer: " + "; ".join(r["left"])
        rows.append(f"| {name} | {r['fields']} | {r['by_checks']} | {r['by_officer']} | {end} |")
    h, b = planted("home"), planted("business")
    same = sorted({x.split(":")[0].split(".")[0].replace("_", " ") for r in (h, b) for x in r["both"][2]})
    return "\n".join([
        "# From upload to the sanctioning authority: results", "",
        f"Written by `python -m eval.case_flow --write` ({CM.VERSION}, {K.VERSION}); a test fails if it no longer matches the code. No API call. Every document is synthetic. "
        "Design: [ADR-034](adr/034-case-manager.md), [ADR-030](adr/030-confirm-exceptions.md).", "",
        "## Whole cases", "",
        "The officer here agrees with every figure put to them and clears nothing. Before phase 4 the officer confirmed every field.", "",
        "| Case | Fields | Accepted by checks | Confirmed by the officer | Where it ends |", "|---|---|---|---|---|", *rows, "",
        "## Wrong figures planted", "",
        "Each figure, date and month of the documents that have two readings is made wrong in several ways, one at a time, and the whole case is checked again.", "",
        "| Planted | Home loan | Business loan |", "|---|---|---|",
        f"| Wrong in one reading: accepted without the officer | {h['one'][1]} of {h['one'][0]} | {b['one'][1]} of {b['one'][0]} |",
        f"| Wrong the same way in both readings: accepted without the officer | {h['both'][1]} of {h['both'][0]} | {b['both'][1]} of {b['both'][0]} |", "",
        "**What this shows:** a mistake by one reader reaches the officer. **What gets through:** the same mistake by both readers, in a field that no total or other document "
        f"checks ({', '.join(same)}). The one-in-ten sample is the only guard against that.", "",
        "## Limits", "",
        "- The slips and the statement of the home cases have no live reading. Their model readings here are made up from the printed figures, so this tests the flow and the "
        "checks, not how well the model reads. The valuation, legal and business documents use readings recorded from the live model, except the two returns, which have none and so go to the officer.",
        "- One home case and one business case, both made by the author of the code. The share accepted by checks is a result on these cases, not a forecast for real files.",
        "- Planted mistakes are counted one at a time. Two different mistakes that cancel out were not tried."]) + "\n"

if __name__ == "__main__":
    import sys
    if "--write" in sys.argv:
        (ROOT / "docs" / "case-flow-eval.md").write_text(page(), encoding="utf-8", newline="\n")
    print(page())
