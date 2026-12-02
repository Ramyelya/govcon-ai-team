---
name: govcon-gate
description: Run the independent review panel on a GovCon deal at a gate (G1 go/hold/pass, G2 price, G3 packet release, G4 order, G5 invoice, or G-SEND before any outbound item). Two seats other than the author review in parallel as separate agents that get only the evidence, each scores the deal and returns PASS / BLOCK / NOT CHECKED per check; seat 1 merges and records. Use whenever a deal reaches a gate, when the owner asks "is this deal good", before showing the owner any price, packet, order or invoice, or before any email, portal entry or owner-facing report is sent.
---

# Review panel - how seat 1 runs a gate

Rules come from `review/REVIEW-GATE.md`. This skill is the procedure.

## 1. Pick the gate and the panel

| Gate | Work checked | Author | Reviewer A | Reviewer B |
|---|---|---|---|---|
| G1 | Notice screening, Mode 1 analysis | seat 2 | `seat-03-compliance` (re-reads the notice page itself) | `seat-01-capture-director` (decision logic, Mode 2 score) |
| G1 | Go / hold / pass call | seat 1 | `seat-02-market-intel` | `seat-04-sourcing-pricing` |
| G1/G3 | Requirements, forms, terms | seat 3 | `seat-02-market-intel` | `seat-05-proposal-quality` |
| G2 | Quote, cost, margin, cash, RFQ drafts | seat 4 | `seat-06-fulfillment-collections` | `seat-03-compliance` |
| G3 | Packet and portal entries | seat 5 | `seat-03-compliance` | `seat-04-sourcing-pricing` |
| G4/G5 | Order, receiving, invoice, collection | seat 6 | `seat-04-sourcing-pricing` | `seat-03-compliance` |
| G-SEND | Any outbound email, portal entry or owner-facing report, before it is sent or shown | the drafting seat (or seat 1, for an owner report) | `seat-08-communications-compliance` (mandatory - the one reviewer this gate requires) | `seat-03-compliance` (only if seat 8's privacy call is ambiguous) |
| Standing | Quality/financial audit sweep, KPI renewal (not tied to one deal's gate) | all seats' numbers and sourcing | `seat-07-quality-controller` | `seat-01-capture-director` (sense-check), `seat-03-compliance` on request for methodology |

Never give a reviewer work it authored. If the main session wrote it, the main session counts as that seat. G-SEND is unlike G1-G5: it is a single-reviewer mandatory gate (seat 8), not a two-reviewer panel, because it runs on every single outbound item rather than once per deal stage - a two-reviewer requirement on every email would make the gate too slow to use. Seat 3 only joins when seat 8 itself flags a privacy call as ambiguous (roles/08 section 31).

## 2. Run the mechanical checks first
`python -I tests/run_tests.py`, `python -I review/review_gate.py data/<deal>.json`, `python -I review/leak_check.py`. Attach the output to both reviewer prompts. For G-SEND, `review/leak_check.py` is mandatory and its result is attached to seat 8's prompt; seat 8 still reads the draft itself for anything the pattern-match would miss.

Checks in REVIEW-GATE v1.2: G1 pipeline row and party map; G2 three evidence levels, hold question, alternate numbers, concurrent-win cash; G3 decision card current; G4 order compared with the bid, reconfirmation, last switch date.

Checks in REVIEW-GATE v1.3: G-SEND - no email, portal entry, or owner report moves to the owner for approval without a dated seat-8 PASS for the exact version. Standing - `data/team-kpis.json` is reviewed by seat 7 at least monthly or after any gate that touches real numbers, with RETAIN / IMPROVE / REPLACE recorded per seat per metric.

## 3. Brief the two reviewers (one message, two Agent calls, in parallel)
Each prompt contains **only**:
- the gate and the checklist row for it from `review/REVIEW-GATE.md` ("Must be true")
- paths to the evidence: the deal JSON, the notice URL, quotes, files to be released, the deal sheet, the mechanical-check output
- today's date and time in America/Chicago and the deal deadlines
- the instruction: "You are a reviewer. Re-derive the facts and numbers from the sources yourself. Do not read `analysis/` or any author memo for conclusions; you may open them only to name what you are checking. Return the format below."

Do **not** paste the author's reasoning, the expected answer, or seat 1's opinion.

### Required reviewer return format
```
GATE: G<n>   DEAL: <deal key>   REVIEWER: seat <n>
CHECKS
<PASS|BLOCK|NOT CHECKED> | <check> | <reason; for BLOCK, the fact that would clear it>
...
DEAL SCORE (Mode 2, re-derived independently)
Eligibility and set-aside fit      __/25 | why
Supply chain and fulfillment       __/25 | why
Profit margin and cash flow fit    __/20 | why
Competition level                  __/15 | why
Risk profile                       __/15 | why
TOTAL __/100 -> strong bid (80-100) | conditional (60-79) | no-bid (<60)
GATE RESULT: PASS | BLOCK
ONE NEXT ACTION FOR THE OWNER: <one line>
PROPOSED MEMORY LINES: <dated lines for memory/, or none>
Outbound actions: none
```

## 4. Merge (seat 1)
- Gate passes only if **every** check from **both** reviewers is PASS. One BLOCK stops the stage. NOT CHECKED is not PASS.
- Scores: report both reviewers' totals and the spread. If they differ by more than 10 points, list the criteria that differ and the evidence each used; do not average away a disagreement. The gate result overrides any score.
- Seat 1 may not overrule a BLOCK. Only the missing proof, or the owner's written decision recorded in `memory/decisions-log.md`, clears it.

## 5. Record
- Append one line per check to `review/gate-log.md`: `date | deal | gate | check | author seat | reviewer seat | result | reason`.
- Append the gate decision and both scores to `memory/decisions-log.md`; keep the reviewers' proposed memory lines that have a source.
- Brief the owner (short, simple language; default Egyptian Arabic, set in CLAUDE.md): result, both scores, the one next action.
