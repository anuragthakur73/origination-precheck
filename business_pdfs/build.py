# Synthetic business documents as PDFs, with known contents (phase 2 of the multi-agent plan; ADR-031): profit and loss account,
# balance sheet, computation of income, GST registration certificate and Udyam registration certificate.
#
# run: python -m business_pdfs.build         writes business_pdfs/expected.json and business_pdfs/files/*.pdf
#
# These are the files the rules (precheck/pdf_business.py, business-text-v1) were written on. The layouts in business_pdfs/held_out.py
# were drawn after the rules were frozen. The figures are those of financial_docs/ (each set's documents agree with each other and
# with its returns to the rupee). The certificates carry the fields of Form GST REG-06 and of the Udyam certificate, in Claude's own
# layouts; every number, name and address is invented, and every page says so. Social category and gender are printed because the real
# certificate prints them, always as "Specimen": nothing may read them.
import json, pathlib

from financial_docs.build import truth
from pdf_docs import build as B
from pdf_docs.build import _dmy, write
from precheck.pdf_business import gstin_check
from slips.build import rs

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ROOT / "files"

def _gstin(state, pan, n="1"):
    s = f"{state}{pan}{n}Z"
    return s + gstin_check(s)

# who -> proprietor, trade name, PAN, GST number, Udyam number; 2 and 3 are the people of pdf_docs/build.py, whose returns these go with
WHO = {1: ("SPECIMEN PROPRIETOR", "SPECIMEN TRADERS", "ABCDE1234F", _gstin("27", "ABCDE1234F"), "UDYAM-MH-01-0000001"),
       2: ("SAMPLE PROPRIETOR", "SAMPLE TRADING HOUSE", "FGHIJ5678K", _gstin("29", "FGHIJ5678K"), "UDYAM-KR-02-0000002"),
       3: ("EXAMPLE STRANGER", "EXAMPLE STORES", "KLMNO9012P", _gstin("07", "KLMNO9012P"), "UDYAM-DL-03-0000003")}
CA = "Example & Associates"
ADDRESS = "Unit 0, Specimen Market, Sample Town 000000"

# ------------------------------------------------------------------ what the documents say
def books(sid, person, relabel=None) -> dict:
    """The set's statements, as {name: document}. relabel: a line's name -> the name this firm uses."""
    out = {}
    for name, t in truth(sid).items():
        t = json.loads(json.dumps(t))
        t.pop("year_ended") if name.startswith("computation") else None
        if "certified_by" in t:
            t["certified_by"] = CA
        for rows in t.values():
            for r in rows if isinstance(rows, list) else ():
                r["label"] = (relabel or {}).get(r["label"], r["label"])
        out[name] = {"kind": "computation" if name.startswith("computation") else name, "person": person, "fields": t}
    return out

def returns(sid, person) -> list[dict]:
    """The set's two returns, latest first, for the layouts of pdf_docs/build.py."""
    t, out = truth(sid), []
    for c, col, filed in ((t["computation"], "amount", "2026-09-28"), (t["computation_previous"], "previous", "2025-09-20")):
        turnover = t["profit_and_loss"]["income"][0][col]
        dep = c["deducted"][0]["amount"]
        interest = sum(r[col] for r in t["profit_and_loss"]["expenses"] if r["label"].startswith("Interest"))
        out.append(B.itr(person, c["assessment_year"], "ITR-3", turnover, c["business_income"], dep, interest, c["other_income"][0]["amount"], c["deductions"], filed))
    return out

def gst(person, **change) -> dict:
    f = {"constitution": "proprietorship", "registration_type": "regular", "liability_from": "2017-07-01", "valid_from": "2017-07-01", "valid_to": "none", "issued_on": "2018-01-25"}
    return {"kind": "gst_certificate", "person": person, "number": change.pop("number", WHO[person][3]), "legal": change.pop("legal", WHO[person][0]),
            "trade": change.pop("trade", WHO[person][1]), "fields": f | change}

def udyam(person, history=(("2025-26", "micro", "2025-04-09"), ("2024-25", "micro", "2024-05-09")), **change) -> dict:
    """history: (classification year, type, date), latest first."""
    f = {"enterprise_type": history[0][1], "classification_year": history[0][0], "major_activity": "trading", "incorporated_on": "2014-04-02",
         "commenced_on": "2014-04-14", "registered_on": "2021-02-11"}
    return {"kind": "udyam_certificate", "person": person, "number": change.pop("number", WHO[person][4]), "trade": change.pop("trade", WHO[person][1]),
            "history": [list(h) for h in history], "fields": f | change}

# ------------------------------------------------------------------ drawing
def money(v, unit, nil="-") -> str:
    if not v:
        return nil
    s = f"{abs(v) / 100000:.2f}" if unit == "lakhs" else rs(abs(v))
    return f"({s})" if v < 0 else s

def dots(iso):
    return _dmy(iso, ".")

def both(r, unit):
    return money(r["amount"], unit), money(r["previous"], unit)

def total(rows, k="amount"):
    return sum(r[k] for r in rows)

def _unit(t, lakhs="(Rs in lakhs)", rupees="(Amount in Rs)"):
    return t.get("unit_words") or (lakhs if t["fields"]["unit"] == "lakhs" else rupees)

def signed(s, y, name, x=360, t=None):
    """The signatures. A planted line, and a statement no accountant signed, are for business_pdfs/cases.py."""
    s.at(40, y, f"For {name}", 9)
    for k, line in enumerate((t or {}).get("planted", ())):
        s.at(40, y + 80 + 12 * k, line, 8)
    if t and t["fields"].get("certified_by") is None:
        s.at(40, y + 34, "Proprietor", 9); return
    s.at(x, y, f"For {CA}", 9)
    s.at(40, y + 34, "Proprietor", 9); s.at(x, y + 12, "Chartered Accountants", 9); s.at(x, y + 34, "Partner, Membership No. 000000", 9)
    s.at(40, y + 48, "Place: Sample Town", 9)

def pl_a(t):
    """Vertical: this year first, a column for the note number, headings for income and expenses."""
    def draw(s):
        f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
        u = f["unit"]
        s.at(40, 48, trade, 14, bold=True); s.at(40, 64, f"Prop.: {name}"); s.at(400, 64, f"PAN: {pan}")
        s.at(40, 84, f"Profit and Loss Account for the year ended {dots(f['year_ended'])}", 12, bold=True)
        s.at(555, 100, _unit(t), 9, right=True)
        s.at(40, 120, "Particulars", bold=True); s.at(330, 120, "Note", bold=True); s.at(450, 120, dots(f["year_ended"]), right=True, bold=True); s.at(555, 120, dots(f["previous_year_ended"]), right=True, bold=True)
        y, note = 140, 1
        for title, rows, tot in (("Income", f["income"], "Total income"), ("Expenses", f["expenses"], "Total expenses")):
            s.at(40, y, title, bold=True); y += 17
            for r in rows:
                a, b = both(r, u)
                s.at(52, y, r["label"]); s.at(337, y, note); s.at(450, y, a, right=True); s.at(555, y, b, right=True); y += 17; note += 1
            s.at(40, y, tot, bold=True); s.at(450, y, money(total(rows), u), right=True, bold=True); s.at(555, y, money(total(rows, "previous"), u), right=True, bold=True); y += 26
        s.at(40, y, "Net profit for the year", bold=True); s.at(450, y, money(f["net_profit"], u), right=True, bold=True); s.at(555, y, money(f["net_profit_previous"], u), right=True, bold=True)
        s.at(40, y + 40, "As per our report of even date", 9); signed(s, y + 56, trade, t=t)
        s.end()
    return [draw]

def _two(s, y, heads, f):
    """The headings of a two-sided statement, last year first; returns the columns' right edges."""
    for x0, xs, h in ((40, (225, 290), heads[0]), (305, (490, 555), heads[1])):
        s.at(x0, y, h, 9, bold=True); s.at(xs[0], y, dots(f["previous_year_ended"]), 9, right=True, bold=True); s.at(xs[1], y, dots(f["year_ended"]), 9, right=True, bold=True)
    return (225, 290), (490, 555)

def pl_b(t):
    """Two-sided trading and profit and loss account, 'To' and 'By', gross profit carried down, last year first."""
    def draw(s):
        f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
        u = f["unit"]
        s.at(297, 44, f"M/s {trade}", 13, bold=True); s.at(40, 60, f"(Prop. {name})", 9)
        s.at(40, 78, "TRADING AND PROFIT & LOSS ACCOUNT", 11, bold=True); s.at(300, 78, f"for the year ended {_dmy(f['year_ended'], ' ', mon=True)}", 10)
        s.at(40, 94, _unit(t, "All amounts in lakhs", "All amounts in Rupees"), 8.5)
        L, R = _two(s, 114, ("Expenditure", "Income"), f)
        trade_x = [r for r in f["expenses"] if r["label"] in ("Opening stock", "Purchases")]; rest = [r for r in f["expenses"] if r not in trade_x]
        trade_i = [r for r in f["income"] if r["label"] != "Miscellaneous income"]; other = [r for r in f["income"] if r not in trade_i]
        g = {k: total(trade_i, k) - total(trade_x, k) for k in ("amount", "previous")}
        def put(y, x0, xs, label, r, bold=False):
            a, b = both(r, u)
            s.at(x0, y, label, 8.5, bold=bold); s.at(xs[0], y, b, 8.5, right=True, bold=bold); s.at(xs[1], y, a, 8.5, right=True, bold=bold)
        def block(y, left, right):
            for k, (label, r) in enumerate(left): put(y + 15 * k, 40, L, label, r)
            for k, (label, r) in enumerate(right): put(y + 15 * k, 305, R, label, r)
            y += 15 * max(len(left), len(right)) + 4
            sums = {k: sum(r[k] for _, r in left) for k in ("amount", "previous")}
            put(y, 40, L, "Total", sums, True); put(y, 305, R, "Total", sums, True)
            return y + 24
        y = block(132, [("To " + r["label"], r) for r in trade_x] + [("To Gross Profit c/d", g)], [("By " + r["label"], r) for r in trade_i])
        n = {"amount": f["net_profit"], "previous": f["net_profit_previous"]}
        y = block(y, [("To " + r["label"], r) for r in rest] + [("To Net Profit transferred to Capital A/c", n)], [("By Gross Profit b/d", g)] + [("By " + r["label"], r) for r in other])
        signed(s, y + 20, trade, t=t)
        s.end()
    return [draw]

def bs_a(t):
    """Vertical: this year first; the capital account as a schedule with its own heading, under the balance sheet."""
    def draw(s):
        f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
        u = f["unit"]
        s.at(40, 48, trade, 14, bold=True); s.at(40, 64, f"Prop.: {name}"); s.at(400, 64, f"PAN: {pan}")
        s.at(40, 84, f"Balance Sheet as at {dots(f['year_ended'])}", 12, bold=True); s.at(555, 100, _unit(t), 9, right=True)
        def head(y, h):
            s.at(40, y, h, bold=True); s.at(450, y, dots(f["year_ended"]), right=True, bold=True); s.at(555, y, dots(f["previous_year_ended"]), right=True, bold=True)
        def put(y, label, a, b, bold=False):
            s.at(40 if bold else 52, y, label, bold=bold); s.at(450, y, money(a, u), right=True, bold=bold); s.at(555, y, money(b, u), right=True, bold=bold)
        head(120, "Particulars"); y = 140
        for title, rows in (("Capital and Liabilities", f["liabilities"]), ("Assets", f["assets"])):
            s.at(40, y, title, bold=True); y += 17
            for r in rows:
                put(y, r["label"], r["amount"], r["previous"]); y += 17
            put(y, "Total", total(rows), total(rows, "previous"), True); y += 26
        s.at(40, y, "Schedule 1: Proprietor's capital account", bold=True); y += 18
        head(y, "Particulars"); y += 17
        cap = next(r for r in f["liabilities"] if "apital" in r["label"])
        for label, k in (("Opening balance", "opening_capital"), ("Add: Net profit for the year", "profit_to_capital"), ("Less: Drawings", "drawings")):
            put(y, label, f[k], f[k + "_previous"]); y += 17
        put(y, "Closing balance", cap["amount"], cap["previous"], True)
        signed(s, y + 30, trade, t=t)
        s.end()
    return [draw]

def bs_b(t):
    """Two-sided, last year first; the capital account worked out inside the liabilities."""
    def draw(s):
        f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
        u = f["unit"]
        s.at(200, 44, f"M/s {trade}", 13, bold=True); s.at(40, 60, f"(Prop. {name})", 9)
        s.at(40, 78, f"BALANCE SHEET AS AT {_dmy(f['year_ended'], ' ', mon=True).upper()}", 11, bold=True)
        s.at(40, 94, _unit(t, "All amounts in lakhs", "All amounts in Rupees"), 8.5)
        L, R = _two(s, 114, ("Liabilities", "Assets"), f)
        def put(y, x0, xs, label, a, b, bold=False):
            s.at(x0, y, label, 7 if len(label) > 34 else 8.5, bold=bold); s.at(xs[0], y, money(b, u), 8.5, right=True, bold=bold); s.at(xs[1], y, money(a, u), 8.5, right=True, bold=bold)
        y = 132
        s.at(40, y, "Capital Account", 8.5, bold=True); y += 15
        for label, k in (("Opening balance", "opening_capital"), ("Add: Net profit", "profit_to_capital"), ("Less: Drawings", "drawings")):
            put(y, 46, L, label, f[k], f[k + "_previous"]); y += 15
        for r in f["liabilities"]:
            put(y, 40, L, r["label"] if r is not f["liabilities"][0] else "Closing balance", r["amount"], r["previous"]); y += 15
        for k, r in enumerate(f["assets"]):
            put(132 + 15 * k, 305, R, r["label"], r["amount"], r["previous"])
        put(y + 4, 40, L, "Total", total(f["liabilities"]), total(f["liabilities"], "previous"), True); put(y + 4, 305, R, "Total", total(f["assets"]), total(f["assets"], "previous"), True)
        signed(s, y + 40, trade, t=t)
        s.end()
    return [draw]

def comp_a(t):
    """One column of amounts."""
    def draw(s):
        f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
        a = int(f["assessment_year"][:4])
        s.at(40, 48, "Computation of Income", 14, bold=True)
        for k, (x, v) in enumerate((("Name of assessee", name), ("Proprietor of", trade), ("PAN", pan), ("Assessment Year", f["assessment_year"]), ("Previous year ended", dots(f"{a}-03-31")))):
            s.at(40, 72 + 16 * k, x); s.at(190, 72 + 16 * k, ": " + v)
        y = 170
        s.at(555, y, "Amount (Rs)", right=True, bold=True); y += 18
        def put(label, v, bold=False):
            nonlocal y
            s.at(40, y, label, bold=bold); s.at(555, y, money(v, "rupees"), right=True, bold=bold); y += 18
        put("Net profit as per Profit and Loss Account", f["net_profit"])
        for r in f["added"]: put("Add: " + r["label"], r["amount"])
        for r in f["deducted"]: put("Less: " + r["label"], r["amount"])
        put("Income from business or profession", f["business_income"], True)
        s.at(40, y, "Income from other sources", bold=True); y += 18
        for r in f["other_income"]: put(r["label"], r["amount"])
        put("Gross Total Income", f["gross_total_income"], True); put("Less: Deductions under Chapter VI-A", f["deductions"]); put("Total Income", f["total_income"], True)
        s.end()
    return [draw]

def comp_b(t):
    """Inner and outer columns: lines in the inner one, results in the outer one, headings over each group."""
    def draw(s):
        f, (name, trade, pan, *_) = t["fields"], WHO[t["person"]]
        s.at(40, 48, "COMPUTATION OF TOTAL INCOME", 13, bold=True); s.at(40, 68, f"Assessee: {name} (PAN {pan})", 9.5); s.at(400, 68, f"A.Y. {f['assessment_year']}")
        s.at(450, 96, "Rs", right=True, bold=True); s.at(555, 96, "Rs", right=True, bold=True)
        y = 114
        def put(label, inner=None, outer=None, x=52):
            nonlocal y
            s.at(x, y, label, bold=x == 40)
            if inner is not None: s.at(450, y, money(inner, "rupees"), right=True)
            if outer is not None: s.at(555, y, money(outer, "rupees"), right=True)
            y += 17
        put("1. Profits and gains of business or profession", x=40)
        put("Net profit as per profit and loss account", f["net_profit"])
        put("Add: Items disallowed or considered separately")
        for r in f["added"]: put(r["label"], r["amount"])
        put("Less: Items allowed")
        for r in f["deducted"]: put(r["label"], r["amount"])
        put("Income from business", outer=f["business_income"])
        put("2. Income from other sources", outer=total(f["other_income"]), x=40)
        for r in f["other_income"]: put(r["label"], r["amount"])
        put("Gross total income", outer=f["gross_total_income"], x=40)
        put("Less: Deduction u/s 80C", f["deductions"] - 25000); put("Less: Deduction u/s 80D", 25000); put("Total deductions", outer=f["deductions"])
        put("Total income", outer=f["total_income"], x=40)
        s.end()
    return [draw]

# ------------------------------------------------------------------ certificates
CONSTITUTION = {"proprietorship": "Proprietorship", "partnership": "Partnership", "private_company": "Private Limited Company", "llp": "Limited Liability Partnership"}
TYPE = {"regular": "Regular", "composition": "Composition", "casual": "Casual Taxable Person"}

def _to(iso, f=_dmy):
    return "Not Applicable" if iso == "none" else f(iso)

def gst_a(t):
    """The order of Form GST REG-06, numbered rows of label and value, with its two annexures on a second page."""
    f, (name, *_) = t["fields"], WHO[t["person"]]
    def one(s):
        s.at(230, 60, "FORM GST REG-06", 13, bold=True); s.at(225, 76, "[See Rule 10(1)]", 9); s.at(200, 96, "Registration Certificate", 13, bold=True)
        s.at(40, 128, f"Registration Number : {t['number']}", 11, bold=True)
        y = 156
        for k, (x, v) in enumerate((("Legal Name", t["legal"]), ("Trade Name, if any", t["trade"]), ("Constitution of Business", CONSTITUTION[f["constitution"]]),
                                    ("Address of Principal Place of Business", ADDRESS), ("Date of Liability", _dmy(f["liability_from"])),
                                    ("Period of Validity", ("From", _dmy(f["valid_from"]), "To", _to(f["valid_to"]))), ("Type of Registration", TYPE[f["registration_type"]]),
                                    ("Particulars of Approving Authority", ""))):
            s.at(40, y, f"{k + 1}."); s.at(60, y, x)
            for j, part in enumerate(v if isinstance(v, tuple) else (v,)):
                s.at(270 + 80 * j, y, part)
            y += 22
        s.at(60, y, "Name"); s.at(270, y, "SPECIMEN OFFICER"); s.at(60, y + 18, "Designation"); s.at(270, y + 18, "Superintendent"); s.at(60, y + 36, "Jurisdictional Office"); s.at(270, y + 36, "Sample Range")
        s.at(40, y + 60, "9."); s.at(60, y + 60, "Date of issue of Certificate"); s.at(270, y + 60, _dmy(f["issued_on"]))
        s.at(40, y + 90, "Note: The registration certificate is required to be prominently displayed at all places of business in the State.", 8)
        s.end()
    def two(s):
        s.at(260, 60, "Annexure A", 12, bold=True)
        for k, (x, v) in enumerate((("GSTIN", t["number"]), ("Legal Name", t["legal"]), ("Trade Name, if any", t["trade"]))):
            s.at(40, 90 + 18 * k, x); s.at(270, 90 + 18 * k, v)
        s.at(40, 150, "Details of Additional Places of Business"); s.at(40, 170, "Total Number of Additional Places of Business in the State"); s.at(420, 170, "0")
        s.at(260, 230, "Annexure B", 12, bold=True); s.at(40, 260, "Details of Proprietor")
        for k, (x, v) in enumerate((("Name", name), ("Designation/Status", "Proprietor"), ("Resident of State", "Specimen"))):
            s.at(40, 282 + 18 * k, x); s.at(270, 282 + 18 * k, v)
        s.end()
    return [one, two]

def gst_b(t):
    """One page: label, colon, value in one run of text."""
    f = t["fields"]
    def draw(s):
        s.at(40, 56, "Goods and Services Tax - Certificate of Registration", 13, bold=True); s.at(40, 74, "Form GST REG-06", 9)
        for k, x in enumerate((f"GSTIN: {t['number']}", f"Legal Name: {t['legal']}", f"Trade Name: {t['trade']}", f"Constitution of Business: {CONSTITUTION[f['constitution']]}",
                               f"Address of Principal Place of Business: {ADDRESS}", f"Date of Liability: {_dmy(f['liability_from'], '-', mon=True)}",
                               f"Validity: {_dmy(f['valid_from'], '-', mon=True)} to {_to(f['valid_to'], lambda i: _dmy(i, '-', mon=True))}", f"Type of Registration: {TYPE[f['registration_type']]}",
                               f"Date of issue: {_dmy(f['issued_on'], '-', mon=True)}")):
            s.at(40, 110 + 22 * k, x)
        s.end()
    return [draw]

def _nic(s, y):
    for x, h in ((40, "SNo."), (80, "NIC 2 Digit"), (220, "NIC 4 Digit"), (380, "NIC 5 Digit"), (500, "Activity")):
        s.at(x, y, h, 8, bold=True)
    for x, h in ((40, "1"), (80, "46 - Wholesale trade"), (220, "4690 - Non-specialised"), (380, "46909 - Other"), (500, "Trading")):
        s.at(x, y + 14, h, 8)

def udy_a(t):
    """Capital labels at the left, values beside them; the classification by year in a table, latest first."""
    f = t["fields"]
    def draw(s):
        s.at(170, 56, "UDYAM REGISTRATION CERTIFICATE", 14, bold=True)
        s.at(40, 90, "UDYAM REGISTRATION NUMBER", 9.5, bold=True); s.at(300, 90, t["number"], bold=True)
        s.at(40, 110, "NAME OF ENTERPRISE", 9.5, bold=True); s.at(300, 110, f"M/S {t['trade']}")
        s.at(40, 134, "TYPE OF ENTERPRISE", 9.5, bold=True)
        for x, h in ((230, "SNo."), (270, "Classification Year"), (375, "Enterprise Type"), (470, "Classification Date")):
            s.at(x, 134, h, 8.5, bold=True)
        y = 150
        for k, (yr, size, on) in enumerate(t["history"]):
            for x, v in ((230, k + 1), (270, yr), (375, size.capitalize()), (470, _dmy(on))):
                s.at(x, y, v, 9)
            y += 14
        y += 12
        for x, v in (("MAJOR ACTIVITY", f["major_activity"].upper()), ("SOCIAL CATEGORY OF ENTREPRENEUR", "SPECIMEN"), ("NAME OF UNIT(S)", t["trade"]), ("OFFICIAL ADDRESS OF ENTERPRISE", ADDRESS),
                     ("Mobile", "0000000000"), ("Email", "specimen@example.com"),
                     ("DATE OF INCORPORATION / REGISTRATION OF ENTERPRISE", _dmy(f["incorporated_on"])), ("DATE OF COMMENCEMENT OF PRODUCTION/BUSINESS", _dmy(f["commenced_on"]))):
            s.at(40, y, x, 8.5, bold=True); s.at(330, y, v, 9.5); y += 20
        s.at(40, y, "NATIONAL INDUSTRY CLASSIFICATION CODE(S)", 8.5, bold=True); _nic(s, y + 16); y += 56
        s.at(40, y, "DATE OF UDYAM REGISTRATION", 8.5, bold=True); s.at(300, y, _dmy(f["registered_on"]))
        s.at(40, y + 30, "Disclaimer: This is a computer generated statement, no signature required.", 8)
        s.end()
    return [draw]

def udy_b(t):
    """Label, colon, value; one line for the enterprise type."""
    f = t["fields"]
    def draw(s):
        s.at(40, 56, "Udyam Registration Certificate", 14, bold=True)
        rows = [("Udyam Registration Number", t["number"]), ("Name of Enterprise", t["trade"]), ("Organisation Type", "Proprietary"), ("Major Activity", f["major_activity"].capitalize()), ("Gender", "Specimen"),
                ("Social Category", "Specimen"), ("Date of Incorporation", _dmy(f["incorporated_on"])), ("Date of Commencement of Production/Business", _dmy(f["commenced_on"])), ("Address", ADDRESS)]
        for k, (x, v) in enumerate(rows):
            s.at(40, 92 + 20 * k, f"{x} : {v}")
        y = 92 + 20 * len(rows) + 10
        s.at(40, y, "Enterprise Type", bold=True)
        for x, h in ((40, "S.No."), (120, "Classification Year"), (260, "Enterprise Type"), (400, "Classification Date")):
            s.at(x, y + 18, h, 9, bold=True)
        for k, (yr, size, on) in enumerate(t["history"]):
            for x, v in ((40, k + 1), (120, yr), (260, size.capitalize()), (400, _dmy(on))):
                s.at(x, y + 34 + 14 * k, v, 9)
        s.at(40, y + 90, f"Date of Udyam Registration : {_dmy(f['registered_on'])}")
        s.end()
    return [draw]

LAYOUT = {"pl_a": pl_a, "pl_b": pl_b, "bs_a": bs_a, "bs_b": bs_b, "comp_a": comp_a, "comp_b": comp_b, "gst_a": gst_a, "gst_b": gst_b, "udy_a": udy_a, "udy_b": udy_b,
          "itr_a": B.itr_a, "itr_b": B.itr_b}
OTHER_WORDS = {"Sales": "Sales (net of GST)", "Sundry creditors": "Trade payables", "Sundry debtors": "Trade receivables", "Closing stock": "Closing stock", "Salaries and wages": "Salaries",
               "Office and other expenses": "Office and administrative expenses", "Fixed assets (net of depreciation)": "Fixed assets"}

def case(sid, person, pl="pl_a", bs="bs_a", comp="comp_a", itr="itr_a", gs="gst_a", ud="udy_a", relabel=None, g=None, u=None) -> list[tuple]:
    """A borrower's whole file: the statements, both computations, both returns and the two certificates."""
    b, r = books(sid, person, relabel), returns(sid, person)
    return [(b["profit_and_loss"], pl), (b["balance_sheet"], bs), (b["computation"], comp), (b["computation_previous"], comp), (r[0], itr), (r[1], itr), (g or gst(person), gs), (u or udyam(person), ud)]

def _set() -> dict:
    a, b, c, d = books("F01", 1), books("F03", 1), books("F02", 1), books("F05", 2, OTHER_WORDS)
    x = lambda s, pl, bs, comp: [(s["profit_and_loss"], pl), (s["balance_sheet"], bs), (s["computation"], comp), (s["computation_previous"], comp)]
    return {"B01": dict(docs=x(a, "pl_a", "bs_a", "comp_a")), "B02": dict(docs=x(b, "pl_b", "bs_b", "comp_b")), "B03": dict(docs=x(c, "pl_a", "bs_a", "comp_b"), password="SPEC0101"),
            "B04": dict(docs=[(gst(1), "gst_a"), (udyam(1), "udy_a")]), "B05": dict(docs=[(gst(2, constitution="partnership", registration_type="composition"), "gst_b"),
                                                                                       (udyam(2, major_activity="manufacturing", history=(("2025-26", "small", "2025-04-20"), ("2024-25", "medium", "2024-04-20"), ("2023-24", "medium", "2023-05-02"))), "udy_b")]),
            "B06": dict(docs=case("F05", 2, relabel=OTHER_WORDS)), "B07": dict(docs=case("F03", 2, "pl_b", "bs_b", "comp_b", "itr_b", "gst_b", "udy_b")),
            "B08": dict(docs=[(d["profit_and_loss"], "pl_b"), (d["balance_sheet"], "bs_b"), (d["computation"], "comp_a"), (gst(2), "gst_a"), (udyam(2), "udy_a")], scan=True)}

def main():
    m = {"synthetic": True, "as_on": "2027-01-15", "files": write(_set(), LAYOUT, FILES)}
    (ROOT / "expected.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(m['files'])} files, {sum(len(f['documents']) for f in m['files'].values())} documents")

if __name__ == "__main__":
    main()
