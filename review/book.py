# Sanction review (ADR-027): a bank's export of sanctioned home loans, one CSV row per loan -> LoanFile + what was
# recorded at sanction. A row that cannot be read is reported with the reason, never dropped. No customer identifiers:
# an identity column (name, PAN, phone ...) refuses the whole export, and any column not listed here is refused too.
import csv, io, re
from dataclasses import dataclass
from pydantic import ValidationError
from precheck.schema import IDENTITY_KEYS, LoanFile

INT, NUM, TXT, YN, LST = "int", "num", "text", "yes/no", "list"
# column -> (path in the loan file, kind). The first block is about the sanction itself, not the loan file.
SANCTION = {"loan_ref": TXT, "branch": TXT, "sanction_date": TXT, "recorded_deviations": LST, "approved_by": TXT}
LOAN = {"loan_amount": ("amount", INT), "tenure_months": ("tenure_months", INT), "rate_pa": ("rate_pa", NUM),
        "purpose": ("purpose", TXT)}
PERSON = {"type": TXT, "constitution": TXT, "age": INT, "pension_earning": YN, "net_monthly_income": INT,
          "annual_income_itr": INT, "previous_itr_income": INT, "third_itr_income": INT, "total_experience_years": NUM,
          "current_employer_months": INT, "business_vintage_years": NUM, "itr_years": INT, "second_itr_obtainable": YN,
          "credit_score": INT, "existing_emis": INT, "card_outstanding": INT}
CO = {"relationship": TXT, "co_owner": YN, "income_counted": YN, **PERSON}
PROPERTY = {"property_type": ("type", TXT), "property_cost": ("cost", INT),
            "stamp_duty_registration": ("stamp_duty_registration", INT), "building_age_years": ("building_age_years", INT),
            "residual_life_years": ("residual_life_years", INT), "market_value": ("market_value", INT),
            "valuation_report": ("valuation_report", YN), "legal_report": ("legal_report", YN),
            "approved_plan_oc": ("approved_plan_oc", YN), "under_construction": ("under_construction", YN),
            "colony_authorised": ("colony_authorised", YN), "construction_stage": ("construction_stage", TXT),
            "builder_demand_letter": ("builder_demand_letter", YN), "plot_price": ("plot_price", INT),
            "construction_estimate": ("construction_estimate", INT),
            "own_title_with_land_share": ("own_title_with_land_share", YN), "independent_access": ("independent_access", YN),
            "existing_house_on_land": ("existing_house_on_land", YN), "land_charge": ("land_charge", TXT),
            "existing_loan_outstanding": ("existing_loan_outstanding", INT), "combined_value": ("combined_value", INT)}
COLUMNS = [*SANCTION, *LOAN, *PERSON, *(f"co_{k}" for k in CO), *PROPERTY, "documents"]
REQUIRED = ("loan_ref", "branch", "sanction_date", "loan_amount", "recorded_deviations", "approved_by")

class BadExport(ValueError):
    """The export as a whole cannot be used (columns)."""

@dataclass
class Row:
    line: int
    ref: str
    branch: str
    amount: int | None
    file: LoanFile | None
    recorded: tuple[str, ...]
    approved_by: str | None
    error: str | None = None

def _cell(v: str | None, kind: str, col: str):
    v = (v or "").strip()
    if kind == LST:
        return [x.strip() for x in v.split(";") if x.strip()]
    if v == "":
        return None
    if kind == TXT:
        return v
    if kind == YN:
        if v.lower() in ("yes", "y", "true", "1"):
            return True
        if v.lower() in ("no", "n", "false", "0"):
            return False
        raise ValueError(f"{col}: {v!r} is not yes or no")
    if not re.fullmatch(r"-?[\d,]+(\.\d+)?", v):                       # 45,00,000 and 4500000 both read
        raise ValueError(f"{col}: {v!r} is not a number")
    n = float(v.replace(",", ""))
    if kind == INT:
        if n != int(n):
            raise ValueError(f"{col}: {v!r} is not a whole number")
        return int(n)
    return n

def _people(r: dict) -> list[dict]:
    a = {"role": "primary", **{k: _cell(r.get(k), t, k) for k, t in PERSON.items()}}
    c = {k: _cell(r.get(f"co_{k}"), t, f"co_{k}") for k, t in CO.items()}
    if all(v is None for v in c.values()):
        return [a]
    if c["income_counted"] is None:                                     # not said: never assumed either way
        raise ValueError("co_income_counted: say yes or no when there is a co-applicant")
    return [a, {"role": "co_applicant", **c}]

def _row(line: int, r: dict) -> Row:
    ref, branch = (r.get("loan_ref") or "").strip(), (r.get("branch") or "").strip()
    out = Row(line, ref or f"line {line}", branch or "not given", None, None, (), None)
    try:
        if r.get(None):
            raise ValueError("more cells than columns")
        out.amount = _cell(r.get("loan_amount"), INT, "loan_amount")
        out.recorded = tuple(_cell(r.get("recorded_deviations"), LST, "recorded_deviations"))
        out.approved_by = _cell(r.get("approved_by"), TXT, "approved_by")
        out.file = LoanFile.model_validate({
            "file_id": ref, "product": "home_loan", "as_on": _cell(r.get("sanction_date"), TXT, "sanction_date"),
            "loan": {p: _cell(r.get(c), t, c) for c, (p, t) in LOAN.items()},
            "applicants": _people(r),
            "property": {p: _cell(r.get(c), t, c) for c, (p, t) in PROPERTY.items()},
            "documents": _cell(r.get("documents"), LST, "documents")})
    except ValidationError as e:
        out.error = "; ".join(f"{'.'.join(str(x) for x in d['loc']) or 'row'}: {d['msg'].lower()}" for d in e.errors())
    except ValueError as e:
        out.error = str(e)
    return out

def read(text: str) -> list[Row]:
    rd = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    cols = [(c or "").strip() for c in rd.fieldnames or []]
    ident = [c for c in cols if c.lower() in IDENTITY_KEYS or c.lower().removeprefix("co_") in IDENTITY_KEYS]
    if ident:
        raise BadExport(f"remove the customer-identity column(s) {', '.join(ident)}: the review needs none of them")
    if len(set(cols)) != len(cols):
        raise BadExport("a column name appears twice")
    unknown = [c for c in cols if c not in COLUMNS]
    if unknown:
        raise BadExport(f"unknown column(s): {', '.join(unknown)}")
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        raise BadExport(f"missing column(s): {', '.join(missing)}")
    rd.fieldnames = cols
    rows = [_row(i, r) for i, r in enumerate(rd, start=2)]
    seen: dict[str, int] = {}
    for r in rows:
        if r.ref in seen:
            r.file, r.error = None, f"loan_ref {r.ref} is also on line {seen[r.ref]}"
        else:
            seen[r.ref] = r.line
    return rows

def _out(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (list, tuple)):
        return ";".join(v)
    return str(v)

def to_row(f: LoanFile, branch: str, recorded=(), approved_by=None) -> dict:
    """The reverse of _row, for tests and the sample book. Refuses what the export has no column for."""
    if f.notes or len(f.applicants) > 2:
        raise ValueError("officer's notes and a third applicant have no column")
    r = {"loan_ref": f.file_id, "branch": branch, "sanction_date": f.as_on.isoformat(),
         "recorded_deviations": recorded, "approved_by": approved_by, "documents": f.documents}
    r |= {c: getattr(f.loan, p) for c, (p, _) in LOAN.items()}
    r |= {k: getattr(f.primary(), k) for k in PERSON}
    for a in f.applicants:
        if a.role != "primary":
            r |= {f"co_{k}": getattr(a, k) for k in CO}
    if f.property:
        r |= {c: getattr(f.property, p) for c, (p, _) in PROPERTY.items()}
    return {c: _out(r.get(c)) for c in COLUMNS}

def write(rows: list[dict]) -> str:
    s = io.StringIO()
    w = csv.DictWriter(s, COLUMNS, lineterminator="\n")
    w.writeheader(); w.writerows(rows)
    return s.getvalue()
