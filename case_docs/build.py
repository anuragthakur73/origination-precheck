# Synthetic home-loan papers for the case manager (ADR-034): three salary slips and a six-month statement drawn as PDF text, and the valuer's and
# the advocate's report of set D04 (appraisal_docs/) as scans. The facts are case BS14's (banker/appraisal_v1). Every name and figure is invented.
#
# run: python -m case_docs.build     writes case_docs/home/*.pdf and case_docs/expected.json
#
#   income.pdf      slips for January to March 2027 and the statement for October 2026 to March 2027
#   reports.pdf     the two reports, scanned
#   differs.pdf     as income.pdf, but March's slip shows Rs 10,000 more than reached the bank
#   stranger.pdf    as income.pdf, but March's slip is another person's
import hashlib, io, json, pathlib

from pdf_docs import build as PB

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "home"
EMPLOYER, DOJ, PAY = "Example Instruments Pvt Ltd", "2025-06-02", 222000
MONTHS = ("2026-10", "2026-11", "2026-12", "2027-01", "2027-02", "2027-03")

def _slips():
    return PB.slips3(1, EMPLOYER, DOJ, 140000, 56000, 62000, 16800, 19000, MONTHS[3:])

def _statement():
    s = PB.statement(1, MONTHS, 8500000, "case", salary=dict.fromkeys(MONTHS, PAY), employer=EMPLOYER, emi=("SPECIMEN FINANCE", 600), per_month=8)
    f, bal = s["fields"], 8500000
    rows = f["rows"] + [{"date": f"{m}-07", "narration": "ECS DR SAMPLE CREDIT SOCIETY", "debit": 480000, "credit": 0} for m in MONTHS]
    rows.sort(key=lambda r: r["date"])
    for r in rows:
        bal += r["credit"] - r["debit"]
        r["balance"] = bal
    f["rows"], f["closing_balance"] = rows, bal
    return s

def reports() -> bytes:
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(PB.W, PB.H), invariant=1)
    for k in ("valuation_report", "legal_report"):
        c.drawImage(ImageReader(str(ROOT.parent / "appraisal_docs" / "img" / f"D04-{k}.png")), 0, 34, PB.W, PB.W * 1.3)
        c.showPage()
    c.save()
    return b.getvalue()

def main():
    pay, stmt = _slips(), _statement()
    more = PB.slip(1, EMPLOYER, "2027-03", DOJ, pay[2]["earn"] | {"Special Allowance": 72000}, pay[2]["ded"])
    other = PB.slip(3, EMPLOYER, "2027-03", DOJ, pay[2]["earn"], pay[2]["ded"])
    sets = {name: {"docs": [(x, "slip_a") for x in slips] + [(stmt, "stmt_p")]}
            for name, slips in (("income", pay), ("differs", pay[:2] + [more]), ("stranger", pay[:2] + [other]))}
    out = PB.write(sets, PB.LAYOUT, FILES)
    data = reports()
    (FILES / "reports.pdf").write_bytes(data)
    exp = json.loads((ROOT.parent / "appraisal_docs" / "expected.json").read_text(encoding="utf-8"))["sets"]["D04"]["documents"]
    out["reports"] = {"file": "home/reports.pdf", "sha256": hashlib.sha256(data).hexdigest(), "password": None, "scan": True,
                      "documents": [{"kind": k, "pages": [i], "image": exp[k]["sha256"], "fields": exp[k]["fields"]} for i, k in enumerate(("valuation_report", "legal_report"), 1)]}
    (ROOT / "expected.json").write_text(json.dumps({"synthetic": True, "as_on": "2027-04-15", "files": out}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(out)} files")

if __name__ == "__main__":
    main()
