# A bank statement from a PDF: many pages, amounts with paise (ADR-029). The rows come as printed, from the text rules
# (precheck/pdf_text.py) or from the model reader page by page; this code makes values in PAISE, because a running balance
# only adds up with them, and hands them to appraisal/statement.py, whose checks and rules are unchanged. The figures come
# back in whole rupees, paise dropped, as the salary slip's net pay is read.
import re
from appraisal.statement import summarise
from precheck.pdf_text import CARRY, CLOSE, OPEN, day, norm, paise
from precheck.slip_text import month

CASH = re.compile(r"\bCASH\b.*\bDEP(OSIT)?\b|\bBY CASH\b|\bCDM\b|\bCASH DEP", re.I)
HEAD = ("period_from", "period_to", "opening_balance", "closing_balance")

def _month(s):
    return month(s) or (d[:7] if (d := day(s)) else None)

def _row(r) -> dict | None:
    if not isinstance(r, dict):
        return None
    side = lambda k: abs(v) if (v := paise(r[k])) is not None else None
    dr, cr = (side(k) if isinstance(r.get(k), str) and r[k].strip() else 0 for k in ("debit", "credit"))
    d, bal, text = day(r.get("date")), paise(r.get("balance")), r.get("narration")
    text = " ".join(text.split())[:200] if isinstance(text, str) and text.strip() else None
    if None in (d, bal, dr, cr, text) or (dr > 0) == (cr > 0):
        return None
    return {"date": d, "narration": text, "debit": dr, "credit": cr, "balance": bal}

def join(pages: list[dict]) -> dict:
    """One table from the model's reading of each page: balances carried between pages are not transactions, the opening
    balance is the first page's and the closing balance the last's."""
    rows, opening, closing = [], None, None
    for p in pages:
        for r in p.get("rows") or []:
            label = norm(r.get("narration") or "")
            if CARRY.fullmatch(label) and not (r.get("debit") or r.get("credit")):
                if OPEN.fullmatch(label) and opening is None:
                    opening = r.get("balance")
                elif CLOSE.fullmatch(label):
                    closing = r.get("balance")
            else:
                rows.append(r)
    pick = lambda k, ps: next((p[k] for p in ps if p.get(k)), None)
    return {"period_from": pick("period_from", pages), "period_to": pick("period_to", pages),
            "opening_balance": pick("opening_balance", pages) or opening, "closing_balance": pick("closing_balance", pages[::-1]) or closing,
            "rows": rows or None}

def values(printed: dict) -> dict:
    """Balances and rows in paise; rows oldest first, whichever way the bank prints them."""
    rows = [_row(r) for r in printed["rows"]] if isinstance(printed.get("rows"), list) else None
    if rows and None not in rows and rows[0]["date"] > rows[-1]["date"]:
        rows = rows[::-1]
    return {"period_from": _month(printed.get("period_from")), "period_to": _month(printed.get("period_to")),
            "opening_balance": paise(printed.get("opening_balance")), "closing_balance": paise(printed.get("closing_balance")), "rows": rows}

def _months(a: str, b: str) -> list[str]:
    i, j = (int(x[:4]) * 12 + int(x[5:]) - 1 for x in (a, b))
    return [f"{n // 12}-{n % 12 + 1:02d}" for n in range(i, j + 1)]

def figures(v: dict) -> dict:
    """What the statement says, in rupees, or why it says nothing. `problems` empty means every balance was checked."""
    s = summarise(v)
    if not s.ready:                                    # its messages hold paise figures; say where, not how much
        why = re.sub(r": expected .*", "", s.problems[0])
        return {"ready": False, "problems": [re.sub(r"closing balance .*", "closing balance is not the last row's", why)]}
    rows = v["rows"]
    seen = sorted({r["date"][:7] for r in rows})
    a, b = v["period_from"], v["period_to"]
    notices = []
    if a and b:
        if outside := [m for m in seen if not a <= m <= b]:
            return {"ready": False, "problems": ["transactions outside the statement's own period: " + ", ".join(outside)]}
        if quiet := [m for m in _months(a, b) if m not in seen]:
            notices.append("no transaction printed in: " + ", ".join(quiet))
    else:
        notices.append("the statement's period was not read")
    rs = lambda p: p // 100
    return {"ready": True, "problems": [], "notices": notices, "months": _months(a, b) if a and b else seen,
            "salary_credits": {m: rs(x) for m, x in s.salary_credits.items()},
            "emi_debits": [e | {"monthly": rs(e["monthly"])} for e in s.emi_debits],
            "bounces": [x | {"amount": rs(x["amount"])} for x in s.bounces],
            "average_month_end_balance": rs(s.average_month_end_balance),
            "total_credits": rs(sum(r["credit"] for r in rows)),
            "cash_deposits": rs(sum(r["credit"] for r in rows if CASH.search(r["narration"]))), "transactions": len(rows)}
