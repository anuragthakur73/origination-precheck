# Held-out PDFs (ADR-029): eight layouts drawn AFTER the text rules (pdf-text-v1) were frozen; see the commit order. The rules
# must not be changed to suit them; if they are changed, draw new layouts and score those.
#
# run: python -m pdf_docs.held_out      writes pdf_docs/held_out.json and pdf_docs/held_out/*.pdf
#
# What differs from pdf_docs/build.py (Claude's idea of common Indian layouts, not copies of real ones):
#   slip_d  an HR portal's grid, two label-value pairs to a line, a "Fixed" column before the "Earned" one
#   slip_e  labels printed above their values, a public body's words (Emoluments, Recoveries), figures without commas
#   slip_f  a small firm with no company suffix, "Salary for", "Amount Payable", the net also in words
#   itr_c   a form with item numbers between label and figure, dates with dots
#   itr_d   three pages, "Net taxable income", receipts in words of the form, the year in the running heading
#   stmt_u  serial number, two dates, headings on two lines, "Transaction Remarks"
#   stmt_v  newest transaction first, dates as "1 Oct 2026", balance brought forward
#   stmt_w  one "Withdrawal (Dr)/Deposit (Cr)" column with the side in brackets after each amount
import json, pathlib
from pdf_docs import build as B
from pdf_docs.build import PEOPLE, _dmy, _pages, amt, itr, slips3, statement
from slips.build import MONTHS, rs
from slips.held_out import words

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out"

def slip_d(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 50, f["employer"], 15, bold=True); s.at(555, 50, f"Payslip - {MONTHS[m - 1][:3]} {y}", 11, right=True)
        for k, (a, b, c, d) in enumerate((("Name", name, "Emp ID", "10442"), ("DOJ", _dmy(f["date_of_joining"], "-", mon=True), "PAN", pan),
                                          ("Paid days", "31", "Location", "Example City"))):
            for x, v in ((40, a), (120, b), (330, c), (420, d)):
                s.at(x, 84 + 17 * k, v)
        for x, h, r in ((40, "Earnings", 0), (230, "Fixed", 1), (310, "Earned", 1), (330, "Deductions", 0), (555, "Amount", 1)):
            s.at(x, 150, h, right=bool(r), bold=True)
        s.line(40, 156, 555, 156)
        for k, (a, v) in enumerate(t["earn"].items()):
            s.at(40, 174 + 17 * k, a); s.at(230, 174 + 17 * k, rs(v + 1500), right=True); s.at(310, 174 + 17 * k, rs(v), right=True)
        for k, (a, v) in enumerate(t["ded"].items()):
            s.at(330, 174 + 17 * k, a); s.at(555, 174 + 17 * k, rs(v), right=True)
        s.at(40, 240, "Gross", bold=True); s.at(230, 240, rs(f["gross_pay"] + 4500), right=True); s.at(310, 240, rs(f["gross_pay"]), right=True)
        s.at(330, 240, "Total Deductions", bold=True); s.at(555, 240, rs(sum(t["ded"].values())), right=True)
        s.at(40, 280, f"Net Pay for the month: Rs {rs(f['net_pay'])}", 13, bold=True)
        s.end()
    return [draw]

def slip_e(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 50, f["employer"].upper(), 14, bold=True); s.at(40, 68, f"PAY BILL {MONTHS[m - 1].upper()} {y}", 11)
        for k, (a, b) in enumerate((("Name of employee", name), ("PAN No.", pan), ("Date of Appointment", _dmy(f["date_of_joining"], ".")), ("Designation", "Clerk"))):
            s.at(40 + 130 * k, 100, a, 8.5); s.at(40 + 130 * k, 114, b, 10)
        yy = 150
        names = {"Basic": "Basic Pay", "HRA": "House Rent Allowance", "Special Allowance": "Dearness Allowance", "Provident Fund": "P.F. Contribution", "Professional Tax": "Prof. Tax", "Income Tax (TDS)": "Income Tax"}
        for a, v in t["earn"].items():
            s.at(40, yy, names[a]); s.at(360, yy, str(v), right=True); yy += 17
        s.at(40, yy, "Gross Emoluments", bold=True); s.at(360, yy, str(f["gross_pay"]), right=True, bold=True); yy += 26
        for a, v in t["ded"].items():
            s.at(40, yy, names[a]); s.at(360, yy, str(v), right=True); yy += 17
        s.at(40, yy, "Total Recoveries", bold=True); s.at(360, yy, str(sum(t["ded"].values())), right=True, bold=True); yy += 26
        s.at(40, yy, "Net Amount Credited to Bank", bold=True); s.at(360, yy, str(f["net_pay"]), right=True, bold=True)
        s.end()
    return [draw]

def slip_f(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 50, f["employer"], 16, bold=True); s.at(40, 66, "Wholesale and Retail, Main Road", 9)
        s.at(40, 92, f"Salary for: {MONTHS[m - 1][:3]} '{y % 100}"); s.at(40, 108, f"Employee: {name} ({pan})"); s.at(40, 124, f"Joining Dt. {_dmy(f['date_of_joining'], '-')}")
        yy = 156
        for a, v in t["earn"].items():
            s.at(50, yy, a); s.at(330, yy, rs(v) + "/-", right=True); yy += 17
        s.at(50, yy, "Total Salary"); s.at(330, yy, rs(f["gross_pay"]) + "/-", right=True); yy += 24
        for a, v in t["ded"].items():
            s.at(50, yy, a + " (less)"); s.at(330, yy, rs(v) + "/-" if v else "Nil", right=True); yy += 17
        s.at(50, yy + 6, "Amount Payable", 12, bold=True); s.at(330, yy + 6, rs(f["net_pay"]) + "/-", 12, right=True, bold=True)
        s.at(50, yy + 28, f"(Rupees {words(f['net_pay'])} only)", 9)
        s.end()
    return [draw]

def itr_c(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def one(s):
        s.at(40, 50, "Return Filing Status - Receipt", 14, bold=True)
        for k, (x, v) in enumerate((("Taxpayer", name), ("PAN", pan), ("AY", f["assessment_year"]), ("ITR type", f["itr_form"]), ("Filing date", _dmy(f["filed_on"], ".")),
                                    ("Status", "Successfully e-Verified"), ("Ack. no.", "SPEC0000123456789"))):
            s.at(50, 84 + 17 * k, x); s.at(230, 84 + 17 * k, v)
        for k, (x, v) in enumerate((("Gross total income (Rs)", f["gross_total_income"]), ("Deductions under Chapter VI-A", t["ded"]), ("Total income (Rs)", f["total_income"]))):
            s.at(50, 230 + 20 * k, x); s.at(400, 230 + 20 * k, str(k + 1)); s.at(545, 230 + 20 * k, str(v), right=True)
        s.end()
    def two(s):
        s.at(40, 50, "Business or profession, summary", 13, bold=True); s.at(40, 70, f"PAN {pan}   Financial Year {int(f['assessment_year'][:4]) - 1}-{f['assessment_year'][2:4]}")
        for k, (x, v) in enumerate((("Gross receipts", b["turnover"]), ("Interest expense", b["interest"]), ("Depreciation allowable", b["depreciation"]), ("Net profit", b["net_profit"]))):
            s.at(50, 100 + 20 * k, x); s.at(400, 100 + 20 * k, str(k + 11)); s.at(545, 100 + 20 * k, str(v), right=True)
        s.end()
    return [one, two]

def itr_d(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def head(s, n):
        s.at(40, 36, f"{f['itr_form']}", 13, bold=True); s.at(300, 36, "INDIAN INCOME TAX RETURN", 11, bold=True); s.at(555, 36, f"Assessment Year: {f['assessment_year']}", 9, right=True)
        s.at(40, 52, f"Name: {name}", 9); s.at(300, 52, f"PAN: {pan}", 9); s.at(555, 800, f"Page {n} of 3", 8, right=True)
    def one(s):
        head(s, 1)
        s.at(40, 90, "Part A - Profit and loss", bold=True)
        for k, (x, v) in enumerate((("Total revenue from operations", b["turnover"]), ("Interest", b["interest"]), ("Depreciation", b["depreciation"]), ("Profit before tax", b["net_profit"]))):
            s.at(50, 112 + 18 * k, x); s.at(545, 112 + 18 * k, rs(v), right=True)
        s.end()
    def two(s):
        head(s, 2)
        s.at(40, 90, "Part B - Computation of total income", bold=True)
        for k, (x, v) in enumerate((("Income from business or profession", b["net_profit"]), ("Income from other sources", t["other"]), ("Gross Total Income", f["gross_total_income"]),
                                    ("Total deductions", t["ded"]), ("Net taxable income", f["total_income"]))):
            s.at(50, 112 + 18 * k, x); s.at(545, 112 + 18 * k, rs(v), right=True)
        s.end()
    def three(s):
        head(s, 3)
        s.at(40, 90, "Verification", bold=True); s.at(50, 112, f"Date of submission: {_dmy(f['filed_on'], '/')}"); s.at(50, 130, "Mode: online, verified with an electronic code")
        s.end()
    return [one, two, three]

def stmt_u(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts, count = _pages(f["rows"], 26, 32), [0]
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, "DETAILED STATEMENT", 13, bold=True); s.at(40, y + 20, f"Name: {name}"); s.at(330, y + 20, f"A/C No: {acc}")
                s.at(40, y + 36, f"Transaction Period: From {_dmy(f['period_from'] + '-01')} To {_dmy(f['period_to'] + '-28')}")
                s.at(40, y + 52, f"Opening Balance (INR): {amt(f['opening_balance'])}"); y += 78
            for x, a, b, r in ((40, "S", "No.", 0), (62, "Value", "Date", 0), (118, "Transaction", "Date", 0), (180, "Transaction", "Remarks", 0),
                               (400, "Withdrawal", "Amount (INR)", 1), (478, "Deposit", "Amount (INR)", 1), (558, "Balance", "(INR)", 1)):
                s.at(x, y, a, 8, right=bool(r), bold=True); s.at(x, y + 10, b, 8, right=bool(r), bold=True)
            s.line(40, y + 14, 558, y + 14); y += 27
            for x in part:
                count[0] += 1
                s.at(40, y, count[0], 8); s.at(62, y, _dmy(x["date"]), 8); s.at(118, y, _dmy(x["date"]), 8); s.at(180, y, x["narration"], 8)
                s.at(400, y, amt(x["debit"]), 8, right=True); s.at(478, y, amt(x["credit"]), 8, right=True); s.at(558, y, amt(x["balance"]), 8, right=True); y += 19
            if i == len(parts) - 1:
                s.at(40, y + 8, f"Closing Balance (INR): {amt(f['closing_balance'])}")
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_v(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"][::-1], 30, 38)
    def dt(iso):
        y, m, d = iso.split("-")
        return f"{int(d)} {MONTHS[int(m) - 1][:3]} {y}"
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 13, bold=True)
                for k, (a, b) in enumerate((("Account Name", name), ("Account Number", acc), ("Start Date", dt(f["period_from"] + "-01")), ("End Date", dt(f["period_to"] + "-28")),
                                            ("Opening Balance", amt(f["opening_balance"])), ("Closing Balance", amt(f["closing_balance"])))):
                    s.at(40, y + 20 + 14 * k, a, 9); s.at(150, y + 20 + 14 * k, ": " + b, 9)
                y += 120
            for x, h, r in ((40, "Txn Date", 0), (95, "Value Date", 0), (152, "Description", 0), (330, "Ref No./Cheque No.", 0), (450, "Debit", 1), (505, "Credit", 1), (565, "Balance", 1)):
                s.at(x, y, h, 8, right=bool(r), bold=True)
            y += 16
            for x in part:
                s.at(40, y, dt(x["date"]), 8); s.at(95, y, dt(x["date"]), 8); s.at(152, y, x["narration"], 7.5)
                if x["debit"]: s.at(450, y, amt(x["debit"]), 8, right=True)
                if x["credit"]: s.at(505, y, amt(x["credit"]), 8, right=True)
                s.at(565, y, amt(x["balance"]), 8, right=True); y += 17
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_w(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 28, 36)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 13); s.at(40, y + 18, name); s.at(300, y + 18, f"Period : {_dmy(f['period_from'] + '-01', '-')} To {_dmy(f['period_to'] + '-28', '-')}")
                s.at(300, y + 32, f"Account No : {acc}"); y += 60
            for x, h, r in ((40, "Date", 0), (100, "Narration", 0), (320, "Chq/Ref No", 0), (480, "Withdrawal (Dr)/Deposit (Cr)", 1), (565, "Balance", 1)):
                s.at(x, y, h, 8.5, right=bool(r), bold=True)
            y += 17
            if i == 0:
                s.at(100, y, "B/F", 8.5); s.at(565, y, amt(f["opening_balance"]) + "(Cr)", 8.5, right=True); y += 17
            for k, x in enumerate(part):
                s.at(40, y, _dmy(x["date"], "-"), 8.5); s.at(100, y, x["narration"], 8); s.at(320, y, f"REF-{i}{k:03d}", 8)
                s.at(480, y, amt(x["debit"] or x["credit"]) + ("(Dr)" if x["debit"] else "(Cr)"), 8.5, right=True); s.at(565, y, amt(x["balance"]) + "(Cr)", 8.5, right=True); y += 17
            if i == len(parts) - 1:
                s.at(40, y + 10, f"Closing Balance : {amt(f['closing_balance'])}(Cr)", 9)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

LAYOUT = {"slip_d": slip_d, "slip_e": slip_e, "slip_f": slip_f, "itr_c": itr_c, "itr_d": itr_d, "stmt_u": stmt_u, "stmt_v": stmt_v, "stmt_w": stmt_w}
HALF = B.HALF

def _set() -> dict:
    d = slips3(1, "Model Infotech Pvt Ltd", "2021-06-14", 55000, 22000, 18000, 6600, 7200)
    e = slips3(1, "Model State Transport Corporation", "2009-12-01", 62000, 14880, 21700, 7440, 6940)
    f = slips3(1, "Anand Model Stores", "2022-10-19", 21000, 6000, 3000, 2520, 0)
    u = statement(1, HALF, 8050025, "u", salary={m: 81000 for m in HALF}, employer="Model Infotech Pvt Ltd", emi=("EXAMPLE HOME FINANCE", 14250))
    v = statement(2, HALF, 22100000, "v", clients=5, per_month=9, emi=("MODEL CAPITAL", 32600), cash=(11, 60000))
    w = statement(2, HALF, 990455, "w", clients=3, per_month=7, cash=(21, 15000))
    i1 = itr(2, "2025-26", "ITR-3", 7450000, 1320000, 172000, 118000, 36000, 150000, "2025-10-21")
    i2 = itr(2, "2026-27", "ITR-3", 8110000, 1455000, 154800, 104500, 39000, 150000, "2026-10-12")
    i3 = itr(2, "2026-27", "ITR-4", 2980000, 715000, 0, 21500, 12000, 50000, "2026-07-24")
    return {"U01": dict(docs=[(x, "slip_d") for x in d]), "U02": dict(docs=[(x, "slip_e") for x in e]), "U03": dict(docs=[(x, "slip_f") for x in f]),
            "U04": dict(docs=[(u, "stmt_u")]), "U05": dict(docs=[(v, "stmt_v")], password="MODE0102"), "U06": dict(docs=[(w, "stmt_w")]),
            "U07": dict(docs=[(i1, "itr_c"), (i2, "itr_c")]), "U08": dict(docs=[(i1, "itr_d"), (i2, "itr_d")]),
            "U09": dict(docs=[(x, "slip_d") for x in d] + [(u, "stmt_u")]), "U10": dict(docs=[(i3, "itr_d"), (v, "stmt_v"), (w, "stmt_w")]),
            "U11": dict(docs=[(x, "slip_e") for x in e] + [(i2, "itr_c")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "pdf-text-v1", "files": B.write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
