# ADR-030: The officer confirms only exceptions

Date: 25 Dec 2026 · Status: **accepted** by Anurag, 26 Dec 2026 ("Accept the two design records"); **built** 26 Dec 2026 ([ADR-034](034-case-manager.md)), off unless the readers run. The direction is
Anurag's (25 Dec 2026: "more autonomy", and "A person still sanctions every loan"); the five conditions are Claude's wording, accepted as written. · Changes ADR-009 decision 1 (phase 4 of the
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
- Built in phase 4 by [ADR-034](034-case-manager.md); [results](../case-flow-eval.md).
- Condition 1: Anurag agreed on 26 Dec 2026 that the pair counts, the fixed rules and the model reading the same figure. A scan has one reading and goes to the officer.
- Condition 4: "close" is 5%, a default Anurag has not yet confirmed (ADR-034 decision 6).
- Basis: RBI's model-risk guidance (final, 3 Dec 2026), para 54 (limits on agents, traceability), para 56 (a person in or
  on the loop, a kill switch) and para 57 (automation bias): the sample in condition 5 is there for the last one.
