# ADR-045: RBI does not permit links to its inner pages, so no file here may hold the address of one.
import pathlib, re, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADDRESS = re.compile(r"(?:https?://|www\.)[\w.-]*rbi(?:docs)?\.(?:org|bank)\.in", re.I)

def test_no_file_holds_an_rbi_web_address():
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    bad = []
    for n in filter(None, names):
        p = ROOT / n
        if p.is_file() and p != pathlib.Path(__file__).resolve() and ADDRESS.search(p.read_text(encoding="utf-8", errors="ignore")):
            bad.append(n)
    assert bad == []
