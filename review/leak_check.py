"""Mode 3 rule check: anything said or sent to a supplier must not identify the end buyer.

Usage: python -I review/leak_check.py
Scans every .md file in drafts/ (README.md is skipped) and, if dashboard/index.html exists, its supplier-script
section (between the markers SUPPLIER-SCRIPTS-START and SUPPLIER-SCRIPTS-END) against data/forbidden-in-supplier-drafts.json.
Exit code 0 = no hits and every source was found. A missing source counts as a failure, never as a pass
(no draft file at all, or a dashboard that exists without the markers).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = json.loads((ROOT / "data" / "forbidden-in-supplier-drafts.json").read_text(encoding="utf-8"))


def scan_text(text):
    """Return [(rule, matched_text)] for every forbidden identifier found in text."""
    hits = []
    low = text.lower()
    for lit in RULES["literals"]:
        if lit.lower() in low:
            hits.append((f"literal: {lit}", lit))
    for rx in RULES["regexes"]:
        for m in re.finditer(rx, text, flags=re.IGNORECASE):
            hits.append((f"pattern: {rx}", m.group(0)))
    return hits


def sources():
    """Return [(label, text)] of everything that can be said or sent to a supplier."""
    out = []
    for p in sorted((ROOT / "drafts").glob("*.md")):
        if p.name.lower() == "readme.md":
            continue
        out.append((f"drafts/{p.name}", p.read_text(encoding="utf-8")))
    dash = ROOT / "dashboard" / "index.html"
    if not dash.exists():
        return out
    page = dash.read_text(encoding="utf-8")
    m = re.search(r"<!-- SUPPLIER-SCRIPTS-START -->(.*?)<!-- SUPPLIER-SCRIPTS-END -->", page, flags=re.S)
    if m:
        out.append(("dashboard/index.html (supplier scripts)", m.group(1)))
    return out


def scan_repo():
    """Return [(label, rule, matched)] over all sources."""
    results = []
    srcs = sources()
    labels = [s[0] for s in srcs]
    if not any(label.startswith("drafts/") for label in labels):
        results.append(("drafts/", "missing: no supplier draft file found", ""))
    if (ROOT / "dashboard" / "index.html").exists() and not any(label.startswith("dashboard/") for label in labels):
        results.append(("dashboard/index.html", "missing: supplier-script markers not found", ""))
    for label, text in srcs:
        for rule, matched in scan_text(text):
            results.append((label, rule, matched))
    return results


def main():
    srcs = sources()
    for label, _ in srcs:
        print("checked:", label)
    hits = scan_repo()
    for label, rule, matched in hits:
        print(f"BLOCK | {label} | {rule} | {matched}")
    print("LEAK CHECK:", "PASS" if not hits else f"BLOCK ({len(hits)} hit(s))")
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
