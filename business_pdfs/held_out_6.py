# Held-out business PDFs, set 6 (ADR-031): six more layouts, drawn AFTER business-text-v7 was committed; see the commit order. The set the
# second live run is judged on: neither the prompts nor any rule that reads a value has learnt from it. business-text-v8 did learn
# from it to recognise a computation that runs over two pages: without that those pages would never have reached the model.
#
# run: python -m business_pdfs.held_out_6    writes business_pdfs/held_out_6.json and business_pdfs/held_out_6/*.pdf
#
#   pl_k    a ruled grid with a serial-number column, "Revenue from operations", the profit before the signature block, "Financial Year 2025-26"
#   bs_l    two pages: assets, then equity and liabilities with the capital account last; "31 March 2026" on the first, "2025-26" on the second
#   comp_j  two pages: the business income, then the other heads and the totals
#   gst_j   numbered lines with the value under the label, "Period of Validity" as one range
#   gst_k   a two-column form, label and value side by side twice on each line
#   udy_k   two pages: the particulars, then the classification table and the dates
import json, pathlib

from business_pdfs import build as Z
from business_pdfs.build import ADDRESS, CA, CONSTITUTION, TYPE, WHO, books, gst, returns, total, udyam
from business_pdfs.held_out import n
from pdf_docs import build as B
from pdf_docs.build import _dmy, write

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_6"

def pl_k(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(40, 42, trade, 13, bold=True); s.at(40, 56, f"Proprietor: {name}", 9); s.at(420, 56, f"PAN: {pan}", 9); s.at(40, 78, "STATEMENT OF PROFIT AND LOSS", 11.5, bold=True); s.at(556, 78, "Amounts in Rs. Lakhs" if u == "lakhs" else "Amounts in Rs.", 8.5, right=True)
        s.line(40, 90, 556, 90); s.at(44, 102, "Sr. No.", 8.5, bold=True); s.at(90, 102, "Particulars", 8.5, bold=True); s.at(440, 102, "Financial Year 2025-26", 8.5, right=True, bold=True); s.at(552, 102, "Financial Year 2024-25", 8.5, right=True, bold=True); s.line(40, 108, 556, 108); y, k = 122, 1
        for title, rows, tot in (("Revenue", f["income"], "Total Revenue (I)"), ("Expenditure", f["expenses"], "Total Expenditure (II)")):
            s.at(90, y, title, 9, bold=True); y += 16
            for r in rows:
                s.at(50, y, k, 9); s.at(96, y, r["label"], 9); s.at(440, y, n(r["amount"], u), 9, right=True); s.at(552, y, n(r["previous"], u), 9, right=True); s.line(40, y + 5, 556, y + 5); y += 16; k += 1
            s.at(90, y, tot, 9, bold=True); s.at(440, y, n(total(rows), u), 9, right=True, bold=True); s.at(552, y, n(total(rows, "previous"), u), 9, right=True, bold=True); y += 22
        s.at(90, y, "Net Profit (I - II)", 9, bold=True); s.at(440, y, n(f["net_profit"], u), 9, right=True, bold=True); s.at(552, y, n(f["net_profit_previous"], u), 9, right=True, bold=True)
        s.at(40, y + 40, "As per our report of even date annexed", 8.5); Z.signed(s, y + 58, trade); s.end()
    return [draw]

def bs_l(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def top(s, title, a, b):
        s.at(40, 42, trade, 12, bold=True); s.at(40, 56, f"(Proprietor: {name})", 8.5); s.at(40, 78, title, 11.5, bold=True); s.at(40, 92, "(all amounts in lakhs of rupees)" if u == "lakhs" else "(all amounts in rupees)", 8.5)
        s.at(40, 114, "Particulars", 9, bold=True); s.at(440, 114, a, 9, right=True, bold=True); s.at(556, 114, b, 9, right=True, bold=True)
    def rows_(s, y, rows):
        for r in rows: s.at(52, y, r["label"], 9); s.at(440, y, n(r["amount"], u), 9, right=True); s.at(556, y, n(r["previous"], u), 9, right=True); y += 17
        s.at(40, y, "Total", 9, bold=True); s.at(440, y, n(total(rows), u), 9, right=True, bold=True); s.at(556, y, n(total(rows, "previous"), u), 9, right=True, bold=True)
        return y + 28
    def one(s):
        top(s, "Balance Sheet as at 31 March 2026", "31 March 2026", "31 March 2025"); s.at(40, 132, "ASSETS", 9.5, bold=True); rows_(s, 150, f["assets"]); s.at(280, 790, "1", 8); s.end()
    def two(s):
        top(s, "Balance Sheet as at 31 March 2026 (contd.)", "2025-26", "2024-25"); s.at(40, 132, "EQUITY AND LIABILITIES", 9.5, bold=True); y = rows_(s, 150, f["liabilities"]); c = f["liabilities"][0]
        s.at(40, y, "Movement in Proprietor's Capital", 9.5, bold=True); y += 17
        for label, a, b in (("Balance at the beginning of the year", f["opening_capital"], f["opening_capital_previous"]), ("Add: Profit for the year", f["profit_to_capital"], f["profit_to_capital_previous"]), ("Less: Drawings", f["drawings"], f["drawings_previous"]), ("Balance at the end of the year", c["amount"], c["previous"])):
            s.at(52, y, label, 9); s.at(440, y, n(a, u), 9, right=True); s.at(556, y, n(b, u), 9, right=True); y += 17
        Z.signed(s, y + 24, trade); s.at(280, 790, "2", 8); s.end()
    return [one, two]

def comp_j(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def top(s, more=""):
        s.at(40, 44, f"Name: {name}", 9.5); s.at(360, 44, f"PAN: {pan}", 9.5); s.at(40, 60, f"Assessment Year: {f['assessment_year']}", 9.5); s.at(180, 86, "COMPUTATION OF TOTAL INCOME" + more, 11.5, bold=True); s.at(556, 104, "Amount (Rs.)", 8.5, right=True)
    def put(s, y, label, v=None, bold=False, x=40):
        s.at(x, y, label, 9.5, bold=bold)
        if v is not None: s.at(556, y, n(v, "rupees"), 9.5, right=True, bold=bold)
        return y + 18
    def one(s):
        top(s); y = put(s, 122, "Income from Business or Profession", bold=True); y = put(s, y, "Net Profit as per Profit & Loss A/c", f["net_profit"], x=52)
        for word, rows in (("Add", f["added"]), ("Less", f["deducted"])):
            for r in rows: y = put(s, y, f"{word}: {r['label']}", r["amount"], x=52)
        put(s, y, "Income from Business or Profession", f["business_income"], True, 52); s.at(480, 790, "Continued on page 2", 8); s.end()
    def two(s):
        top(s, " (contd.)"); y = put(s, 122, "Income from Other Sources", bold=True)
        for r in f["other_income"]: y = put(s, y, r["label"], r["amount"], x=52)
        y = put(s, y, "Gross Total Income", f["gross_total_income"], True); y = put(s, y, "Less: Deductions under Chapter VI-A", f["deductions"]); put(s, y, "Total Income", f["total_income"], True); s.at(480, 790, "Page 2", 8); s.end()
    return [one, two]

def gst_j(t):
    f, d = t["fields"], lambda i: _dmy(i, "/")
    end = "Not Applicable" if f["valid_to"] == "none" else d(f["valid_to"])
    def draw(s):
        s.at(200, 42, "Form GST REG-06", 12, bold=True); s.at(200, 58, "[See Rule 10(1)]", 8.5); s.at(180, 78, "Registration Certificate", 12.5, bold=True); y = 108
        for k, (a, b) in enumerate((("Registration Number", t["number"]), ("Legal Name", t["legal"]), ("Trade Name, if any", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]]), ("Address of Principal Place of Business", ADDRESS), ("Date of Liability", d(f["liability_from"])),
                                    ("Period of Validity", f"{d(f['valid_from'])} to {end}"), ("Type of Registration", TYPE[f["registration_type"]]), ("Date of issue of Certificate", d(f["issued_on"])))):
            s.at(40, y, f"{k + 1}. {a}", 8.5, bold=True); s.at(54, y + 14, b, 10); y += 38
        s.end()
    return [draw]

def gst_k(t):
    f, d = t["fields"], lambda i: _dmy(i, "-", mon=True)
    end = "NA" if f["valid_to"] == "none" else d(f["valid_to"])
    def draw(s):
        s.at(180, 42, "GOVERNMENT OF INDIA", 11, bold=True); s.at(190, 58, "FORM GST REG-06", 11, bold=True); s.at(170, 78, "REGISTRATION CERTIFICATE", 12, bold=True); y = 112
        for a, b, c, e in (("Registration Number", t["number"], "Type of Registration", TYPE[f["registration_type"]]), ("Legal Name", t["legal"], "Constitution of Business", CONSTITUTION[f["constitution"]]), ("Trade Name", t["trade"], "Date of Liability", d(f["liability_from"])),
                           ("Validity From", d(f["valid_from"]), "Validity To", end), ("Date of issue", d(f["issued_on"]), "Jurisdiction", "Specimen Ward")):
            s.at(40, y, a, 8.5, bold=True); s.at(150, y, b, 9); s.at(310, y, c, 8.5, bold=True); s.at(440, y, e, 9); s.line(36, y + 7, 560, y + 7); y += 24
        s.at(40, y, "Address of Principal Place of Business", 8.5, bold=True); s.at(230, y, ADDRESS, 9); s.end()
    return [draw]

def udy_k(t):
    f = t["fields"]
    def lines(s, y, pairs):
        for a, b in pairs: s.at(40, y, a, 9, bold=True); s.at(290, y, b, 9.5); y += 22
        return y
    def one(s):
        s.at(150, 46, "UDYAM REGISTRATION CERTIFICATE", 13, bold=True)
        lines(s, 84, (("UDYAM REGISTRATION NUMBER", t["number"]), ("NAME OF ENTERPRISE", t["trade"]), ("MAJOR ACTIVITY", f["major_activity"].upper()), ("SOCIAL CATEGORY OF ENTREPRENEUR", "Specimen"), ("OFFICIAL ADDRESS OF ENTERPRISE", ADDRESS), ("MOBILE", "0000000000"))); s.at(500, 790, "Page 1 of 2", 8); s.end()
    def two(s):
        s.at(150, 46, "UDYAM REGISTRATION CERTIFICATE", 12, bold=True); s.at(40, 72, "Udyam Registration Number", 9, bold=True); s.at(290, 72, t["number"], 9.5); y = 104
        for x, h in ((40, "SNo."), (90, "Classification Year"), (230, "Enterprise Type"), (360, "Classification Date")): s.at(x, y, h, 9, bold=True)
        for k, (yr, size, on) in enumerate(reversed(t["history"])):
            y += 16
            for x, v in ((44, k + 1), (90, yr), (230, size.capitalize()), (360, _dmy(on))): s.at(x, y, v, 9)
        lines(s, y + 34, (("Date of Incorporation / Registration of Enterprise", _dmy(f["incorporated_on"])), ("Date of Commencement of Production/Business", _dmy(f["commenced_on"])), ("Date of Udyam Registration", _dmy(f["registered_on"])))); s.at(500, 790, "Page 2 of 2", 8); s.end()
    return [one, two]

LAYOUT = {"pl_k": pl_k, "bs_l": bs_l, "comp_j": comp_j, "gst_j": gst_j, "gst_k": gst_k, "udy_k": udy_k, "itr_b": B.itr_b}
NAMES = {"Sales": "Revenue from operations", "Miscellaneous income": "Other income", "Sundry creditors": "Trade creditors", "Sundry debtors": "Trade debtors", "Cash and bank balances": "Cash and cash equivalents", "Office and other expenses": "Administrative expenses"}

def _set() -> dict:
    a, b, c, d = books("F03", 1, NAMES), books("F06", 2), books("F07", 2, NAMES), books("F05", 1)
    x = lambda s, lim=2: [(s["profit_and_loss"], "pl_k"), (s["balance_sheet"], "bs_l"), (s["computation"], "comp_j"), (s["computation_previous"], "comp_j")][:2 + lim]
    g1 = gst(1, liability_from="2018-02-01", valid_from="2018-02-12", issued_on="2018-02-13")
    g2 = gst(2, constitution="partnership", registration_type="composition", liability_from="2021-04-01", valid_from="2021-04-09", issued_on="2021-04-10")
    g3 = gst(3, registration_type="casual", liability_from="2026-12-05", valid_from="2026-12-05", valid_to="2027-03-04", issued_on="2026-12-01")
    u1 = udyam(1, major_activity="services", incorporated_on="2015-09-01", commenced_on="2015-09-21", registered_on="2020-11-06")
    u2 = udyam(2, major_activity="manufacturing", history=(("2025-26", "medium", "2025-04-19"), ("2024-25", "small", "2024-05-15")))
    r = returns("F07", 2)
    return {"Q01": dict(docs=x(a)), "Q02": dict(docs=x(b, 1)), "Q03": dict(docs=x(d, 1)), "Q04": dict(docs=[(g1, "gst_j"), (u1, "udy_k")]), "Q05": dict(docs=[(g2, "gst_k"), (u2, "udy_k")]),
            "Q06": dict(docs=x(c) + [(r[0], "itr_b"), (r[1], "itr_b"), (gst(2), "gst_j"), (udyam(2), "udy_k")]), "Q07": dict(docs=[(udyam(3), "udy_k"), (g3, "gst_k")], password="SPEC0606"),
            "Q08": dict(docs=x(c, 1) + [(g2, "gst_j"), (u2, "udy_k")], scan=True), "Q09": dict(docs=x(d, 1)[1:] + [(g1, "gst_k")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "business-text-v7, certificates-v1", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_6.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
