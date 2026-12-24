# The part of the PDF reader that touches the file itself (ADR-027). It runs as a separate process, one per call, started
# by precheck/pdfs.py: a PDF is untrusted input parsed by a C++ library (PDFium), so a file that crashes or hangs the
# parser ends this process and not the service.
#
# In:  one JSON line (what to do; the password, if any, is here and never on the command line), then the file's bytes.
# Out: one JSON object. Nothing is written to disk and nothing goes over the network.
import base64, io, json, sys

MAX_SIDE = 2200                                        # pixels: a page with an absurd size cannot exhaust memory
HIDDEN_CONTRAST = 40                                   # a word whose own area shows less contrast than this is not visible
MEMORY = 1536 * 1024 * 1024                            # bytes of address space, where the system can limit it (not Windows)

class Stop(Exception):
    pass

def _limit():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    except (ImportError, ValueError, OSError):
        pass

def _open(data: bytes, password: str | None, max_pages: int):
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    try:
        pdf = pdfium.PdfDocument(data, password=password or None)
    except pdfium.PdfiumError as e:
        if getattr(e, "err_code", None) == raw.FPDF_ERR_PASSWORD:
            raise Stop("wrong_password" if password else "password_needed")
        raise Stop("not_readable")
    if len(pdf) == 0:
        raise Stop("not_readable")
    if len(pdf) > max_pages:
        raise Stop("too_many_pages")
    return pdf

def _scale(page, dpi: float) -> float:
    w, h = page.get_size()
    if w < 1 or h < 1:
        raise Stop("not_readable")
    return min(dpi / 72, MAX_SIDE / max(w, h))

def _render(page, dpi: float):
    return page.render(scale=_scale(page, dpi), rev_byteorder=True).to_pil().convert("RGB")

def _words(page) -> list[list]:
    """[text, x0, top, x1, bottom], points from the page's top left as the reader sees it; in reading order within a line."""
    tp = page.get_textpage()
    W, H = page.get_size()
    left, bottom, *_ = page.get_mediabox() if page.get_rotation() == 0 else (0, 0)
    out, cur, prev = [], None, None
    def close():
        nonlocal cur
        if cur:
            out.append(cur)
        cur = None
    for i in range(tp.count_chars()):
        ch = tp.get_text_range(i, 1)
        if not ch or not ch.strip() or ch == "\ufffe":
            close(); prev = None
            continue
        l, b, r, t = tp.get_charbox(i, loose=True)
        box = (l - left, H - (t - bottom), r - left, H - (b - bottom))
        size = max(box[3] - box[1], 1)
        if cur and prev and (abs(box[1] - prev[1]) > size * .5 or box[0] - prev[2] > size * .25 or box[0] < prev[0] - size * .5):
            close()
        if cur is None:
            cur = [ch, *box]
        else:
            cur[0] += ch
            cur[1], cur[2], cur[3], cur[4] = min(cur[1], box[0]), min(cur[2], box[1]), max(cur[3], box[2]), max(cur[4], box[3])
        prev = box
    close()
    return [[w[0], *(round(x, 1) for x in w[1:])] for w in out]

def _image_share(page) -> float:
    """The largest share of the page one picture covers."""
    import pypdfium2.raw as raw
    W, H = page.get_size()
    best = 0.0
    for o in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE], max_depth=4):
        l, b, r, t = o.get_bounds()
        best = max(best, max(0, min(r, W) - max(l, 0)) * max(0, min(t, H) - max(b, 0)) / (W * H))
    return round(best, 3)

def _hidden(page, words: list[list]) -> list[int]:
    """Words the text layer holds but the page does not show: invisible, white on white, or painted over."""
    if not words:
        return []
    im = _render(page, 110).convert("L")
    s, out = im.width / page.get_size()[0], []
    for i, (t, x0, y0, x1, y1) in enumerate(words):
        if not any(ch.isalnum() for ch in t):          # a lone dash is too thin to judge, and says nothing
            continue
        box = (max(0, int(x0 * s)), max(0, int(y0 * s)), min(im.width, int(x1 * s) + 1), min(im.height, int(y1 * s) + 1))
        if box[2] <= box[0] or box[3] <= box[1]:       # outside the page
            out.append(i)
            continue
        lo, hi = im.crop(box).getextrema()
        if hi - lo < HIDDEN_CONTRAST:
            out.append(i)
    return out

def pages(pdf) -> list[dict]:
    out = []
    for page in pdf:
        words = _words(page)
        out.append({"width": round(page.get_size()[0], 1), "height": round(page.get_size()[1], 1), "words": words,
                    "image_share": _image_share(page), "hidden": _hidden(page, words)})
    return out

def signatures(data: bytes, password: str | None) -> list[dict]:
    """Each digital signature: whether the signed bytes are unchanged and whether they are the whole file. Who signed is
    not checked against India's licensed certifying authorities (no root certificates are held): `trusted` is always None."""
    if b"/ByteRange" not in data and b"/Sig" not in data and b"/ObjStm" not in data:
        return []
    import logging
    logging.disable(logging.CRITICAL)
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext
    try:
        r = PdfFileReader(io.BytesIO(data), strict=False)
        if r.encrypted:
            r.decrypt(password or "")
        found = r.embedded_regular_signatures
    except Exception:
        return [{"intact": None, "whole_file": None, "trusted": None}] if b"/ByteRange" in data else []
    out = []
    for s in found:
        try:
            st = validate_pdf_signature(s, ValidationContext(trust_roots=[], allow_fetching=False))
            out.append({"intact": bool(st.intact and st.valid), "whole_file": st.coverage.name == "ENTIRE_FILE", "trusted": None})
        except Exception:
            out.append({"intact": None, "whole_file": None, "trusted": None})
    return out

def png(page, dpi: float, black: list[list]) -> bytes:
    """The page as a picture, with the given areas blacked out before anything leaves this process."""
    from PIL import ImageDraw
    im = _render(page, dpi)
    s, d = im.width / page.get_size()[0], ImageDraw.Draw(im)
    for x0, y0, x1, y1 in black:
        d.rectangle((x0 * s - 2, y0 * s - 2, x1 * s + 2, y1 * s + 2), fill=(0, 0, 0))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()

def split(pdf, groups: list[list[int]]) -> list[bytes]:
    """One unlocked PDF for each group of pages (numbers from 1)."""
    import pypdfium2 as pdfium
    out = []
    for g in groups:
        new, b = pdfium.PdfDocument.new(), io.BytesIO()
        new.import_pages(pdf, [n - 1 for n in g])
        new.save(b)
        out.append(b.getvalue())
    return out

def main() -> dict:
    head = json.loads(sys.stdin.buffer.readline())
    data, pw = sys.stdin.buffer.read(), head.get("password")
    _limit()
    pdf = _open(data, pw, head["max_pages"])
    b64 = lambda b: base64.standard_b64encode(b).decode("ascii")
    if head["do"] == "pages":
        import pypdfium2.raw as raw
        return {"pages": pages(pdf), "locked": raw.FPDF_GetSecurityHandlerRevision(pdf) != -1, "signatures": signatures(data, pw)}
    if head["do"] == "png":
        return {"png": [b64(png(pdf[n - 1], head["dpi"], black)) for n, black in head["pages"]]}
    return {"pdf": [b64(x) for x in split(pdf, head["groups"])]}

if __name__ == "__main__":
    try:
        out = main()
    except Stop as e:
        out = {"stop": str(e)}
    except MemoryError:
        out = {"stop": "too_big"}
    except Exception as e:                             # the class only: a message could quote the document
        out = {"stop": "not_readable", "why": type(e).__name__}
    sys.stdout.write(json.dumps(out))
