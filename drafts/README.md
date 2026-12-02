# drafts/ - supplier-facing and outbound drafts

Every text that may be said or sent to a supplier or a buyer is drafted here first: supplier quote requests (Mode 3), questions to the contracting officer and delay notices (Mode 5).

Rules:
- A draft is never sent until seat 8 records a dated PASS for that exact version AND the owner approves the exact wording and recipient in chat.
- Supplier-facing text never names the buyer, the buyer's street address, the notice id or a government email. ZIP code only.
- `python -I review/leak_check.py` scans every `.md` file in this folder (this README is skipped). Add each real buyer's names to `data/forbidden-in-supplier-drafts.json`.
- `supplier-quote-request-EXAMPLE-0001.md` is a SYNTHETIC example that shows the format (short script, full script, email).
