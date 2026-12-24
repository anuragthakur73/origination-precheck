# Held-out PDFs, set 3 (ADR-027): six more layouts, drawn AFTER pdf-text-v3 was frozen; see the commit order.
#
# run: python -m pdf_docs.held_out_3    writes pdf_docs/held_out_3.json and pdf_docs/held_out_3/*.pdf
#
#   slip_i  "Company Name" as a label, month as 10/2026, a cumulative column, "Net Amount Payable"
#   slip_j  a co-operative society's slip: serial numbers before each line, "Total Deduction" in the singular, western grouping
#   itr_g   numbered lines ("7. Gross Total Income"), the filing date inside a sentence
#   itr_h   an e-filing portal's cards: every label above its value
#   stmt_s  one signed amount column, a time after each date, newest first
#   stmt_t  a dash in the empty column, DR and CR headings, value date before posting date, a branch code column
import json, pathlib
from pdf_docs import build as B
from pdf_docs.build import PEOPLE, _dmy, _pages, amt, itr, slips3, statement
from slips.build import MONTHS, rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_3"

def slip_i(t):
    def draw(s):
        f, (name, pan, acc), n = t["fields"], PEOPLE[t["person"]], t["months_paid"]
        y, m = f["pay_month"].split("-")
        s.at(220, 46, "SALARY SLIP", 14, bold=True)
        for k, (a, b, c, d) in enumerate((("Company Name", f["employer"], "Salary Month", f"{m}/{y}"), ("Employee Name", name, "Date of Joining", _dmy(f["date_of_joining"], "-")),
                                          ("PAN", pan, "Bank Account", acc))):
            for x, v in ((40, a), (130, ": " + b), (340, c), (430, ": " + d)):
                s.at(x, 76 + 17 * k, v, 9.5)
        s.at(40, 146, "Particulars", bold=True); s.at(360, 146, "For the month", right=True, bold=True); s.at(500, 146, "Cumulative", right=True, bold=True)
        yy = 166
        def row(a, v, bold=False):
            nonlocal yy
            s.at(40, yy, a, bold=bold); s.at(360, yy, rs(v), right=True, bold=bold); s.at(500, yy, rs(v * n), right=True, bold=bold); yy += 17
        for a, v in t["earn"].items(): row(a, v)
        row("Gross Amount", f["gross_pay"], True)
        for a, v in t["ded"].items(): row(a, v)
        row("Total Deductions", sum(t["ded"].values()), True); row("Net Amount Payable", f["net_pay"], True)
        s.end()
    return [draw]

def slip_j(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        w = lambda v: f"{v:,}"
        s.at(40, 46, f["employer"], 14, bold=True); s.at(40, 64, f"Salary statement for the month of {MONTHS[m - 1]} {y}")
        s.at(40, 88, f"Name of the employee: {name}"); s.at(330, 88, f"PAN: {pan}"); s.at(40, 104, f"Joined on: {_dmy(f['date_of_joining'], ' ', mon=True)}")
        yy, k = 136, 1
        for a, v in t["earn"].items(): s.at(40, yy, k); s.at(62, yy, a); s.at(320, yy, w(v), right=True); yy += 16; k += 1
        s.at(62, yy, "Gross Pay", bold=True); s.at(320, yy, w(f["gross_pay"]), right=True); yy += 22
        for a, v in t["ded"].items(): s.at(40, yy, k); s.at(62, yy, a); s.at(320, yy, w(v), right=True); yy += 16; k += 1
        s.at(62, yy, "Total Deduction", bold=True); s.at(320, yy, w(sum(t["ded"].values())), right=True); yy += 22
        s.at(62, yy, "Take Home Pay", bold=True); s.at(320, yy, w(f["net_pay"]), right=True)
        s.end()
    return [draw]

def itr_g(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    a = int(f["assessment_year"][:4])
    def draw(s):
        s.at(40, 48, f"Computation of income for A.Y. {f['assessment_year']}", 13, bold=True); s.at(40, 68, f"Name: {name}"); s.at(330, 68, f"PAN: {pan}"); s.at(40, 84, f"Previous year ended 31st March {a}")
        for k, (x, v) in enumerate((("1. Gross receipts", b["turnover"]), ("2. Interest paid", b["interest"]), ("3. Depreciation", b["depreciation"]), ("4. Net profit", b["net_profit"]),
                                    ("5. Business income", b["net_profit"]), ("6. Income from other sources", t["other"]), ("7. Gross Total Income", f["gross_total_income"]),
                                    ("8. Deductions under Chapter VI-A", t["ded"]), ("9. Total Income (7 - 8)", f["total_income"]))):
            s.at(50, 114 + 18 * k, x); s.at(500, 114 + 18 * k, rs(v), right=True)
        s.at(40, 300, f"The return in Form {f['itr_form']} was filed electronically on {_dmy(f['filed_on'], '-', mon=True)} under section 139(1).")
        s.end()
    return [draw]

def itr_h(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def draw(s):
        s.at(40, 48, "Income Tax Return - filed form details", 14, bold=True)
        cards = [(("Assessment Year", f["assessment_year"]), ("ITR Form", f["itr_form"]), ("Filing Date", _dmy(f["filed_on"], "-", mon=True))),
                 (("Name", name), ("PAN", pan), ("Filing Type", "Original")),
                 (("Gross Total Income", rs(f["gross_total_income"])), ("Total Deductions", rs(t["ded"])), ("Total Income", rs(f["total_income"]))),
                 (("Gross Receipts", rs(b["turnover"])), ("Net Profit", rs(b["net_profit"])), ("Depreciation", rs(b["depreciation"])))]
        for r, row in enumerate(cards):
            for c, (x, v) in enumerate(row):
                s.at(40 + 180 * c, 84 + 48 * r, x, 8.5); s.at(40 + 180 * c, 100 + 48 * r, v, 12)
        s.end()
    return [draw]

def stmt_s(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"][::-1], 30, 38)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, "Account statement", 14, bold=True); s.at(40, y + 20, f"Account holder: {name}"); s.at(330, y + 20, f"Account number: {acc}")
                s.at(40, y + 36, f"From {_dmy(f['period_from'] + '-01', '-')} to {_dmy(f['period_to'] + '-28', '-')}")
                s.at(40, y + 52, f"Opening balance: Rs. {amt(f['opening_balance'])}"); s.at(330, y + 52, f"Closing balance: Rs. {amt(f['closing_balance'])}"); y += 78
            for x, h, r in ((40, "Transaction Date", 0), (150, "Description", 0), (440, "Amount (Rs.)", 1), (555, "Balance (Rs.)", 1)):
                s.at(x, y, h, 9, right=bool(r), bold=True)
            y += 17
            for k, x in enumerate(part):
                s.at(40, y, f"{_dmy(x['date'], '-')} {10 + k % 8}:{17 + k:02d}:05", 9); s.at(150, y, x["narration"], 9)
                s.at(440, y, ("-" if x["debit"] else "+") + amt(x["debit"] or x["credit"]), 9, right=True); s.at(555, y, amt(x["balance"]), 9, right=True); y += 17
            s.at(500, 800, f"{i + 1}/{len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_t(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 28, 36)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 14, bold=True); s.at(40, y + 20, f"Name : {name}"); s.at(330, y + 20, f"Account No. {acc}")
                s.at(40, y + 36, f"Statement Period : {_dmy(f['period_from'] + '-01')} - {_dmy(f['period_to'] + '-28')}"); y += 64
            for x, h, r in ((40, "Value Date", 0), (100, "Post Date", 0), (160, "Branch Code", 0), (225, "Description", 0), (410, "DR", 1), (485, "CR", 1), (565, "Balance", 1)):
                s.at(x, y, h, 8.5, right=bool(r), bold=True)
            y += 17
            if i == 0:
                s.at(225, y, "OPENING BALANCE", 8.5); s.at(565, y, amt(f["opening_balance"]) + "CR", 8.5, right=True); y += 17
            for x in part:
                s.at(40, y, _dmy(x["date"]), 8.5); s.at(100, y, _dmy(x["date"]), 8.5); s.at(160, y, "04417", 8.5); s.at(225, y, x["narration"], 8)
                s.at(410, y, amt(x["debit"]) if x["debit"] else "-", 8.5, right=True); s.at(485, y, amt(x["credit"]) if x["credit"] else "-", 8.5, right=True)
                s.at(565, y, amt(x["balance"]) + "CR", 8.5, right=True); y += 17
            if i == len(parts) - 1:
                s.at(225, y, "CLOSING BALANCE", 8.5); s.at(565, y, amt(f["closing_balance"]) + "CR", 8.5, right=True)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

LAYOUT = {"slip_i": slip_i, "slip_j": slip_j, "itr_g": itr_g, "itr_h": itr_h, "stmt_s": stmt_s, "stmt_t": stmt_t}

def _set() -> dict:
    a = slips3(1, "Sample Cold Chain Services Pvt Ltd", "2018-05-21", 51000, 20400, 11200, 6120, 4300)
    b = slips3(1, "Example Milk Producers Cooperative Society", "2014-09-08", 29000, 11600, 5400, 3480, 600)
    x = statement(1, B.HALF, 12044060, "s", salary={m: a[0]["fields"]["net_pay"] for m in B.HALF}, employer="Sample Cold Chain Services", emi=("SPECIMEN BIKE LOANS", 4150))
    y = statement(2, B.HALF, 50520075, "t", clients=4, per_month=7, emi=("SAMPLE MACHINERY FINANCE", 52800), cash=(19, 35000))
    i1 = itr(2, "2025-26", "ITR-3", 10450000, 1822000, 231000, 162000, 34000, 150000, "2025-10-30")
    i2 = itr(2, "2026-27", "ITR-3", 11210000, 1968000, 214500, 149300, 37000, 150000, "2026-10-26")
    return {"W01": dict(docs=[(d, "slip_i") for d in a]), "W02": dict(docs=[(d, "slip_j") for d in b]), "W03": dict(docs=[(i1, "itr_g"), (i2, "itr_g")]),
            "W04": dict(docs=[(i1, "itr_h"), (i2, "itr_h")]), "W05": dict(docs=[(x, "stmt_s")]), "W06": dict(docs=[(y, "stmt_t")], password="SAMP0909"),
            "W07": dict(docs=[(d, "slip_i") for d in a] + [(x, "stmt_s")]), "W08": dict(docs=[(i2, "itr_g"), (i1, "itr_h"), (y, "stmt_t")]),
            "W09": dict(docs=[(b[0], "slip_j"), (y, "stmt_t")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "pdf-text-v3", "files": B.write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_3.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
