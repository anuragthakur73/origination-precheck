# Held-out PDFs, set 4 (ADR-029): six more layouts, drawn AFTER pdf-text-v5 and statement-page-v1 were frozen; see the commit order.
#
# run: python -m pdf_docs.held_out_4    writes pdf_docs/held_out_4.json and pdf_docs/held_out_4/*.pdf
#
#   slip_k  a ruled form, month as Oct-26, earnings and deductions side by side, "Net Salary Credited"
#   slip_l  a letter-like slip: everything in one column, "Gross Earnings" and "Net Pay for the month"
#   itr_i   two pages: the year in the page heading, "Date of e-Filing", the figures on page 2 with last year's beside them
#   itr_j   "Assessment Year" directly under PAN and the address, amounts with Rs. before them
#   stmt_m  a summary box with opening and closing balance under their labels, a cheque number column
#   stmt_n  newest first, one amount column with Dr or Cr after each figure, the opening balance as the last row, page totals
import json, pathlib
from pdf_docs import build as B
from pdf_docs.build import PEOPLE, _dmy, _pages, amt, itr, slips3, statement
from slips.build import MONTHS, rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_4"

def slip_k(t):
    def draw(s):
        f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
        y, m = f["pay_month"].split("-")
        s.at(40, 46, f["employer"], 14, bold=True); s.at(40, 64, f"Pay slip: {MONTHS[int(m) - 1][:3]}-{y[2:]}")
        for k, (a, b, c, d) in enumerate((("Employee Name", name, "Employee No.", "E-2208"), ("PAN", pan, "DOJ", _dmy(f["date_of_joining"], "-", mon=True)), ("Bank A/c No.", acc, "Grade", "M2"))):
            for x, v in ((40, a), (130, b), (330, c), (420, d)):
                s.at(x, 92 + 18 * k, v)
        yy = 164
        for x, h, r in ((40, "Earnings", 0), (270, "Rs.", 1), (310, "Deductions", 0), (550, "Rs.", 1)):
            s.at(x, yy, h, right=bool(r), bold=True)
        e, d = list(t["earn"].items()), list(t["ded"].items())
        for k in range(max(len(e), len(d))):
            if k < len(e): s.at(40, yy + 18 * (k + 1), e[k][0]); s.at(270, yy + 18 * (k + 1), rs(e[k][1]), right=True)
            if k < len(d): s.at(310, yy + 18 * (k + 1), d[k][0]); s.at(550, yy + 18 * (k + 1), rs(d[k][1]), right=True)
        yy += 18 * (max(len(e), len(d)) + 1) + 6
        s.at(40, yy, "Gross Salary", bold=True); s.at(270, yy, rs(f["gross_pay"]), right=True, bold=True)
        s.at(310, yy, "Total Deductions", bold=True); s.at(550, yy, rs(sum(t["ded"].values())), right=True, bold=True)
        s.at(40, yy + 28, "Net Salary Credited", 11, bold=True); s.at(270, yy + 28, rs(f["net_pay"]), 11, right=True, bold=True)
        s.end()
    return [draw]

def slip_l(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(60, 50, f["employer"], 13, bold=True); s.at(60, 74, f"Salary certificate for {MONTHS[m - 1]} {y}", 11)
        s.at(60, 104, f"Employee Name : {name}"); s.at(60, 120, f"PAN : {pan}"); s.at(60, 136, f"Date of Joining : {_dmy(f['date_of_joining'], '.')}")
        yy = 170
        def row(a, v, bold=False):
            nonlocal yy
            s.at(60, yy, a, bold=bold); s.at(380, yy, f"{v:,}.00", right=True, bold=bold); yy += 19
        for a, v in t["earn"].items(): row(a, v)
        row("Gross Earnings", f["gross_pay"], True); yy += 6
        for a, v in t["ded"].items(): row(a, v)
        row("Total Deductions", sum(t["ded"].values()), True); yy += 6
        row("Net Pay for the month", f["net_pay"], True)
        s.end()
    return [draw]

def itr_i(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def head(s, n):
        s.at(40, 44, f"{f['itr_form']}  Return of Income  Assessment Year {f['assessment_year']}", 12, bold=True); s.at(500, 800, f"Page {n} of 2", 8)
    def one(s):
        head(s, 1)
        for k, (a, v) in enumerate((("Name of Assessee", name), ("PAN", pan), ("Date of e-Filing", _dmy(f["filed_on"], "/")), ("Verification", "Aadhaar OTP"), ("Residential Status", "Resident"))):
            s.at(40, 84 + 20 * k, a); s.at(220, 84 + 20 * k, v)
        s.end()
    def two(s):
        head(s, 2)
        s.at(420, 80, "Current year", right=True, bold=True); s.at(540, 80, "Previous year", right=True, bold=True)
        for k, (a, v) in enumerate((("Gross receipts", b["turnover"]), ("Depreciation", b["depreciation"]), ("Interest", b["interest"]), ("Net profit", b["net_profit"]),
                                    ("Gross Total Income", f["gross_total_income"]), ("Deductions under Chapter VI-A", t["ded"]), ("Total Income", f["total_income"]))):
            s.at(40, 102 + 20 * k, a); s.at(420, 102 + 20 * k, rs(v), right=True); s.at(540, 102 + 20 * k, rs(v * 9 // 10), right=True)
        s.end()
    return [one, two]

def itr_j(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def draw(s):
        s.at(40, 46, "Acknowledgement of Income Tax Return", 13, bold=True)
        for k, (a, v) in enumerate((("Name", name), ("Address", "12 Sample Road, Example City"), ("PAN", pan), ("Assessment Year", f["assessment_year"]), ("Form No.", f["itr_form"]),
                                    ("Filed on", _dmy(f["filed_on"], "-")), ("Acknowledgement Number", "SPEC0000987654321"))):
            s.at(40, 80 + 18 * k, a); s.at(230, 80 + 18 * k, v)
        for k, (a, v) in enumerate((("Gross receipts of business", b["turnover"]), ("Net profit", b["net_profit"]), ("Gross Total Income", f["gross_total_income"]),
                                    ("Deductions under Chapter VI-A", t["ded"]), ("Total Income", f["total_income"]))):
            s.at(40, 232 + 20 * k, a); s.at(480, 232 + 20 * k, f"Rs. {rs(v)}", right=True)
        s.end()
    return [draw]

def stmt_m(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 26, 36)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, t["bank"], 14, bold=True)
                s.at(40, y + 22, f"Account Name: {name}"); s.at(330, y + 22, f"Account No: {acc}")
                s.at(40, y + 38, f"Statement period: {_dmy(f['period_from'] + '-01', ' ', mon=True)} to {_dmy(f['period_to'] + '-28', ' ', mon=True)}")
                for x, h, v in ((40, "Opening Balance", f["opening_balance"]), (180, "Total Withdrawals", sum(r["debit"] for r in f["rows"])),
                                (320, "Total Deposits", sum(r["credit"] for r in f["rows"])), (460, "Closing Balance", f["closing_balance"])):
                    s.at(x, y + 64, h, 8.5); s.at(x, y + 78, amt(v), 10, bold=True)
                y += 108
            for x, h, r in ((40, "Date", 0), (105, "Particulars", 0), (345, "Cheque No.", 0), (445, "Withdrawal", 1), (505, "Deposit", 1), (570, "Balance", 1)):
                s.at(x, y, h, 8.5, right=bool(r), bold=True)
            y += 17
            for k, x in enumerate(part):
                s.at(40, y, _dmy(x["date"], "-"), 8.5); s.at(105, y, x["narration"], 8)
                if k % 6 == 2: s.at(345, y, f"{400310 + k}", 8.5)
                if x["debit"]: s.at(445, y, amt(x["debit"]), 8.5, right=True)
                if x["credit"]: s.at(505, y, amt(x["credit"]), 8.5, right=True)
                s.at(570, y, amt(x["balance"]), 8.5, right=True); y += 17
            s.at(40, 800, f"Page {i + 1} of {len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_n(t):
    f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"][::-1], 28, 36)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                s.at(40, y, "Transaction history", 14, bold=True)
                for k, (a, v) in enumerate((("Customer Name", name), ("Account Number", acc), ("From Date", _dmy(f["period_from"] + "-01")), ("To Date", _dmy(f["period_to"] + "-28")),
                                            ("Closing Balance", amt(f["closing_balance"]) + " Cr"))):
                    s.at(40, y + 24 + 16 * k, a); s.at(170, y + 24 + 16 * k, v)
                y += 118
            for x, h, r in ((40, "Tran Date", 0), (120, "Remarks", 0), (430, "Amount", 1), (555, "Balance", 1)):
                s.at(x, y, h, 9, right=bool(r), bold=True)
            y += 17
            for x in part:
                s.at(40, y, _dmy(x["date"]), 9); s.at(120, y, x["narration"], 9)
                s.at(430, y, f"{amt(x['debit'] or x['credit'])} {'Dr' if x['debit'] else 'Cr'}", 9, right=True); s.at(555, y, amt(x["balance"]) + " Cr", 9, right=True); y += 17
            if i == len(parts) - 1:
                s.at(120, y, "Opening Balance", 9); s.at(555, y, amt(f["opening_balance"]) + " Cr", 9, right=True)
            s.at(500, 800, f"{i + 1} of {len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

LAYOUT = {"slip_k": slip_k, "slip_l": slip_l, "itr_i": itr_i, "itr_j": itr_j, "stmt_m": stmt_m, "stmt_n": stmt_n}

def _set() -> dict:
    a = slips3(1, "Specimen Paper Mills Ltd", "2019-02-18", 47000, 18800, 9300, 5640, 3100)
    b = slips3(1, "Model Public School Trust", "2016-06-01", 33500, 13400, 4200, 4020, 900)
    x = statement(1, B.HALF, 30550085, "m", salary={m: a[0]["fields"]["net_pay"] for m in B.HALF}, employer="Specimen Paper Mills Ltd", emi=("EXAMPLE HOME LOANS", 18200))
    y = statement(2, B.HALF, 61030040, "n", clients=4, per_month=8, emi=("SPECIMEN CAPITAL", 37500), cash=(9, 42000))
    i1 = itr(2, "2025-26", "ITR-3", 8360000, 1433000, 187500, 121000, 26000, 150000, "2025-10-17")
    i2 = itr(2, "2026-27", "ITR-3", 9045000, 1561000, 171000, 109400, 31000, 150000, "2026-10-22")
    return {"X01": dict(docs=[(d, "slip_k") for d in a]), "X02": dict(docs=[(d, "slip_l") for d in b]), "X03": dict(docs=[(i1, "itr_i"), (i2, "itr_i")]),
            "X04": dict(docs=[(i1, "itr_j"), (i2, "itr_j")]), "X05": dict(docs=[(x, "stmt_m")]), "X06": dict(docs=[(y, "stmt_n")], password="SAMP0110"),
            "X07": dict(docs=[(d, "slip_k") for d in a] + [(x, "stmt_m")]), "X08": dict(docs=[(i2, "itr_j"), (i1, "itr_i"), (y, "stmt_n")]),
            "X09": dict(docs=[(b[0], "slip_l"), (x, "stmt_m")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "pdf-text-v5, statement-page-v1", "files": B.write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_4.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
