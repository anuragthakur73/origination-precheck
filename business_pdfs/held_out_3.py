# Held-out business PDFs, set 3 (ADR-031): seven more layouts, drawn AFTER business-text-v3 was committed; see the commit order. The set
# the live run was meant to be judged on; the rules have since learnt from it (v4), so set 4 took its place.
#
# run: python -m business_pdfs.held_out_3    writes business_pdfs/held_out_3.json and business_pdfs/held_out_3/*.pdf
#
#   pl_g    ruled table, the year's figures under "Current Year" and "Previous Year" with the dates in brackets; expenses before income
#   bs_g    assets before liabilities, the capital worked out inside the liabilities with "Balance b/f" and "Balance c/f", paise
#   bs_h    two-sided, a serial number before every line, financial years as headings
#   comp_g  serial numbers in a column of their own, "Net Profit as per P & L A/c", "Business Income (A)", "Gross Total Income (A + B)"
#   gst_g   the numbered rows of the form with the values in a second column in capitals, dates as 01.07.2017, a page two
#   udy_g   label and value in one line with a dash between, the type for one year only
#   udy_h   a ruled table of label and value, the classification years in columns, not rows
import json, pathlib

from business_pdfs import build as Z
from business_pdfs.build import ADDRESS, CA, CONSTITUTION, TYPE, WHO, books, gst, returns, total, udyam
from business_pdfs.held_out import n
from pdf_docs import build as B
from pdf_docs.build import _dmy, write

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_3"

def pl_g(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(40, 44, f"Name of the concern: {trade}", 10); s.at(40, 58, f"Name of the proprietor: {name}", 10); s.at(360, 58, f"PAN: {pan}", 10)
        s.at(40, 82, "INCOME AND EXPENDITURE STATEMENT / PROFIT AND LOSS ACCOUNT", 11, bold=True); s.at(40, 96, "Rs. in lakhs" if u == "lakhs" else "(figures in Rs.)", 8.5)
        s.line(40, 102, 556, 102); s.at(44, 114, "Description", 9, bold=True)
        for x, a, b in ((452, "Current Year", "(31.03.2026)"), (552, "Previous Year", "(31.03.2025)")):
            s.at(x, 114, a, 9, right=True, bold=True); s.at(x, 126, b, 9, right=True, bold=True)
        s.line(40, 132, 556, 132); y = 146
        for title, rows, tot in (("EXPENDITURE", f["expenses"], "Total Expenditure"), ("INCOME", f["income"], "Total Income")):
            s.at(44, y, title, 9, bold=True); y += 15
            for r in rows:
                s.at(52, y, r["label"], 9); s.at(452, y, n(r["amount"], u), 9, right=True); s.at(552, y, n(r["previous"], u), 9, right=True); y += 15
            s.at(44, y, tot, 9, bold=True); s.at(452, y, n(total(rows), u), 9, right=True, bold=True); s.at(552, y, n(total(rows, "previous"), u), 9, right=True, bold=True); y += 20
        s.line(40, y - 10, 556, y - 10)
        s.at(44, y + 4, "Net Profit for the year (carried to capital)", 9, bold=True); s.at(452, y + 4, n(f["net_profit"], u), 9, right=True, bold=True); s.at(552, y + 4, n(f["net_profit_previous"], u), 9, right=True, bold=True)
        s.at(330, y + 50, f"Audited by: {CA}, Chartered Accountants", 8.5); s.at(40, y + 50, f"For {trade}", 8.5); s.at(40, y + 80, "Authorised signatory", 8.5); s.end()
    return [draw]

def bs_g(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(230, 44, trade.title(), 14, bold=True); s.at(230, 58, f"Prop. {name.title()}", 9); s.at(40, 80, "Balance Sheet as at March 31, 2026", 12, bold=True); s.at(556, 94, "(Rs. in lakhs)" if u == "lakhs" else "(in Rs.)", 8.5, right=True)
        s.at(40, 112, "Particulars", 9, bold=True); s.at(446, 112, "March 31, 2026", 9, right=True, bold=True); s.at(556, 112, "March 31, 2025", 9, right=True, bold=True); y = 130
        def put(label, a=None, b=None, bold=False, x=52):
            nonlocal y
            s.at(x, y, label, 9, bold=bold)
            if a is not None: s.at(446, y, n(a, u, True), 9, right=True, bold=bold); s.at(556, y, n(b, u, True), 9, right=True, bold=bold)
            y += 15
        put("A. ASSETS", bold=True, x=40)
        for r in f["assets"]: put(r["label"], r["amount"], r["previous"])
        put("Total (A)", total(f["assets"]), total(f["assets"], "previous"), True, 40); y += 8
        put("B. CAPITAL AND LIABILITIES", bold=True, x=40); put("Capital Account:")
        put("Balance b/f", f["opening_capital"], f["opening_capital_previous"], x=64); put("Add: Net Profit as per P&L A/c", f["profit_to_capital"], f["profit_to_capital_previous"], x=64); put("Less: Drawings", f["drawings"], f["drawings_previous"], x=64)
        put("Balance c/f", f["liabilities"][0]["amount"], f["liabilities"][0]["previous"], x=64)
        for r in f["liabilities"][1:]: put(r["label"], r["amount"], r["previous"])
        put("Total (B)", total(f["liabilities"]), total(f["liabilities"], "previous"), True, 40)
        s.at(40, y + 30, "In terms of our report attached", 8.5); s.at(40, y + 46, f"For {CA}", 9); s.at(40, y + 58, "Chartered Accountants", 9); s.at(400, y + 46, f"For {trade.title()}", 9); s.at(400, y + 76, "Proprietor", 9); s.end()
    return [draw]

def bs_h(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(40, 44, f"BALANCE SHEET OF M/S {trade}", 12, bold=True); s.at(40, 60, f"Proprietor: {name}; PAN: {pan}", 9); s.at(40, 76, "Position as on 31.03.2026 (Amounts in Rupees)", 9)
        L, R = (222, 286), (492, 556)
        for x, xs, h in ((40, L, "LIABILITIES"), (302, R, "ASSETS")):
            s.at(x, 100, h, 8, bold=True); s.at(xs[0], 100, "2025-26", 8, right=True, bold=True); s.at(xs[1], 100, "2024-25", 8, right=True, bold=True)
        y = 116
        for x, xs, rows in ((40, L, f["liabilities"]), (302, R, f["assets"])):
            for k, r in enumerate(rows):
                s.at(x, y + 15 * k, f"{k + 1}.", 7.5); s.at(x + 12, y + 15 * k, r["label"], 7 if len(r["label"]) > 34 else 7.5); s.at(xs[0], y + 15 * k, n(r["amount"], u), 8, right=True); s.at(xs[1], y + 15 * k, n(r["previous"], u), 8, right=True)
            s.at(x, 220, "GRAND TOTAL", 8, bold=True); s.at(xs[0], 220, n(total(rows), u), 8, right=True, bold=True); s.at(xs[1], 220, n(total(rows, "previous"), u), 8, right=True, bold=True)
        s.at(40, 250, "PROPRIETOR'S CAPITAL ACCOUNT", 9, bold=True); s.at(L[0], 266, "2025-26", 8, right=True, bold=True); s.at(L[1], 266, "2024-25", 8, right=True, bold=True)
        cap = f["liabilities"][0]
        for k, (label, a, b) in enumerate((("Opening balance as on 1st April", f["opening_capital"], f["opening_capital_previous"]), ("Profit for the year", f["profit_to_capital"], f["profit_to_capital_previous"]),
                                           ("Drawings", f["drawings"], f["drawings_previous"]), ("Closing balance", cap["amount"], cap["previous"]))):
            s.at(40, 282 + 15 * k, label, 7.5); s.at(L[0], 282 + 15 * k, n(a, u), 8, right=True); s.at(L[1], 282 + 15 * k, n(b, u), 8, right=True)
        Z.signed(s, 380, trade); s.end()
    return [draw]

def comp_g(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 44, "Assessee", 9); s.at(130, 44, name, 9); s.at(340, 44, "PAN", 9); s.at(430, 44, pan, 9); s.at(40, 58, "Assessment Year", 9); s.at(130, 58, f["assessment_year"], 9); s.at(340, 58, "Financial Year", 9)
        a = int(f["assessment_year"][:4]); s.at(430, 58, f"{a - 1}-{a % 100:02d}", 9)
        s.at(190, 84, "COMPUTATION OF TOTAL INCOME", 12, bold=True); s.at(40, 108, "Sl.", 9, bold=True); s.at(70, 108, "Particulars", 9, bold=True); s.at(552, 108, "Amount (Rs.)", 9, right=True, bold=True); y = 126
        rows = [("Net Profit as per P & L A/c", f["net_profit"])] + [("Add: " + r["label"], r["amount"]) for r in f["added"]] + [("Less: " + r["label"], r["amount"]) for r in f["deducted"]] + [("Business Income (A)", f["business_income"])] \
            + [(r["label"] + " (B)", r["amount"]) for r in f["other_income"]] + [("Gross Total Income (A + B)", f["gross_total_income"]), ("Less: Deduction u/s 80C to 80U", f["deductions"]), ("Total Income", f["total_income"])]
        for k, (label, v) in enumerate(rows):
            s.at(44, y, str(k + 1), 9); s.at(70, y, label, 9.5); s.at(552, y, n(v, "rupees"), 9.5, right=True); y += 18
        s.at(40, y + 20, "Computed from the books and records produced by the assessee.", 8); s.end()
    return [draw]

def gst_g(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    d = lambda i: _dmy(i, ".")
    def one(s):
        s.at(40, 44, "Form GST REG-06", 10); s.at(40, 58, "[See Rule 10(1)]", 8); s.at(200, 80, "REGISTRATION CERTIFICATE", 13, bold=True); s.at(40, 106, "Registration Number :"); s.at(180, 106, t["number"], bold=True); y = 134
        for k, (a, b) in enumerate((("Legal Name", t["legal"]), ("Trade Name, if any", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]].upper()), ("Address of Principal Place of Business", ADDRESS.upper()), ("Date of Liability", d(f["liability_from"])),
                                    ("Date of Validity", f"From {d(f['valid_from'])} To {'Not Applicable' if f['valid_to'] == 'none' else d(f['valid_to'])}"), ("Type of Registration", TYPE[f["registration_type"]].upper()), ("Particulars of Approving Authority", "Centre"))):
            s.at(40, y, f"{k + 1}."); s.at(62, y, a, 9.5); s.at(300, y, b, 9.5); s.line(36, y + 7, 558, y + 7); y += 24
        s.at(40, y + 14, "Signature Not Verified", 8); s.at(40, y + 30, "Date of issue of Certificate"); s.at(300, y + 30, d(f["issued_on"])); s.end()
    def two(s):
        s.at(40, 44, "Goods and Services Tax Identification Number: " + t["number"]); s.at(40, 62, "Details of Additional Place of Business(s)", 10, bold=True); s.at(40, 84, "Legal Name"); s.at(300, 84, t["legal"]); s.at(40, 102, "Trade Name, if any"); s.at(300, 102, t["trade"])
        s.at(40, 126, "Annexure A"); s.at(40, 144, "GSTIN"); s.at(300, 144, t["number"]); s.end()
    return [one, two]

def udy_g(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(160, 48, "UDYAM REGISTRATION CERTIFICATE", 13, bold=True)
        for k, x in enumerate((f"Udyam Registration Number - {t['number']}", f"Name of Enterprise - {t['trade']}", f"Type of Enterprise - {f['enterprise_type'].upper()}", f"Classification Year - {f['classification_year']}", f"Major Activity - {f['major_activity'].upper()}",
                               "Social Category of Entrepreneur - Specimen", f"Official Address of Enterprise - {ADDRESS}", f"Date of Incorporation / Registration of Enterprise - {_dmy(f['incorporated_on'])}",
                               f"Date of Commencement of Production/Business - {_dmy(f['commenced_on'])}", f"Date of Udyam Registration - {_dmy(f['registered_on'])}")):
            s.at(40, 86 + 22 * k, x)
        s.end()
    return [draw]

def udy_h(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 48, "UDYAM REGISTRATION CERTIFICATE", 13, bold=True); y = 84
        def put(a, b):
            nonlocal y
            s.at(44, y, a, 9); s.at(290, y, b, 9.5); s.line(40, y + 6, 556, y + 6); y += 20
        put("Udyam Registration Number", t["number"]); put("Name of Enterprise", t["trade"])
        s.at(44, y, "Classification Year", 9)
        for k, (yr, _, _) in enumerate(t["history"]): s.at(290 + 90 * k, y, yr, 9.5)
        y += 20; s.at(44, y, "Enterprise Type", 9)
        for k, (_, size, _) in enumerate(t["history"]): s.at(290 + 90 * k, y, size.capitalize(), 9.5)
        y += 20
        put("Major Activity", f["major_activity"].upper()); put("Gender", "Specimen"); put("Mobile", "0000000000"); put("Date of Incorporation / Registration of Enterprise", _dmy(f["incorporated_on"])); put("Date of Commencement of Production/Business", _dmy(f["commenced_on"]))
        put("Date of Udyam Registration", _dmy(f["registered_on"])); s.end()
    return [draw]

LAYOUT = {"pl_g": pl_g, "bs_g": bs_g, "bs_h": bs_h, "comp_g": comp_g, "gst_g": gst_g, "udy_g": udy_g, "udy_h": udy_h, "itr_b": B.itr_b}
NAMES = {"Sales": "Gross sales", "Sundry creditors": "Creditors for goods (trade creditors)", "Cash and bank balances": "Cash and bank balance", "Rent": "Shop rent", "Expenses disallowed": "Income-tax paid, disallowed", "Security deposits": "Deposits with landlord and electricity board"}

def _set() -> dict:
    a, b, c, d = books("F04", 1, NAMES), books("F06", 2), books("F07", 2, NAMES), books("F05", 1)
    x = lambda s, bs, lim=2: [(s["profit_and_loss"], "pl_g"), (s["balance_sheet"], bs), (s["computation"], "comp_g"), (s["computation_previous"], "comp_g")][:2 + lim]
    g1 = gst(1, liability_from="2018-05-14", valid_from="2018-05-21", issued_on="2018-05-21")
    g2 = gst(2, constitution="llp", registration_type="casual", liability_from="2026-12-10", valid_from="2026-12-10", valid_to="2027-03-09", issued_on="2026-12-05")
    u1 = udyam(1, major_activity="services", incorporated_on="2012-01-09", commenced_on="2012-02-01", registered_on="2020-12-28")
    u2 = udyam(2, major_activity="manufacturing", history=(("2025-26", "small", "2025-04-19"), ("2024-25", "medium", "2024-05-15"), ("2023-24", "medium", "2023-05-20")))
    r = returns("F07", 2)
    return {"L01": dict(docs=x(a, "bs_g")), "L02": dict(docs=x(b, "bs_g", 0)), "L03": dict(docs=x(d, "bs_h", 1)), "L04": dict(docs=[(g1, "gst_g"), (u1, "udy_g")]), "L05": dict(docs=[(g2, "gst_g"), (u2, "udy_h")]),
            "L06": dict(docs=x(c, "bs_h") + [(r[0], "itr_b"), (r[1], "itr_b"), (gst(2), "gst_g"), (udyam(2), "udy_g")]), "L07": dict(docs=[(udyam(3), "udy_h"), (gst(3), "gst_g")], password="SPEC0303"),
            "L08": dict(docs=x(c, "bs_g", 1) + [(g2, "gst_g"), (u1, "udy_g")], scan=True), "L09": dict(docs=[(d["balance_sheet"], "bs_h"), (u2, "udy_h")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "business-text-v3, certificates-v1", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_3.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
