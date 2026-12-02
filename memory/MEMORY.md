# Team memory - index

This folder is the GovCon team's long-term memory. It lives in the project folder, so it survives every session and is the same for every seat.

## Rules
1. **Read at the start of every session** (seat 1 reads all of it; a seat reads what its task touches).
2. **Write at the end of every session** (seat 1 only, after the review panel; seats return proposed memory lines in their handoff, seat 1 decides what is kept).
3. **One fact per line, dated** (`YYYY-MM-DD`, America/Chicago by default), with its source (file, URL or "owner said in chat"). No source = not a memory.
4. **Append, never rewrite history.** A fact that turns out wrong is struck through and the correction is added below it with the date: `~~old~~ -> corrected YYYY-MM-DD: new (source)`.
5. **Never store** passwords, log-in codes, bank or tax identifiers, or anything a supplier or buyer said that is not in writing (mark verbal facts "verbal").
6. Facts already in a deal file or role file are not copied here; link to them.
7. `python -I tests/run_tests.py` (test T11) checks this index: every file listed exists, and no file has a line that looks like a password, SSN, EIN or bank number.

## Files
- [company-profile.md](company-profile.md) - legal name, formation, address, signer, registration status (no tax ID numbers)
- [owner-profile.md](owner-profile.md) - who the owner is, how the owner wants to be spoken to, what the owner does personally, limits
- [decisions-log.md](decisions-log.md) - every go / hold / pass decision and owner approval, with its gate
- [deal-history.md](deal-history.md) - every deal the team touched, its status and outcome
- [supplier-history.md](supplier-history.md) - suppliers contacted or researched, what they quoted, how they behaved
- [lessons-learned.md](lessons-learned.md) - what went wrong or right, and the rule it changed
