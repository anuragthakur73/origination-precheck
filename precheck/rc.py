# A car's registration certificate (phase 5, ADR-036), read from a digital PDF's own text by fixed rules, and set against the loan it was bought with.
#
# DB-VL-015: the bank's hypothecation must be on the certificate, and the borrower gives a copy within 30 days of the disbursement. This system does not appraise car
# loans, so nothing here is part of a case: a certificate is read, compared and forgotten. The officer compares every value with the paper.
# Fields: those of Form 23 (Central Motor Vehicles Rules, 1989) that tie the car to the loan. The owner's name, address and the registration number are not read out.
# A field that is missing, or printed with two different values, is blank. No model: a scan is for the officer to read.
import datetime, re

from precheck import pdfs as P
from precheck.pdf_text import DATE, _split, day, lines, norm

VERSION = "rc-text-v1"
FIELDS = ("chassis", "engine", "made", "valid_to", "financier")
LABELS = {"chassis": r"(chassis|vin|chassis vin)( number| no)?", "engine": r"(engine|motor|engine motor|engine or motor)( number| no)?( or motor number.*)?",
          "made": r"(month and year|month year|date|mth yr|month yr) of (manufacture|manufacturing|mfg)|(mfg|manufacturing) (date|month year)",
          "valid_to": r"(valid|validity|regn validity|registration validity|registration valid|regn valid)( up)?( ?to| till)?|fit(ness)? up ?to",
          "financier": r"subject to hypothecation in favour of|hypothecat(ed|ion)( to| with| in favour of)?|financier( name)?|name of( the)? financier|hp to"}
LABELS = {k: re.compile(v) for k, v in LABELS.items()}
_NUMBERED = re.compile(r"^\s*(\(?[0-9ivx]{1,3}[.)]|\([a-z]\))\s+", re.I)
_TITLE = re.compile(r"certificate\s+of\s+registration|registration\s+certificate", re.I)
_MONTH = "jan feb mar apr may jun jul aug sep oct nov dec".split()
WHOLE_LABEL = re.compile(r"[a-z ]*\b(number|no|name|class|colour|fuel|body|owner|address|capacity|weight|date|maker|model|validity|signature|authority|cylinders|dealer)\b[a-z ]*")

def _code(s: str) -> str | None:
    s = re.sub(r"[\s-]", "", s).upper()
    return s if re.fullmatch(r"(?=.*\d)[A-Z0-9]{5,20}", s) else None

def _made(s: str) -> str | None:
    """'03/2027', 'March 2027', 'MAR-27' and '2027-03' -> '2027-03'."""
    s = s.strip()
    if m := re.fullmatch(r"(\d{1,2})\s?[/.-]\s?(20\d\d)", s):
        y, n = int(m[2]), int(m[1])
    elif m := re.fullmatch(r"(20\d\d)-(\d\d)", s):
        y, n = int(m[1]), int(m[2])
    elif (m := re.fullmatch(r"([a-z]{3,9})[\s,.'-]+(\d\d|20\d\d)", s, re.I)) and m[1][:3].lower() in _MONTH:
        y, n = int(m[2]) % 100 + 2000, _MONTH.index(m[1][:3].lower()) + 1
    else:
        return None
    return f"{y}-{n:02d}" if 1 <= n <= 12 else None

def _valid(s: str) -> str | None:
    """The last date of the period: 'from 05/04/2027 to 04/04/2042' ends on the second."""
    got = [d for m in re.finditer(DATE, s, re.I) if (d := day(m[0]))]
    return got[-1] if got and len(got) <= 2 and got == sorted(got) else None

def _who(s: str) -> str | None:
    s = " ".join(s.split()).strip(" .:-")
    return "none" if re.fullmatch(r"nil|none|n\.?/?a\.?|not applicable|", s, re.I) else s[:80]

CONVERT = {"chassis": _code, "engine": _code, "made": _made, "valid_to": _valid, "financier": _who}

def _label(s: str) -> str | None:
    n = norm(_NUMBERED.sub("", s))
    return next((f for f, x in LABELS.items() if x.fullmatch(n)), None)

def values(pages: list[P.Page]) -> dict:
    """{field: value or None} from the pages of one certificate."""
    seen: dict[str, set] = {f: set() for f in FIELDS}
    for p in pages:
        ls = lines(p)
        for i, ln in enumerate(ls):
            for k, c in enumerate(ln):
                t = _NUMBERED.sub("", c.text)
                if t.lower().startswith("this certificate is valid"):
                    seen["valid_to"].add(_valid(" ".join(x.text for x in ln[k:])))
                    continue
                name, rest = _split(c)
                if m := re.match(r"(.*?\bin favour of|.*?\bvalid(?:ity)? (?:up ?to|till|to))\s+(?=\S)", t, re.I):     # a sentence, with no colon
                    f, v = _label(m[1]), t[m.end():]
                    if f:
                        seen[f].add(CONVERT[f](v.lstrip(": ")))
                        continue
                f = _label(name)
                if f is None:
                    continue
                if rest is None:                       # beside it, else right under it
                    after = [x for x in ln[k + 1:] if x.text.strip(" :-")]
                    under = [x for x in (ls[i + 1] if i + 1 < len(ls) else []) if min(c.x1, x.x1) > max(c.x0, x.x0)]
                    good = lambda x: _label(x.text) is None and not WHOLE_LABEL.fullmatch(norm(_split(x)[0]))
                    rest = after[0] if after and good(after[0]) else under[0] if len(under) == 1 and good(under[0]) and (not after or not good(after[0])) else None
                if rest is not None:
                    seen[f].add(CONVERT[f](rest.text.lstrip(": ")))
    return {f: next(iter(v - {None})) if len(v - {None}) == 1 else None for f, v in seen.items()}

def read(data: bytes, password: str | None = None) -> dict:
    """-> {"values", "notes"}. P.Refused for a file that cannot be opened; ValueError for one that is not a certificate this can read."""
    pdf = P.open_pdf(data, password)
    pages = [p for p in pdf.pages if p.kind == "digital"]
    if not pages:
        raise ValueError("the file is a scan or a photo: read the certificate by eye")
    if not any(_TITLE.search(" ".join(w.text for w in p.words)) for p in pages):
        raise ValueError("this does not look like a registration certificate")
    notes = sorted({n for p in pages for n in p.notes} | ({"signature_" + pdf.signature} if pdf.signature in ("changed", "unreadable") else set()))
    return {"values": values(pages), "notes": notes}

def check(v: dict, loan: dict, rule: dict, today: datetime.date) -> list[dict]:
    """The certificate against the loan. loan: chassis, engine (from the invoice), disbursed_on, bank (the lender's name). rule: DB-VL-015's days.
    Each finding: item, ok (True, False, or None: cannot be told), text."""
    out = []
    def say(item, ok, text):
        out.append({"item": item, "ok": ok, "text": text})
    for f, name in (("chassis", "Chassis number"), ("engine", "Engine number")):
        want = _code(loan[f])
        if want is None:
            raise ValueError(f"{name.lower()}: give it as the invoice has it")
        say(f, None if v[f] is None else v[f] == want, f"{name}: " + ("not found on the certificate" if v[f] is None else "the same as on the invoice" if v[f] == want else "not the one on the invoice: this may be another car"))
    fin, bank = v["financier"], norm(loan["bank"])
    if fin is None:
        say("hypothecation", None, "Hypothecation: not found on the certificate")
    elif fin == "none":
        say("hypothecation", False, "Hypothecation: the certificate shows none: the bank's charge is not recorded")
    else:
        ok = re.fullmatch(rf"(m s )?{re.escape(bank)}( ltd| limited)?", norm(fin)) is not None
        say("hypothecation", ok, "Hypothecation: " + ("in the bank's favour" if ok else "in favour of another lender, or under a name that is not the bank's"))
    if v["made"] is None:
        say("made", None, "Month of manufacture: not found on the certificate")
    else:
        ok = v["made"] <= loan["disbursed_on"].isoformat()[:7]
        say("made", ok, f"Month of manufacture: {v['made']}" + ("" if ok else ", after the loan was paid out"))
    say("valid_to", None if v["valid_to"] is None else v["valid_to"] >= today.isoformat(),
        "Registration validity: " + ("not found on the certificate" if v["valid_to"] is None else f"until {v['valid_to']}" + ("" if v["valid_to"] >= today.isoformat() else ", which has passed")))
    due = loan["disbursed_on"] + datetime.timedelta(days=rule["rc_copy_due_days"])
    say("in_time", today <= due, f"Copy due by {due.isoformat()}, {rule['rc_copy_due_days']} days after the disbursement (DB-VL-015)" + ("" if today <= due else ": it is late"))
    return out
