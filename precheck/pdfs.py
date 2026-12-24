# Opening a PDF safely (ADR-029): size and page limits, a password used once and never kept, the digital signature check, and
# which pages are digital (their own text can be read by code) and which are scans (pictures). The file is parsed in a
# separate process (precheck/pdf_worker.py). What the pages say is precheck/pdf_text.py's work.
import base64, json, pathlib, subprocess, sys, threading
from dataclasses import dataclass, field

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 100                                        # a year of a busy account; the model API's own limit is higher
TIMEOUT = 60                                           # seconds for one call to the worker
DPI = 130                                              # about the 1,000-pixel width the image readers were measured at
SCAN_SHARE = 0.5                                       # one picture over this much of the page: a scan, whatever text it carries
_ONE = threading.Lock()                               # one file is parsed at a time: the hosted machine is small
ROOT = pathlib.Path(__file__).resolve().parent.parent

WHY = {"not_pdf": "send a PDF file", "too_big": f"the PDF is over {MAX_BYTES // 1024 // 1024} MB or needs too much memory",
       "too_many_pages": f"the PDF has more than {MAX_PAGES} pages; send it in parts",
       "password_needed": "the PDF is locked: type its password",
       "wrong_password": "that password does not open the PDF",
       "not_readable": "the PDF is damaged or not a PDF this service can open",
       "too_slow": "the PDF took too long to open"}

class Refused(Exception):
    """The file was not opened; nothing was read. `code` is a key of WHY."""
    def __init__(self, code: str):
        super().__init__(WHY[code])
        self.code = code

@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float

@dataclass
class Page:
    n: int                                             # from 1, in the file as received
    width: float
    height: float
    kind: str                                          # digital | scanned | blank
    words: list[Word]                                  # of a digital page only: a scan's own text layer is not trusted
    notes: list[str] = field(default_factory=list)     # codes: hidden_text, overlapping_text

@dataclass
class Pdf:
    data: bytes
    pages: list[Page]
    locked: bool
    signature: str                                     # none | intact | changed | added_to | unreadable
    password: str | None = field(default=None, repr=False)      # in memory while this request runs; never stored or logged

def _worker(data: bytes, password: str | None, **head) -> dict:
    line = json.dumps(head | {"password": password, "max_pages": MAX_PAGES}).encode() + b"\n"
    try:
        with _ONE:
            r = subprocess.run([sys.executable, "-m", "precheck.pdf_worker"], input=line + data, capture_output=True,
                               timeout=TIMEOUT, cwd=ROOT)
    except subprocess.TimeoutExpired:
        raise Refused("too_slow") from None
    try:
        out = json.loads(r.stdout)
    except ValueError:                                 # the parser died: whatever it printed is not passed on
        raise Refused("not_readable") from None
    if stop := out.get("stop"):
        raise Refused(stop)
    return out

def _signature(found: list[dict]) -> str:
    """The worst of the file's signatures. A later signature covers the earlier one's bytes, so only the last need cover all."""
    if not found:
        return "none"
    if any(s["intact"] is False for s in found):
        return "changed"
    if any(s["intact"] is None for s in found):
        return "unreadable"
    return "intact" if any(s["whole_file"] for s in found) else "added_to"

def _overlap(words: list[Word]) -> bool:
    """Two different words printed over each other: how an edited figure often looks in the text layer."""
    ws = sorted(words, key=lambda w: w.top)
    for i, a in enumerate(ws):
        for b in ws[i + 1:]:
            if b.top > a.bottom:
                break
            w, h = min(a.x1, b.x1) - max(a.x0, b.x0), min(a.bottom, b.bottom) - max(a.top, b.top)
            if w > 0 and h > 0 and w * h > .5 * min((a.x1 - a.x0) * (a.bottom - a.top), (b.x1 - b.x0) * (b.bottom - b.top)) \
                    and a.text != b.text:
                return True
    return False

def _page(n: int, p: dict) -> Page:
    words, hidden = [Word(*w) for w in p["words"]], set(p["hidden"])
    if p["image_share"] >= SCAN_SHARE:
        return Page(n, p["width"], p["height"], "scanned", [])
    if not words:
        return Page(n, p["width"], p["height"], "scanned" if p["image_share"] else "blank", [])
    notes = (["hidden_text"] if hidden else []) + (["overlapping_text"] if _overlap(words) else [])
    return Page(n, p["width"], p["height"], "digital", [w for i, w in enumerate(words) if i not in hidden], notes)

def open_pdf(data: bytes, password: str | None = None) -> Pdf:
    """The file's pages, or Refused. Nothing here goes to a model."""
    if len(data) > MAX_BYTES:
        raise Refused("too_big")
    if b"%PDF-" not in data[:1024]:
        raise Refused("not_pdf")
    out = _worker(data, password, do="pages")
    return Pdf(data, [_page(i, p) for i, p in enumerate(out["pages"], 1)], out["locked"], _signature(out["signatures"]), password)

def pictures(pdf: Pdf, pages: dict[int, list[tuple]]) -> dict[int, bytes]:
    """A PNG of each page asked for (number -> areas to black out: x0, top, x1, bottom)."""
    ask = sorted(pages.items())
    out = _worker(pdf.data, pdf.password, do="png", dpi=DPI, pages=ask)["png"]
    return {n: base64.b64decode(x) for (n, _), x in zip(ask, out)}

def split(pdf: Pdf, groups: list[list[int]]) -> list[bytes]:
    """An unlocked PDF of each group of pages. The digital signature does not survive it: it is checked first."""
    return [base64.b64decode(x) for x in _worker(pdf.data, pdf.password, do="split", groups=groups)["pdf"]]

def picture_of(data: bytes, page: int) -> bytes:
    """One page of a stored (unlocked) PDF, for the officer's screen."""
    return pictures(Pdf(data, [], False, "none"), {page: []})[page]
