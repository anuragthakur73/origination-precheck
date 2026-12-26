# Held-out PDFs, set 5 (ADR-029): seven more layouts, drawn AFTER statement-page-v2 was committed (ff81521); see the commit order. The
# statements are drawn to be hard where set 4 went wrong: where the opening balance is printed, and which column an amount is in.
#
# run: python -m pdf_docs.held_out_5    writes pdf_docs/held_out_5.json and pdf_docs/held_out_5/*.pdf
#
#   slip_m  deductions before earnings, "Pay Month: November, 2026", "Take Home Salary"
#   slip_n  a small table with quantity and rate columns before the amount, "Joined on", "Net Amount Paid"
#   itr_k   label, a row of dots, then the figure; the form and the date of filing in one line of boxes
#   itr_l   schedule numbers in a column of their own, this year's figures only, the year at the foot of the heading
#   stmt_i  Paid Out and Paid In, a brought forward line at the top and a carried forward line at the foot of EVERY page
#   stmt_j  newest first, one amount column with DR or CR in a column of its own, "Opening Bal." as the last line
#   stmt_k  credit before debit, the balance before both, opening and closing balance only in a box on the last page
import json, pathlib
from pdf_docs import build as B
from pdf_docs.build import PEOPLE, _dmy, _pages, amt, itr, slips3, statement
from slips.build import MONTHS, rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "held_out_5"

def slip_m(t):
    def draw(s):
        f, (name, pan, acc) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(40, 48, f["employer"], 15, bold=True); s.at(40, 68, f"Pay Month: {MONTHS[m - 1]}, {y}", 11)
        for k, (a, v) in enumerate((("Name of Employee", name), ("PAN", pan), ("Date of Joining", _dmy(f["date_of_joining"], " ", mon=True)), ("Account Number", acc))):
            s.at(40, 98 + 17 * k, a); s.at(190, 98 + 17 * k, v)
        yy = 184
        for title, lines, label, total in (("Deductions", t["ded"], "Total Deductions", sum(t["ded"].values())), ("Earnings", t["earn"], "Gross Salary", f["gross_pay"])):
            s.at(40, yy, title, bold=True); s.at(420, yy, "Amount", right=True, bold=True); yy += 18
            for a, v in lines.items():
                s.at(52, yy, a); s.at(420, yy, rs(v) + ".00", right=True); yy += 18
            s.at(40, yy, label, bold=True); s.at(420, yy, rs(total) + ".00", right=True, bold=True); yy += 28
        s.at(40, yy, "Take Home Salary", 12, bold=True); s.at(420, yy, rs(f["net_pay"]) + ".00", 12, right=True, bold=True)
        s.end()
    return [draw]

def slip_n(t):
    def draw(s):
        f, (name, pan, _) = t["fields"], PEOPLE[t["person"]]
        y, m = map(int, f["pay_month"].split("-"))
        s.at(300, 44, "PAYSLIP", 14, bold=True); s.at(40, 66, f"Employer: {f['employer']}", 11); s.at(400, 66, f"{MONTHS[m - 1]} {y}", 11)
        s.at(40, 90, f"Employee: {name}"); s.at(300, 90, f"PAN: {pan}"); s.at(40, 107, f"Joined on: {_dmy(f['date_of_joining'])}"); s.at(300, 107, "Days paid: 30")
        for x, h, r in ((40, "Head", 0), (300, "Days", 1), (400, "Per day", 1), (530, "Amount", 1)):
            s.at(x, 140, h, right=bool(r), bold=True)
        yy = 160
        for a, v in t["earn"].items():
            s.at(40, yy, a); s.at(300, yy, "30", right=True); s.at(400, yy, f"{v / 30:,.2f}", right=True); s.at(530, yy, rs(v), right=True); yy += 18
        s.at(40, yy, "Gross Pay", bold=True); s.at(530, yy, rs(f["gross_pay"]), right=True, bold=True); yy += 24
        for a, v in t["ded"].items():
            s.at(40, yy, f"Less: {a}"); s.at(530, yy, rs(v), right=True); yy += 18
        s.at(40, yy, "Net Amount Paid", bold=True); s.at(530, yy, rs(f["net_pay"]), right=True, bold=True)
        s.end()
    return [draw]

def itr_k(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def draw(s):
        s.at(40, 46, "Income Tax Return: Summary", 14, bold=True); s.at(40, 68, f"Assessment Year: {f['assessment_year']}", 11)
        s.at(40, 92, f"Name: {name}"); s.at(330, 92, f"PAN: {pan}")
        s.line(40, 104, 555, 104); s.at(46, 118, f"Form: {f['itr_form']}"); s.at(220, 118, f"Date of filing: {_dmy(f['filed_on'], '-', mon=True)}"); s.at(430, 118, "Status: Individual"); s.line(40, 126, 555, 126)
        for k, (a, v) in enumerate((("Turnover", b["turnover"]), ("Interest", b["interest"]), ("Depreciation", b["depreciation"]), ("Net profit", b["net_profit"]),
                                    ("Income from other sources", t["other"]), ("Gross Total Income", f["gross_total_income"]), ("Deductions under Chapter VI-A", t["ded"]), ("Total Income", f["total_income"]))):
            s.at(40, 156 + 22 * k, a); s.at(400, 156 + 22 * k, "." * 60, 8, right=True); s.at(540, 156 + 22 * k, rs(v), right=True)
        s.end()
    return [draw]

def itr_l(t):
    f, b, (name, pan, _) = t["fields"], t["business"], PEOPLE[t["person"]]
    def one(s):
        s.at(40, 44, f"FORM {f['itr_form']}", 16, bold=True); s.at(40, 62, "Indian Income Tax Return", 10); s.at(40, 78, f"Assessment Year {f['assessment_year']}", 10)
        for k, (a, v) in enumerate((("Name", name), ("PAN", pan), ("Return filed on", _dmy(f["filed_on"], ".")), ("Filed under section", "139(1)"))):
            s.at(40, 110 + 19 * k, a); s.at(240, 110 + 19 * k, v)
        s.end()
    def two(s):
        s.at(40, 44, f"FORM {f['itr_form']}   Assessment Year {f['assessment_year']}", 10); s.at(400, 44, f"PAN {pan}", 10)
        s.at(40, 76, "Schedule", bold=True); s.at(120, 76, "Particulars", bold=True); s.at(540, 76, "Amount (Rs)", right=True, bold=True)
        for k, (n, a, v) in enumerate((("BP", "Turnover", b["turnover"]), ("BP", "Depreciation", b["depreciation"]), ("BP", "Interest", b["interest"]), ("BP", "Net profit", b["net_profit"]),
                                       ("OS", "Income from other sources", t["other"]), ("B-TI", "Gross Total Income", f["gross_total_income"]), ("VI-A", "Total deductions", t["ded"]), ("B-TI", "Total Income", f["total_income"]))):
            s.at(40, 98 + 21 * k, n); s.at(120, 98 + 21 * k, a); s.at(540, 98 + 21 * k, rs(v), right=True)
        s.end()
    return [one, two]

def _period(f, sep="/", mon=False):
    return _dmy(f["period_from"] + "-01", sep, mon=mon), _dmy(f["period_to"] + "-28", sep, mon=mon)

def stmt_i(t):
    f, (name, _, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 27, 34)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                a, b = _period(f, " ", True)
                s.at(40, y, t["bank"], 14, bold=True); s.at(40, y + 20, f"Statement from {a} to {b}")
                s.at(40, y + 36, f"Customer: {name}"); s.at(330, y + 36, f"Account No: {acc}"); y += 64
            for x, h, r in ((40, "Date", 0), (110, "Details", 0), (400, "Paid Out", 1), (475, "Paid In", 1), (560, "Balance", 1)):
                s.at(x, y, h, 9, right=bool(r), bold=True)
            y += 17
            s.at(110, y, "Brought Forward", 9); s.at(560, y, amt(part[0]["balance"] - part[0]["credit"] + part[0]["debit"]), 9, right=True); y += 17
            for x in part:
                s.at(40, y, _dmy(x["date"], " ", mon=True, y2=True), 9); s.at(110, y, x["narration"], 9)
                if x["debit"]: s.at(400, y, amt(x["debit"]), 9, right=True)
                if x["credit"]: s.at(475, y, amt(x["credit"]), 9, right=True)
                s.at(560, y, amt(x["balance"]), 9, right=True); y += 17
            s.at(110, y, "Closing Balance" if i == len(parts) - 1 else "Carried Forward", 9); s.at(560, y, amt(part[-1]["balance"]), 9, right=True)
            s.at(500, 800, f"Sheet {i + 1} of {len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_j(t):
    f, (name, _, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"][::-1], 28, 36)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                a, b = _period(f, "-")
                s.at(40, y, "Account Activity", 14, bold=True)
                for k, (h, v) in enumerate((("Account Holder", name), ("Account Number", acc), ("Period", f"{a} to {b}"), ("Closing Balance", amt(f["closing_balance"])))):
                    s.at(40, y + 24 + 16 * k, h); s.at(170, y + 24 + 16 * k, v)
                y += 104
            for x, h, r in ((40, "Txn Date", 0), (115, "Description", 0), (420, "Amount", 1), (440, "DR/CR", 0), (555, "Balance", 1)):
                s.at(x, y, h, 9, right=bool(r), bold=True)
            y += 17
            for x in part:
                s.at(40, y, _dmy(x["date"], "-"), 9); s.at(115, y, x["narration"], 9); s.at(420, y, amt(x["debit"] or x["credit"]), 9, right=True)
                s.at(440, y, "DR" if x["debit"] else "CR", 9); s.at(555, y, amt(x["balance"]), 9, right=True); y += 17
            if i == len(parts) - 1:
                s.at(115, y, "Opening Bal.", 9); s.at(555, y, amt(f["opening_balance"]), 9, right=True)
            s.at(500, 800, f"Page {i + 1} of {len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

def stmt_k(t):
    f, (name, _, acc) = t["fields"], PEOPLE[t["person"]]
    parts = _pages(f["rows"], 29, 34)
    def page(i, part):
        def draw(s):
            y = 40
            if i == 0:
                a, b = _period(f)
                s.at(40, y, t["bank"].upper(), 13, bold=True); s.at(40, y + 20, f"Account Name: {name}"); s.at(330, y + 20, f"A/c No: {acc}")
                s.at(40, y + 36, f"Statement Period: {a} - {b}"); y += 62
            for x, h, r in ((40, "Date", 0), (105, "Particulars", 0), (400, "Balance", 1), (480, "Credit", 1), (560, "Debit", 1)):
                s.at(x, y, h, 9, right=bool(r), bold=True)
            y += 17
            for x in part:
                s.at(40, y, _dmy(x["date"]), 9); s.at(105, y, x["narration"], 8.5); s.at(400, y, amt(x["balance"]), 9, right=True)
                if x["credit"]: s.at(480, y, amt(x["credit"]), 9, right=True)
                if x["debit"]: s.at(560, y, amt(x["debit"]), 9, right=True)
                y += 17
            if i == len(parts) - 1:
                y += 12
                for k, (h, v) in enumerate((("Opening Balance", f["opening_balance"]), ("Closing Balance", f["closing_balance"]))):
                    s.at(40, y + 16 * k, h, bold=True); s.at(240, y + 16 * k, amt(v), right=True)
            s.at(500, 800, f"{i + 1}/{len(parts)}", 8)
            s.end()
        return draw
    return [page(i, p) for i, p in enumerate(parts)]

LAYOUT = {"slip_m": slip_m, "slip_n": slip_n, "itr_k": itr_k, "itr_l": itr_l, "stmt_i": stmt_i, "stmt_j": stmt_j, "stmt_k": stmt_k}

def _set() -> dict:
    a = slips3(1, "Example Ceramics Pvt Ltd", "2020-07-06", 52000, 20800, 7700, 6240, 4350)
    b = slips3(1, "Sample District Hospital", "2015-01-12", 38200, 15280, 5120, 4584, 1250)
    x = statement(1, B.HALF, 18245075, "i5", salary={m: a[0]["fields"]["net_pay"] for m in B.HALF}, employer="Example Ceramics Pvt Ltd", emi=("SAMPLE AUTO FINANCE", 11450))
    y = statement(2, B.HALF, 47315560, "j5", clients=3, per_month=9, emi=("EXAMPLE CAPITAL", 28900), cash=(11, 35000))
    z = statement(1, B.HALF, 9632015, "k5", salary={m: b[0]["fields"]["net_pay"] for m in B.HALF}, employer="Sample District Hospital", emi=("SPECIMEN HOUSING", 14300))
    i1 = itr(2, "2025-26", "ITR-3", 7420000, 1268000, 143000, 98700, 31500, 150000, "2025-09-29")
    i2 = itr(2, "2026-27", "ITR-3", 8015000, 1394000, 137500, 91200, 28400, 150000, "2026-10-08")
    return {"Y01": dict(docs=[(d, "slip_m") for d in a]), "Y02": dict(docs=[(d, "slip_n") for d in b]), "Y03": dict(docs=[(i1, "itr_k"), (i2, "itr_k")]),
            "Y04": dict(docs=[(i1, "itr_l"), (i2, "itr_l")]), "Y05": dict(docs=[(x, "stmt_i")]), "Y06": dict(docs=[(y, "stmt_j")], password="SAMP0110"),
            "Y07": dict(docs=[(z, "stmt_k")]), "Y08": dict(docs=[(d, "slip_m") for d in a] + [(x, "stmt_i")]),
            "Y09": dict(docs=[(i2, "itr_l"), (y, "stmt_j")]), "Y10": dict(docs=[(b[0], "slip_n"), (z, "stmt_k")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "held_out_from": "pdf-text-v5, statement-page-v2", "files": B.write(_set(), LAYOUT, FILES)}
    (ROOT / "held_out_5.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} held-out files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
