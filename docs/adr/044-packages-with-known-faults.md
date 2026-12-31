# ADR-044: Two packages with known faults and no fix yet

Date: 31 Dec 2026 · Status: **proposed**, for Anurag to accept by merging

## Problem
`filelock` is not installed here. bank-policy-qa has the matching decision in its ADR-029.

`orjson` 3.13.0 and `pillow` 13.0.0 have published security faults. Both are the newest versions, and PyPI lists no fixed version
(checked 31 Dec 2026).

| Package | Fault | What it takes |
|---|---|---|
| `orjson` | CVE-2026-120506, CVE-2026-111186: writing JSON can overrun memory | someone else's nested or long lists passed to `dumps()` |
| `orjson` | CVE-2026-111182: two keys with the same hash are mixed up when reading JSON | someone else's JSON keys passed to `loads()` |
| `orjson` | CVE-2026-111189: reading a buffer that was already released | a released `memoryview` passed to `loads()` |
| `pillow` | CVE-2026-137940: a crafted image can crash `ImageMath` divide or modulo by -1 | a call to `ImageMath` |

## Where they are used
- **`orjson`:** this project's own code never uses it. Three installed packages do.
  - `langgraph` uses it in its SQLite *store*. This project uses only the SQLite *checkpointer*, which does not.
  - `langsmith` uses it only when tracing is on. It is off, and nothing here turns it on.
  - `langgraph_sdk` uses it to talk to a LangGraph server. There is none.
- **`pillow`:** used here to draw synthetic papers and to read uploaded pictures and pages. Neither our code nor anything installed calls `ImageMath`.

A recording of every `orjson` call during the full test run (3,708 passed, 1 skipped) found none, and `ImageMath` was never loaded.

## Decision
1. **Keep both packages.** The faults cannot be reached by an uploaded paper or typed text, and removing them is not possible: LangGraph and ReportLab require them.
2. **`tests/test_packages.py` guards the reasons.** It fails if our code starts to use `orjson` or `ImageMath`, if another installed package
   starts to, if the SQLite store is used, or if tracing is switched on in the Dockerfile or `fly.toml`.
3. **Look for fixed versions at the start of each build stage** and before the live month, and update when they exist.

## Limits
- `pillow` opens files that people upload, so a new fault in its image readers would matter more than this one. Check it first.
- Tracing could still be switched on by a setting on the host. That would also send loan facts to an outside service, so it must stay off.
