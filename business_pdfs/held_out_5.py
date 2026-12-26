# Held-out business PDFs, set 5 (ADR-031): six more layouts, drawn AFTER business-text-v6 was committed; see the commit order. The set the
# second live run was drawn for. The rules have since learnt from it (v7), so set 6 took its place. Set 4 showed that two pages of one document could be
# joined wrongly, so three of these layouts run over two pages and print the year or the unit differently on each.
#
# run: python -m business_pdfs.held_out_5    writes business_pdfs/held_out_5.json and business_pdfs/held_out_5/*.pdf
#
#   pl_j    two pages: income, then expenses and the profit; "Year ended March 31, 2026" on the first, "F.Y. 2025-26" on the second
#   bs_j    two pages: capital and liabilities, then assets; "As on 31.03.2026" on the first, "31-03-2026" on the second; the capital worked out inside
#   bs_k    two-sided with assets on the left, last year's column first, the capital account under it
#   comp_i  numbered steps, the additions and deductions each with its own total, "Income from Business"
#   gst_i   "label : value" lines, "Valid from" and "Valid upto", then an annexure page
#   udy_j   label over value in two columns, the classification table latest year first
import json, pathlib

from business_pdfs import build as Z
from business_pdfs.build import ADDRESS, CA, CONSTITUTION, TYPE, WHO, books, gst, returns, total, udyam
from business_pdfs.held_out import n
from pdf_docs import build as B
from pdf_docs.build import _dmy, write

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_5"

def _table(s, y, rows, u, xs=(440, 556), x=48, size=9):
    for r in rows:
        s.at(x, y, r["label"], size); s.at(xs[0], y, n(r["amount"], u), size, right=True); s.at(xs[1], y, n(r["previous"], u), size, right=True); y += 16
    return y

def _sum(s, y, label, rows, u, xs=(440, 556), x=48, size=9):
    s.at(x, y, label, size, bold=True); s.at(xs[0], y, n(total(rows), u), size, right=True, bold=True); s.at(xs[1], y, n(total(rows, "previous"), u), size, right=True, bold=True)
    return y + 22

def pl_j(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def one(s):
        s.at(40, 44, f"M/s. {trade}", 13, bold=True); s.at(40, 60, f"Prop: {name}", 9); s.at(40, 84, "PROFIT AND LOSS ACCOUNT", 12, bold=True); s.at(556, 84, "(Rs. in Lakhs)" if u == "lakhs" else "(Figures in Rupees)", 8.5, right=True)
        s.at(40, 108, "Income", 9.5, bold=True); s.at(440, 108, "Year ended March 31, 2026", 8.5, right=True, bold=True); s.at(556, 108, "Year ended March 31, 2025", 8.5, right=True, bold=True)
        _sum(s, _table(s, 128, f["income"], u), "Total Income carried over", f["income"], u); s.at(500, 780, "Page 1 of 2", 8); s.end()
    def two(s):
        s.at(40, 44, f"M/s. {trade}", 11, bold=True); s.at(40, 66, "PROFIT AND LOSS ACCOUNT (continued)", 11, bold=True); s.at(556, 66, "Rs. in Lakhs" if u == "lakhs" else "Rupees", 8.5, right=True)
        s.at(40, 90, "Expenses", 9.5, bold=True); s.at(440, 90, "F.Y. 2025-26", 9, right=True, bold=True); s.at(556, 90, "F.Y. 2024-25", 9, right=True, bold=True)
        y = _sum(s, _table(s, 110, f["expenses"], u), "Total Expenses", f["expenses"], u)
        s.at(48, y, "Net Profit for the year", 9, bold=True); s.at(440, y, n(f["net_profit"], u), 9, right=True, bold=True); s.at(556, y, n(f["net_profit_previous"], u), 9, right=True, bold=True)
        Z.signed(s, y + 40, trade); s.at(500, 780, "Page 2 of 2", 8); s.end()
    return [one, two]

def bs_j(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def one(s):
        s.at(40, 44, f"M/s. {trade}", 13, bold=True); s.at(40, 60, f"Prop: {name}", 9); s.at(40, 84, "BALANCE SHEET", 12, bold=True); s.at(556, 84, "(Rs. in Lakhs)" if u == "lakhs" else "(Figures in Rupees)", 8.5, right=True)
        s.at(40, 108, "Capital and Liabilities", 9.5, bold=True); s.at(440, 108, "As on 31.03.2026", 9, right=True, bold=True); s.at(556, 108, "As on 31.03.2025", 9, right=True, bold=True); s.at(48, 128, "Proprietor's Capital Account", 9, bold=True)
        c, y = f["liabilities"][0], 144
        for label, a, b in (("Opening Balance", f["opening_capital"], f["opening_capital_previous"]), ("Add: Net Profit for the year", f["profit_to_capital"], f["profit_to_capital_previous"]), ("Less: Drawings", f["drawings"], f["drawings_previous"]), ("Closing Balance", c["amount"], c["previous"])):
            s.at(60, y, label, 9); s.at(440, y, n(a, u), 9, right=True); s.at(556, y, n(b, u), 9, right=True); y += 16
        _sum(s, _table(s, y + 4, f["liabilities"][1:], u), "Total", f["liabilities"], u); s.at(500, 780, "Page 1 of 2", 8); s.end()
    def two(s):
        s.at(40, 44, f"M/s. {trade}", 11, bold=True); s.at(40, 66, "BALANCE SHEET (continued)", 11, bold=True); s.at(556, 66, "Rs. in Lakhs" if u == "lakhs" else "Rupees", 8.5, right=True)
        s.at(40, 90, "Assets", 9.5, bold=True); s.at(440, 90, "31-03-2026", 9, right=True, bold=True); s.at(556, 90, "31-03-2025", 9, right=True, bold=True)
        Z.signed(s, _sum(s, _table(s, 110, f["assets"], u), "Total", f["assets"], u) + 30, trade); s.at(500, 780, "Page 2 of 2", 8); s.end()
    return [one, two]

def bs_k(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    u = f["unit"]
    def draw(s):
        s.at(200, 44, trade, 13, bold=True); s.at(200, 58, f"(Prop. {name.title()})", 9); s.at(170, 78, "Balance Sheet as at 31st March, 2026", 11, bold=True); s.at(556, 92, "Rs. in Lakhs" if u == "lakhs" else "Amount in Rs.", 8, right=True)
        L, R = (222, 286), (492, 556)                  # last year's column first
        for x, xs, h, rows in ((40, L, "Assets", f["assets"]), (302, R, "Liabilities", f["liabilities"])):
            s.at(x, 108, h, 8.5, bold=True); s.at(xs[0], 108, "31.03.2025", 8, right=True, bold=True); s.at(xs[1], 108, "31.03.2026", 8, right=True, bold=True); y = 126
            for r in rows:
                s.at(x, y, r["label"], 6.5 if len(r["label"]) > 30 else 7.5); s.at(xs[0], y, n(r["previous"], u), 8, right=True); s.at(xs[1], y, n(r["amount"], u), 8, right=True); y += 15
            s.at(x, 224, "Total", 8, bold=True); s.at(xs[0], 224, n(total(rows, "previous"), u), 8, right=True, bold=True); s.at(xs[1], 224, n(total(rows), u), 8, right=True, bold=True)
        c = f["liabilities"][0]
        s.at(40, 256, "Capital Account of the Proprietor", 9, bold=True); s.at(L[0], 272, "31.03.2025", 8, right=True, bold=True); s.at(L[1], 272, "31.03.2026", 8, right=True, bold=True)
        for k, (label, a, b) in enumerate((("Opening Capital", f["opening_capital"], f["opening_capital_previous"]), ("Net Profit for the year", f["profit_to_capital"], f["profit_to_capital_previous"]), ("Withdrawals", f["drawings"], f["drawings_previous"]), ("Closing Capital", c["amount"], c["previous"]))):
            s.at(40, 288 + 15 * k, label, 7.5); s.at(L[0], 288 + 15 * k, n(b, u), 8, right=True); s.at(L[1], 288 + 15 * k, n(a, u), 8, right=True)
        Z.signed(s, 380, trade); s.end()
    return [draw]

def comp_i(t):
    f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
    def draw(s):
        s.at(40, 44, name, 12, bold=True); s.at(40, 58, f"Prop. of {trade}", 9); s.at(400, 44, f"PAN: {pan}", 9); s.at(400, 58, f"A.Y. {f['assessment_year']}", 9); s.at(180, 86, "Computation of Taxable Income", 12, bold=True); y = 116
        def put(label, v=None, bold=False, x=40, right=556):
            nonlocal y
            s.at(x, y, label, 9.5, bold=bold)
            if v is not None: s.at(right, y, n(v, "rupees"), 9.5, right=True, bold=bold)
            y += 17
        put("1. Income from Business", bold=True); put("Net Profit as per books of account", f["net_profit"], x=54)
        for title, rows in (("Add:", f["added"]), ("Less:", f["deducted"])):
            put(title, x=54)
            for r in rows: put(r["label"], r["amount"], x=68, right=440)
            put("", total(rows))
        put("Net Income from Business", f["business_income"], True, 54); put("2. Income from Other Sources", bold=True)
        for r in f["other_income"]: put(r["label"], r["amount"], x=54)
        put("3. Gross Total Income (1 + 2)", f["gross_total_income"], True); put("4. Deductions under Chapter VI-A", f["deductions"]); put("5. Taxable Income (3 - 4)", f["total_income"], True); s.end()
    return [draw]

def gst_i(t):
    f, d = t["fields"], lambda i: _dmy(i, "/")
    def one(s):
        s.at(210, 44, "FORM GST REG-06", 12, bold=True); s.at(190, 62, "Registration Certificate", 12, bold=True)
        for k, (a, b) in enumerate((("Registration Number", t["number"]), ("Legal Name", t["legal"]), ("Trade Name", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]]), ("Address of Principal Place of Business", ADDRESS), ("Date of Liability", d(f["liability_from"])),
                                    ("Valid from", d(f["valid_from"])), ("Valid upto", "Not Applicable" if f["valid_to"] == "none" else d(f["valid_to"])), ("Type of Registration", TYPE[f["registration_type"]]), ("Date of issue of Certificate", d(f["issued_on"])))):
            s.at(40, 96 + 22 * k, f"{a} : {b}")
        s.end()
    def two(s):
        s.at(260, 44, "Annexure A", 12, bold=True); s.at(40, 74, f"GSTIN : {t['number']}"); s.at(40, 94, f"Legal Name : {t['legal']}"); s.at(40, 114, f"Trade Name : {t['trade']}"); s.at(40, 140, "Total Number of Additional Places of Business in the State : 0"); s.end()
    return [one, two]

def udy_j(t):
    f = t["fields"]
    def draw(s):
        s.at(150, 48, "UDYAM REGISTRATION CERTIFICATE", 13, bold=True); y = 84
        for left, right in ((("Udyam Registration Number", t["number"]), ("Name of Enterprise", t["trade"])), (("Major Activity", f["major_activity"].upper()), ("Social Category of Entrepreneur", "Specimen")),
                            (("Date of Incorporation / Registration of Enterprise", _dmy(f["incorporated_on"])), ("Date of Commencement of Production/Business", _dmy(f["commenced_on"]))), (("Date of Udyam Registration", _dmy(f["registered_on"])), ("Official Address of Enterprise", ADDRESS))):
            for x, (a, b) in ((40, left), (310, right)): s.at(x, y, a, 8, bold=True); s.at(x, y + 12, b, 9)
            y += 34
        for x, h in ((40, "SNo."), (90, "Classification Year"), (230, "Enterprise Type"), (360, "Classification Date")): s.at(x, y + 8, h, 8.5, bold=True)
        for k, (yr, size, on) in enumerate(t["history"]):
            for x, v in ((44, k + 1), (90, yr), (230, size.upper()), (360, _dmy(on))): s.at(x, y + 23 + 15 * k, v, 8.5)
        s.end()
    return [draw]

LAYOUT = {"pl_j": pl_j, "bs_j": bs_j, "bs_k": bs_k, "comp_i": comp_i, "gst_i": gst_i, "udy_j": udy_j, "itr_b": B.itr_b}
NAMES = {"Sales": "Sales and services", "Sundry creditors": "Creditors for purchases", "Sundry debtors": "Debtors", "Cash and bank balances": "Cash in hand and at bank", "Salaries and wages": "Staff salaries"}

def _set() -> dict:
    a, b, c, d = books("F03", 1), books("F06", 2, NAMES), books("F07", 2, NAMES), books("F05", 1)
    x = lambda s, bs, lim=2: [(s["profit_and_loss"], "pl_j"), (s["balance_sheet"], bs), (s["computation"], "comp_i"), (s["computation_previous"], "comp_i")][:2 + lim]
    g1 = gst(1, liability_from="2020-07-01", valid_from="2020-07-08", issued_on="2020-07-09")
    g2 = gst(2, constitution="private_company", registration_type="regular", liability_from="2019-01-01", valid_from="2019-01-14", issued_on="2019-01-15")
    g3 = gst(3, registration_type="casual", liability_from="2026-12-01", valid_from="2026-12-01", valid_to="2027-02-28", issued_on="2026-11-27")
    u1 = udyam(1, major_activity="services", incorporated_on="2017-05-02", commenced_on="2017-05-15", registered_on="2021-08-19")
    u2 = udyam(2, major_activity="manufacturing", history=(("2025-26", "small", "2025-04-19"), ("2024-25", "micro", "2024-05-15")))
    r = returns("F07", 2)
    return {"N01": dict(docs=x(a, "bs_j")), "N02": dict(docs=x(b, "bs_j", 1)), "N03": dict(docs=x(d, "bs_k", 1)), "N04": dict(docs=[(g1, "gst_i"), (u1, "udy_j")]), "N05": dict(docs=[(g2, "gst_i"), (u2, "udy_j")]),
            "N06": dict(docs=x(c, "bs_k") + [(r[0], "itr_b"), (r[1], "itr_b"), (gst(2), "gst_i"), (udyam(2), "udy_j")]), "N07": dict(docs=[(udyam(3), "udy_j"), (g3, "gst_i")], password="SPEC0505"),
            "N08": dict(docs=x(c, "bs_j", 1) + [(g2, "gst_i"), (u2, "udy_j")], scan=True), "N09": dict(docs=x(d, "bs_j", 1)[1:], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "business-text-v6, certificates-v1", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_5.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
