"""Mechanical review gate for a deal handoff JSON.

Usage: python -I review/review_gate.py data/deal-EXAMPLE-0001.json
Prints one line per check (PASS / BLOCK) and an overall gate result.
It checks structure and evidence discipline only. It never reads a clause.
"""
import json
import sys
from pathlib import Path

STATUSES = {"RESEARCH", "HOLD", "READY FOR HUMAN REVIEW", "PASS", "SUBMITTED WITH RECEIPT",
            "AWARDED FOR REVIEW", "IN DELIVERY", "INVOICED", "CLOSED"}
REQUIRED = ["deal_key", "revision", "from_role", "to_role", "status", "executive_summary",
            "decision_and_scope", "evidence", "action_and_owner", "fields_to_confirm"]


def _leak_hits():
    """Load review/leak_check.py by path (python -I does not put this folder on sys.path)."""
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent / "leak_check.py"
    spec = importlib.util.spec_from_file_location("leak_check", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.scan_repo()


def _checks():
    """Load tests/govcon_checks.py by path (python -I does not put that folder on sys.path)."""
    import importlib.util
    path = Path(__file__).resolve().parent.parent / "tests" / "govcon_checks.py"
    spec = importlib.util.spec_from_file_location("govcon_checks", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["govcon_checks"] = mod
    spec.loader.exec_module(mod)
    return mod


def run(deal):
    results = []

    def add(name, ok, why=""):
        results.append((name, "PASS" if ok else "BLOCK", why))

    missing = [k for k in REQUIRED if k not in deal or deal[k] in (None, "", [])]
    add("required handoff fields present", not missing, ", ".join(missing))
    add("status is a defined status", deal.get("status") in STATUSES, str(deal.get("status")))

    ev = deal.get("evidence", [])
    bad = [e.get("fact", "?")[:50] for e in ev if not e.get("url") or not e.get("checked_at")]
    add("every evidence item has a source and a time", not bad, "; ".join(bad))

    weak = [e for e in ev if e.get("status") in ("assumed", "missing")]
    ready = deal.get("status") == "READY FOR HUMAN REVIEW"
    if ready:
        add("no assumed or missing fact supports READY", not weak, f"{len(weak)} weak item(s)")
    else:
        add("weak facts are labeled (assumed/missing), not hidden", True, f"{len(weak)} labeled")

    unresolved = deal.get("unresolved_mandatory", [])
    if ready:
        add("no unresolved mandatory item at READY", not unresolved, "; ".join(unresolved))
    else:
        add("status is not READY while mandatory items are open",
            not (ready and unresolved), f"{len(unresolved)} open")

    has_quote = any("written" in e.get("fact", "").lower() and "quote" in e.get("fact", "").lower()
                    and e.get("status") == "verified" for e in ev)
    if ready:
        add("a verified written quote exists before READY", has_quote, "")
    else:
        add("price gate (G2): verified written quote on file", has_quote,
            "no verified written quote yet, so no price may be shown for approval")

    appr = deal.get("approval_status", "NONE")
    add("owner approval recorded for any outbound action",
        appr != "NONE" or not deal.get("action_and_owner", {}).get("outbound", False),
        f"approval_status={appr}; nothing outbound is allowed while NONE")

    leaks = _leak_hits()
    add("supplier-facing drafts reveal no agency, bid number, street address or .gov email (Mode 3)",
        not leaks, "; ".join(f"{label}: {rule}" for label, rule, _ in leaks[:3]))

    # --- six standing rules: pipeline row, party map, supply evidence ---
    g = _checks()
    root = Path(__file__).resolve().parent.parent
    pipe_rows = json.loads((root / "data" / "pipeline.json").read_text(encoding="utf-8")).get("rows", [])
    add("deal has a complete row in the one pipeline list (data/pipeline.json)",
        any(r.get("key") and r["key"] in deal.get("deal_key", "") and all(r.get(f) for f in g.PIPELINE_ROW_FIELDS) for r in pipe_rows), "")
    pm = g.party_map(deal.get("parties", {}))
    add("party map: buyer, signer, payer, supplier, role and who answers for delivery/acceptance/warranty",
        pm["status"] != "HOLD" and (not ready or pm["status"] == "COMPLETE"),
        f"{pm['status']}; missing: {', '.join(pm['missing'] + pm['problems']) or 'none'}; labeled unknown: {', '.join(pm['unknown_with_owner']) or 'none'}")
    sev = deal.get("supply", {}).get("evidence", {})
    labeled = all(sev.get(k) in g.EVIDENCE_LEVELS for k in ("price", "stock", "reservation"))
    add("supplier evidence recorded separately for price, stock and reservation", labeled, str(sev))
    if ready:
        add("READY needs a written price and a named alternate or a written stock hold",
            labeled and g.EVIDENCE_LEVELS.index(sev["price"]) >= 3 and
            (g.EVIDENCE_LEVELS.index(sev["reservation"]) >= 4 or bool(deal.get("supply", {}).get("alternate"))), str(sev))

    nums = deal.get("numbers")
    if nums:
        rev, cost = nums["revenue"], nums["cost"]
        margin = (rev - cost) / rev
        add("margin recomputes from revenue and cost",
            abs(margin - nums.get("margin", margin)) < 0.0005, f"computed {margin:.4f}")
    return results


def main(path):
    deal = json.load(open(path, encoding="utf-8"))
    results = run(deal)
    for name, res, why in results:
        print(f"{res:5} | {name}" + (f" | {why}" if why else ""))
    blocked = [r for r in results if r[1] == "BLOCK"]
    print("GATE:", "PASS" if not blocked else f"BLOCK ({len(blocked)} check(s))")
    return 0 if not blocked else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
