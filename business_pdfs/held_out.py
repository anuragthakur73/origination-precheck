# Held-out business PDFs, set 1 (ADR-031): ten layouts drawn AFTER business-text-v1 and certificates-v1 were committed; see the commit order.
#
# run: python -m business_pdfs.held_out    writes business_pdfs/held_out.json and business_pdfs/held_out/*.pdf
#
#   pl_c    vertical with the cost of goods worked out inside it, closing stock taken off there; headings "F.Y. 2025-26"; two pages
#   pl_d    two-sided without "To" and "By", this year first, "Rs." and paise on every amount; the accountant's name with no "For"
#   bs_c    "Sources of funds" and "Application of funds", schedule letters; the capital account on a page of its own
#   bs_d    two-sided, "As at 31st March 2026" headings, the figures in thousands, drawings in brackets
#   comp_c  numbered groups, "Profit as per books of account", paise, the rounding line u/s 288A
#   comp_d  a ruled form: assessment year in a box at the top, lines before their headings' totals
#   gst_c   labels above their values, two to a row
#   gst_d   labels over two lines, the date of issue at the foot
#   udy_c   the older certificate: one enterprise type, no classification years
#   udy_d   the years oldest first, a date of printing at the foot
import json, pathlib

from business_pdfs import build as Z
from business_pdfs.build import ADDRESS, CA, CONSTITUTION, TYPE, WHO, books, gst, returns, total, udyam
from pdf_docs import build as B
from pdf_docs.build import _dmy, write
from slips.build import rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out"

def n(v, unit, paise=False, nil="-"):
    if not v:
        return nil
    if unit == "lakhs":
        return f"{v / 100000:.2f}"
    if unit == "thousands":
        return rs(v // 1000)
    return rs(v) + (".00" if paise else "")

def fy(iso):
    y = int(iso[:4])
    return f"F.Y. {y - 1}-{y % 100:02d}"

def pl_c(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def put(s, y, label, a, b, bold=False, x=40):
        s.at(x, y, label, bold=bold); s.at(440, y, n(a, u), right=True, bold=bold); s.at(550, y, n(b, u), right=True, bold=bold)
    def head(s, title):
        s.at(200, 46, trade, 14, bold=True); s.at(200, 62, f"Proprietor: {name}", 9); s.at(160, 84, title, 12, bold=True)
        s.at(550, 100, "₹ in lakhs".replace("₹", "Rs.") if u == "lakhs" else "Figures in Rupees", 8.5, right=True)
        s.at(40, 120, "Particulars", bold=True); s.at(440, 120, fy(f["year_ended"]), right=True, bold=True); s.at(550, 120, fy(f["previous_year_ended"]), right=True, bold=True)
    pick = lambda rows, *names: [r for r in rows if r["label"] in names]
    goods = pick(f["expenses"], "Opening stock", "Purchases"); rest = [r for r in f["expenses"] if r not in goods]
    close, sales = pick(f["income"], "Closing stock"), f["income"][0]
    other = [r for r in f["income"] if r is not sales and r not in close]
    cogs = {k: total(goods, k) - total(close, k) for k in ("amount", "previous")}
    def one(s):
        head(s, "Statement of Profit and Loss")
        put(s, 140, sales["label"], sales["amount"], sales["previous"]); s.at(40, 160, "Less: Cost of goods sold", bold=True); y = 177
        for r in goods:
            put(s, y, r["label"], r["amount"], r["previous"], x=60); y += 17
        for r in close:
            put(s, y, "Less: " + r["label"], r["amount"], r["previous"], x=60); y += 17
        put(s, y, "Cost of goods sold", cogs["amount"], cogs["previous"], True); y += 22
        put(s, y, "Gross Profit", sales["amount"] - cogs["amount"], sales["previous"] - cogs["previous"], True); y += 22
        for r in other:
            put(s, y, "Add: " + r["label"], r["amount"], r["previous"]); y += 17
        s.at(500, 800, "Page 1 of 2", 8); s.end()
    def two(s):
        head(s, "Statement of Profit and Loss (continued)")
        s.at(40, 140, "Less: Operating expenses", bold=True); y = 157
        for r in rest:
            put(s, y, r["label"], r["amount"], r["previous"], x=60); y += 17
        put(s, y, "Total operating expenses", total(rest), total(rest, "previous"), True); y += 22
        put(s, y, "Net Profit before tax", f["net_profit"], f["net_profit_previous"], True)
        Z.signed(s, y + 40, trade)
        s.at(500, 800, "Page 2 of 2", 8); s.end()
    return [one, two]

def pl_d(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 44, f"{trade} (Prop: {name})", 12, bold=True)
        s.at(40, 64, f"PROFIT & LOSS A/C FOR THE YEAR ENDED ON {Z.dots(f['year_ended'])}", 11, bold=True)
        X = ((40, (226, 292), "EXPENSES", f["expenses"]), (302, (488, 556), "INCOME", f["income"]))
        for x, (a, b), h, _ in X:
            s.at(x, 92, h, 8, bold=True); s.at(a, 92, Z.dots(f["year_ended"]), 8, right=True, bold=True); s.at(b, 92, Z.dots(f["previous_year_ended"]), 8, right=True, bold=True)
            s.at(a, 103, "Rs. P.", 7, right=True); s.at(b, 103, "Rs. P.", 7, right=True)
        for x, (a, b), _, rows in X:
            rows = rows + ([{"label": "Net Profit", "amount": f["net_profit"], "previous": f["net_profit_previous"]}] if x == 40 else [])
            for k, r in enumerate(rows):
                s.at(x, 120 + 16 * k, r["label"], 7.5); s.at(a, 120 + 16 * k, n(r["amount"], "rupees", True), 7.5, right=True); s.at(b, 120 + 16 * k, n(r["previous"], "rupees", True), 7.5, right=True)
        for x, (a, b), _, _ in X:
            s.at(x, 290, "TOTAL", 8, bold=True); s.at(a, 290, n(total(f["income"]), "rupees", True), 8, right=True, bold=True); s.at(b, 290, n(total(f["income"], "previous"), "rupees", True), 8, right=True, bold=True)
        s.at(40, 330, "As per our report of even date attached", 8.5); s.at(40, 350, CA, 9, bold=True); s.at(40, 362, "Chartered Accountants", 9); s.at(40, 392, "(A. Specimen) Partner", 8.5)
        s.at(420, 350, f"For {trade}", 9); s.at(420, 392, "Proprietor", 8.5); s.at(40, 410, "Date: 20.08.2026", 8.5)
        s.end()
    return [draw]

def bs_c(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def put(s, y, label, a, b, bold=False, x=40, sch=""):
        s.at(x, y, label, bold=bold); s.at(330, y, sch); s.at(440, y, n(a, u), right=True, bold=bold); s.at(550, y, n(b, u), right=True, bold=bold)
    def heads(s, y):
        s.at(40, y, "PARTICULARS", 9, bold=True); s.at(320, y, "Schedule", 9, bold=True); s.at(440, y, "31-03-2026", 9, right=True, bold=True); s.at(550, y, "31-03-2025", 9, right=True, bold=True)
    li, at = f["liabilities"], f["assets"]
    current = [r for r in li if r["label"] in ("Sundry creditors", "Expenses payable", "Term loan instalments due within 12 months")]
    funds = [r for r in li if r not in current]
    def one(s):
        s.at(40, 46, trade, 13, bold=True); s.at(40, 62, f"Name of proprietor: {name}", 9); s.at(400, 62, f"PAN: {pan}", 9)
        s.at(40, 86, "BALANCE SHEET AS ON 31-03-2026", 12, bold=True); s.at(550, 100, "(Amount in Rs.)" if u == "rupees" else "(Rs. in Lakhs)", 8.5, right=True)
        heads(s, 118); y, letters = 138, iter("ABCDEFGHIJKLMN")
        for title, rows in (("SOURCES OF FUNDS", funds), ("Current liabilities", current), ("APPLICATION OF FUNDS", at)):
            s.at(40, y, title, bold=True); y += 17
            for r in rows:
                put(s, y, r["label"], r["amount"], r["previous"], x=54, sch=next(letters)); y += 17
            if title != "SOURCES OF FUNDS":
                put(s, y, "TOTAL", total(li if title[0] == "C" else at), total(li if title[0] == "C" else at, "previous"), True); y += 24
        Z.signed(s, y + 16, trade); s.end()
    def two(s):
        s.at(40, 46, trade, 13, bold=True); s.at(40, 70, "SCHEDULE A : CAPITAL ACCOUNT", 11, bold=True); heads(s, 100)
        for k, (label, key) in enumerate((("Balance as per last balance sheet", "opening_capital"), ("Add: Net profit transferred from Profit & Loss A/c", "profit_to_capital"), ("Less: Drawings during the year", "drawings"))):
            put(s, 120 + 17 * k, label, f[key], f[key + "_previous"])
        put(s, 175, "Balance carried to Balance Sheet", li[0]["amount"], li[0]["previous"], True)
        s.end()
    return [one, two]

def bs_d(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(200, 44, trade, 13, bold=True); s.at(215, 58, f"(Proprietor - {name})", 8.5); s.at(190, 78, "Balance Sheet", 12, bold=True); s.at(556, 78, "Rs. in thousands" if u == "thousands" else "Amount in Rs.", 8, right=True)
        L, R = (222, 288), (490, 556)
        for x, xs, h in ((40, L, "Capital & Liabilities"), (302, R, "Properties & Assets")):
            s.at(x, 100, h, 8, bold=True)
            for e, d in zip(xs, ("31st March 2026", "31st March 2025")):
                s.at(e, 100, d, 6.8, right=True, bold=True)
        def put(y, x, xs, label, a, b, bold=False, neg=False):
            w = (lambda v: f"({n(v, u)})") if neg else (lambda v: n(v, u))
            s.at(x, y, label, 7.5, bold=bold); s.at(xs[0], y, w(a), 8, right=True, bold=bold); s.at(xs[1], y, w(b), 8, right=True, bold=bold)
        y = 118
        s.at(40, y, "Capital A/c of the Proprietor", 8, bold=True); y += 14
        put(y, 46, L, "Opening Capital", f["opening_capital"], f["opening_capital_previous"]); put(y + 14, 46, L, "Add: Profit for the year", f["profit_to_capital"], f["profit_to_capital_previous"])
        put(y + 28, 46, L, "Less: Drawings", f["drawings"], f["drawings_previous"], neg=True); y += 42
        for r in f["liabilities"]:
            put(y, 40, L, r["label"], r["amount"], r["previous"]); y += 14
        for k, r in enumerate(f["assets"]):
            put(118 + 14 * k, 302, R, r["label"], r["amount"], r["previous"])
        for x, xs in ((40, L), (302, R)):
            put(y + 6, x, xs, "Total", total(f["assets"]), total(f["assets"], "previous"), True)
        s.at(40, y + 46, f"For M/s {CA}, Chartered Accountants", 8.5); s.at(400, y + 46, f"For {trade}", 8.5); s.at(400, y + 76, "Proprietor", 8.5); s.end()
    return [draw]

def comp_c(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        for k, (a, b) in enumerate((("Name", name), ("P.A.N.", pan), ("Status", "Individual"), ("A.Y.", f["assessment_year"]), ("Year ended", f"31.03.{f['assessment_year'][:4]}"))):
            s.at(40, 44 + 14 * k, a, 9); s.at(150, 44 + 14 * k, b, 9)
        s.at(180, 130, "Computation of Total Income", 13, bold=True); y = 156
        def put(label, v=None, x=60, bold=False):
            nonlocal y
            s.at(x, y, label, 9.5, bold=bold)
            if v is not None: s.at(540, y, n(v, "rupees", True), 9.5, right=True, bold=bold)
            y += 16
        put("(i) Income under the head Business", x=40, bold=True); put("Profit as per books of account", f["net_profit"])
        for r in f["added"]: put("Add : " + r["label"], r["amount"])
        for r in f["deducted"]: put("Less : " + r["label"], r["amount"])
        put("Business income", f["business_income"], bold=True); put("(ii) Income from other sources", x=40, bold=True)
        for r in f["other_income"]: put(r["label"], r["amount"])
        put("Gross Total Income", f["gross_total_income"], x=40, bold=True); put("Less : Deductions under chapter VI-A (80C, 80D)", f["deductions"]); put("Total Income", f["total_income"], x=40, bold=True)
        put("Total Income rounded off u/s 288A", f["total_income"], x=40, bold=True); put("Tax payable as per normal provisions", 100000, x=40); s.end()
    return [draw]

def comp_d(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 48, "STATEMENT OF INCOME", 13, bold=True); s.at(300, 48, f"Assessment Year : {f['assessment_year']}", 10); s.line(40, 56, 555, 56)
        s.at(40, 72, f"Name of the assessee : {name}", 9); s.at(300, 72, f"PAN : {pan}", 9); s.line(40, 80, 555, 80)
        s.at(40, 96, "Particulars", bold=True); s.at(440, 96, "Amount", right=True, bold=True); s.at(550, 96, "Amount", right=True, bold=True); y = 116
        def put(label, inner=None, outer=None, bold=False):
            nonlocal y
            s.at(44, y, label, 9.5, bold=bold)
            if inner is not None: s.at(440, y, n(inner, "rupees"), 9.5, right=True)
            if outer is not None: s.at(550, y, n(outer, "rupees"), 9.5, right=True)
            y += 17
        put("PROFITS AND GAINS OF BUSINESS OR PROFESSION", bold=True); put("Net profit before tax as per P & L a/c", f["net_profit"])
        for r in f["added"]: put("Add: " + r["label"], r["amount"])
        put("Total", f["net_profit"] + total(f["added"]))
        for r in f["deducted"][:-1]: put("Less: " + r["label"], r["amount"])
        put("Less: " + f["deducted"][-1]["label"], f["deducted"][-1]["amount"], f["business_income"])
        put("Income from business", None, f["business_income"]); put("INCOME FROM OTHER SOURCES", bold=True)
        for r in f["other_income"]: put(r["label"], r["amount"], r["amount"])
        put("GROSS TOTAL INCOME", None, f["gross_total_income"], True); put("Less: Deduction under section 80C", None, f["deductions"]); put("TAXABLE INCOME", None, f["total_income"], True); s.end()
    return [draw]

def gst_c(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 50, "Government of India", 10); s.at(40, 68, "Form GST REG-06 - Registration Certificate", 13, bold=True)
        rows = ((("Registration Number", t["number"]), ("Legal Name", t["legal"])), (("Trade Name, if any", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]])),
                (("Address of Principal Place of Business", ADDRESS), ("Date of Liability", _dmy(f["liability_from"]))),
                (("Period of Validity", f"From {_dmy(f['valid_from'])} To {'NA' if f['valid_to'] == 'none' else _dmy(f['valid_to'])}"), ("Type of Registration", TYPE[f["registration_type"]])),
                (("Particulars of Approving Authority", "Specimen Officer"), ("Date of issue of Certificate", _dmy(f["issued_on"]))))
        for k, row in enumerate(rows):
            for x, (a, b) in zip((40, 320), row):
                s.at(x, 100 + 40 * k, a, 8.5, bold=True); s.at(x, 114 + 40 * k, b, 10)
        s.end()
    return [draw]

def gst_d(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(210, 50, "Form GST REG-06", 13, bold=True); s.at(200, 68, "Registration Certificate", 12, bold=True); s.at(40, 96, "Registration Number"); s.at(260, 96, t["number"])
        y = 120
        for k, (a, a2, b) in enumerate((("Legal Name", "", t["legal"]), ("Trade Name, if", "any", t["trade"]), ("Constitution of", "Business", CONSTITUTION[f["constitution"]]),
                                        ("Address of Principal", "Place of Business", ADDRESS), ("Date of Liability", "", _dmy(f["liability_from"], "-")),
                                        ("Date of Validity", "", f"{_dmy(f['valid_from'], '-')} to {'Not Applicable' if f['valid_to'] == 'none' else _dmy(f['valid_to'], '-')}"), ("Type of", "Registration", TYPE[f["registration_type"]]))):
            s.at(40, y, f"{k + 1}"); s.at(70, y, a); s.at(260, y, b)
            if a2: s.at(70, y + 12, a2); y += 12
            y += 20
        s.at(40, y + 40, f"Date of issue of Certificate - {_dmy(f['issued_on'], '-')}"); s.end()
    return [draw]

def udy_c(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 46, "Ministry of Micro, Small and Medium Enterprises", 9); s.at(150, 70, "UDYAM REGISTRATION CERTIFICATE", 14, bold=True)
        for k, (a, b) in enumerate((("UDYAM REGISTRATION NUMBER", t["number"]), ("NAME OF ENTERPRISE", t["trade"]), ("TYPE OF ENTERPRISE *", f["enterprise_type"].upper()), ("MAJOR ACTIVITY", f["major_activity"].upper()),
                                    ("SOCIAL CATEGORY OF ENTREPRENEUR", "SPECIMEN"), ("NAME OF UNIT(S)", t["trade"]), ("OFFICIAL ADDRESS OF ENTERPRISE", ADDRESS),
                                    ("DATE OF INCORPORATION", _dmy(f["incorporated_on"], "-")), ("DATE OF COMMENCEMENT OF BUSINESS", _dmy(f["commenced_on"], "-")), ("DATE OF UDYAM REGISTRATION", _dmy(f["registered_on"], "-")))):
            s.at(40, 110 + 24 * k, a, 9, bold=True); s.at(290, 110 + 24 * k, b)
        s.at(40, 370, "* In case of graduation (upward/reverse) of status of an enterprise, the benefit of the Government Schemes will be availed as per the provisions of the notification.", 6.5); s.end()
    return [draw]

def udy_d(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 50, "UDYAM REGISTRATION CERTIFICATE", 13, bold=True); s.at(40, 74, f"Udyam Registration Number: {t['number']}"); s.at(40, 92, f"Name of Enterprise: {t['trade']}")
        s.at(40, 118, "Type of Enterprise", bold=True)
        for x, h in ((40, "Classification Year"), (200, "Enterprise Type"), (340, "Classification Date")):
            s.at(x, 136, h, 9, bold=True)
        y = 152
        for yr, size, on in reversed(t["history"]):
            for x, v in ((40, yr), (200, size.upper()), (340, _dmy(on, "-", mon=True))):
                s.at(x, y, v, 9)
            y += 14
        for a, b in (("Major Activity", f["major_activity"].upper()), ("Gender", "Specimen"), ("Date of Incorporation / Registration of Enterprise", _dmy(f["incorporated_on"], "-", mon=True)),
                     ("Date of Commencement of Production / Business", _dmy(f["commenced_on"], "-", mon=True)), ("Date of Udyam Registration", _dmy(f["registered_on"], "-", mon=True))):
            y += 20
            s.at(40, y, a); s.at(330, y, b)
        s.at(40, y + 60, "Date of printing: 02-Jan-2027", 8); s.end()
    return [draw]

LAYOUT = {"pl_c": pl_c, "pl_d": pl_d, "bs_c": bs_c, "bs_d": bs_d, "comp_c": comp_c, "comp_d": comp_d, "gst_c": gst_c, "gst_d": gst_d, "udy_c": udy_c, "udy_d": udy_d,
          "itr_a": B.itr_a, "itr_b": B.itr_b}
NAMES = {"Depreciation as per books": "Depreciation debited to profit and loss account", "Depreciation as per Income-tax Act": "Depreciation allowable u/s 32", "Expenses disallowed": "Donations and penalties disallowed",
         "Interest on savings and deposits": "Interest on fixed deposits", "Sales": "Sales and service charges", "Sundry debtors": "Sundry debtors (considered good)", "Cash and bank balances": "Cash in hand and at bank"}

def _thousands(d):
    d["fields"]["unit"] = "thousands"
    return d

def _set() -> dict:
    a, b, c, d = books("F08", 1, NAMES), books("F06", 1), books("F04", 1, NAMES), books("F07", 2)
    old = udyam(1, major_activity="services", incorporated_on="2009-08-17", commenced_on="2009-09-01", registered_on="2020-11-06")
    old["fields"]["classification_year"] = None
    grown = udyam(2, major_activity="manufacturing", history=(("2025-26", "small", "2025-04-11"), ("2024-25", "micro", "2024-05-06"), ("2023-24", "micro", "2023-05-09")))
    g1, g2 = gst(1, constitution="llp", issued_on="2019-03-08", liability_from="2019-02-20", valid_from="2019-03-05"), gst(2, registration_type="casual", valid_from="2026-11-01", valid_to="2027-01-29", liability_from="2026-11-01", issued_on="2026-10-28")
    r = returns("F07", 2)
    whole = [(d["profit_and_loss"], "pl_c"), (d["balance_sheet"], "bs_c"), (d["computation"], "comp_c"), (d["computation_previous"], "comp_c"), (r[0], "itr_b"), (r[1], "itr_b"), (gst(2), "gst_d"), (udyam(2), "udy_d")]
    e = books("F05", 2)
    return {"H01": dict(docs=[(a["profit_and_loss"], "pl_c"), (a["balance_sheet"], "bs_c"), (a["computation"], "comp_c"), (a["computation_previous"], "comp_c")]),
            "H02": dict(docs=[(c["profit_and_loss"], "pl_d"), (_thousands(c["balance_sheet"]), "bs_d"), (c["computation"], "comp_d"), (c["computation_previous"], "comp_d")]),
            "H03": dict(docs=[(b["profit_and_loss"], "pl_c"), (b["balance_sheet"], "bs_c")]), "H04": dict(docs=[(g1, "gst_c"), (old, "udy_c")]), "H05": dict(docs=[(g2, "gst_d"), (grown, "udy_d")]),
            "H06": dict(docs=whole), "H07": dict(docs=[(g2, "gst_c"), (gst(3), "gst_d")]), "H08": dict(docs=[(e["profit_and_loss"], "pl_d"), (_thousands(e["balance_sheet"]), "bs_d"), (e["computation"], "comp_d")]),
            "H09": dict(docs=[(e["profit_and_loss"], "pl_d"), (e["computation_previous"], "comp_c"), (g1, "gst_c"), (grown, "udy_d")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "business-text-v1, certificates-v1", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
