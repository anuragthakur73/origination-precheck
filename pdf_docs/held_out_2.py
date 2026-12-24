# Held-out PDFs, set 2 (ADR-027): six more layouts, drawn AFTER pdf-text-v2 was frozen; see the commit order. Set 1 taught v2, so
# it no longer counts; these do. Several are drawn to tempt a wrong reading, not only a blank one.
#
# run: python -m pdf_docs.held_out_2    writes pdf_docs/held_out_2.json and pdf_docs/held_out_2/*.pdf
#
#   slip_g  the payroll software's name larger than the employer's; Rate, Current and YTD columns; a pay date in the next month
#   slip_h  a card layout: big NET PAY under its label, a yearly gross in the heading box
#   itr_e   two income columns, this year's and last year's
#   itr_f   an original and a revised return's dates on one page
#   stmt_x  headings on the first page only, dates as "01 Oct 26", numeric cheque numbers, an overdrawn (Dr) balance
#   stmt_y  deposits before withdrawals, narrations over three lines, a page total on every page
import json, pathlib
from pdf_docs import build as B
from pdf_docs.build import PEOPLE, _dmy, _pages, amt, itr, slips3, statement
from slips.build import MONTHS, rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_2"

def _next(ym):
    y, m = map(int, ym.split("-"))
    return f"{y + m // 12}-{m % 12 + 1:02d}"

def slip_g(t):
    def draw(s):
        f, (name, pan, acc), n = t["fields"], PEOPLE[t["person"]], t["months_paid"]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 50, "PayEasy", 20, bold=True); s.at(300, 46, f["employer"], 12, bold=True); s.at(300, 62, "Payslip for the period of " + f"{MONTHS[m - 1]} {y}", 10)
        for k, (a, b, c, d) in enumerate((("Employee Name", name, "Employee ID", "77120"), ("Date Joined", _dmy(f["date_of_joining"], " ", mon=True), "PAN", pan),
                                          ("Pay Date", _dmy(_next(f["pay_month"]) + "-01"), "Bank A/c", acc))):
            for x, v in ((40, a), (140, b), (330, c), (420, d)):
                s.at(x, 92 + 16 * k, v, 9)
        for x, h in ((230, "Rate"), (330, "Current"), (440, "YTD")):
            s.at(x, 156, h, right=True, bold=True)
        yy = 174
        def row(a, r, v, bold=False):
            nonlocal yy
            s.at(40, yy, a, bold=bold)
            for x, q in ((230, r), (330, v), (440, v * n)):
                s.at(x, yy, rs(q) + ".00", right=True, bold=bold)
            yy += 17
        for a, v in t["earn"].items(): row(a, v + 1000, v)
        row("Gross Salary", f["gross_pay"] + 3000, f["gross_pay"], True); yy += 8
        for a, v in t["ded"].items(): row(a, v, v)
        row("Total Deductions", sum(t["ded"].values()), sum(t["ded"].values()), True); yy += 8
        row("Net Salary", f["net_pay"] + 3000, f["net_pay"], True)
        s.end()
    return [draw]

def slip_h(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 48, f["employer"], 14, bold=True); s.at(40, 66, f"Pay advice, {MONTHS[m - 1]} {y}", 11)
        s.at(40, 96, "EMPLOYEE", 8); s.at(40, 110, name, 11); s.at(240, 96, "PAN", 8); s.at(240, 110, pan, 11); s.at(400, 96, "DOJ", 8); s.at(400, 110, _dmy(f["date_of_joining"], "/"), 11)
        s.at(40, 140, "NET PAY", 8); s.at(40, 160, rs(f["net_pay"]), 18, bold=True); s.at(240, 140, "GROSS PAY", 8); s.at(240, 160, rs(f["gross_pay"]), 18)
        s.at(400, 140, "ANNUAL GROSS", 8); s.at(400, 160, rs(f["gross_pay"] * 12), 18)
        yy = 200
        for a, v in t["earn"].items(): s.at(40, yy, a); s.at(300, yy, rs(v), right=True); yy += 16
        for a, v in t["ded"].items(): s.at(40, yy, a); s.at(300, yy, "-" + rs(v), right=True); yy += 16
        s.end()
    return [draw]

def itr_e(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    a = int(f["assessment_year"][:4])
    def draw(s):
        s.at(40, 50, "Statement of Total Income", 14, bold=True); s.at(40, 70, f"Name of assessee: {name}"); s.at(330, 70, f"PAN: {pan}")
        s.at(40, 86, f"Assessment Year: {f['assessment_year']}"); s.at(330, 86, f"Form: {f['itr_form']}"); s.at(40, 102, f"Date of filing: {_dmy(f['filed_on'], '-', mon=True)}")
        s.at(40, 130, "Particulars", bold=True); s.at(440, 130, "Current year", right=True, bold=True); s.at(550, 130, "Previous year", right=True, bold=True)
        rows = (("Income from business or profession", b["net_profit"]), ("Income from other sources", t["other"]), ("Gross Total Income", f["gross_total_income"]),
                ("Deductions under Chapter VI-A", t["ded"]), ("Total Income", f["total_income"]))
        for k, (x, v) in enumerate(rows):
            s.at(50, 150 + 18 * k, x); s.at(440, 150 + 18 * k, rs(v), right=True); s.at(550, 150 + 18 * k, rs(v - (0 if "VI-A" in x or "other" in x else 111000)), right=True)
        for k, (x, v) in enumerate((("Gross receipts", b["turnover"]), ("Depreciation", b["depreciation"]), ("Interest paid", b["interest"]))):
            s.at(50, 270 + 18 * k, x); s.at(440, 270 + 18 * k, rs(v), right=True)
        s.at(50, 340, f"Business figures are for the year ended 31 March {a}.", 9)
        s.end()
    return [draw]

def itr_f(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def draw(s):
        s.at(40, 50, "INDIAN INCOME TAX RETURN ACKNOWLEDGEMENT", 13, bold=True); s.at(400, 68, f"Assessment Year {f['assessment_year']}")
        for k, (x, v) in enumerate((("PAN", pan), ("Name", name), ("Status", "Individual"), ("Form Number", f["itr_form"]), ("Filed u/s", "139(5) Revised"))):
            s.at(50, 92 + 16 * k, x); s.at(200, 92 + 16 * k, v)
        s.at(50, 180, "Original return filed on"); s.at(250, 180, _dmy(f["assessment_year"][:4] + "-07-15"))
        s.at(50, 196, "Date of filing"); s.at(250, 196, _dmy(f["filed_on"]))
        for k, (x, v) in enumerate((("Total turnover", b["turnover"]), ("Net profit", b["net_profit"]), ("Gross Total Income", f["gross_total_income"]), ("Total deductions", t["ded"]), ("Total Income", f["total_income"]),
                                    ("Net tax payable", round(f["total_income"] * .1)))):
            s.at(50, 230 + 18 * k, x); s.at(420, 230 + 18 * k, k + 1); s.at(545, 230 + 18 * k, rs(v), right=True)
        s.end()
    return [draw]

def stmt_x(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 30, 40)
    def bal(p): return amt(p) + (" Dr" if p < 0 else " Cr")
    def dt(iso): return f"{iso[8:]} {MONTHS[int(iso[5:7]) - 1][:3]} {iso[2:4]}"
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 14, bold=True); s.at(40, y + 20, f"Customer Name: {name}"); s.at(330, y + 20, f"Account Number: {acc}")
                s.at(40, y + 36, f"Statement for the period {_dmy(f['period_from'] + '-01')} to {_dmy(f['period_to'] + '-28')}")
                s.at(40, y + 52, "Opening Balance"); s.at(200, y + 52, bal(f["opening_balance"])); y += 78
                for x, h, r in ((40, "Date", 0), (100, "Transaction Details", 0), (330, "Cheque No.", 0), (430, "Withdrawals", 1), (495, "Deposits", 1), (565, "Balance", 1)):
                    s.at(x, y, h, 8.5, right=bool(r), bold=True)
                y += 17
            for k, x in enumerate(part):
                s.at(40, y, dt(x["date"]), 8.5); s.at(100, y, x["narration"], 8)
                if k % 5 == 2: s.at(330, y, f"{100200 + 40 * i + k}", 8)
                if x["debit"]: s.at(430, y, amt(x["debit"]), 8.5, right=True)
                if x["credit"]: s.at(495, y, amt(x["credit"]), 8.5, right=True)
                s.at(565, y, bal(x["balance"]), 8.5, right=True); y += 17
            if i == len(parts) - 1:
                s.at(40, y + 10, "Closing Balance"); s.at(200, y + 10, bal(f["closing_balance"]))
            s.at(270, 800, f"Page {i + 1} of {len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_y(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 16, 19)
    def page(i, part):
        def draw(s):
            y = 40
            s.at(40, y, t["bank"] + " - Account Statement", 12, bold=True)
            if i == 0:
                s.at(40, y + 18, f"Account Name: {name}"); s.at(330, y + 18, f"A/c Number: {acc}"); s.at(40, y + 34, f"Period: {MONTHS[int(f['period_from'][5:]) - 1]} {f['period_from'][:4]} - {MONTHS[int(f['period_to'][5:]) - 1]} {f['period_to'][:4]}")
                s.at(40, y + 50, f"Opening Balance: {amt(f['opening_balance'])}"); s.at(330, y + 50, f"Closing Balance: {amt(f['closing_balance'])}"); y += 50
            y += 26
            for x, h, r in ((40, "Post Date", 0), (105, "Particulars", 0), (390, "Deposits", 1), (470, "Withdrawals", 1), (555, "Balance", 1)):
                s.at(x, y, h, 9, right=bool(r), bold=True)
            y += 18
            for x in part:
                w = x["narration"].split()
                s.at(40, y, _dmy(x["date"], "-"), 9); s.at(105, y, " ".join(w[:2]), 9)
                if x["credit"]: s.at(390, y, amt(x["credit"]), 9, right=True)
                if x["debit"]: s.at(470, y, amt(x["debit"]), 9, right=True)
                s.at(555, y, amt(x["balance"]), 9, right=True)
                if w[2:3]: s.at(105, y + 11, w[2], 9)
                if w[3:]: s.at(105, y + 22, " ".join(w[3:]), 9)
                y += 36
            s.at(105, y, "Page Total", 9, bold=True); s.at(390, y, amt(sum(x["credit"] for x in part)), 9, right=True); s.at(470, y, amt(sum(x["debit"] for x in part)), 9, right=True)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

LAYOUT = {"slip_g": slip_g, "slip_h": slip_h, "itr_e": itr_e, "itr_f": itr_f, "stmt_x": stmt_x, "stmt_y": stmt_y}

def _set() -> dict:
    g = slips3(1, "Specimen Marine Products Ltd", "2020-02-17", 47000, 18800, 9500, 5640, 3100)
    h = slips3(1, "Example Diagnostics LLP", "2023-08-01", 36000, 14400, 7600, 4320, 1450)
    x = statement(1, B.HALF, 1875010, "x", salary={m: g[0]["fields"]["net_pay"] for m in B.HALF}, employer="Specimen Marine Products Ltd", emi=("MODEL AUTO LOANS", 27500), per_month=10)
    y = statement(2, B.HALF, 40250000, "y", clients=4, per_month=6, emi=("EXAMPLE BUSINESS CREDIT", 41200), cash=(13, 72000))
    i1 = itr(2, "2025-26", "ITR-3", 9120000, 1610000, 205000, 141000, 28000, 150000, "2025-10-29")
    i2 = itr(2, "2026-27", "ITR-3", 9980000, 1745000, 188300, 126700, 31000, 150000, "2026-10-19")
    return {"V01": dict(docs=[(d, "slip_g") for d in g]), "V02": dict(docs=[(d, "slip_h") for d in h]), "V03": dict(docs=[(i1, "itr_e"), (i2, "itr_e")]),
            "V04": dict(docs=[(i1, "itr_f"), (i2, "itr_f")]), "V05": dict(docs=[(x, "stmt_x")], password="SPEC1702"), "V06": dict(docs=[(y, "stmt_y")]),
            "V07": dict(docs=[(x, "stmt_x")] + [(d, "slip_g") for d in g]), "V08": dict(docs=[(i1, "itr_f"), (i2, "itr_e"), (y, "stmt_y")]),
            "V09": dict(docs=[(i2, "itr_f"), (y, "stmt_y")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "pdf-text-v2", "files": B.write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_2.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
