# ADR-045: No links to RBI's inner pages

Date: 31 Dec 2026 · Status: **proposed**, for Anurag to accept by merging · Follows bank-policy-qa ADR-030

## Problem
RBI's website terms ask for permission before anyone links to a page other than its home page. The officer's report linked the RBI directions behind each
bank rule, and three documents linked other RBI pages. Anurag asked, and on 31 Dec 2026 told Claude that RBI said no.

## Decision
1. **RBI's directions are named, not linked:** title and paragraph, in the report, the example reports and the documents.
2. **Stored answers from bank-policy-qa** (`eval/`, `banker/`) had such links in their `link` fields and in one line of text. The addresses were replaced
   by the reference that service now gives (`RBI-CB-CREDIT-FAC-2025#para-92`). No word of an answer or a quote was changed.
3. **`tests/test_no_rbi_links.py`** fails if the address of an RBI page comes back.

## Limits
- A reader has to find the paragraph on RBI's site by its title and number.
- Older versions in Git's history still hold the links. The change reaches the running service only when it is deployed.
