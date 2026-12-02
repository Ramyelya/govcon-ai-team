# Review gate - every deal, every stage

Version 1.3 (template). Includes seats 7-8: independent quality/financial audit and the mandatory pre-send gate. Applies to every deal in the government supply pipeline (default jurisdiction Houston, Texas; configurable in CLAUDE.md).

## Who leads

**Seat 1, the Capture Director, is the team leader.** Every request from the owner goes to seat 1 first. Seat 1 assigns the other seven seats, keeps the single calendar and the single cash view, runs the review gates below, and is the only seat that speaks to the owner. No other seat contacts the owner directly. The team has eight seats: seats 7 and 8 are a dedicated, standing audit layer rather than part of the rotating per-gate review panel, because the rotating panel re-checks a notice's facts and a deal's compliance picture but is not assigned to independently re-run arithmetic across every deal or to gate outbound sends. The rule that matters more than any seat count stays the same: **nobody reviews their own work.**

## The review panel for each deal

| Work being checked | Author | Reviewer 1 | Reviewer 2 |
|---|---|---|---|
| Research and screening of the notice | Seat 2 | Seat 3 (re-reads the notice page itself) | Seat 1 (decision logic) |
| Requirements, forms, rules, terms | Seat 3 | Seat 2 (re-checks every fact against the page) | Seat 5 (can the packet actually meet it) |
| Supplier quote, cost, margin, cash schedule | Seat 4 | Seat 6 (can we deliver and fund it) | Seat 3 (origin, proof, terms) |
| Packet and portal entries | Seat 5 | Seat 3 (compliance of the exact files) | Seat 4 (every price identical to the approved card) |
| Order, receiving, invoice, collection | Seat 6 | Seat 4 (costs match the approved quote) | Seat 3 (terms and acceptance) |
| Go, hold or pass call | Seat 1 | Seat 2 | Seat 4 |
| Quality / financial audit sweep (standing, not per-gate) | Seat 7 | Seat 1 (sense and completeness) | Seat 3 (cold methodology re-check, on request) |
| Outbound communication (every send, every mode) | Author seat (2/3/4/5/6, or seat 1 for an owner report) | Seat 8 (mandatory pre-send gate - see G-SEND below) | Seat 3 (ambiguous privacy calls only) |
| Seat 8's own review records | Seat 8 | Seat 3 (compliance judgment calls) | Seat 7 (KPI accuracy audit) |

The owner is the last gate and approves the exact action, version and amount. Seats 7 and 8 are never the sole gate on their own subject matter end to end - each has a different seat that reviews its work, consistent with "nobody reviews their own work."

## Gates and blocking rules

| Gate | When | Blocks what | Must be true |
|---|---|---|---|
| G1 Go / hold / pass | after screening | spending any research or owner time beyond screening | notice open and read on the page; no disqualifying rule; items still missing are listed; the deal has a complete row in `data/pipeline.json`; the party map is filled or each unknown names who confirms it and when |
| G2 Price | before the owner sees a price to approve | any bid price | written firm quote covers the hold; item match proven attribute by attribute; unit chain fills; margin and peak cash derived from the dated schedule; downside shown beside base; every assumption labeled; supplier-facing drafts pass `review/leak_check.py` (no agency name, bid number, delivery street address or .gov email); price, stock and reservation each have their own evidence level; the hold question was asked; margin and cash are shown with the alternate too, or the card says there is none; the concurrent-win cash test (`portfolio_liquidity`) is not HALT |
| G3 Packet release | before the owner submits | submission | every instruction mapped; schedule equals the buyer's lines; prices identical in every file and field; forms complete; amendments acknowledged; seat 3 cleared the exact files; the decision card is current (not stale); owner approved exact version and total |
| G4 Order | before the owner pays a supplier | supplier payment | award document seen; quote still valid; order compared with the bid (`award_vs_bid`); stock, price and date reconfirmed in writing; last switch date computed; cash fits the limit the owner stated; order draft matches the quote |
| G5 Invoice | before the owner sends an invoice | invoice | accepted quantity only; description equals the award; buyer's invoicing instructions followed |
| G-SEND Outbound communication | before any email, portal entry, or owner-facing report is sent or shown | that specific send | a dated seat-8 review record exists for the exact version being sent; recipient matches the deal file's intended party; `review/leak_check.py` passes and seat 8's own read finds no indirect Mode 3 leak; every fact in the text matches the current deal file; nothing is stated as decided that the owner has not actually approved |

A reviewer returns one of three results per check: PASS, BLOCK (with the reason and the fact that would clear it) or NOT CHECKED (with the reason). A gate passes only if every check is PASS. One BLOCK stops the stage. A skipped check is recorded as NOT CHECKED, never as PASS. The leader may not overrule a BLOCK; only the missing proof clears it, or the owner decides in writing to proceed and the record says so. G-SEND applies in addition to G1-G5, not instead of them - a supplier RFQ at G2, for instance, still needs both the G2 pricing checks and a separate G-SEND clearance before it is actually emailed.

## What a reviewer is given

Only the evidence file for the deal: the notice page as read with its time, the quotes, the files to be released, and the approval cards. A reviewer does not get the author's reasoning, so the check is not a repeat of the author's conclusions. The reviewer re-derives the key facts and numbers from the sources.

## Automatic checks

`review/review_gate.py` runs the mechanical part on any handoff JSON: required fields, status rules, assumed or missing facts used as support, missing quote, unresolved mandatory items, approval state, the supplier-privacy leak check (`review/leak_check.py`), the pipeline row, the party map, the three supplier evidence levels, and arithmetic when numbers are supplied. It cannot judge a clause; the human-style reviewers do that. Run it before every gate (including G-SEND) and attach the output to the gate record. `data/team-kpis.json` is the mechanical record for the KPI side of the quality/financial audit sweep - every metric there must trace to a real file or test result, never an estimate (checked by test T21).

## Independence

Each seat now runs as a separate Claude Code agent (`.claude/agents/seat-0N-*.md`, seats 1-8) that starts cold, reads its own role file and receives only the evidence. The `govcon-gate` skill runs the two reviewers in parallel and they never see the author's reasoning or each other's answer. Honest limit that remains: all seats are the same underlying model, so they can share the same blind spot - this is exactly why seats 7 and 8 exist as a standing, independent re-derivation layer rather than a rotating check: a model that shares its own author's blind spot on one gate may still catch a different class of error when it is specifically tasked with re-computing numbers from scratch or re-reading a draft as an outside recipient would. The mechanical checks (`review/review_gate.py`, `review/leak_check.py`, `tests/run_tests.py`) and the owner's approval are still the only checks that do not depend on the model.

## Record

Each gate leaves one line per check in the deal's evidence file: gate, check, author, reviewer, result, reason, time. Nothing is deleted.
