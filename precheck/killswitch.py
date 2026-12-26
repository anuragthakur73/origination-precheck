# Kill switches (Week 15 S2, ADR-010; Week 16 S2, ADR-015. RBI model-risk guidance, final 3 Dec 2026, para 56: kill switch;
# RAAI Guidance 2026, paras 101-103, 162-164: suspension and tested fallback to a manual process).
# Every switch read here is in governance/inventory.json (Week 16 S1, ADR-014); tests/test_governance.py checks it.
# KILL_SWITCH stops every component this service runs; KILL_SWITCH_<COMPONENT> stops one: MODEL_READER (salary slips),
# ITR_READER, OCR_READER, PDF_TEXT_READER, BUSINESS_TEXT_READER (precheck/pdf_read.py), BUREAU, JUDGEMENT_CHECKS, MASKING, VALUATION_READER, LEGAL_READER, STATEMENT_READER, FINANCIALS_READER, CERTIFICATE_READER (appraisal/readers.py) and
# APPRAISAL_AGENT (appraisal/agent.py), Project 2C S5-9; MEMO_AGENT (appraisal/memo_agent.py, ADR-033); DOCUMENT_AGENT (ADR-035) and ACCEPT_BY_CHECKS
# (appraisal/accept.py, ADR-034), CLOSING_AGENT (ADR-037) and HANDOVER (appraisal/closing.py, ADR-036: no loan is released). ACCEPT_BY_CHECKS: with this or any reader or agent switch on, the officer confirms every figure of a case. Each works as an environment variable set to 1, or as a file of
# that name in the repo folder - the file works without a restart. Read before every call.
# Week 17 S2 (ADR-018): a third way, through the service (POST /governance/switches/{name}): stored in the applications
# database with who, when and why. Environment and file stay the operator's switches; the service cannot undo them.
import os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
_service = None              # callable -> set of switch names turned on through the service; set by the API (ADR-018)

def use(provider) -> None:
    """Where switches turned on through the service are read from (the API passes its store's); None: nowhere."""
    global _service
    _service = provider

def sources(name: str, folder: pathlib.Path = ROOT) -> list[str]:
    """Which of the three ways hold this switch on: environment, file, service."""
    return ([s for s, on in (("environment", os.environ.get(name) == "1"), ("file", (folder / name).exists())) if on]
            + (["service"] if _service is not None and name in _service() else []))

def _on(name: str, folder: pathlib.Path) -> bool:
    return bool(sources(name, folder))

def global_off(folder: pathlib.Path = ROOT) -> bool:
    return _on("KILL_SWITCH", folder)

def own_off(component: str, folder: pathlib.Path = ROOT) -> bool:
    return _on(f"KILL_SWITCH_{component.upper()}", folder)

def off(component: str, folder: pathlib.Path = ROOT) -> bool:
    return global_off(folder) or own_off(component, folder)
