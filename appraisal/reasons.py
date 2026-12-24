# Reason codes for the Appraisal copilot (Project 2C, ADR-024; session 1, 22 Dec 2026).
# One code per appraisal rule of home-loan policy v1.2 (DB-HL-035 to DB-HL-041, in force from 1 Apr 2027), each with
# the outcome the rule leads to and the plain line a letter or the officer may use. The rules themselves live in 1A
# (bank-policy-qa, policy/demo_bank/home_loan_v1_2.yaml) and reach this repo as rules_snapshot/home_loan_1.2.0.json.
# No check runs here yet: the rulebook that applies these comes in session 3.
from dataclasses import dataclass

POLICY = ("home_loan", "1.2.0")
OUTCOMES = ("decline", "refer", "information")      # what one failed rule leads to; the module's overall outcome
                                                    # (sanction / sanction with deviation / decline / refer) is session 3

@dataclass(frozen=True)
class Code:
    code: str
    rule_id: str
    outcome: str            # one of OUTCOMES
    deviable: bool          # the Regional Credit Head may approve it under DB-HL-030
    letter: str | None      # the line for the customer or the officer's request; None = never in a letter

CODES = (
    Code("TITLE_NOT_CLEAR", "DB-HL-035", "decline", False,
         "The legal report does not confirm that the property's title is clear, marketable and free from "
         "encumbrance."),
    Code("VALUATION_STALE", "DB-HL-036", "refer", True,
         "The property's valuation is more than 6 months old; a fresh valuation is needed."),
    Code("DPD_30_12M", "DB-HL-037", "decline", False,
         "Your credit report shows a payment 30 or more days late in the last 12 months."),
    Code("WRITEOFF_SETTLED_36M", "DB-HL-038", "decline", False,
         "Your credit report shows a loan written off or settled in the last 36 months."),
    Code("EMI_NOT_IN_BUREAU", "DB-HL-039", "information", False, None),
    Code("SALARY_CREDIT_MISMATCH", "DB-HL-040", "refer", False,
         "The salary on your slips does not match the salary credited to your bank account."),
    Code("ITR_AVERAGE_BASIS", "DB-HL-041", "information", False,
         "Your income has been taken from your latest income tax return, or as the average of your last three returns "
         "if it changed by more than 30% in the latest year."),
)
BY_CODE = {c.code: c for c in CODES}
BY_RULE = {c.rule_id: c for c in CODES}

@dataclass(frozen=True)
class Reason:
    """One reason on a recommendation: what was seen, against which rule and limit, from which confirmed field."""
    code: str
    rule_id: str
    policy_version: str
    effective_from: str
    observed: object
    limit: object
    source_document: str    # e.g. "D4" (the legal report) or "bureau:0"
    source_field: str
    confirmed_by: str       # the officer who confirmed the value (ADR-009); a reason never rests on an unconfirmed value
    rbi_ref: str | None = None

    def __post_init__(self):
        c = BY_CODE.get(self.code)
        if c is None or c.rule_id != self.rule_id:
            raise ValueError(f"{self.code} is not the code of {self.rule_id}")
        if not self.confirmed_by:
            raise ValueError("a reason needs the officer who confirmed its value")
