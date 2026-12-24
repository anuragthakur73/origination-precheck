# Synthetic PDFs with known contents (phase 1 of the multi-agent plan; ADR-027): salary slips, income tax returns and bank
# statements, alone and mixed in one file.
#
# run: python -m pdf_docs.build         writes pdf_docs/expected.json and pdf_docs/files/*.pdf
#
# These are the files the text rules (precheck/pdf_text.py, pdf-text-v1) were written on. The layouts in pdf_docs/held_out.py were drawn
# after the rules were frozen. Every person, employer, bank and figure is invented, and every page says so. The column
# orders and headings are Claude's idea of what Indian documents commonly use, not copies of any real bank's or portal's
# page. Amounts in a statement are in paise here, because real statements print them.
import hashlib, io, json, pathlib, random
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from slips.build import MONTHS, rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "files"
W, H = 595, 842
MARK = "SYNTHETIC SPECIMEN - not a real document. Every name and figure is invented."
# printed on the documents; none of it may reach a record or a model
PEOPLE = {1: ("SPECIMEN EMPLOYEE", "ABCDE1234F", "000011112222"), 2: ("SAMPLE PROPRIETOR", "FGHIJ5678K", "000033334444"),
          3: ("EXAMPLE STRANGER", "KLMNO9012P", "000055556666")}

def amt(p: int, paise=True) -> str:
    """Paise -> '1,18,000.50'."""
    s = rs(abs(p) // 100) if abs(p) >= 100 else "0"
    return s + (f".{abs(p) % 100:02d}" if paise else "")

class Sheet:
    """A page to draw on, measured from the top left in points."""
    def __init__(self, c, title=None):
        self.c = c
    def at(self, x, y, s, size=10, right=False, bold=False):
        self.c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        (self.c.drawRightString if right else self.c.drawString)(x, H - y, str(s))
    def line(self, x0, y0, x1, y1):
        self.c.setLineWidth(.6); self.c.line(x0, H - y0, x1, H - y1)
    def end(self):
        self.at(40, H - 24, MARK, 7.5)
        self.c.showPage()

def pdf(draws, password=None) -> bytes:
    from reportlab.lib.pdfencrypt import StandardEncryption
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(W, H), invariant=1, pageCompression=1,
                      encrypt=StandardEncryption(password, strength=128) if password else None)
    for d in draws:
        d(Sheet(c))
    c.save()
    return b.getvalue()

# ------------------------------------------------------------------ what the documents say
def slip(person, employer, month, doj, earn, ded):
    gross = sum(earn.values())
    return {"kind": "salary_slip", "person": person, "earn": earn, "ded": ded, "months_paid": 7 if month > "2026-04" else 1,
            "fields": {"employer": employer, "pay_month": month, "net_pay": gross - sum(ded.values()), "gross_pay": gross,
                       "date_of_joining": doj}}

def slips3(person, employer, doj, basic, hra, special, pf, tds, months=("2026-10", "2026-11", "2026-12")):
    return [slip(person, employer, m, doj, {"Basic": basic, "HRA": hra, "Special Allowance": special},
                 {"Provident Fund": pf, "Professional Tax": 200, "Income Tax (TDS)": tds}) for m in months]

def itr(person, ay, form, turnover, profit, dep, interest, other, ded, filed):
    a = int(ay[:4])
    gti = profit + other
    return {"kind": "itr", "person": person, "other": other, "ded": ded,
            "fields": {"assessment_year": ay, "itr_form": form, "gross_total_income": gti, "total_income": gti - ded, "filed_on": filed},
            "business": {"year_ended": f"{a}-03-31", "turnover": turnover, "net_profit": profit, "depreciation": dep, "interest": interest}}

def statement(person, months, opening, seed, salary=None, employer="", emi=None, clients=0, per_month=9, cash=None):
    """Rows in date order with a running balance, all in paise. salary: {month: rupees}."""
    r, rows = random.Random(seed), []
    for mo in months:
        def add(day, text, dr=0, cr=0):
            rows.append({"date": f"{mo}-{day:02d}", "narration": text, "debit": dr, "credit": cr})
        if salary and mo in salary:
            add(1, f"NEFT CR SALARY {employer.upper()}", cr=salary[mo] * 100)
        if emi:
            add(5, f"ACH DR {emi[0]} EMI", dr=emi[1] * 100)
        for _ in range(clients):
            add(r.randint(2, 27), f"NEFT CR {r.choice(['ALPHA TRADERS', 'BETA STORES', 'GAMMA AGENCIES'])} INV {r.randint(100, 999)}",
                cr=r.randint(4000000, 16000000))
        if cash:
            add(cash[0], "CASH DEPOSIT SELF BRANCH", cr=cash[1] * 100)
        for _ in range(per_month):
            add(r.randint(2, 28), f"UPI DR {r.choice(['GROCERY', 'FUEL', 'PHARMACY', 'ELECTRICITY', 'MOBILE RECHARGE'])} {r.randint(100000, 999999)}",
                dr=r.randint(9900, 990000))
    rows.sort(key=lambda x: x["date"])
    bal = opening
    for x in rows:
        bal += x["credit"] - x["debit"]
        x["balance"] = bal
    return {"kind": "bank_statement", "person": person, "bank": "Sample Bank of India",
            "fields": {"period_from": months[0], "period_to": months[-1], "opening_balance": opening, "closing_balance": bal, "rows": rows}}

# ------------------------------------------------------------------ salary slip layouts
def _dmy(iso, sep="/", mon=False, y2=False):
    y, m, d = iso.split("-")
    return sep.join((d, MONTHS[int(m) - 1][:3] if mon else m, y[2:] if y2 else y))

def slip_a(t):
    """Two-sided table, figures with paise."""
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 50, f["employer"], 16, bold=True); s.at(40, 70, f"PAY SLIP FOR THE MONTH OF {MONTHS[m - 1].upper()} {y}", 11)
        for k, (a, b) in enumerate((("Employee Name", name), ("PAN", pan), ("Employee Code", "E-00017"),
                                    ("Date of Joining", _dmy(f["date_of_joining"])))):
            s.at(40, 100 + 16 * k, a); s.at(150, 100 + 16 * k, ": " + b)
        s.line(40, 175, 555, 175)
        s.at(45, 190, "Earnings", bold=True); s.at(290, 190, "Amount (Rs)", right=True); s.at(310, 190, "Deductions", bold=True); s.at(550, 190, "Amount (Rs)", right=True)
        s.line(40, 196, 555, 196)
        for k, (a, v) in enumerate(t["earn"].items()):
            s.at(45, 214 + 18 * k, a); s.at(290, 214 + 18 * k, rs(v) + ".00", right=True)
        for k, (a, v) in enumerate(t["ded"].items()):
            s.at(310, 214 + 18 * k, a); s.at(550, 214 + 18 * k, rs(v) + ".00", right=True)
        s.line(40, 278, 555, 278)
        s.at(45, 294, "Gross Earnings"); s.at(290, 294, rs(f["gross_pay"]) + ".00", right=True)
        s.at(310, 294, "Total Deductions"); s.at(550, 294, rs(sum(t["ded"].values())) + ".00", right=True)
        s.at(40, 330, "Net Pay", 13, bold=True); s.at(290, 330, "Rs. " + rs(f["net_pay"]) + ".00", 13, right=True)
        s.end()
    return [draw]

def slip_b(t):
    """One list with a year-to-date column."""
    def draw(s):
        f, (name, pan, _), n = t["fields"], PEOPLE[t["person"]], t["months_paid"]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(180, 50, f["employer"], 15, bold=True); s.at(240, 72, "Salary Statement", 12)
        s.at(40, 104, f"Pay Period: {MONTHS[m - 1][:3]}-{y}"); s.at(330, 104, "Emp. Name: " + name)
        s.at(40, 122, "PAN: " + pan); s.at(330, 122, "DOJ: " + _dmy(f["date_of_joining"], "-", mon=True))
        s.at(40, 160, "Description", bold=True); s.at(390, 160, "This month", right=True, bold=True); s.at(550, 160, "Year to date", right=True, bold=True)
        s.line(40, 166, 555, 166)
        yy = 184
        def row(a, v, bold=False):
            nonlocal yy
            s.at(40, yy, a, bold=bold); s.at(390, yy, rs(v), right=True, bold=bold); s.at(550, yy, rs(v * n), right=True, bold=bold); yy += 18
        for a, v in t["earn"].items():
            row(a, v)
        row("Total Earnings (A)", f["gross_pay"], True); yy += 8
        for a, v in t["ded"].items():
            row(a, v)
        row("Total Deductions (B)", sum(t["ded"].values()), True); yy += 8
        row("Net Salary Payable (A - B)", f["net_pay"], True)
        s.end()
    return [draw]

# ------------------------------------------------------------------ ITR layouts (each two pages)
def itr_a(t):
    """An e-filing acknowledgement, then a computation with the business figures."""
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    a = int(f["assessment_year"][:4])
    def one(s):
        s.at(40, 50, "INCOME TAX RETURN - ACKNOWLEDGEMENT OF FILING", 14, bold=True); s.at(40, 68, "Specimen e-filing record", 9)
        for k, (x, v) in enumerate((("Name", name), ("PAN", pan), ("Assessment Year", f["assessment_year"]), ("Form filed", f["itr_form"]),
                                    ("Filed on", _dmy(f["filed_on"], "-", mon=True)), ("Acknowledgement No.", "SPEC0000123456789"))):
            s.at(40, 100 + 18 * k, x); s.at(200, 100 + 18 * k, ": " + v)
        for k, (x, v) in enumerate((("Gross Total Income", f["gross_total_income"]), ("Deductions under Chapter VI-A", t["ded"]),
                                    ("Total Income", f["total_income"]))):
            s.at(50, 240 + 22 * k, x); s.at(545, 240 + 22 * k, rs(v), right=True)
        s.at(500, 800, "Page 1 of 2", 8)
        s.end()
    def two(s):
        s.at(40, 50, "Income from business or profession", 13, bold=True); s.at(40, 70, f"PAN {pan}    Year ended 31 March {a}", 10)
        yy = 110
        for x, v in (("Gross turnover or receipts", b["turnover"]), ("Interest paid", b["interest"]), ("Depreciation", b["depreciation"]),
                     ("Net profit from business", b["net_profit"]), ("Income from other sources", t["other"]),
                     ("Gross Total Income", f["gross_total_income"]), ("Less: Chapter VI-A", t["ded"]), ("Total Income", f["total_income"])):
            s.at(50, yy, x); s.at(545, yy, rs(v), right=True); yy += 20
        s.at(500, 800, "Page 2 of 2", 8)
        s.end()
    return [one, two]

def itr_b(t):
    """A chartered accountant's computation: financial year beside the assessment year; the form and filing date at the end."""
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    a = int(f["assessment_year"][:4])
    def one(s):
        s.at(40, 50, "COMPUTATION OF TOTAL INCOME", 14, bold=True)
        s.at(40, 74, f"Previous Year (F.Y.) {a - 1}-{a % 100:02d}      Assessment Year (A.Y.) {f['assessment_year']}")
        s.at(40, 92, f"Assessee: {name}      PAN: {pan}", 9.5)
        s.at(420, 120, "Rs", right=True); s.at(545, 120, "Rs", right=True)
        yy = 140
        for x, v, inner in (("Turnover / gross receipts for the year", b["turnover"], True), ("Interest on borrowings debited", b["interest"], True),
                            ("Depreciation u/s 32", b["depreciation"], True), ("Net profit as per profit and loss account", b["net_profit"], False),
                            ("Income from other sources (interest)", t["other"], False), ("Gross Total Income", f["gross_total_income"], False),
                            ("Less: Deductions u/s 80C, 80D", t["ded"], False), ("Total Income (rounded off u/s 288A)", f["total_income"], False)):
            s.at(50, yy, x); s.at(420 if inner else 545, yy, rs(v), right=True); yy += 22
        s.end()
    def two(s):
        s.at(40, 50, "Particulars of the return", 13, bold=True); s.at(40, 72, f"PAN: {pan}")
        s.at(40, 96, f"Return of income filed in Form {f['itr_form']} on {_dmy(f['filed_on'])}")
        s.at(40, 114, "e-filing acknowledgement number SPEC0000123456789")
        s.at(40, 160, "Prepared by: Specimen & Co., Chartered Accountants", 9)
        s.end()
    return [one, two]

# ------------------------------------------------------------------ bank statement layouts
def _pages(rows, first, rest):
    out, i = [rows[:first]], first
    while i < len(rows):
        out.append(rows[i:i + rest]); i += rest
    return out

def stmt_p(t):
    """Debit and credit columns; headings repeated on each page."""
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 30, 38)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 15, bold=True)
                a, b = f["period_from"], f["period_to"]
                s.at(40, y + 22, f"Statement of account from 01/{a[5:]}/{a[:4]} to 28/{b[5:]}/{b[:4]}")
                s.at(40, y + 38, f"Account holder: {name}"); s.at(330, y + 38, f"Account No: {acc}")
                s.at(40, y + 54, f"Opening Balance: Rs {amt(f['opening_balance'])}"); y += 80
            for x, h, r in ((40, "Date", 0), (110, "Narration", 0), (390, "Debit", 1), (470, "Credit", 1), (555, "Balance", 1)):
                s.at(x, y, h, 9.5, right=bool(r), bold=True)
            s.line(40, y + 5, 555, y + 5); y += 19
            for x in part:
                s.at(40, y, _dmy(x["date"]), 9); s.at(110, y, x["narration"], 9)
                if x["debit"]: s.at(390, y, amt(x["debit"]), 9, right=True)
                if x["credit"]: s.at(470, y, amt(x["credit"]), 9, right=True)
                s.at(555, y, amt(x["balance"]), 9, right=True); y += 17
            if i == len(parts) - 1:
                s.at(40, y + 12, f"Closing Balance: Rs {amt(f['closing_balance'])}")
            s.at(500, 800, f"Page {i + 1} of {len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_q(t):
    """Reference number and value date columns, two-digit years, narrations over two lines, totals at the end."""
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts, r = _pages(f["rows"], 20, 26), random.Random(acc)
    def page(i, part):
        def draw(s):
            s.at(400, 40, "Page No .: " + str(i + 1), 8); s.at(40, 40, t["bank"].upper(), 13, bold=True)
            y = 64
            if i == 0:
                s.at(40, y, name, 10); s.at(330, y, f"Account No : {acc}", 9)
                s.at(330, y + 14, f"From : 01/{f['period_from'][5:]}/{f['period_from'][:4]}  To : 28/{f['period_to'][5:]}/{f['period_to'][:4]}", 9); y += 40
            for x, h, a in ((40, "Date", 0), (92, "Narration", 0), (262, "Chq./Ref.No.", 0), (335, "Value Dt", 0), (440, "Withdrawal Amt.", 1),
                            (505, "Deposit Amt.", 1), (570, "Closing Balance", 1)):
                s.at(x, y, h, 7.5, right=bool(a), bold=True)
            s.line(40, y + 4, 570, y + 4); y += 16
            for x in part:
                words = x["narration"].split()
                k = max(2, len(words) - 1) if len(x["narration"]) > 26 else len(words)
                s.at(40, y, _dmy(x["date"], y2=True), 8); s.at(92, y, " ".join(words[:k]), 7.5); s.at(262, y, f"{r.randrange(10 ** 12):016d}", 7)
                s.at(335, y, _dmy(x["date"], y2=True), 8)
                if x["debit"]: s.at(440, y, amt(x["debit"]), 8, right=True)
                if x["credit"]: s.at(505, y, amt(x["credit"]), 8, right=True)
                s.at(570, y, amt(x["balance"]), 8, right=True)
                if words[k:]:
                    s.at(92, y + 10, " ".join(words[k:]), 7.5)
                y += 26
            if i == len(parts) - 1:
                s.at(40, y + 6, "STATEMENT SUMMARY :-", 8, bold=True)
                dr, cr = sum(x["debit"] for x in f["rows"]), sum(x["credit"] for x in f["rows"])
                for k, (h, v) in enumerate((("Opening Balance", amt(f["opening_balance"])), ("Dr Count", sum(x["debit"] > 0 for x in f["rows"])),
                                            ("Cr Count", sum(x["credit"] > 0 for x in f["rows"])), ("Debits", amt(dr)), ("Credits", amt(cr)),
                                            ("Closing Bal", amt(f["closing_balance"])))):
                    s.at(40 + 88 * k, y + 22, h, 8); s.at(40 + 88 * k, y + 34, v, 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_r(t):
    """One amount column with Dr or Cr beside it; opening balance as the first line, carried forward on each page."""
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 28, 34)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 14); s.at(40, y + 20, f"Customer Name  {name}"); s.at(330, y + 20, f"A/c No. {acc}")
                s.at(40, y + 36, f"Period  {MONTHS[int(f['period_from'][5:]) - 1]} {f['period_from'][:4]} to {MONTHS[int(f['period_to'][5:]) - 1]} {f['period_to'][:4]}"); y += 66
            for x, h, a in ((40, "Txn Date", 0), (115, "Particulars", 0), (400, "Amount (Rs)", 1), (415, "Dr/Cr", 0), (555, "Balance (Rs)", 1)):
                s.at(x, y, h, 9, right=bool(a), bold=True)
            y += 18
            s.at(115, y, "Opening Balance" if i == 0 else "Balance brought forward", 9)
            s.at(555, y, amt(f["opening_balance"] if i == 0 else parts[i - 1][-1]["balance"]) + " Cr", 9, right=True); y += 18
            for x in part:
                s.at(40, y, _dmy(x["date"], "-", mon=True), 9); s.at(115, y, x["narration"], 9)
                s.at(400, y, amt(x["debit"] or x["credit"]), 9, right=True); s.at(415, y, "Dr" if x["debit"] else "Cr", 9)
                s.at(555, y, amt(x["balance"]) + " Cr", 9, right=True); y += 18
            s.at(115, y, "Closing Balance" if i == len(parts) - 1 else "Balance carried forward", 9); s.at(555, y, amt(part[-1]["balance"]) + " Cr", 9, right=True)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

LAYOUT = {"slip_a": slip_a, "slip_b": slip_b, "itr_a": itr_a, "itr_b": itr_b, "stmt_p": stmt_p, "stmt_q": stmt_q, "stmt_r": stmt_r}

# ------------------------------------------------------------------ the files: a list of (document, layout)
HALF = ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12")

def _set() -> dict:
    one = slips3(1, "Example Textiles Pvt Ltd", "2022-07-11", 40000, 16000, 12000, 4800, 2000)
    two = slips3(1, "Sample Software Services Limited", "2019-04-01", 90000, 36000, 38500, 10800, 18500)
    pay = {m: 61000 for m in HALF}
    s1 = statement(1, HALF, 4215075, "p", salary=pay, employer="Example Textiles Pvt Ltd", emi=("SPECIMEN FINANCE", 8500))
    s2 = statement(2, HALF, 15730040, "q", clients=4, per_month=10, emi=("SAMPLE CAPITAL", 21000), cash=(9, 48000))
    s3 = statement(2, HALF, 9801010, "r", clients=3, per_month=8, cash=(17, 25000))
    i1 = itr(2, "2025-26", "ITR-3", 6120000, 1105000, 148000, 96000, 42000, 150000, "2025-10-24")
    i2 = itr(2, "2026-27", "ITR-3", 6840000, 1238000, 131500, 88400, 47000, 150000, "2026-09-30")
    return {"P01": dict(docs=[(x, "slip_a") for x in one]), "P02": dict(docs=[(x, "slip_b") for x in two]),
            "P03": dict(docs=[(s1, "stmt_p")]), "P04": dict(docs=[(s2, "stmt_q")], password="SAMP1990"),
            "P05": dict(docs=[(s3, "stmt_r")]), "P06": dict(docs=[(i1, "itr_a"), (i2, "itr_a")]), "P07": dict(docs=[(i1, "itr_b"), (i2, "itr_b")]),
            "P08": dict(docs=[(x, "slip_a") for x in one] + [(s1, "stmt_p")], scan=True),
            "P09": dict(docs=[(i2, "itr_a"), (s2, "stmt_p"), (i1, "itr_b")]),
            "P10": dict(docs=[(one[0], "slip_a"), (one[1], "slip_a"), (slip(3, "Example Textiles Pvt Ltd", "2026-12", "2021-03-01",
                {"Basic": 40000, "HRA": 16000, "Special Allowance": 12000}, {"Provident Fund": 4800, "Professional Tax": 200, "Income Tax (TDS)": 2000}), "slip_a")])}

def scanned(data: bytes, seed: str) -> bytes:
    """The same pages as pictures, tilted and worn, as from an office scanner."""
    import pypdfium2 as pdfium
    from PIL import Image, ImageFilter
    r, b = random.Random(seed), io.BytesIO()
    c = canvas.Canvas(b, pagesize=(W, H), invariant=1)
    for page in pdfium.PdfDocument(data):
        im = page.render(scale=150 / 72).to_pil().convert("L")
        im = im.rotate(r.choice([-1, 1]) * r.uniform(.3, .8), resample=Image.Resampling.BICUBIC, fillcolor=255).filter(ImageFilter.GaussianBlur(.6))
        j = io.BytesIO(); im.save(j, "JPEG", quality=60); j.seek(0)
        c.drawImage(ImageReader(j), 0, 0, W, H); c.showPage()
    c.save()
    return b.getvalue()

def write(sets: dict, layouts: dict, folder: pathlib.Path) -> dict:
    """Draws the files and returns their manifest."""
    folder.mkdir(exist_ok=True)
    out = {}
    for fid, f in sets.items():
        draws, docs = [], []
        for t, lay in f["docs"]:
            d = layouts[lay](t)
            n = len(draws)
            draws += d
            docs.append({"kind": t["kind"], "layout": lay, "person": t["person"], "pages": list(range(n + 1, n + len(d) + 1)),
                         "fields": t["fields"]} | ({"business": t["business"]} if "business" in t else {}))
        data = pdf(draws, f.get("password"))
        if f.get("scan"):
            data = scanned(data, fid)
        (folder / f"{fid}.pdf").write_bytes(data)
        out[fid] = {"file": f"{folder.name}/{fid}.pdf", "sha256": hashlib.sha256(data).hexdigest(), "password": f.get("password"),
                    "scan": bool(f.get("scan")), "documents": docs}
    return out

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "expected.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
