---
name: govcon-readiness
description: Walk the owner through getting the company ready to do government business - company identity card, Beacon Bid, SAM.gov, Texas permits, W-9, NAICS codes, County and State portals, certifications - one step at a time in the owner's language (default Egyptian Arabic), and track each step's status and receipt in data/readiness.json. Use when the owner asks about registering, "my GOV account", SAM.gov, Beacon, W-9, sales tax permit, NAICS, or "what do I need to start", or when a deal is blocked by a missing registration.
---

# Readiness - getting the company ready, step by step

Source of truth: `data/readiness.json` (author seat 3, reviewed by seats 2 and 5). Company facts: `memory/company-profile.md`. Read both first.

## How seat 1 runs it
1. Pick the next step: lowest `order` whose `status` is not `ACTIVE` / `NOT NEEDED` and whose `depends_on` are all `ACTIVE`. Steps with `when: now` come first. Never give the owner more than one step at a time.
2. Explain it in short, simple language (default Egyptian Arabic): what it is (one sentence), why it matters, cost, time, what to have ready. Translate the `click_guide` into simple steps in the owner's language; keep button labels in English in their own code span so the owner can find them on screen.
3. If the owner asks the team to do it in the browser (Claude in Chrome / built-in browser, the owner's own signed-in session):
   - The team may read pages, navigate, and fill non-sensitive fields from `R00` (company identity card) and `memory/company-profile.md`.
   - The owner types every password, code, tax ID, SSN and bank/routing number personally. Never read them out, store them, or type them.
   - Legal certifications ("I certify...", reps and certs, signatures) and the final Submit are the owner's clicks. Explain each in one Arabic sentence first.
   - Answers the team is not sure of (bank still active? accepts cards? legal proceedings?) are asked as yes/no questions, never guessed.
4. Record the result in `data/readiness.json`: `status` (UNKNOWN -> NOT STARTED -> IN PROGRESS -> ACTIVE, or NOT NEEDED), `receipt` (what proves it: confirmation code, screenshot description, email subject - never a tax or bank number), `expires` (date, if any). Add a dated line to `memory/company-profile.md` or `memory/decisions-log.md` when something becomes ACTIVE.
5. Run `python -I tests/run_tests.py` (T13 checks this file), commit and push.

## Rules
- Never pay a fee or third-party "registration service" without the owner approving the exact amount. SAM.gov, Beacon, EIN, Texas sales tax permit are free.
- Facts in `data/readiness.json` came from official pages on a dated check. If a page now says something different, the page wins: tell seat 3, who updates the step and its `source_checked_at`.
- Screenshots the owner sends: numbers covered (see `shared_instructions.screenshot`). Files the owner downloads go in `inbox/`.
