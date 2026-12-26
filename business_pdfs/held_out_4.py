# Held-out business PDFs, set 4 (ADR-031): five more layouts, drawn AFTER business-text-v4 was committed; see the commit order. The set
# the live run of 26 Dec 2026 is judged on: neither the prompts nor any rule that reads a value had learnt from it by then. business-text-v5 did learn from it how
# to recognise a scanned page whose title OCR gives in two pieces: without that the page would never have reached the model.
#
# run: python -m business_pdfs.held_out_4    writes business_pdfs/held_out_4.json and business_pdfs/held_out_4/*.pdf
#
#   pl_i    last year's figures to the LEFT of the particulars and this year's to the right, "To" on the expenses, "By" on the income
#   bs_i    vertical, "Sources of Funds" and "Application of Funds", a column of schedule letters, the capital account as Schedule A on page 2
#   comp_h  an inner column for the lines and an outer one for the totals, heads of income in capitals, the words of the Act
#   gst_h   a boxed form: the period of validity split over two cells each for From and To, dates with dashes
#   udy_i   labels and values two to a line, the classification table under them, oldest year first
import json, pathlib

from business_pdfs import build as Z
from business_pdfs.build import ADDRESS, CA, CONSTITUTION, TYPE, WHO, books, gst, returns, total, udyam
from business_pdfs.held_out import n
from pdf_docs import build as B
from pdf_docs.build import _dmy, write

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_4"

def pl_i(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(180, 44, trade, 13, bold=True); s.at(180, 58, f"(Proprietor {name.title()})", 9); s.at(120, 78, "Trading and Profit & Loss Account for the year ended 31st March, 2026", 10.5, bold=True)
        s.at(556, 94, "Rs. in Lakhs" if u == "lakhs" else "Amount in Rs.", 8.5, right=True); s.line(40, 100, 556, 100)
        s.at(130, 112, "31.03.2025", 9, right=True, bold=True); s.at(160, 112, "Particulars", 9, bold=True); s.at(556, 112, "31.03.2026", 9, right=True, bold=True); s.line(40, 118, 556, 118); y = 132
        def put(label, a=None, b=None, bold=False):
            nonlocal y
            s.at(160, y, label, 9, bold=bold)
            if a is not None: s.at(130, y, n(b, u), 9, right=True, bold=bold); s.at(556, y, n(a, u), 9, right=True, bold=bold)
            y += 15
        put("INCOME", bold=True)
        for r in f["income"]: put("By " + r["label"], r["amount"], r["previous"])
        put("Total", total(f["income"]), total(f["income"], "previous"), True); y += 6; put("EXPENDITURE", bold=True)
        for r in f["expenses"]: put("To " + r["label"], r["amount"], r["previous"])
        put("Total", total(f["expenses"]), total(f["expenses"], "previous"), True); y += 6; put("Net Profit transferred to Capital A/c", f["net_profit"], f["net_profit_previous"], True)
        s.at(40, y + 24, "Subject to our report of even date", 8.5); s.at(40, y + 44, f"for {CA}", 9); s.at(40, y + 56, "Chartered Accountants", 9); s.at(400, y + 44, f"for {trade}", 9); s.at(400, y + 74, "(Proprietor)", 9); s.end()
    return [draw]

def bs_i(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def top(s, title):
        s.at(40, 44, trade, 12, bold=True); s.at(40, 58, f"PAN {pan}", 8.5); s.at(40, 78, title, 11, bold=True); s.at(556, 78, "(Rs. in Lakhs)" if u == "lakhs" else "(Rupees)", 8.5, right=True)
    def one(s):
        top(s, "BALANCE SHEET AS AT 31ST MARCH 2026"); s.at(40, 100, "Particulars", 9, bold=True); s.at(300, 100, "Schedule", 9, bold=True); s.at(450, 100, "As at 31.03.2026", 9, right=True, bold=True); s.at(556, 100, "As at 31.03.2025", 9, right=True, bold=True); y, k = 118, 0
        for title, rows in (("SOURCES OF FUNDS", f["liabilities"]), ("APPLICATION OF FUNDS", f["assets"])):
            s.at(40, y, title, 9, bold=True); y += 16
            for r in rows:
                s.at(50, y, r["label"], 9); s.at(316, y, "ABCDEFGHIJKLMNOP"[k], 9); s.at(450, y, n(r["amount"], u), 9, right=True); s.at(556, y, n(r["previous"], u), 9, right=True); y += 15; k += 1
            s.at(50, y, "TOTAL", 9, bold=True); s.at(450, y, n(total(rows), u), 9, right=True, bold=True); s.at(556, y, n(total(rows, "previous"), u), 9, right=True, bold=True); y += 24
        Z.signed(s, y + 20, trade); s.end()
    def two(s):
        top(s, "SCHEDULES FORMING PART OF THE BALANCE SHEET"); s.at(40, 104, "Schedule A: Proprietor's Capital Account", 9.5, bold=True); s.at(450, 104, "31.03.2026", 9, right=True, bold=True); s.at(556, 104, "31.03.2025", 9, right=True, bold=True)
        c = f["liabilities"][0]
        for k, (label, a, b) in enumerate((("Balance as per last Balance Sheet", f["opening_capital"], f["opening_capital_previous"]), ("Add: Profit for the year", f["profit_to_capital"], f["profit_to_capital_previous"]),
                                           ("Less: Drawings during the year", f["drawings"], f["drawings_previous"]), ("Balance carried to Balance Sheet", c["amount"], c["previous"]))):
            s.at(50, 122 + 16 * k, label, 9); s.at(450, 122 + 16 * k, n(a, u), 9, right=True); s.at(556, 122 + 16 * k, n(b, u), 9, right=True)
        s.end()
    return [one, two]

def comp_h(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 44, f"Name of Assessee : {name}", 9.5); s.at(40, 58, f"Trade Name : {trade}", 9.5); s.at(360, 44, f"P.A.N. : {pan}", 9.5); s.at(360, 58, f"Assessment Year : {f['assessment_year']}", 9.5); s.at(40, 72, "Status : Individual", 9.5)
        s.at(190, 98, "STATEMENT OF TOTAL INCOME", 12, bold=True); s.at(440, 116, "Rs.", 9, right=True); s.at(556, 116, "Rs.", 9, right=True); y = 134
        def put(label, v=None, x=None, bold=False, at=40):
            nonlocal y
            s.at(at, y, label, 9.5, bold=bold)
            if v is not None: s.at(x, y, n(v, "rupees"), 9.5, right=True, bold=bold)
            y += 17
        put("PROFITS AND GAINS OF BUSINESS OR PROFESSION", bold=True); put("Net profit as per Profit and Loss Account", f["net_profit"], 440, at=52)
        put("Add: Items inadmissible or considered separately", at=52)
        for r in f["added"]: put(r["label"], r["amount"], 440, at=66)
        put("Less: Items allowable", at=52)
        for r in f["deducted"]: put(r["label"], r["amount"], 440, at=66)
        put("Income chargeable under the head Business", f["business_income"], 556, at=52); put("INCOME FROM OTHER SOURCES", bold=True)
        for r in f["other_income"]: put(r["label"], r["amount"], 556, at=52)
        put("GROSS TOTAL INCOME", f["gross_total_income"], 556, True); put("Less: Deductions under Chapter VI-A", f["deductions"], 556); put("TOTAL INCOME", f["total_income"], 556, True); s.end()
    return [draw]

def gst_h(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    d = lambda i: _dmy(i, "-")
    def draw(s):
        s.at(200, 40, "Government of India", 11, bold=True); s.at(210, 56, "Form GST REG-06", 11, bold=True); s.at(200, 80, "Registration Certificate", 12, bold=True); s.at(40, 106, "Registration Number"); s.at(250, 106, t["number"], bold=True); y = 134
        for k, (a, b) in enumerate((("Legal Name", t["legal"]), ("Trade Name, if any", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]]), ("Address of Principal Place of Business", ADDRESS), ("Date of Liability", d(f["liability_from"])))):
            s.at(40, y, f"{k + 1}."); s.at(60, y, a, 9.5); s.at(250, y, b, 9.5); s.line(36, y + 7, 558, y + 7); y += 24
        s.at(40, y, "6."); s.at(60, y, "Period of Validity", 9.5); s.at(250, y, "From", 9.5); s.at(290, y, d(f["valid_from"]), 9.5); s.at(400, y, "To", 9.5); s.at(430, y, "Not Applicable" if f["valid_to"] == "none" else d(f["valid_to"]), 9.5); s.line(36, y + 7, 558, y + 7); y += 24
        s.at(40, y, "7."); s.at(60, y, "Type of Registration", 9.5); s.at(250, y, TYPE[f["registration_type"]], 9.5); y += 24
        s.at(40, y, "8."); s.at(60, y, "Particulars of Approving Authority", 9.5); y += 18; s.at(60, y, "Name", 9.5); s.at(250, y, "SPECIMEN OFFICER", 9.5); y += 18; s.at(60, y, "Designation", 9.5); s.at(250, y, "Superintendent", 9.5); y += 24
        s.at(40, y, "9."); s.at(60, y, "Date of issue of Certificate", 9.5); s.at(250, y, d(f["issued_on"]), 9.5); s.at(40, y + 30, "Note: The registration certificate is required to be prominently displayed at all places of business in the State.", 7.5); s.end()
    return [draw]

def udy_i(t):
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(150, 48, "UDYAM REGISTRATION CERTIFICATE", 13, bold=True); y = 82
        for a, b, c, d in (("Udyam Registration Number", t["number"], "Major Activity", f["major_activity"].upper()), ("Name of Enterprise", t["trade"], "Social Category", "Specimen"),
                           ("Date of Incorporation", _dmy(f["incorporated_on"]), "Date of Commencement of Business", _dmy(f["commenced_on"])), ("Date of Udyam Registration", _dmy(f["registered_on"]), "Mobile", "0000000000")):
            s.at(40, y, a, 8.5, bold=True); s.at(170, y, b, 8.5); s.at(326, y, c, 8.5, bold=True); s.at(486, y, d, 8.5); y += 20
        s.at(40, y, "Official Address of Enterprise", 8.5, bold=True); s.at(40, y + 13, ADDRESS, 8.5); y += 40
        s.at(40, y, "Type of Enterprise", 9.5, bold=True); y += 16
        for x, h in ((40, "S.No."), (90, "Classification Year"), (230, "Enterprise Type"), (360, "Classification Date")): s.at(x, y, h, 8.5, bold=True)
        for k, (yr, size, on) in enumerate(reversed(t["history"])):
            y += 15; s.at(44, y, k + 1, 8.5); s.at(90, y, yr, 8.5); s.at(230, y, size.capitalize(), 8.5); s.at(360, y, _dmy(on), 8.5)
        s.end()
    return [draw]

LAYOUT = {"pl_i": pl_i, "bs_i": bs_i, "comp_h": comp_h, "gst_h": gst_h, "udy_i": udy_i, "itr_b": B.itr_b}
NAMES = {"Sales": "Sales (net of GST)", "Sundry creditors": "Trade payables", "Sundry debtors": "Trade receivables", "Cash and bank balances": "Cash and balance with bank", "Office and other expenses": "General expenses"}

def _set() -> dict:
    a, b, c, d = books("F03", 1, NAMES), books("F06", 2), books("F07", 2, NAMES), books("F05", 1)
    x = lambda s, lim=2: [(s["profit_and_loss"], "pl_i"), (s["balance_sheet"], "bs_i"), (s["computation"], "comp_h"), (s["computation_previous"], "comp_h")][:2 + lim]
    g1 = gst(1, liability_from="2019-04-01", valid_from="2019-04-11", issued_on="2019-04-11")
    g2 = gst(2, constitution="partnership", registration_type="composition", liability_from="2018-10-01", valid_from="2018-10-09", issued_on="2018-10-09")
    g3 = gst(3, registration_type="casual", liability_from="2026-12-20", valid_from="2026-12-20", valid_to="2027-03-19", issued_on="2026-12-15")
    u1 = udyam(1, major_activity="services", incorporated_on="2016-08-01", commenced_on="2016-08-16", registered_on="2020-09-03")
    u2 = udyam(2, major_activity="manufacturing", history=(("2025-26", "medium", "2025-04-19"), ("2024-25", "small", "2024-05-15"), ("2023-24", "micro", "2023-05-20")))
    r = returns("F07", 2)
    return {"M01": dict(docs=x(a)), "M02": dict(docs=x(b, 1)), "M03": dict(docs=x(d, 1)), "M04": dict(docs=[(g1, "gst_h"), (u1, "udy_i")]), "M05": dict(docs=[(g2, "gst_h"), (u2, "udy_i")]),
            "M06": dict(docs=x(c) + [(r[0], "itr_b"), (r[1], "itr_b"), (gst(2), "gst_h"), (udyam(2), "udy_i")]), "M07": dict(docs=[(udyam(3), "udy_i"), (g3, "gst_h")], password="SPEC0404"),
            "M08": dict(docs=x(c, 1) + [(g2, "gst_h"), (u2, "udy_i")], scan=True), "M09": dict(docs=x(d, 1)[1:], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "business-text-v4, certificates-v1", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_4.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
