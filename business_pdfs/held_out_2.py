# Held-out business PDFs, set 2 (ADR-031): ten more layouts, drawn AFTER business-text-v2 was committed; see the commit order.
#
# run: python -m business_pdfs.held_out_2    writes business_pdfs/held_out_2.json and business_pdfs/held_out_2/*.pdf
#
#   pl_e    vertical with roman numerals, "Year ended" over each date, "Total revenue (I + II)", "Profit before tax"
#   pl_f    two-sided with last year's figures to the LEFT of the particulars, as many accountants still print it
#   bs_e    vertical, equity and liabilities, a total under each group, the capital account beneath with "Withdrawals"
#   bs_f    two-sided with last year to the left of the particulars, the capital account in a box under it
#   comp_e  assessment year in the title, the sections 80C and 80D each on a line, "Net taxable income"
#   comp_f  "Rs." before every amount, dotted leaders, business income named "Income from business/profession"
#   gst_e   a colon in a column of its own, the two ends of the validity on two lines
#   gst_f   three columns: number, label, value, in small capitals, dates with month names
#   udy_e   labels over two lines, a classification table with its heading over two lines
#   udy_f   a colon in a column of its own, "Enterprise Type : Small (2025-26)"
import json, pathlib

from business_pdfs import build as Z
from business_pdfs.build import ADDRESS, CA, CONSTITUTION, TYPE, WHO, books, gst, returns, total, udyam
from business_pdfs.held_out import n
from pdf_docs import build as B
from pdf_docs.build import _dmy, write

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_2"

def pl_e(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(40, 46, f"M/S. {trade}", 13, bold=True); s.at(40, 62, f"PROP. {name}", 9); s.at(40, 84, "Statement of Profit & Loss for the year ended 31st March, 2026", 11, bold=True)
        s.at(556, 100, "(Rupees in lakhs)" if u == "lakhs" else "(In Rupees)", 8.5, right=True)
        s.at(80, 122, "Particulars", 9, bold=True); s.at(355, 122, "Note No.", 9, bold=True)
        for x, d in ((465, "31.03.2026"), (556, "31.03.2025")):
            s.at(x, 114, "Year ended", 8.5, right=True, bold=True); s.at(x, 126, d, 9, right=True, bold=True)
        y = 146
        def put(no, label, a=None, b=None, bold=False, note=""):
            nonlocal y
            s.at(44, y, no, 9); s.at(80, y, label, 9.5, bold=bold); s.at(368, y, note, 9)
            if a is not None:
                s.at(465, y, n(a, u), 9.5, right=True, bold=bold); s.at(556, y, n(b, u), 9.5, right=True, bold=bold)
            y += 16
        inc, exp = f["income"], f["expenses"]
        put("I", "Revenue from operations:", bold=True); put("", inc[0]["label"], inc[0]["amount"], inc[0]["previous"], note="12")
        put("II", "Other income and stock:", bold=True)
        for r in inc[1:]: put("", r["label"], r["amount"], r["previous"], note="13")
        put("III", "Total revenue (I + II)", total(inc), total(inc, "previous"), True); y += 6
        put("IV", "Expenses:", bold=True)
        for k, r in enumerate(exp): put("", r["label"], r["amount"], r["previous"], note=str(14 + k))
        put("", "Total expenses (IV)", total(exp), total(exp, "previous"), True); y += 6
        put("V", "Profit before tax (III - IV)", f["net_profit"], f["net_profit_previous"], True)
        s.at(80, y + 6, "Notes 1 to 25 form part of these accounts.", 8)
        Z.signed(s, y + 40, trade); s.end()
    return [draw]

def _left(s, y, L, R, h, size=8.5):
    """Headings of a two-sided account with last year to the left of the particulars."""
    for (a, x, b), t in ((L, h[0]), (R, h[1])):
        s.at(a, y, "31.03.2025", size, right=True, bold=True); s.at(x, y, t, size, bold=True); s.at(b, y, "31.03.2026", size, right=True, bold=True)

LEFT, RIGHT = (92, 100, 292), (352, 360, 556)

def pl_f(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(200, 44, trade, 13, bold=True); s.at(190, 60, f"Proprietor : {name}", 9); s.at(120, 78, "Trading, Profit and Loss Account for the year ended 31.03.2026", 11, bold=True); s.at(556, 92, "Amount in Rs.", 8, right=True)
        _left(s, 110, LEFT, RIGHT, ("Particulars", "Particulars"))
        for (a, x, b), rows, pre in ((LEFT, f["expenses"] + [{"label": "Net Profit c/o to Capital A/c", "amount": f["net_profit"], "previous": f["net_profit_previous"]}], "To "), (RIGHT, f["income"], "By ")):
            for k, r in enumerate(rows):
                y = 128 + 15 * k
                s.at(a, y, n(r["previous"], u), 8, right=True); s.at(x, y, pre + r["label"], 8); s.at(b, y, n(r["amount"], u), 8, right=True)
            s.at(a, 290, n(total(f["income"], "previous"), u), 8, right=True, bold=True); s.at(x, 290, "Total", 8, bold=True); s.at(b, 290, n(total(f["income"]), u), 8, right=True, bold=True)
        Z.signed(s, 330, trade); s.end()
    return [draw]

GROUPS = (("Shareholders' or proprietor's funds", ("Proprietor's capital account",)), ("Non-current liabilities", ("Term loan from bank",)),
          ("Current liabilities", ("Term loan instalments due within 12 months", "Cash credit from bank", "Sundry creditors", "Expenses payable")))

def bs_e(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(40, 44, f"M/S. {trade}", 13, bold=True); s.at(40, 58, f"PROP. {name}", 9); s.at(40, 76, "Balance Sheet as at 31st March, 2026", 11, bold=True); s.at(556, 90, "(Rupees in lakhs)" if u == "lakhs" else "(In Rupees)", 8.5, right=True)
        y = 104
        def head(label):
            nonlocal y
            s.at(40, y, label, 9, bold=True); s.at(465, y, "As at 31.03.2026", 8.5, right=True, bold=True); s.at(556, y, "As at 31.03.2025", 8.5, right=True, bold=True); y += 15
        def put(label, a=None, b=None, bold=False, x=60):
            nonlocal y
            s.at(x, y, label, 9, bold=bold)
            if a is not None: s.at(465, y, n(a, u), 9, right=True, bold=bold); s.at(556, y, n(b, u), 9, right=True, bold=bold)
            y += 14.5
        head("Particulars"); put("EQUITY AND LIABILITIES", bold=True, x=40)
        for title, names in GROUPS:
            rows = [r for r in f["liabilities"] if r["label"] in names]
            if rows:
                put(title, bold=True, x=48)
                for r in rows: put(r["label"], r["amount"], r["previous"])
                put(f"Total {title.lower()}", total(rows), total(rows, "previous"), True)
        put("TOTAL EQUITY AND LIABILITIES", total(f["liabilities"]), total(f["liabilities"], "previous"), True, 40); y += 6
        put("ASSETS", bold=True, x=40)
        for title, rows in (("Non-current assets", f["assets"][:2]), ("Current assets", f["assets"][2:])):
            put(title, bold=True, x=48)
            for r in rows: put(r["label"], r["amount"], r["previous"])
            put(f"Total {title.lower()}", total(rows), total(rows, "previous"), True)
        put("TOTAL ASSETS", total(f["assets"]), total(f["assets"], "previous"), True, 40); y += 14
        s.at(40, y, "Note 1 - Proprietor's Capital Account", 9.5, bold=True); y += 15
        head("Particulars")
        for label, k in (("Balance at the beginning of the year", "opening_capital"), ("Add: Profit for the year", "profit_to_capital"), ("Less: Withdrawals", "drawings")):
            put(label, f[k], f[k + "_previous"])
        cap = f["liabilities"][0]
        put("Balance at the end of the year", cap["amount"], cap["previous"], True); Z.signed(s, y + 24, trade); s.end()
    return [draw]

def bs_f(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(200, 44, trade, 13, bold=True); s.at(190, 60, f"Proprietor : {name}", 9); s.at(190, 78, "Balance Sheet as on 31.03.2026", 11, bold=True); s.at(556, 92, "Amount in Rs.", 8, right=True)
        _left(s, 110, LEFT, RIGHT, ("Liabilities", "Assets"))
        for (a, x, b), rows in ((LEFT, f["liabilities"]), (RIGHT, f["assets"])):
            for k, r in enumerate(rows):
                y = 128 + 15 * k
                s.at(a, y, n(r["previous"], u), 8, right=True); s.at(x, y, r["label"], 7 if len(r["label"]) > 34 else 8); s.at(b, y, n(r["amount"], u), 8, right=True)
            s.at(a, 230, n(total(rows, "previous"), u), 8, right=True, bold=True); s.at(x, 230, "Total", 8, bold=True); s.at(b, 230, n(total(rows), u), 8, right=True, bold=True)
        s.at(40, 270, "Capital Account", 10, bold=True)
        a, x, b = 92, 100, 292
        s.at(a, 286, "31.03.2025", 8.5, right=True, bold=True); s.at(x, 286, "Particulars", 8.5, bold=True); s.at(b, 286, "31.03.2026", 8.5, right=True, bold=True)
        cap = f["liabilities"][0]
        for k, (label, v, w) in enumerate((("Opening Balance", f["opening_capital"], f["opening_capital_previous"]), ("Add : Net Profit", f["profit_to_capital"], f["profit_to_capital_previous"]),
                                           ("Less : Drawings", f["drawings"], f["drawings_previous"]), ("Closing Balance", cap["amount"], cap["previous"]))):
            s.at(a, 304 + 15 * k, n(w, u), 8, right=True); s.at(x, 304 + 15 * k, label, 8); s.at(b, 304 + 15 * k, n(v, u), 8, right=True)
        Z.signed(s, 400, trade); s.end()
    return [draw]

def comp_e(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 46, name, 12, bold=True); s.at(40, 62, f"PAN: {pan}"); s.at(40, 86, f"Computation of Total Income for A.Y. {f['assessment_year']}", 12, bold=True); y = 116
        def put(label, inner=None, outer=None, bold=False, x=50):
            nonlocal y
            s.at(x, y, label, 9.5, bold=bold)
            if inner is not None: s.at(430, y, n(inner, "rupees"), 9.5, right=True)
            if outer is not None: s.at(550, y, n(outer, "rupees"), 9.5, right=True, bold=bold)
            y += 16
        put("Income from Business & Profession", bold=True, x=40); put("Profit as per Profit & Loss Account", f["net_profit"]); put("Add: Inadmissible items", bold=True)
        for r in f["added"]: put(r["label"], r["amount"], x=66)
        put("Less: Admissible items", bold=True)
        for r in f["deducted"]: put(r["label"], r["amount"], x=66)
        put("Profits and gains of business or profession", None, f["business_income"], True); put("Income from Other Sources", bold=True, x=40)
        for r in f["other_income"]: put(r["label"], None, r["amount"])
        put("Gross Total Income", None, f["gross_total_income"], True, 40); put("Deductions under Chapter VI-A", bold=True); put("Section 80C", f["deductions"] - 25000, x=66); put("Section 80D", 25000, x=66)
        put("Total deductions under Chapter VI-A", None, f["deductions"]); put("Net Taxable Income", None, f["total_income"], True, 40); s.end()
    return [draw]

def comp_f(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(200, 46, "COMPUTATION OF INCOME", 13, bold=True); s.at(40, 74, f"Name: {name}", 9.5); s.at(300, 74, f"PAN: {pan}", 9.5); s.at(40, 90, f"Asst. Year: {f['assessment_year']}   (A.Y. {f['assessment_year']})", 9.5); y = 122
        def put(label, v):
            nonlocal y
            s.at(40, y, label + " " + "." * int((420 - len(label) * 5) / 2.8), 9.5); s.at(540, y, "Rs. " + n(v, "rupees"), 9.5, right=True); y += 18
        put("Net profit as per P&L account", f["net_profit"])
        for r in f["added"]: put("Add: " + r["label"], r["amount"])
        for r in f["deducted"]: put("Less: " + r["label"], r["amount"])
        put("Income from business/profession", f["business_income"])
        for r in f["other_income"]: put("Add: " + r["label"], r["amount"])
        put("Gross total income", f["gross_total_income"]); put("Less: Chapter VI-A deductions", f["deductions"]); put("Total taxable income", f["total_income"]); s.end()
    return [draw]

def gst_e(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(180, 50, "GOVERNMENT OF INDIA", 10); s.at(200, 66, "Form GST REG-06", 12, bold=True); s.at(180, 84, "Registration Certificate", 12, bold=True); y = 116
        for a, b in (("Registration Number", t["number"]), ("Legal Name", t["legal"]), ("Trade Name, if any", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]]), ("Address of Principal Place of Business", ADDRESS),
                     ("Date of Liability", _dmy(f["liability_from"], ".")), ("Period of Validity", "From  " + _dmy(f["valid_from"], ".")), ("", "To  " + ("Not Applicable" if f["valid_to"] == "none" else _dmy(f["valid_to"], "."))),
                     ("Type of Registration", TYPE[f["registration_type"]]), ("Date of issue of Certificate", _dmy(f["issued_on"], "."))):
            s.at(40, y, a)
            if a: s.at(250, y, ":")
            s.at(270, y, b); y += 20
        s.end()
    return [draw]

def gst_f(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    d = lambda i: _dmy(i, " ", mon=True)
    def draw(s):
        s.at(150, 50, "FORM GST REG-06 : REGISTRATION CERTIFICATE", 12, bold=True); s.at(40, 78, f"GSTIN {t['number']}", 11, bold=True); y = 110
        for k, (a, b) in enumerate((("LEGAL NAME", t["legal"]), ("TRADE NAME", t["trade"]), ("CONSTITUTION OF BUSINESS", CONSTITUTION[f["constitution"]].upper()), ("PRINCIPAL PLACE OF BUSINESS", ADDRESS), ("DATE OF LIABILITY", d(f["liability_from"])),
                                    ("PERIOD OF VALIDITY", f"{d(f['valid_from'])} to {'N.A.' if f['valid_to'] == 'none' else d(f['valid_to'])}"), ("TYPE OF REGISTRATION", TYPE[f["registration_type"]].upper()), ("DATE OF ISSUE", d(f["issued_on"])))):
            s.at(40, y, f"({k + 1})", 9); s.at(70, y, a, 8.5); s.at(290, y, b, 9.5); s.line(40, y + 6, 555, y + 6); y += 22
        s.at(40, y + 10, "This is a system generated certificate issued on the basis of approval of the application.", 8); s.end()
    return [draw]

def udy_e(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(150, 50, "UDYAM REGISTRATION CERTIFICATE", 14, bold=True); y = 90
        def put(a, b, a2=""):
            nonlocal y
            s.at(40, y, a, 9, bold=True); s.at(260, y, b, 9.5)
            if a2: s.at(40, y + 11, a2, 9, bold=True); y += 11
            y += 20
        put("UDYAM REGISTRATION", t["number"], "NUMBER"); put("NAME OF ENTERPRISE", "M/S " + t["trade"])
        s.at(40, y, "TYPE OF ENTERPRISE", 9, bold=True)
        for x, h, h2 in ((260, "S.No.", ""), (310, "Classification", "Year"), (400, "Enterprise", "Type"), (480, "Classification", "Date")):
            s.at(x, y, h, 8, bold=True); s.at(x, y + 9, h2, 8, bold=True)
        y += 24
        for k, (yr, size, on) in enumerate(t["history"]):
            for x, v in ((260, f"{k + 1}"), (310, yr), (400, size.capitalize()), (480, _dmy(on))):
                s.at(x, y, v, 8.5)
            y += 13
        y += 12
        put("MAJOR ACTIVITY", f["major_activity"].upper()); put("SOCIAL CATEGORY OF", "SPECIMEN", "ENTREPRENEUR"); put("DATE OF INCORPORATION /", _dmy(f["incorporated_on"]), "REGISTRATION OF ENTERPRISE")
        put("DATE OF COMMENCEMENT OF", _dmy(f["commenced_on"]), "PRODUCTION/BUSINESS"); put("DATE OF UDYAM", _dmy(f["registered_on"]), "REGISTRATION"); s.end()
    return [draw]

def udy_f(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    d = lambda i: _dmy(i, "-", mon=True)
    def draw(s):
        s.at(40, 50, "Udyam Registration Certificate", 13, bold=True); s.at(40, 66, "Government of India, Ministry of MSME", 8.5); y = 96
        for a, b in (("Udyam Registration Number", t["number"]), ("Name of Enterprise", t["trade"]), ("Enterprise Type", f"{f['enterprise_type'].capitalize()} ({f['classification_year']})"), ("Major Activity", f["major_activity"].capitalize()), ("Social Category", "Specimen"), ("Specially Abled", "Specimen"),
                     ("Date of Incorporation", d(f["incorporated_on"])), ("Date of Commencement", d(f["commenced_on"])), ("Official Address", ADDRESS), ("Date of Udyam Registration", d(f["registered_on"])), ("Date of Printing", "02-Jan-2027")):
            s.at(40, y, a); s.at(230, y, ":"); s.at(245, y, b); y += 20
        s.end()
    return [draw]

LAYOUT = {"pl_e": pl_e, "pl_f": pl_f, "bs_e": bs_e, "bs_f": bs_f, "comp_e": comp_e, "comp_f": comp_f, "gst_e": gst_e, "gst_f": gst_f, "udy_e": udy_e, "udy_f": udy_f, "itr_a": B.itr_a}
NAMES = {"Office and other expenses": "Administrative and selling expenses", "Depreciation": "Depreciation for the year", "Sundry debtors": "Trade receivables", "Closing stock": "Closing stock", "Salaries and wages": "Employee cost",
         "Depreciation as per books": "Depreciation considered separately", "Depreciation as per Income-tax Act": "Depreciation u/s 32 of the Act", "Expenses disallowed": "Personal expenses u/s 37", "Interest on savings and deposits": "Bank interest"}

def _set() -> dict:
    a, b, c, d = books("F01", 1, NAMES), books("F02", 1), books("F03", 2, NAMES), books("F08", 2)
    x = lambda s, pl, bs, comp: [(s["profit_and_loss"], pl), (s["balance_sheet"], bs), (s["computation"], comp), (s["computation_previous"], comp)]
    g1, g2 = gst(1, constitution="partnership", liability_from="2021-10-04", valid_from="2021-10-12", issued_on="2021-10-12"), gst(2, constitution="private_company", registration_type="casual", liability_from="2026-12-01", valid_from="2026-12-01", valid_to="2027-02-28", issued_on="2026-11-25")
    u1 = udyam(1, major_activity="services", incorporated_on="2011-06-30", commenced_on="2011-07-15", registered_on="2022-03-19", history=(("2026-27", "small", "2026-05-02"), ("2025-26", "micro", "2025-04-18")))
    u2 = udyam(2, major_activity="manufacturing", history=(("2025-26", "medium", "2025-04-30"),))
    r = returns("F03", 2)
    return {"J01": dict(docs=x(a, "pl_e", "bs_e", "comp_e")), "J02": dict(docs=x(d, "pl_f", "bs_f", "comp_f")), "J03": dict(docs=[(b["profit_and_loss"], "pl_e"), (b["balance_sheet"], "bs_e")]),
            "J04": dict(docs=[(g1, "gst_e"), (u1, "udy_e")]), "J05": dict(docs=[(g2, "gst_f"), (u2, "udy_f")]),
            "J06": dict(docs=x(c, "pl_e", "bs_e", "comp_f") + [(r[0], "itr_a"), (r[1], "itr_a"), (gst(2), "gst_e"), (udyam(2), "udy_f")]),
            "J07": dict(docs=x(a, "pl_f", "bs_e", "comp_e") + [(gst(1), "gst_f"), (udyam(1), "udy_e")], password="SPEC0202"),
            "J08": dict(docs=[(c["profit_and_loss"], "pl_f"), (c["balance_sheet"], "bs_f"), (c["computation"], "comp_e"), (g1, "gst_f"), (u1, "udy_e")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "business-text-v2, certificates-v1", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_2.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
