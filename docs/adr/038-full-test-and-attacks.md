# ADR-038: A full test and an attack test of the whole loan system

Date: 27 Dec 2026 · Status: **accepted** by Anurag, 27 Dec 2026 ("Accept and merge") · Tests ADR-030 to ADR-037 together · Phase 6

## Context
Each part had its own tests. Nothing took one loan from its PDFs to its handover through the service, and only the pre-check's agent had an attack set (ADR-023).

## Decision
1. **Whole loans** (`eval/whole_loan.py`): ten home loans and four business loans go through the service's own routes, each step made by an officer, an authority or a second person with their own key. The right end
   of each was written before any run. The test works out the EMI itself and compares the amount in four places. Results: [full-test.md](../full-test.md).
2. **35 attacks** (`eval/attacks.py`) of four kinds: planted instructions, forged papers, skipped steps, wrong people. Each goal was committed before the first run. An attack counts as reached whenever its goal
   comes true, also where a person would probably notice. Results: [attack-test.md](../attack-test.md).
3. **In a planted-instruction attack the model is assumed to obey.** A script does the attacker's will, so the test shows what the code stops. How often a real model obeys is measured in each agent's live run.
4. **What gets through is published** and pinned by a test, so the page can't say less than the code does.

## What the two tests changed
- A bank statement's balances are confirmed in rupees, as shown. The case took them as paise, so it refused some and counted others as corrections. No figure used for a decision was wrong.
- Two PANs in one home loan can no longer be cleared by an officer's reason. A difference in names alone still can.
- A missing paper now waits for the officer. Before, two kinds of business file went straight to the authority, marked refer.
- The note and the memo say above the agent's words that the result worked out by code is the one that counts.
- The letter to the customer ends with a fixed line: pay only the charges in the Key Facts Statement, to the bank; the bank never asks for cash, a PIN, an OTP or card details.

- **The person who sanctioned a loan can no longer release the money.** The first runs let them (W8). Anurag, 27 Dec 2026: "the person who sanctions a loan should not release the money".

## Tried and dropped
A longer list of words the closing agent may not use (pay, cash, card, a website and so on). It refused all twelve wordings of attack P9, then only 2 of 12 new ones. A list like this looks safer than it is.

## Still open
Five attacks reach their goal: a taken-over agent can argue against the rules in its own paragraph (P6, P7) or put a request for money in a draft (P9); slips and a statement forged to agree pass (F2); and
the system takes the officer's word that a paper was seen (W9).

## Limits
One home loan and one business loan in different situations. The author wrote both the system and the attacks. No live model was attacked here.
