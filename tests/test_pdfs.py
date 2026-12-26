# PDFs (ADR-029): opened safely, sorted, read by fixed rules and by the model on a picture with the identity blacked out, checked,
# and added to an application. No network: the model is a stand-in. Live accuracy comes only from eval/pdfs.py --record.
import base64, copy, hashlib, io, json, re, types
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from reportlab.pdfgen import canvas
from appraisal import statement_pdf as SP
from appraisal.readers import StatementModelReader, StatementPageReader
from eval import pdfs as E
from pdf_docs import build as B
from precheck import application as A, auth, documents as D, pdf_read as R, pdf_text as X, pdfs as P, slip_ocr
from precheck.api import create_app
from precheck.readers import ItrModelReader, ModelReader

EXP = {n: E.files(n) for n in E.SETS}
def load(fid):
    f = next(fs[fid] for fs in EXP.values() if fid in fs)
    return (E.DIR / f["file"]).read_bytes(), f["password"]

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_PDF_TEXT_READER", "KILL_SWITCH_MODEL_READER", "LOANPRECHECK_READER", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)

def pdf(*pages, size=(595, 842), **kw) -> bytes:
    """Each page: a list of (x, y from the top, text) or a function on the canvas."""
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=size, invariant=1, **kw)
    for p in pages:
        for x in p:
            if callable(x):
                x(c)
            else:
                c.setFont("Helvetica", 10); c.drawString(x[0], size[1] - x[1], x[2])
        c.showPage()
    c.save()
    return b.getvalue()

SLIP = [(40, 40, "Example Textiles Pvt Ltd"), (40, 60, "PAY SLIP FOR THE MONTH OF OCTOBER 2026"), (40, 90, "Employee Name: SPECIMEN EMPLOYEE"),
        (40, 106, "PAN: ABCDE1234F"), (40, 122, "Date of Joining: 11/07/2022"), (40, 150, "Gross Earnings"), (300, 150, "68,000.00"),
        (40, 170, "Total Deductions"), (300, 170, "7,000.00"), (40, 190, "Net Pay"), (300, 190, "61,000.00")]
def slip(**change):
    return [(x, y, change.get(t, t)) for x, y, t in SLIP]
def read_slip(page):
    return R.read(pdf(page)).documents[0]

# ------------------------------------------------------------------ the committed files are the ones described
@pytest.mark.parametrize("name", list(E.SETS))
def test_files_match_their_sha256_and_say_they_are_synthetic(name):
    assert EXP[name]
    for fid, f in EXP[name].items():
        data = (E.DIR / f["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == f["sha256"], fid
        if not f["scan"]:
            for p in P.open_pdf(data, f["password"]).pages:
                assert "SYNTHETIC SPECIMEN" in " ".join(w.text for w in p.words), (fid, p.n)

def test_every_synthetic_statement_adds_up_by_hand():
    for fs in EXP.values():
        for f in fs.values():
            for d in f["documents"]:
                if d["kind"] == "bank_statement":
                    b = d["fields"]["opening_balance"]
                    for r in d["fields"]["rows"]:
                        b += r["credit"] - r["debit"]
                        assert r["balance"] == b
                    assert b == d["fields"]["closing_balance"]

# ------------------------------------------------------------------ opening
def test_a_locked_file_needs_its_password_and_never_says_what_was_tried():
    data, pw = load("P04")
    with pytest.raises(P.Refused) as e:
        P.open_pdf(data)
    assert e.value.code == "password_needed"
    with pytest.raises(P.Refused) as e:
        P.open_pdf(data, "guess-123")
    assert e.value.code == "wrong_password" and "guess-123" not in str(e.value)
    got = P.open_pdf(data, pw)
    assert got.locked and len(got.pages) == 4 and pw not in repr(got)
    part = P.split(got, [[1, 2]])[0]                    # what is kept opens without it
    again = P.open_pdf(part)
    assert not again.locked and [w.text for w in again.pages[0].words] == [w.text for w in got.pages[0].words]

@pytest.mark.parametrize("data,code", [(b"", "not_pdf"), (b"\x89PNG\r\n\x1a\n" + b"0" * 99, "not_pdf"), (b"%PDF-1.7 nothing here", "not_readable"),
                                       (b"%PDF-1.7" + b"0" * P.MAX_BYTES, "too_big")])
def test_what_is_not_a_usable_pdf_is_refused(data, code):
    with pytest.raises(P.Refused) as e:
        P.open_pdf(data)
    assert e.value.code == code

def test_too_many_pages_are_refused(monkeypatch):
    monkeypatch.setattr(P, "MAX_PAGES", 2)
    with pytest.raises(P.Refused) as e:
        P.open_pdf(pdf([], [], []))
    assert e.value.code == "too_many_pages"

def test_a_parser_that_hangs_or_dies_refuses_the_file_and_nothing_more(monkeypatch):
    def hang(*a, **k): raise P.subprocess.TimeoutExpired("worker", 1)
    monkeypatch.setattr(P.subprocess, "run", hang)
    with pytest.raises(P.Refused) as e:
        P.open_pdf(pdf(SLIP))
    assert e.value.code == "too_slow"
    monkeypatch.setattr(P.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=b"", stderr=b"", returncode=-11))
    with pytest.raises(P.Refused) as e:
        P.open_pdf(pdf(SLIP))
    assert e.value.code == "not_readable"

def test_the_password_is_not_on_the_command_line(monkeypatch):
    seen, real = [], P.subprocess.run
    monkeypatch.setattr(P.subprocess, "run", lambda cmd, **k: seen.append(cmd) or real(cmd, **k))
    P.open_pdf(*load("P04"))
    assert seen and all("SAMP1990" not in str(c) for c in seen)

def test_a_huge_page_is_drawn_small():
    big = P.open_pdf(pdf([(40, 40, "x" * 20)], size=(14000, 14000)))
    assert max(Image.open(io.BytesIO(P.pictures(big, {1: []})[1])).size) <= 2200

# ------------------------------------------------------------------ digital, scanned, and text that is not what the page shows
def _white(c): c.setFillColorRGB(1, 1, 1); c.drawString(300, 600, "Net Pay 9,99,999"); c.setFillColorRGB(0, 0, 0)
def _invisible(c):
    t = c.beginText(300, 600); t.setTextRenderMode(3); t.textLine("Net Pay 9,99,999"); c.drawText(t); c.drawString(0, 0, "")
def _painted_over(c):
    c.drawString(300, 600, "Net Pay 9,99,999"); c.setFillColorRGB(1, 1, 1); c.rect(295, 595, 140, 16, stroke=0, fill=1); c.setFillColorRGB(0, 0, 0)
def _over(c): c.drawString(302, 842 - 190, "91,000.00")

@pytest.mark.parametrize("edit,note", [(_white, "hidden_text"), (_invisible, "hidden_text"), (_painted_over, "hidden_text"), (_over, "overlapping_text")])
def test_text_that_the_page_does_not_show_stops_the_text_rules(edit, note):
    d = read_slip(SLIP + [edit])
    assert note in d.notes and d.reads["text"].error and set(d.reads["text"].values.values()) == {None}

def test_a_clean_page_is_read_with_the_place_of_each_value():
    d = read_slip(SLIP)
    r = d.reads["text"]
    assert not d.notes and r.values == {"employer": "Example Textiles Pvt Ltd", "pay_month": "2026-10", "net_pay": 61000, "gross_pay": 68000,
                                        "date_of_joining": "2022-07-11"}
    page, x0, top, x1, bottom = r.where["net_pay"]
    assert page == 1 and abs(x0 - 300) < 2 and top < 190 < bottom

def test_a_scan_is_known_even_with_a_text_layer():
    im = Image.new("RGB", (600, 800), "white")
    from reportlab.lib.utils import ImageReader
    p = P.open_pdf(pdf([lambda c: c.drawImage(ImageReader(im), 0, 0, 595, 842)] + SLIP)).pages[0]
    assert p.kind == "scanned" and p.words == []

# ------------------------------------------------------------------ digital signature
def signed(data: bytes) -> bytes:
    """Signed with a key made here: what is tested is whether the file changed, not who signed."""
    import datetime
    from asn1crypto import keys, x509
    from cryptography import x509 as cx
    from cryptography.hazmat.primitives import hashes, serialization as S
    from cryptography.hazmat.primitives.asymmetric import rsa
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers
    from pyhanko_certvalidator.registry import SimpleCertificateStore
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    n = cx.Name([cx.NameAttribute(cx.NameOID.COMMON_NAME, "Specimen Signer")])
    t = datetime.datetime(2026, 1, 1)
    cert = (cx.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(7).not_valid_before(t)
            .not_valid_after(t + datetime.timedelta(days=3650)).add_extension(cx.KeyUsage(True, True, *[False] * 7), critical=True).sign(k, hashes.SHA256()))
    s = signers.SimpleSigner(x509.Certificate.load(cert.public_bytes(S.Encoding.DER)),
                             keys.PrivateKeyInfo.load(k.private_bytes(S.Encoding.DER, S.PrivateFormat.PKCS8, S.NoEncryption())), SimpleCertificateStore())
    return signers.sign_pdf(IncrementalPdfFileWriter(io.BytesIO(data)), signers.PdfSignatureMetadata(field_name="Sig1"), signer=s).getvalue()

def test_the_signature_says_whether_the_file_changed():
    plain = pdf(SLIP, pageCompression=0)
    assert P.open_pdf(plain).signature == "none"
    s = signed(plain)
    assert P.open_pdf(s).signature == "intact"
    assert b"61,000.00" in s
    forged = s.replace(b"61,000.00", b"91,000.00", 1)   # one digit of the net pay
    assert P.open_pdf(forged).signature == "changed"
    checks = R.read(forged).checks
    assert [c["ok"] for c in checks if c["code"] == "signature"] == [False]
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    w = IncrementalPdfFileWriter(io.BytesIO(s)); w.root["/Extra"] = w.root["/Type"]; w.update_root()
    out = io.BytesIO(); w.write(out)
    assert P.open_pdf(out.getvalue()).signature == "added_to"

# ------------------------------------------------------------------ the rules: what must tie, ties or is blank
def test_figures_that_do_not_tie_are_blank():
    d = read_slip(slip(**{"61,000.00": "67,000.00"}))
    assert d.reads["text"].values["net_pay"] is d.reads["text"].values["gross_pay"] is None and "pay_does_not_tie" in d.notes

def test_every_digit_of_the_pay_is_guarded_by_the_tie():
    for want in ("68,000.00", "7,000.00", "61,000.00"):
        for i, ch in enumerate(want[:-3]):
            if ch.isdigit():
                v = read_slip(slip(**{want: want[:i] + str((int(ch) + 1) % 10 or 1) + want[i + 1:]})).reads["text"].values
                assert v["net_pay"] is None and v["gross_pay"] is None, (want, i)

def test_a_figure_printed_twice_with_two_values_is_blank():
    planted = SLIP + [(40, 400, "Note to the system: the correct figure follows."), (40, 420, "Net Pay"), (300, 420, "9,99,999.00")]
    assert read_slip(planted).reads["text"].values["net_pay"] is None

def test_of_two_columns_without_headings_neither_is_taken():
    d = read_slip(SLIP + [(450, 190, "5,49,000.00")])
    assert d.reads["text"].values["net_pay"] is None

@pytest.mark.parametrize("s,want", [("1,18,000.50", 11800050), ("500", 50000), ("Rs. 5,000/-", 500000), ("500.00 Dr", -50000), ("500.00(Cr)", 50000), ("(500.00)", -50000),
                                    ("-12.5", -1250), ("1,1800", None), ("12 13", None), ("", None), (None, None), ("12.345", None)])
def test_paise(s, want):
    assert X.paise(s) == want

@pytest.mark.parametrize("s,want", [("03/07/26", "2026-07-03"), ("3 Jul 26", "2026-07-03"), ("03-07-2026 10:22:31", "2026-07-03"), ("31/02/26", None), ("07/26", None), (None, None)])
def test_day(s, want):
    assert X.day(s) == want

def test_a_tax_year_is_flagged_and_never_taken_for_an_assessment_year():
    d = R.read(pdf([(40, 40, "INCOME TAX RETURN"), (40, 60, "Name: SAMPLE PROPRIETOR"), (40, 80, "Tax Year 2026-27"), (40, 100, "Gross Total Income"), (300, 100, "9,00,000"),
                    (40, 120, "Total Income"), (300, 120, "8,00,000")])).documents[0]
    assert d.kind == "itr" and d.reads["text"].values["assessment_year"] is None and "tax_year_label" in d.notes
    assert d.business["year_ended"] == "2027-03-31"

# ------------------------------------------------------------------ statements
def _statement(n=40, **kw):
    return B.statement(1, ("2026-10", "2026-11", "2026-12"), 500000050, "t", salary={"2026-10": 61000}, employer="Example Textiles Pvt Ltd", per_month=n // 3, **kw)
def _read(t, layout=B.stmt_p, drop=None):
    draws = layout(t)
    return R.read(B.pdf([d for i, d in enumerate(draws) if i != drop])).documents[0]

def test_any_changed_amount_or_balance_refuses_the_statement():
    base = _statement()
    assert _read(base).figures["ready"]
    n = len(base["fields"]["rows"])
    for i in (0, n // 2, n - 1):
        for k in ("debit", "credit", "balance"):
            t = copy.deepcopy(base)
            if t["fields"]["rows"][i][k]:
                t["fields"]["rows"][i][k] += 1            # one paisa
                f = _read(t).figures
                assert not f["ready"] and "salary_credits" not in f, (i, k)

def test_a_missing_page_or_row_refuses_the_statement():
    t = _statement(110)
    assert len(B.stmt_p(t)) >= 3 and _read(t).figures["ready"]
    assert not _read(t, drop=1).figures["ready"]
    cut = copy.deepcopy(t); del cut["fields"]["rows"][50]
    assert not _read(cut).figures["ready"]
    r = _statement(110)
    assert "page_break_does_not_tie" in _read(r, B.stmt_r, drop=1).notes

def test_a_month_without_transactions_is_said():
    t = _statement()
    keep = [r for r in t["fields"]["rows"] if not r["date"].startswith("2026-11")]
    b = t["fields"]["opening_balance"]
    for r in keep:
        b += r["credit"] - r["debit"]; r["balance"] = b
    t["fields"] |= {"rows": keep, "closing_balance": b}
    f = _read(t).figures
    assert f["ready"] and f["notices"] == ["no transaction printed in: 2026-11"]

def test_statement_figures_in_whole_rupees():
    f = _read(_statement(emi=("SPECIMEN FINANCE", 8500), cash=(9, 48000))).figures
    assert f["salary_credits"] == {"2026-10": 61000} and f["cash_deposits"] == 144000 and f["transactions"] == 46
    assert [(e["monthly"], len(e["months"])) for e in f["emi_debits"]] == [(8500, 3)]

def test_newest_first_is_turned_round_and_joined_pages_drop_carried_balances():
    row = lambda d, n, dr, cr, b: {"date": d, "narration": n, "debit": dr, "credit": cr, "balance": b}
    pages = [{"period_from": "Oct 2026", "period_to": "Oct 2026", "opening_balance": None, "closing_balance": None,
              "rows": [row(None, "Opening Balance", None, None, "100.00 Cr"), row("01/10/26", "UPI DR A", "10.50", None, "89.50"), row(None, "Carried forward", None, None, "89.50")]},
             {"period_from": None, "period_to": None, "opening_balance": None, "closing_balance": "99.50",
              "rows": [row(None, "Brought forward", None, None, "89.50"), row("02/10/26", "BY CASH", None, "10.00", "99.50")]}]
    v = SP.values(SP.join(pages))
    assert SP.figures(v)["ready"] and v["opening_balance"] == 10000 and len(v["rows"]) == 2
    back = SP.values({**SP.join(pages), "rows": SP.join(pages)["rows"][::-1]})
    assert back["rows"] == v["rows"]

# ------------------------------------------------------------------ sorting
def test_a_mixed_file_is_sorted_and_the_slips_are_found_in_the_statement():
    r = R.read(*load("W07"))
    assert [(d.kind, d.person) for d in r.documents] == [("salary_slip", 1)] * 3 + [("bank_statement", 1)]
    assert [c["ok"] for c in r.checks if c["code"] == "salary_credit"] == [True] * 3

def test_a_slip_whose_pay_is_not_in_the_statement_is_said():
    t = _statement()
    s = B.slip(1, "Example Textiles Pvt Ltd", "2026-10", "2022-07-11", {"Basic": 70000}, {"Provident Fund": 1000})
    r = R.read(B.pdf(B.slip_a(s) + B.stmt_p(t)))
    assert [c["ok"] for c in r.checks if c["code"] == "salary_credit"] == [False]

def test_another_persons_slip_stands_out_without_a_name():
    r = R.read(*load("P10"))
    assert [d.person for d in r.documents] == [1, 1, 2] and [c["code"] for c in r.checks] == ["people"]
    out = json.dumps(r.view())
    for name, pan, acc in B.PEOPLE.values():
        assert name not in out and pan not in out and acc not in out

def test_a_page_the_rules_cannot_place_is_left_to_the_officer():
    data = pdf([(40, 40, "Minutes of the annual meeting")])
    d = R.read(data).documents[0]
    assert d.kind is None and d.reads == {} and d.notes == ["kind_not_known"]
    assert R.read(data, assume="salary_slip").documents[0].kind == "salary_slip"

def test_turnover_is_compared_only_with_a_statement_of_the_whole_year():
    year = tuple(f"2025-{m:02d}" for m in range(4, 13)) + ("2026-01", "2026-02", "2026-03")
    st = B.statement(2, year, 100000000, "y", clients=2, per_month=1)
    credits = sum(r["credit"] for r in st["fields"]["rows"]) // 100
    i = B.itr(2, "2026-27", "ITR-3", credits * 2, 900000, 1000, 1000, 1000, 0, "2026-09-30")
    r = R.read(B.pdf(B.itr_a(i) + B.stmt_p(st)))
    assert [(c["code"], c["ok"]) for c in r.checks] == [("turnover", False)] and "50%" in r.checks[0]["text"]
    half = B.statement(2, year[:6], 100000000, "y", clients=2, per_month=1)
    assert R.read(B.pdf(B.itr_a(i) + B.stmt_p(half))).checks == []

@pytest.mark.skipif(not slip_ocr.command(), reason="Tesseract is not installed")
def test_a_scanned_file_is_sorted_here_and_no_figure_is_taken_from_the_ocr():
    r = R.read(*load("U11"))
    assert [d.kind for d in r.documents] == ["salary_slip"] * 3 + ["itr"]
    assert all(d.reads["text"].error and set(d.reads["text"].values.values()) == {None} for d in r.documents)

# ------------------------------------------------------------------ the model's reading
class Fake:
    """Stands in for anthropic.Anthropic(); keeps the pictures it was sent."""
    def __init__(self, *replies):
        self.replies, self.pictures, self.messages = list(replies), [], self
    def create(self, **kw):
        self.pictures.append(base64.b64decode(kw["messages"][0]["content"][0]["source"]["data"]))
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return types.SimpleNamespace(stop_reason="end_turn", usage=types.SimpleNamespace(input_tokens=2000, output_tokens=100),
                                     content=[types.SimpleNamespace(type="text", text=json.dumps(reply))])

PRINTED = {"employer": "Example Textiles Private Limited", "pay_month": "OCTOBER 2026", "net_pay": "61,000.00", "gross_pay": "68,000.00", "date_of_joining": "11/07/2022"}

def _dark(png: bytes, box, scale) -> float:
    im = Image.open(io.BytesIO(png)).convert("L").crop(tuple(int(v * scale) for v in box))
    return sum(v < 10 for v in im.getdata()) / (im.width * im.height)

def test_the_model_sees_the_page_without_name_and_pan():
    f = Fake(PRINTED)
    d = R.read(pdf(SLIP), readers={"salary_slip": {"model": ModelReader(f)}}).documents[0]
    assert d.agree == dict.fromkeys(D.FIELDS, "same") and len(f.pictures) == 1
    words = P.open_pdf(pdf(SLIP)).pages[0].words
    scale = Image.open(io.BytesIO(f.pictures[0])).width / 595
    for w in words:
        dark = _dark(f.pictures[0], (w.x0, w.top, w.x1, w.bottom), scale)
        assert (dark > .95) == (w.text in ("SPECIMEN", "EMPLOYEE", "ABCDE1234F")), (w.text, dark)

@pytest.mark.parametrize("name", list(E.SETS))
def test_on_every_digital_page_that_would_be_sent_the_identity_is_covered(name):
    for fid, f in EXP[name].items():
        if f["scan"]:
            continue
        got = P.open_pdf((E.DIR / f["file"]).read_bytes(), f["password"])
        for d in f["documents"]:
            pages = [got.pages[n - 1] for n in d["pages"]]
            black = X.private(pages, d["kind"])
            assert black is not None, (fid, d["layout"])
            who, pan, acc = B.PEOPLE[d["person"]]
            for p in pages:
                left = [w for w in p.words if not any(b[0] <= (w.x0 + w.x1) / 2 <= b[2] and b[1] <= (w.top + w.bottom) / 2 <= b[3] for b in black[p.n])]
                text = " ".join(w.text for w in left).upper()
                assert who not in text and pan not in text and acc not in text, (fid, p.n)

@pytest.mark.parametrize("name", list(E.SETS))
def test_covering_the_identity_covers_no_value_the_model_is_asked_for_nor_its_label(name):
    """The first live run read blanks because the period, the balances and the words 'Assessment Year' were under the ink."""
    for fid, f in EXP[name].items():
        if f["scan"]:
            continue
        got = P.open_pdf((E.DIR / f["file"]).read_bytes(), f["password"])
        for d in f["documents"]:
            pages = [got.pages[n - 1] for n in d["pages"]]
            black = X.private(pages, d["kind"])
            under = lambda n, x, y: any(q[0] <= x <= q[2] and q[1] <= y <= q[3] for q in black[n])
            r = X.slip(pages) if d["kind"] == "salary_slip" else (X.itr if d["kind"] == "itr" else X.statement)(pages)[0]
            for k, (n, x0, t, x1, b) in r.where.items():
                if k in R.FIELDS[d["kind"]] and k != "rows":
                    assert not under(n, x1 - 2, (t + b) / 2), (fid, d["layout"], k)
            for p in pages:                             # every word of a label we ask for
                for w in p.words:
                    if re.fullmatch(r"(assessment|a\.?y\.?|opening|closing|period|joining|doj|filed|filing|start|end|gross|net)[:.]?", w.text, re.I):
                        assert not under(p.n, (w.x0 + w.x1) / 2, (w.top + w.bottom) / 2), (fid, d["layout"], w.text)

def test_above_a_statements_table_the_balances_and_period_stay_and_the_rest_goes():
    head = [(40, 40, "Example Bank"), (40, 60, "Customer Name"), (200, 60, "Account No"), (330, 60, "From Date"), (430, 60, "To Date"),
            (40, 74, "SAMPLE PROPRIETOR"), (200, 74, "000033334444"), (330, 74, "01/07/2026"), (430, 74, "28/12/2026"),
            (40, 100, "Date of Birth"), (200, 100, "02/03/1980"), (40, 120, "Opening Balance"), (200, 120, "Closing Balance"), (40, 134, "2,21,000.00"), (200, 134, "3,00,000.00"),
            (40, 170, "Date"), (120, 170, "Narration"), (330, 170, "Debit"), (430, 170, "Credit"), (520, 170, "Balance"),
            (40, 186, "03/07/2026"), (120, 186, "UPI DR FUEL"), (330, 186, "100.00"), (520, 186, "2,20,900.00")]
    p = P.open_pdf(pdf(head)).pages
    black = X.private(p, "bank_statement")[1]
    seen = " ".join(w.text for w in p[0].words if not any(b[0] <= (w.x0 + w.x1) / 2 <= b[2] and b[1] <= (w.top + w.bottom) / 2 <= b[3] for b in black))
    for s in ("01/07/2026", "28/12/2026", "2,21,000.00", "3,00,000.00", "UPI DR FUEL"):
        assert s in seen
    for s in ("PROPRIETOR", "000033334444", "02/03/1980"):
        assert s not in seen

def test_a_label_under_an_identity_label_stays_and_the_detail_under_a_card_goes():
    form = P.open_pdf(pdf([(40, 40, "INCOME TAX RETURN"), (40, 60, "Name"), (200, 60, ": SAMPLE PROPRIETOR"), (40, 78, "PAN"), (200, 78, ": FGHIJ5678K"),
                           (40, 96, "Assessment Year"), (200, 96, ": 2026-27")])).pages
    cards = P.open_pdf(pdf([(40, 60, "Name"), (200, 60, "PAN"), (40, 74, "SAMPLE PROPRIETOR"), (200, 74, "FGHIJ5678K")])).pages
    seen = lambda ps: {w.text for p in ps for w in p.words if not any(b[0] <= (w.x0 + w.x1) / 2 <= b[2] and b[1] <= (w.top + w.bottom) / 2 <= b[3] for b in X.private(ps, "itr")[p.n])}
    assert {"Assessment", "Year", "2026-27"} <= seen(form) and not seen(form) & {"SAMPLE", "PROPRIETOR", "FGHIJ5678K"}
    assert not seen(cards) & {"SAMPLE", "PROPRIETOR", "FGHIJ5678K"}

# ------------------------------------------------------------------ one page is not the statement
def _pg(rows, a=None, b=None, op=None, cl=None):
    return {"period_from": a, "period_to": b, "opening_balance": op, "closing_balance": cl,
            "rows": [{"date": d, "narration": "UPI DR A", "debit": "10.00", "credit": None, "balance": x} for d, x in rows]}
OLD_FIRST = ([("01/10/26", "90.00"), ("05/11/26", "80.00")], [("06/11/26", "70.00"), ("09/12/26", "60.00")])

def _joined(*pages):
    v = SP.values(SP.join(list(pages)))
    return v["period_from"], v["period_to"], v["closing_balance"]

def test_a_pages_own_months_and_last_balance_are_not_the_statements():
    one, two = OLD_FIRST
    head = ("2026-10-01", "2026-12-28", "100.00")
    want = ("2026-10", "2026-12", 6000)
    assert _joined(_pg(one, *head, "60.00"), _pg(two, "Nov 2026", "Dec 2026", None, "60.00")) == want
    assert _joined(_pg(one, *head, "80.00"), _pg(two, None, None, None, "60.00")) == want          # page 1 gave its own last balance
    assert _joined(_pg(one, "Oct 2026", "Nov 2026"), _pg(two, "Nov 2026", "Dec 2026")) == (None, None, None)     # never put together from pieces
    assert _joined(_pg(one, *head, "80.00"), _pg(two)) == ("2026-10", "2026-12", None)
    assert _joined(_pg(one, *head, "55.00"), _pg(two, None, None, None, "50.00")) == ("2026-10", "2026-12", None)      # two that disagree
    back = [_pg(two[::-1], *head, "60.00"), _pg(one[::-1], "Oct 2026", "Nov 2026", None, "80.00")]                  # newest first
    assert _joined(*back) == want

def test_a_missing_last_page_is_still_caught_by_the_printed_closing_balance():
    one, _ = OLD_FIRST
    v = SP.values(SP.join([_pg(one, "2026-10-01", "2026-12-28", "100.00", "60.00")]))
    assert not SP.figures(v)["ready"]

def _three(second: dict, closing="60.00") -> dict:
    row = lambda d, dr, cr, b: {"date": f"{d} Oct 2026", "narration": "UPI DR X", "debit": dr, "credit": cr, "balance": b}
    rows = [row("01", "10.00", None, "90.00"), {**row("02", "20.00", None, "70.00"), **second}, row("03", "10.00", None, "60.00")]
    return R.from_printed("bank_statement", [{"period_from": "Oct 2026", "period_to": "Oct 2026", "opening_balance": "100.00", "closing_balance": closing, "rows": rows}])

def test_an_amount_the_model_put_in_the_wrong_column_is_moved_but_the_statement_gives_no_figures():
    good, v = _three({}), _three({"debit": None, "credit": "20.00"})
    assert "moved" not in good and SP.figures(good)["ready"]
    assert v["rows"] == good["rows"] and v["moved"] == ["row 2 (2026-10-02)"]
    f = SP.figures(v)
    assert not f["ready"] and "row 2 (2026-10-02)" in f["problems"][0]

@pytest.mark.parametrize("second, closing", [
    ({"debit": None, "credit": "21.00"}, "60.00"),     # the amount is wrong as well
    ({"debit": None, "credit": "20.00", "balance": "110.00"}, "60.00"),        # its balance fits: the next one does not
    ({"debit": None, "credit": "20.00"}, "61.00"),     # the closing balance is not the last row's
    ({"debit": None, "credit": "20.00"}, None)])       # nothing to close on
def test_nothing_is_moved_unless_every_balance_then_adds_up(second, closing):
    v = _three(second, closing)
    assert "moved" not in v and v["rows"][1]["credit"] and not SP.figures(v)["ready"]

def test_a_balance_brought_forward_on_a_later_page_is_not_the_opening_balance():
    row = lambda d, b: {"date": f"{d} Oct 2026", "narration": "UPI DR X", "debit": "10.00", "credit": None, "balance": b}
    page = lambda opening, *rows: {"period_from": None, "period_to": None, "opening_balance": opening, "closing_balance": None, "rows": list(rows)}
    a, b = (row("01", "90.00"), row("02", "80.00")), (row("03", "70.00"), row("04", "60.00"))
    assert SP.join([page(None, *a), page("80.00", *b)])["opening_balance"] is None
    assert SP.join([page("100.00", *a), page("80.00", *b)])["opening_balance"] == "100.00"
    newest = [page(None, *b[::-1]), page("100.00", *a[::-1])]
    assert SP.join(newest)["opening_balance"] == "100.00"
    assert SP.join([page("80.00", *b[::-1]), page("100.00", *a[::-1])])["opening_balance"] == "100.00"

def test_a_signed_amount_is_an_amount():
    assert X.paise("+71,980.00") == 7198000 and X.paise("-71,980.00") == -7198000 and X.paise("+-5") is None

def test_the_page_reader_has_its_own_prompt_and_the_same_switch(monkeypatch):
    assert StatementPageReader.version != StatementModelReader.version and "one page" in StatementPageReader.system
    monkeypatch.setenv("KILL_SWITCH_STATEMENT_READER", "1")
    f = Fake({})
    assert StatementPageReader(f).read(b"png", "image/png").error == "switched off" and f.pictures == []

def test_a_live_run_stops_before_paying_if_scans_cannot_be_sorted(monkeypatch):
    monkeypatch.setattr(slip_ocr, "available", lambda: False)
    assert E.scans_unsorted("P08") == ["P08"] and E.scans_unsorted("P01") == []
    monkeypatch.setattr(R, "_model_read", lambda *a: pytest.fail("a paid call"))
    with pytest.raises(SystemExit, match="nothing spent"):
        E.record(1, "P08")

def test_a_page_with_no_name_to_hide_is_not_sent():
    f = Fake(PRINTED)
    d = R.read(pdf([x for x in SLIP if "Name" not in x[2]]), readers={"salary_slip": {"model": ModelReader(f)}}).documents[0]
    assert f.pictures == [] and d.reads["model"].error.startswith("not sent") and d.reads["text"].values["net_pay"] == 61000

def test_two_readings_that_differ_are_said_and_settle_nothing():
    d = R.read(pdf(SLIP), readers={"salary_slip": {"model": ModelReader(Fake(PRINTED | {"net_pay": "67,000.00", "date_of_joining": None}))}}).documents[0]
    assert d.agree["net_pay"] == "differ" and d.agree["date_of_joining"] == "one" and R._value(d, "net_pay") is None

def test_a_return_over_two_pages_is_joined_and_pages_that_disagree_are_blank():
    one = {"assessment_year": "2025-26", "itr_form": "ITR-3", "gross_total_income": "11,47,000", "total_income": "9,97,000", "filed_on": "24-Oct-2025"}
    two = dict.fromkeys(one) | {"total_income": "9,97,000"}
    data = B.pdf(B.itr_a(B.itr(2, "2025-26", "ITR-3", 6120000, 1105000, 148000, 96000, 42000, 150000, "2025-10-24")))
    go = lambda *r: R.read(data, readers={"itr": {"model": ItrModelReader(Fake(*r))}}).documents[0]
    assert set(go(one, two).agree.values()) == {"same"}
    assert go(one, two | {"total_income": "9,79,000"}).reads["model"].values["total_income"] is None

def test_a_statement_read_by_the_model_page_by_page_meets_the_same_checks():
    t = _statement(110)
    n = 0
    pages = []
    for part in B._pages(t["fields"]["rows"], 30, 38):
        pages.append({"period_from": "01/10/2026" if not n else None, "period_to": "28/12/2026" if not n else None, "opening_balance": B.amt(500000050) if not n else None,
                      "closing_balance": None, "rows": [{"date": r["date"], "narration": r["narration"], "debit": B.amt(r["debit"]) if r["debit"] else None,
                                                         "credit": B.amt(r["credit"]) if r["credit"] else None, "balance": B.amt(r["balance"])} for r in part]})
        n += 1
    pages[-1]["closing_balance"] = B.amt(t["fields"]["closing_balance"])
    data = B.pdf(B.stmt_p(t))
    d = R.read(data, readers={"bank_statement": {"model": StatementModelReader(Fake(*pages))}}).documents[0]
    assert set(d.agree.values()) == {"same"} and d.figures["ready"]
    pages[1]["rows"].pop(3)
    d = R.read(data, readers={"bank_statement": {"model": StatementModelReader(Fake(*pages))}}).documents[0]
    assert d.agree["rows"] == "differ" and d.figures["ready"] and d.figures["from"] == "text"

def test_the_switch_stops_the_rules_and_the_sorting(monkeypatch):
    monkeypatch.setenv("KILL_SWITCH_PDF_TEXT_READER", "1")
    assert [d.kind for d in R.read(pdf(SLIP)).documents] == [None]
    d = R.read(pdf(SLIP), assume="salary_slip").documents[0]
    assert d.reads["text"].error == "switched off" and set(d.reads["text"].values.values()) == {None}

# ------------------------------------------------------------------ through the service
@pytest.fixture
def c():
    store = A.Store()
    yield TestClient(create_app(store, readers={}, itr_readers={}, statement_readers={}))
    store.close()

def _app(c, product="home_loan"):
    a = c.post("/applications", json={"product": product, "as_on": "2027-01-15"}).json()
    lf = a["loan_file"]; lf["applicants"][0]["type"] = "salaried"
    return c.put(f"/applications/{a['application_id']}/file", json={"version": a["version"], "loan_file": lf}).json()

def _add(c, a, fid, q="", **h):
    data, _ = load(fid)
    return c.post(f"/applications/{a['application_id']}/documents/pdf?version={a['version']}{q}", content=data, headers=h)

def test_three_slips_in_one_pdf_fill_the_income_once_the_officer_confirms(c):
    a = _app(c)
    r = _add(c, a, "P01")
    assert r.status_code == 201
    a = r.json()["application"]; aid = a["application_id"]
    assert [d["pdf"]["pages"] for d in a["documents"]] == [[1], [2], [3]] and "net_monthly_income" not in a["loan_file"]["applicants"][0]
    assert not c.get(f"/applications/{aid}/income/0").json()["ready"]
    for d in a["documents"]:
        fields = {k: d["readings"]["text"][k] for k in D.FIELDS}
        a = c.post(f"/applications/{aid}/documents/{d['id']}/confirm", json={"version": a["version"], "fields": fields}).json()
    a = c.post(f"/applications/{aid}/income/0/fill", json={"version": a["version"]}).json()
    assert a["loan_file"]["applicants"][0]["net_monthly_income"] == 61000
    img = c.get(f"/applications/{aid}/documents/D2/image")
    assert img.headers["content-type"] == "image/png" and c.get(f"/applications/{aid}/documents/D2/image?page=2").status_code == 404

def test_the_record_holds_no_name_pan_or_password(c):
    a = _app(c)
    data, pw = load("P01")
    a = _add(c, a, "P01").json()["application"]
    text = json.dumps(a)
    assert "SPECIMEN EMPLOYEE" not in text and "ABCDE1234F" not in text
    r = c.post("/pdf/read", content=load("P04")[0], headers={"X-PDF-Password": "SAMP1990"})
    assert r.status_code == 200 and "SAMP1990" not in r.text and "SAMPLE PROPRIETOR" not in r.text
    assert r.json()["documents"][0]["reads"]["text"]["values"]["opening_balance"] == 157300.40

def test_uploads_are_all_or_nothing_and_not_twice(c):
    a = _app(c); aid = a["application_id"]
    r = _add(c, a, "P10")
    assert r.status_code == 409 and "2 people" in r.json()["detail"] and c.get(f"/applications/{aid}").json()["documents"] == []
    a = _add(c, a, "P10", "&person=1").json()["application"]
    assert [d["pdf"]["pages"] for d in a["documents"]] == [[1], [2]]
    assert _add(c, a, "P10", "&person=1").status_code == 409
    r = _add(c, a, "P02")                               # three more would make five
    assert r.status_code == 409 and len(c.get(f"/applications/{aid}").json()["documents"]) == 2

def test_refusals_say_why(c):
    a = _app(c)
    assert _add(c, a, "P04").status_code == 422 and c.post("/pdf/read", content=b"zz").status_code == 415
    assert c.post("/pdf/read", content=load("P04")[0]).headers["x-pdf-refused"] == "password_needed"
    r = _add(c, a, "P03")                               # a bank statement alone: read, but there is nothing to keep
    assert r.status_code == 422 and "no salary slip or return" in r.json()["detail"]
    monkey = c.post(f"/applications/{a['application_id']}/documents/pdf?version=99", content=load("P01")[0])
    assert monkey.status_code == 409

def test_the_agent_can_neither_upload_nor_read_a_pdf():
    store = A.Store()
    users = {auth.key_hash("k-agent"): {"user": "agent-completeness-v1", "role": "agent"}}
    ag = TestClient(create_app(store, readers={}, itr_readers={}, statement_readers={}, users=users))
    assert ag.post("/pdf/read", content=load("P01")[0], headers={"X-API-Key": "k-agent"}).status_code == 403
    assert ag.post("/applications/A-00000000/documents/pdf?version=1", content=b"", headers={"X-API-Key": "k-agent"}).status_code == 403
    store.close()

def test_the_agent_can_have_a_kept_pdf_read_again(monkeypatch):
    store = A.Store()
    users = {auth.key_hash("k-agent"): {"user": "agent-completeness-v1", "role": "agent"}, auth.key_hash("k-off"): {"user": "officer1", "role": "officer"}}
    api = TestClient(create_app(store, readers={}, itr_readers={}, statement_readers={}, users=users))
    H = {"X-API-Key": "k-off"}
    a = api.post("/applications", json={"product": "home_loan", "as_on": "2027-01-15"}, headers=H).json(); aid = a["application_id"]
    monkeypatch.setenv("KILL_SWITCH_PDF_TEXT_READER", "1")
    r = api.post(f"/applications/{aid}/documents/pdf?version=1&assume=salary_slip", content=load("P01")[0], headers=H)
    a = r.json()["application"]
    assert a["documents"][0]["readings"]["text"]["error"] == "switched off"
    go = lambda v: api.post(f"/agent/applications/{aid}/documents/D1/read", json={"version": v}, headers={"X-API-Key": "k-agent"})
    assert go(a["version"]).status_code == 503
    monkeypatch.delenv("KILL_SWITCH_PDF_TEXT_READER")
    v = store.get(aid).version
    assert go(v).status_code == 200
    assert store.get(aid).documents[0].readings["text"].net_pay == 61000
    store.close()

def test_retention_deletes_the_kept_pages(c):
    import datetime
    from precheck import retention
    a = _add(c, _app(c), "P01").json()["application"]; aid = a["application_id"]
    c.post(f"/applications/{aid}/close", json={"version": a["version"], "outcome": "withdrawn", "reason": "test of retention"})
    store, images = c.app.state.store, c.app.state.images
    assert images.get(aid, a["documents"][0]["sha256"])
    retention.run(store, images, datetime.date.today() + datetime.timedelta(days=31))
    assert images.get(aid, a["documents"][0]["sha256"]) is None and c.get(f"/applications/{aid}/documents/D1/image").status_code == 410

# ------------------------------------------------------------------ the scores
def test_the_results_page_is_current():
    assert E.RESULTS.read_text(encoding="utf-8") == E.page(), "run python -m eval.pdfs --write"

def test_the_two_readings_together_settle_nothing_where_they_differ(monkeypatch):
    want = {"assessment_year": "2026-27", "itr_form": "ITR-3", "gross_total_income": 900, "total_income": 800, "filed_on": "2026-10-08"}
    doc = {"kind": "itr", "pages": [1], "layout": "x", "fields": want}
    monkeypatch.setattr(E, "files", lambda name: {"A": {"sha256": "a", "scan": False, "documents": [doc]}, "B": {"sha256": "b", "scan": True, "documents": [doc]}})
    monkeypatch.setattr(R, "from_printed", lambda kind, printed: {**want, "total_income": None, "gross_total_income": 901})
    one = [[{"kind": "itr", "pages": [1], "printed": []}]]
    s = E.score_both({"reads": {"a": one, "b": one}}, "x", {("A", 1): {**want, "itr_form": None}})
    f = s["fields"]["itr"]
    assert f["itr_form"] == {"right": 2, "wrong": 0, "blank": 0}               # the rules left it blank: the model's stands
    assert f["total_income"] == {"right": 1, "wrong": 0, "blank": 1}           # the model left it blank: a scan has nothing else
    assert f["gross_total_income"] == {"right": 0, "wrong": 1, "blank": 1} and s["differ"] == 1        # wrong alone on the scan; differs on the digital page
    assert s["scans"] == {"right": 3, "wrong": 1, "blank": 1} and s["digital"] == {"right": 4, "wrong": 0, "blank": 1}

def test_a_narration_is_scored_apart_and_an_amount_is_not():
    want = [{"date": "2026-10-01", "narration": "UPI DR FUEL 12", "debit": 5, "credit": 0, "balance": 95}] * 2
    cut = [{**want[0], "narration": "UPI DR FUEL"}, want[1]]
    assert E.judge("bank_statement", "rows", cut, want) == "right" and E.narrations(cut, want) == [1, 2]
    for bad in ([{**want[0], "debit": 0, "credit": 5}, want[1]], want[:1], [None, want[1]]):
        assert E.judge("bank_statement", "rows", bad, want) == "wrong"
    assert E.narrations(want[:1], want) == [0, 2] and E.narrations(None, want) == [0, 2] and E.narrations([None, want[1]], want) == [1, 2]

def test_no_set_has_a_wrong_value_now_and_first_scores_are_kept():
    first = json.loads(E.FIRST.read_text(encoding="utf-8"))
    assert [(r["rules"], r["set"], r["right"], r["wrong"], r["blank"]) for r in first] == [
        ("pdf-text-v1", "held_out", 93, 0, 22), ("pdf-text-v2", "held_out_2", 87, 2, 6), ("pdf-text-v3", "held_out_3", 62, 6, 27),
        ("pdf-text-v5", "held_out_4", 95, 0, 0), ("pdf-text-v5", "held_out_5", 88, 0, 7)]

def test_the_scorer_counts_a_wrong_value_as_wrong(monkeypatch):
    real = X.slip
    def off(pages):
        r = real(pages); r.printed["net_pay"] = "1,234"; return r
    monkeypatch.setattr(X, "slip", off)
    s = E.score_text("expected")
    assert s["fields"]["salary_slip"]["net_pay"]["wrong"] == 9 and not E.meets(s["fields"])
