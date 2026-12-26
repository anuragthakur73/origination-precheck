# ADR-030: The officer confirms only exceptions

Date: 25 Dec 2026 · Status: **accepted** by Anurag, 26 Dec 2026 ("Accept the two design records"); **not built**. The direction is
Anurag's (25 Dec 2026: "more autonomy", and "A person still sanctions every loan"); the five conditions are Claude's wording, accepted as written. · Changes ADR-009 decision 1 once built (phase 4 of the
multi-agent plan)

## Context
ADR-009 has the officer confirm every field of every document. With several documents a file, most of that work is agreeing
with figures that are right. The time is better spent on the ones that are not.

## Decision
A figure may enter the file without an officer only if **all five** hold:
1. the reader that gave it has met the bar (no wrong figure, at least 95% right per field) on layouts it had never seen;
2. two independent readings agree, such as the PDF's text and the model on the page's picture (ADR-029 decision 7);
3. every total and cross-check that involves it passes;
4. it is not so close to a policy limit that a small error would change the outcome;
5. the file is not in the one-in-ten sample that an officer checks in full.

Anything else goes to the officer, with the reason.

## What does not change
- **A person sanctions every loan**, and a second person reviews every decline.
- Code computes every figure; a model never does.
- The record says "accepted by checks", with the checks, and never an officer's name.
- Each reader and agent keeps its own switch. With any of them off, the officer confirms everything, as today.

## Where it stands
- Accepting this record switches nothing on. Until it is built, everything is confirmed by the officer.
- Condition 1 speaks of the reader that gave the figure. On set 5 neither reader met the bar alone; the two together did (ADR-029 decision 18).
  Whether the pair can meet condition 1, and what a scan with one reading needs, is to be decided before phase 4 builds this.
- Condition 2 is recorded on each document now (`pdf.agree`); nothing acts on it.
- How close is "close" in condition 4 is not decided.
- Basis: RBI's model-risk guidance (final, 3 Dec 2026), para 54 (limits on agents, traceability), para 56 (a person in or
  on the loop, a kill switch) and para 57 (automation bias): the sample in condition 5 is there for the last one.
