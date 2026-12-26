# Bank statement: from the rows as read to what the appraisal uses (Project 2C session 7, ADR-024 decision 20).
#
# The model reader copies the transactions table and nothing else (appraisal/readers.py, StatementModelReader). This
# code, never the model, finds the salary credits (DB-HL-040), the EMI debits (DB-HL-039), bounced payments and the
# average month-end balance, and first checks that the statement adds up: every row's balance must equal the one before
# plus its credit less its debit, and the closing balance the last row's. A statement that does not add up gives no
# figures: one misread digit would otherwise move the income or the obligations without anyone noticing.
import re
from dataclasses import dataclass, field

from precheck.slip_text import date, money, month

SALARY = re.compile(r"\bSAL(ARY)?\b", re.I)
EMI = re.compile(r"\b(EMI|NACH|ECS)\b|\bACH\s+DR\b", re.I)
BOUNCE = re.compile(r"\b(RETURN(ED)?|BOUNCE[D]?|INSUFFICIENT|INSUFF|DISHONOU?RED|UNPAID)\b", re.I)

def row_values(r) -> dict | None:
    """One row as printed -> {date, narration, debit, credit, balance}, or None if it is not exactly one transaction."""
    if not isinstance(r, dict):
        return None
    d, bal = date(r.get("date")), money(r.get("balance"))
    dr = money(r["debit"]) if isinstance(r.get("debit"), str) and r["debit"].strip() else 0
    cr = money(r["credit"]) if isinstance(r.get("credit"), str) and r["credit"].strip() else 0
    text = " ".join(r["narration"].split())[:200] if isinstance(r.get("narration"), str) and r["narration"].strip() else None
    if d is None or bal is None or dr is None or cr is None or text is None or (dr > 0) == (cr > 0):
        return None
    return {"date": d, "narration": text, "debit": dr, "credit": cr, "balance": bal}

def statement_values(printed: dict) -> dict:
    rows = printed.get("rows")
    return {"period_from": month(printed.get("period_from")), "period_to": month(printed.get("period_to")),
            "opening_balance": money(printed.get("opening_balance")),
            "closing_balance": money(printed.get("closing_balance")),
            "rows": [row_values(r) for r in rows] if isinstance(rows, list) else None}

@dataclass
class Summary:
    ready: bool
    problems: list[str] = field(default_factory=list)
    salary_credits: dict = field(default_factory=dict)        # YYYY-MM -> total salary credited that month
    emi_debits: list[dict] = field(default_factory=list)      # [{narration, monthly, months}] one per lender line
    bounces: list[dict] = field(default_factory=list)
    average_month_end_balance: int | None = None
    months: list = field(default_factory=list)                # the months it has rows for

def _key(narration: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d+", "", narration.upper())).strip()

def summarise(v: dict) -> Summary:
    """The figures the appraisal uses, or why there are none."""
    rows, problems = v.get("rows"), []
    if not rows:
        return Summary(False, ["no transactions read"])
    if v.get("opening_balance") is None or v.get("closing_balance") is None:
        problems.append("opening or closing balance not read")
    bad = [i + 1 for i, r in enumerate(rows) if r is None]
    if bad:
        problems.append(f"rows not read as one transaction: {', '.join(map(str, bad))}")
    if problems:
        return Summary(False, problems)
    bal = v["opening_balance"]
    for i, r in enumerate(rows, 1):
        bal += r["credit"] - r["debit"]
        if r["balance"] != bal:
            return Summary(False, [f"balance does not add up at row {i} ({r['date']}): expected {bal}, read {r['balance']}"])
        if i > 1 and r["date"] < rows[i - 2]["date"]:
            return Summary(False, [f"row {i} is dated before the row above it"])
    if v["closing_balance"] != bal:
        return Summary(False, [f"closing balance {v['closing_balance']} is not the last row's {bal}"])
    salary, emis, bounces, month_end = {}, {}, [], {}
    for r in rows:
        mo = r["date"][:7]
        month_end[mo] = r["balance"]
        if BOUNCE.search(r["narration"]):
            bounces.append({"date": r["date"], "narration": r["narration"], "amount": r["debit"] or r["credit"]})
        elif r["credit"] and SALARY.search(r["narration"]):
            salary[mo] = salary.get(mo, 0) + r["credit"]
        elif r["debit"] and EMI.search(r["narration"]):
            e = emis.setdefault(_key(r["narration"]), {"narration": r["narration"], "amounts": [], "months": []})
            e["amounts"].append(r["debit"]); e["months"].append(mo)
    emi_debits = [{"narration": e["narration"], "monthly": max(set(e["amounts"]), key=e["amounts"].count),
                   "months": sorted(set(e["months"]))} for e in emis.values()]
    avg = round(sum(month_end.values()) / len(month_end)) if month_end else None
    return Summary(True, [], salary, emi_debits, bounces, avg, sorted(month_end))

def eval_values(printed: dict) -> dict:
    """What the statement eval scores: the table as read, then the two figures code finds in it (None if it does not
    add up). EMI lines are compared on narration and monthly amount only; whether the bureau has them is S8's check."""
    v = statement_values(printed)
    s = summarise(v)
    return v | {"salary_credits": s.salary_credits if s.ready else None,
                "emi_lines": sorted(((e["narration"], e["monthly"]) for e in s.emi_debits)) if s.ready else None}
