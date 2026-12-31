# ADR-044: orjson and pillow have known faults with no fix yet, and are kept because nothing here reaches them.
# These tests fail when that stops being true. Then read the ADR again before changing the lists below.
import pathlib, re, sysconfig

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP = {".venv", "venv", "node_modules", "build", ".git"}
ORJSON = re.compile(r"^\s*(?:import orjson|from orjson)\b", re.M)
MATH = re.compile(r"\bImageMath\b")
KNOWN = {"langgraph", "langgraph_sdk", "langsmith"}

def _ours():
    for p in ROOT.rglob("*.py"):
        if not SKIP & set(p.relative_to(ROOT).parts) and p != pathlib.Path(__file__).resolve():
            yield p, p.read_text(encoding="utf-8", errors="ignore")

def test_our_code_uses_neither():
    bad = [str(p.relative_to(ROOT)) for p, s in _ours() if ORJSON.search(s) or MATH.search(s) or "langgraph.store.sqlite" in s]
    assert bad == []

def test_no_other_installed_package_uses_them():
    lib = pathlib.Path(sysconfig.get_paths()["purelib"])
    orjson, math = set(), set()
    for p in lib.rglob("*.py"):
        top = p.relative_to(lib).parts[0]
        if top in ("orjson", "PIL"):
            continue
        s = p.read_text(encoding="utf-8", errors="ignore")
        if ORJSON.search(s):
            orjson.add(top)
        if MATH.search(s):
            math.add(top)
    assert orjson == KNOWN and math == set()

def test_tracing_is_not_switched_on_in_the_deployment_files():
    for name in ("Dockerfile", "fly.toml"):
        p = ROOT / name
        if p.exists():
            assert not re.search(r"(LANGSMITH|LANGCHAIN)_TRACING", p.read_text(encoding="utf-8")), name
