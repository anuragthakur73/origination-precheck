# A business borrower's PDFs (ADR-031): read by fixed rules, compared with each other, and sent to a model only with the identity covered.
# No network: the model is a stand-in. Live accuracy comes only from eval/business_pdfs.py --record.
import base64, copy, datetime, hashlib, json, re
import pytest
from fastapi.testclient import TestClient
from appraisal import business_docs as BD
from appraisal.readers import CERTIFICATE_FIELDS, CertificateModelReader, FinancialsModelReader
from business_pdfs import build as B
from eval import business_pdfs as E
from pdf_docs import build as PB
from precheck import application as A, auth, pdf_business as Z, pdf_read as R, pdfs as P, slip_ocr
from precheck.api import create_app
from tests.test_pdfs import Fake

SETS = {n: E.manifest(n) for n in (*E.SETS, "cases")}
HELD = [n for n in E.SETS if n != "expected"]
DAY = datetime.date(2027, 1, 15)
SECRETS = [s.upper() for w in B.WHO.values() for s in w] + ["SPECIMEN MARKET", "SAMPLE TOWN", "0000000000", "SPECIMEN OFFICER"]

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_PDF_TEXT_READER", "KILL_SWITCH_BUSINESS_TEXT_READER", "KILL_SWITCH_CERTIFICATE_READER", "KILL_SWITCH_FINANCIALS_READER", "ANTHROPIC_API_KEY",
              "LOANPRECHECK_FINANCIALS_READER", "LOANPRECHECK_CERTIFICATE_READER"):
        monkeypatch.delenv(k, raising=False)

def data_of(name, fid):
    return (E.DIR / SETS[name][fid]["file"]).read_bytes()

def one(doc, layout) -> bytes:
    return PB.pdf(B.LAYOUT[layout](doc))

# ------------------------------------------------------------------ the committed files are the ones described
@pytest.mark.parametrize("name", list(SETS))
def test_files_match_their_sha256(name):
    assert SETS[name]
    for fid, f in SETS[name].items():
        assert hashlib.sha256(data_of(name, fid)).hexdigest() == f["sha256"], fid

def test_every_digital_page_says_it_is_synthetic():
    for name in E.SETS:
        for fid, f in SETS[name].items():
            if not f["scan"]:
                for p in P.open_pdf(data_of(name, fid), f["password"]).pages:
                    assert "SYNTHETIC SPECIMEN" in " ".join(w.text for w in p.words), (fid, p.n)

# ------------------------------------------------------------------ reading
def test_no_set_has_a_wrong_value_and_first_scores_are_kept():
    for name in E.SETS:
        s, _ = E.score_text(name)
        assert s.total["wrong"] == 0 and (s.sorted == s.documents or not slip_ocr.command()), name
        assert s.meets, name
    first = json.loads(E.FIRST.read_text(encoding="utf-8"))
    assert [(r["set"], r["right"], r["wrong"], r["blank"]) for r in first] == [("held_out", 135, 0, 76), ("held_out_2", 186, 0, 34), ("held_out_3", 121, 0, 52), ("held_out_4", 134, 0, 48), ("held_out_5", 126, 0, 56), ("held_out_6", 128, 0, 54)]

def test_a_statement_that_does_not_add_up_gives_no_figure_only_the_reason():
    d = copy.deepcopy(B.books("F04", 1)["balance_sheet"])
    d["fields"]["assets"][0]["amount"] += 1000
    r = R.read(one(d, "bs_a"), today=DAY)
    v = r.documents[0].reads["text"].values
    assert v["assets"] is None and v["liabilities"] is None and v["drawings"] is None and v["year_ended"] == "2026-03-31"
    assert r.documents[0].notes[0].startswith("does_not_add_up: ") and r.refer

def test_an_account_over_two_pages_is_one_document_and_a_side_named_in_the_line_of_years_counts():
    f = SETS["held_out_5"]["N01"]
    r = R.read(data_of("held_out_5", "N01"), f["password"], today=DAY)
    assert [(d.kind, d.pages) for d in r.documents][:2] == [("profit_and_loss", [1, 2]), ("balance_sheet", [3, 4])]
    assert all(d.lines and not d.notes for d in r.documents[:2])

def test_a_computation_over_two_pages_is_one_document_and_a_returns_own_is_not_taken_for_one():
    f = SETS["held_out_6"]["Q06"]
    got = [(d.kind, d.pages) for d in R.read(data_of("held_out_6", "Q06"), f["password"], today=DAY).documents]
    assert got == [(d["kind"], d["pages"]) for d in f["documents"]]

def test_a_sentence_that_names_two_years_is_not_two_columns():
    line = lambda s: PB.pdf([lambda sh: (sh.at(40, 60, s), sh.end())])
    assert not [ln for ln in Z.lines(P.open_pdf(line("for the years ended 31.03.2026 and 31.03.2025")).pages[0]) if Z._year_line(ln)]

def test_each_line_is_shown_under_a_standard_head_or_as_not_sorted():
    d = R.read(one(B.books("F04", 1)["profit_and_loss"], "pl_a"), today=DAY).documents[0]
    assert {r["label"]: r["head"] for r in d.lines["income"]}["Sales"] == "sales"
    assert Z.head_of("expenses", "Zari work") is None

def test_the_latest_year_of_a_udyam_table_counts_wherever_it_stands():
    for name in ("held_out_3", "held_out_4"):
        for fid, f in SETS[name].items():
            for d in R.read(data_of(name, fid), f["password"], today=DAY).documents if not f["scan"] else ():
                if d.kind == "udyam_certificate":
                    assert d.reads["text"].values["classification_year"] == "2025-26", fid

@pytest.mark.parametrize("g, ok", [(B.WHO[1][3], True), (B.WHO[2][3], True), (B.WHO[1][3][:-1] + "9", False), ("39" + B.WHO[1][3][2:], False)])
def test_the_last_character_of_a_gst_number_is_checked(g, ok):
    assert Z.gstin_state({g}, True) == ("ok" if ok else "fails")

def test_one_wrong_digit_anywhere_in_a_gst_number_is_caught():
    g = B.WHO[1][3]
    for i, c in enumerate(g[:14]):
        for x in "0123456789" if c.isdigit() else "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if x != c:
                assert Z.gstin_check(g[:i] + x + g[i + 1:]) != g[14], (i, x)

# ------------------------------------------------------------------ the documents against each other
def test_every_planted_mismatch_refers_for_its_reason_and_a_clean_file_does_not():
    rows = E.planted()
    assert sum(bool(r[2]) for r in rows) == 23 and sum(not r[2] for r in rows) == 4
    assert [r[0] for r in rows if not r[5]] == []

def test_what_is_not_there_is_said_and_refers_nothing():
    r = R.read(one(B.gst(1), "gst_a"), today=DAY)
    assert not r.refer and {c["code"]: c["ok"] for c in r.checks}["gst_status"] is None
    r = R.read(one(B.books("F04", 1)["profit_and_loss"], "pl_a"), today=DAY)
    assert {c["code"]: c["ok"] for c in r.checks}["not_there"] is None

def test_a_business_document_nobody_could_read_refers():
    assert BD.refers(BD.compare([BD.Paper("balance_sheet", {}, read=False)], DAY))

def test_phase_one_files_get_no_business_findings():
    from eval import pdfs as OLD
    f = OLD.files("expected")["P01"]
    r = R.read((OLD.DIR / f["file"]).read_bytes())
    assert not r.refer and not {c["code"] for c in r.checks} & {"not_there", "gst_status", "not_read"}

# ------------------------------------------------------------------ the model's reading
@pytest.mark.parametrize("name", list(E.SETS))
def test_on_every_digital_page_the_identity_is_covered_and_no_value_asked_for_is(name):
    for fid, f in SETS[name].items():
        if f["scan"]:
            continue
        pdf = P.open_pdf(data_of(name, fid), f["password"])
        for d in f["documents"]:
            if d["kind"] not in Z.KINDS:
                continue
            pages = [pdf.pages[n - 1] for n in d["pages"]]
            black = Z.private(pages, d["kind"])
            assert black is not None, (fid, d["layout"])
            left = []
            for p in pages:
                q = copy.copy(p)
                q.words = [w for w in p.words if not any(x0 - .5 <= (w.x0 + w.x1) / 2 <= x1 + .5 and t - .5 <= (w.top + w.bottom) / 2 <= b + .5 for x0, t, x1, b in black[p.n])]
                left.append(q)
                seen = " ".join(w.text for w in q.words).upper()
                assert not [s for s in SECRETS if s in seen], (fid, d["layout"])
                assert not re.search(r"(SOCIAL CATEGORY[^:]{0,20}:?|GENDER ?:?) SPECIMEN", seen), (fid, d["layout"])
            assert Z.values(d["kind"], Z.read(d["kind"], left).printed) == Z.values(d["kind"], Z.read(d["kind"], pages).printed), (fid, d["layout"])

def test_a_page_with_no_name_to_cover_is_not_sent():
    words = [w for w in P.open_pdf(one(B.gst(1), "gst_a")).pages[0].words]
    page = copy.copy(P.open_pdf(one(B.gst(1), "gst_a")).pages[0])
    page.words = [w for w in words if w.text not in ("SPECIMEN", "PROPRIETOR", "TRADERS")]
    assert Z.private([page], "gst_certificate") is None

CERT = {"enterprise_type": "MICRO", "classification_year": "2025-26", "major_activity": "Trading", "incorporated_on": "02/04/2014", "commenced_on": "14/04/2014", "registered_on": "11/02/2021"}

def test_the_certificate_reader_agrees_with_the_rules_or_the_difference_is_said():
    data = one(B.udyam(1), "udy_a")
    read = lambda reply: R.read(data, readers={"udyam_certificate": {"model": CertificateModelReader("udyam_certificate", Fake(reply))}}, today=DAY).documents[0]
    assert set(read(CERT).agree.values()) == {"same"}
    d = read(CERT | {"enterprise_type": "Small"})
    assert d.agree["enterprise_type"] == "differ" and R._value(d, "enterprise_type") is None

def test_the_certificate_reader_is_asked_for_no_identity():
    for k, fields in CERTIFICATE_FIELDS.items():
        r = CertificateModelReader(k, Fake({}))
        assert set(r.schema["properties"]) == set(fields) and not [f for f in fields if re.search("name|number|pan|address|social|gender", f)]
        assert "social category" in r.system

def test_a_statement_read_by_the_model_must_add_up_too():
    d = B.books("F04", 1)["profit_and_loss"]
    reply = {f: None for f in Z.FIELDS["profit_and_loss"]} | {"unit": "Rs", "year_ended": "31.03.2026", "previous_year_ended": "31.03.2025", "income": [{"label": "Sales", "amount": "10", "previous": "10"}],
             "expenses": [{"label": "Rent", "amount": "4", "previous": "4"}], "net_profit": "7", "net_profit_previous": "6"}
    r = R.read(one(d, "pl_a"), readers={"profit_and_loss": {"model": FinancialsModelReader("profit_and_loss", Fake(reply))}}, today=DAY)
    assert r.documents[0].agree["net_profit"] == "differ" and r.refer

def test_the_switches_stop_each_reader(monkeypatch):
    data = one(B.udyam(1), "udy_a")
    f = Fake(CERT)
    readers = {"udyam_certificate": {"model": CertificateModelReader("udyam_certificate", f)}}
    monkeypatch.setenv("KILL_SWITCH_CERTIFICATE_READER", "1")
    d = R.read(data, readers=readers, today=DAY).documents[0]
    assert d.reads["model"].error == "switched off" and f.pictures == [] and d.reads["text"].values["enterprise_type"] == "micro"
    monkeypatch.setenv("KILL_SWITCH_BUSINESS_TEXT_READER", "1")
    r = R.read(data, today=DAY)
    assert r.documents[0].reads["text"].error == "switched off" and r.refer

@pytest.mark.parametrize("heading, year", [("As at 31.03.2026", "2026-03-31"), ("March 31, 2026", "2026-03-31"), ("Current Year (31.03.2026)", "2026-03-31"), ("F.Y. 2025-26", "2026-03-31"),
                                           ("As at 31.03.2026 As at 31.03.2025", None), ("A.Y. 2026-27", None), ("2025-27", None), ("Current Year", None)])
def test_a_column_headings_year_is_read_through_the_words_round_it(heading, year):
    assert Z.heading_year(heading) == year

@pytest.mark.parametrize("f, one, two, kept", [("year_ended", "As at 31.03.2026", "31.03.2026", True), ("year_ended", "As at 31.03.2026", "31.03.2025", False), ("year_ended", "unclear", "31.03.2026", False),
                                               ("unit", "(Rupees)", "Rupees", True), ("unit", "Rs. in Lakhs", "Rupees", False), ("drawings", "5,000", "5,001", False),
                                               ("certified_by", "For Example & Associates", "Example & Associates, Chartered Accountants", True)])
def test_two_pages_agree_by_what_they_mean_not_by_how_it_is_printed(f, one, two, kept):
    page = dict.fromkeys(Z.FIELDS["balance_sheet"]) | ({"unit": "Rs"} if f != "unit" else {})
    assert Z.join("balance_sheet", [page | {f: one}, page | {f: two}])[f] == (one if kept else None)

# ------------------------------------------------------------------ several files, through the service
@pytest.fixture(scope="module")
def eight():
    """One borrower's eight documents, each a file of its own."""
    f = SETS["cases"]["K00"]
    return P.split(P.open_pdf(data_of("cases", "K00"), f["password"]), [d["pages"] for d in f["documents"]])

def test_files_read_together_are_compared_as_one(eight):
    r = R.read_together([(b, None) for b in eight], today=DAY)
    assert [d.file for d in r.documents] == list(range(1, 9)) and not r.refer
    assert not [c for c in r.checks if c["ok"] is False] and "name_agrees" in {c["code"] for c in r.checks}

def test_no_page_is_sent_until_every_file_has_opened(eight):
    f = Fake(CERT)
    with pytest.raises(P.Refused, match="file 2"):
        R.read_together([(eight[7], None), (b"zz", None)], {"udyam_certificate": {"model": CertificateModelReader("udyam_certificate", f)}}, today=DAY)
    assert f.pictures == []

def _client(**kw):
    return TestClient(create_app(A.Store(), readers={}, itr_readers={}, statement_readers={}, business_readers={}, **kw))

def _b64(b):
    return base64.b64encode(b).decode()

def test_the_service_reads_files_together_and_answers_with_no_identity(eight):
    r = _client().post("/pdf/read-together", json={"files": [{"data": _b64(b)} for b in eight]})
    assert r.status_code == 200 and r.json()["refer"] is False and len(r.json()["documents"]) == 8
    up = r.text.upper()
    assert not [s for s in SECRETS if s in up] and '"who"' not in r.text

def test_the_service_refuses_without_repeating_the_password(eight):
    c = _client()
    locked = data_of("held_out_4", "M07")
    r = c.post("/pdf/read-together", json={"files": [{"data": _b64(eight[0])}, {"data": _b64(locked), "password": "not-this-one"}]})
    assert r.status_code == 422 and "file 2" in r.json()["detail"] and "not-this-one" not in r.text
    for bad in ({"files": []}, {"files": [{"data": "%%", "password": "not-this-one"}]}, {"files": [{"data": "", "pass": "not-this-one"}]}, {"files": [{"data": _b64(eight[0])}] * 11}):
        r = c.post("/pdf/read-together", json=bad)
        assert r.status_code == 422 and "not-this-one" not in r.text
    assert c.post("/pdf/read-together", content=b"x", headers={"Content-Type": "application/json"}).status_code == 422
    assert c.post("/pdf/read?assume=gst_certificate", content=eight[6]).status_code == 200

def test_the_agent_cannot_read_files_together():
    ag = _client(users={auth.key_hash("k-agent"): {"user": "agent-completeness-v1", "role": "agent"}})
    assert ag.post("/pdf/read-together", json={"files": []}, headers={"X-API-Key": "k-agent"}).status_code == 403

# ------------------------------------------------------------------ the eval
def test_the_results_page_is_current():
    if slip_ocr.command():                             # scans are sorted with Tesseract
        assert E.RESULTS.read_text(encoding="utf-8") == E.page()

def test_the_two_readings_together_settle_nothing_where_they_differ():
    fid, f = next((k, f) for k, f in SETS["held_out_4"].items() if [d["kind"] for d in f["documents"]] == ["gst_certificate", "udyam_certificate"] and not f["scan"])
    _, text = E.score_text("held_out_4")
    good = {"enterprise_type": "Micro", "classification_year": "2025-26", "major_activity": "SERVICES", "incorporated_on": "01/08/2016", "commenced_on": "16/08/2016", "registered_on": "03/09/2020"}
    doc = next(d for d in f["documents"] if d["kind"] == "udyam_certificate")
    rec = lambda p: {"reads": {f["sha256"]: [[{"kind": doc["kind"], "pages": doc["pages"], "printed": [p], "error": None}]]}}
    cell = lambda p, t: E.score_model(rec(p), "held_out_4", t).fields["udyam_certificate"]["enterprise_type"]
    assert cell(good, None)["right"] == cell(good, text)["right"] == 1
    assert cell(good | {"enterprise_type": "Small"}, None)["wrong"] == 1 and cell(good | {"enterprise_type": "Small"}, text) == {"right": 0, "wrong": 0, "blank": 1}
