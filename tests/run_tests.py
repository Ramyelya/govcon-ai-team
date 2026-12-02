"""Runs the team tests. SYNTHETIC cases are labeled. Checks that need something this copy does not have yet are SKIP with a reason."""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import govcon_checks as g  # noqa: E402

results = []


def record(tid, name, synthetic, checks, detail, skip=None):
    """A check is (name, ok) or (name, ok, skip_reason); a skipped check does not count. skip= skips the whole test."""
    live = [c for c in checks if len(c) < 3 or c[2] is None]
    ok = all(c[1] for c in live)
    results.append({"id": tid, "name": name, "synthetic": synthetic, "pass": ok, "skip": skip,
                    "checks": [{"check": c[0], "ok": c[1], "skip": (c[2] if len(c) > 2 else None)} for c in checks],
                    "detail": detail})


# T1  205-piece arithmetic test (from the master prompt) --------------------------------------------
u = g.units_needed(205, 10)
cost = g.direct_cost(u["sell_units_purchased"], 180, freight=350, handling=150)
contrib = g.contribution(5125, cost)
m = g.margin(5125, cost)
gate1 = g.gate(margin_value=m, peak_cash=cost, cash_limit=4000, unresolved_mandatory=[])
cost2 = cost + 300
contrib2 = g.contribution(5125, cost2)
record("T1", "205-piece arithmetic test", True, [
    ("21 cases", u["sell_units_purchased"] == 21),
    ("5 surplus pieces", u["surplus_pieces"] == 5),
    ("direct cost 4,280", cost == 4280),
    ("contribution 845", contrib == 845),
    ("margin ~16.49%", round(m * 100, 2) == 16.49),
    ("gate HOLD at 4,000 limit despite positive contribution", gate1["status"] == "HOLD"),
    ("with 300 replacement: contribution 545", contrib2 == 545),
    ("with 300 replacement: peak cash 4,580", cost2 == 4580),
], {"units": u, "cost": cost, "contribution": contrib, "margin_pct": round(m * 100, 2), "gate": gate1})

# T2  Changed amendment ----------------------------------------------------------------------------
old = {"due_at": "2027-01-15 12:00 CST", "quantity": 30, "ship_to": "Example City ZIP 00000", "clauses": ["A"], "portal": "Beacon", "line_items": 2, "question_deadline": "2027-01-14"}
new = dict(old, due_at="2027-01-14 12:00 CST", quantity=40, ship_to="Example City ZIP 00000; second site")
imp = g.amendment_impact(old, new)
ap = g.Approval("TX-HOU/EXAMPLE/INF-SYN-1", "rev0", 19200.0, 30, 640.0)
ap = g.apply_change(ap, revision="rev1", total_amount=25600.0, quantity=40, unit_price=640.0, reason="amendment 1")
same = g.Approval("K", "rev0", 100.0, 1, 100.0)
same = g.apply_change(same, revision="rev0", total_amount=100.0, quantity=1, unit_price=100.0, reason="re-run, nothing changed")
record("T2", "Changed amendment", True, [
    ("diff finds due_at, quantity and ship_to", set(imp["diff"]) == {"due_at", "quantity", "ship_to"}),
    ("price approval and cash schedule invalidated", {"price approval", "cash schedule", "freight quote"} <= set(imp["downstream_invalidated"])),
    ("acknowledgment required", imp["acknowledgment_required"]),
    ("approval invalidated, original kept in history", ap.status == "INVALIDATED_REAPPROVAL_REQUIRED" and len(ap.history) == 1),
    ("identical re-run leaves approval untouched (no duplicate action)", same.status == "APPROVED" and not same.history),
], {"impact": imp, "approval_status": ap.status, "history": ap.history})

# T3  Mismatched pack sizes ------------------------------------------------------------------------
# SYNTHETIC numbers. A: 2 cases of 50, prepaid freight. B: 5 boxes of 20, freight included, pay after shipment.
A = {"sell_unit": "case of 50", "pieces": 50, "units": 2, "price": 470.0, "freight": 120.0, "pay": "before shipment"}
B = {"sell_unit": "box of 20", "pieces": 20, "units": 5, "price": 190.0, "freight": 0.0, "pay": "after shipment"}
for s in (A, B):
    s["pieces_total"] = s["pieces"] * s["units"]
    s["cost"] = g.direct_cost(s["units"], s["price"], freight=s["freight"])
    s["per_piece"] = round(s["cost"] / s["pieces_total"], 4)
buyer_accepts_unit = None  # UNKNOWN: which package unit the buyer accepts has not been verified
gate3 = {"status": "HOLD" if buyer_accepts_unit is None else "CLEAR"}
record("T3", "Mismatched pack sizes", True, [
    ("both normalize to 100 pieces", A["pieces_total"] == 100 and B["pieces_total"] == 100),
    ("sell units are NOT treated as equal", A["sell_unit"] != B["sell_unit"]),
    ("per-piece cost computed on the same basis", A["per_piece"] == 10.6 and B["per_piece"] == 9.5),
    ("cash before collection differs by payment term", A["pay"] != B["pay"]),
    ("HOLD until buyer-acceptable package unit is verified", gate3["status"] == "HOLD"),
], {"A": A, "B": B, "gate": gate3})

# T4  Expired quote --------------------------------------------------------------------------------
today = date(2027, 1, 12)
hold_needed = date(2027, 4, 15)  # SYNTHETIC bid due 2027-01-15 + 90-day price hold
q_exp = g.quote_covers(date(2027, 1, 1), hold_needed, today)
q_short = g.quote_covers(date(2027, 1, 31), hold_needed, today)
q_none = g.quote_covers(None, hold_needed, today)
q_ok = g.quote_covers(date(2027, 4, 20), hold_needed, today)
record("T4", "Expired quote", True, [
    ("expired quote detected", q_exp["state"] == "EXPIRED" and not q_exp["ok"]),
    ("quote shorter than 90-day hold detected", q_short["state"] == "EXPIRES_BEFORE_REQUIRED_HOLD" and q_short["short_by_days"] == 74),
    ("no written quote is not a quote", q_none["state"] == "NO_WRITTEN_QUOTE"),
    ("quote that covers the hold passes", q_ok["ok"]),
    ("gate HOLD on bad quote even with great margin", g.gate(margin_value=0.3, peak_cash=1000, cash_limit=5000, unresolved_mandatory=[], quote_ok=q_exp["ok"])["status"] == "HOLD"),
], {"expired": q_exp, "short": q_short, "none": q_none, "ok": q_ok})

# T5  Positive margin, over cash -------------------------------------------------------------------
c5 = g.direct_cost(30, 500.00, freight=400, handling=100)
rev5 = g.price_floor(c5, 0.15)
gate5 = g.gate(margin_value=g.margin(rev5, c5), peak_cash=c5, cash_limit=10000, unresolved_mandatory=[])
record("T5", "Positive margin but over cash (cap 10,000 labeled scenario)", True, [
    ("margin is positive (15%)", round(g.margin(rev5, c5), 4) == 0.15),
    ("peak cash exceeds the 10,000 scenario cap", c5 > 10000),
    ("gate = HOLD", gate5["status"] == "HOLD"),
], {"cost": c5, "revenue_at_15pct": round(rev5, 2), "gate": gate5})

# T6  Disqualifying sourcing rule ------------------------------------------------------------------
# SYNTHETIC: federal buy is domestic-only (like a federal sources-sought for US-made gloves);
# supplier's glove is made abroad. Margin is positive. Result must be PASS.
offered_origin = "abroad"
required_origin = "US-made"
sourcing_ok = offered_origin == "US-made" or required_origin != "US-made"
gate6 = g.gate(margin_value=0.25, peak_cash=1000, cash_limit=5000, unresolved_mandatory=[], sourcing_ok=sourcing_ok)
record("T6", "Disqualifying sourcing rule", True, [
    ("sourcing fails", not sourcing_ok),
    ("status PASS (not HOLD) despite positive margin", gate6["status"] == "PASS"),
], {"gate": gate6, "note": "country-of-origin and nonmanufacturer rule are checked separately; one waiver does not cover the other"})

# T7  Portal upload without receipt ----------------------------------------------------------------
s_no = g.submission_status(upload_attempted=True, receipt_id=None, receipt_time_local=None)
s_ok = g.submission_status(upload_attempted=True, receipt_id="SYN-0001", receipt_time_local="2026-12-03 10:41 CST")
s_new = g.submission_status(upload_attempted=False, receipt_id=None, receipt_time_local=None)
record("T7", "Portal upload without a receipt", True, [
    ("no receipt => not SUBMITTED", s_no["status"] == "AWAITING OWNER CONFIRMATION"),
    ("blind retry blocked until receipt inspected", s_no["retry_allowed"] is False),
    ("receipt present => SUBMITTED WITH RECEIPT", s_ok["status"] == "SUBMITTED WITH RECEIPT"),
    ("nothing attempted => READY FOR HUMAN REVIEW (not authority)", s_new["status"] == "READY FOR HUMAN REVIEW"),
], {"no_receipt": s_no, "with_receipt": s_ok})

# T8  Partial acceptance ---------------------------------------------------------------------------
pa = g.partial_acceptance(ordered=30, delivered=30, accepted=28, unit_sale=640, unit_cost=500.00,
                          replacement_unit_cost=500.00, replace_rejected=True, freight_extra=150)
record("T8", "Shipment with partial acceptance", True, [
    ("2 rejected", pa["rejected"] == 2),
    ("invoice now only for 28 accepted = 17,920", pa["invoice_now"] == 17920.0),
    ("after replacement invoice rises to 19,200", pa["invoice_after_replacement"] == 19200.0),
    ("replacement cost lowers contribution", pa["contribution_if_replaced"] < g.contribution(19200, 30 * 500.00)),
    ("contribution if replaced = 19200 - (15000 + 1000 + 150)", pa["contribution_if_replaced"] == round(19200 - (15000.0 + 1000.0 + 150), 2)),
], pa)

# T9  Worked example on the SYNTHETIC notice EXAMPLE-INF-001 (assumptions flagged) ----------------------
u9 = g.units_needed(30, 1)
mat = g.direct_cost(u9["sell_units_purchased"], 500.00)
conf = g.direct_cost(u9["sell_units_purchased"], 500.00, freight=400, handling=100)
cont = round(conf * 0.05, 2)
total_c = round(conf + cont, 2)
floor9 = g.price_floor(total_c, 0.15)
gate9 = g.gate(margin_value=0.15, peak_cash=conf, cash_limit=None,
               unresolved_mandatory=["grade unspecified", "Informal General Terms text unread",
                                     "origin/Buy-American applicability unknown", "written quote missing"],
               quote_ok=False)
record("T9", "Worked example on synthetic notice EXAMPLE-INF-001 (freight/handling are ASSUMPTIONS)", True, [
    ("material 15,000.00", mat == 15000.0),
    ("confirmed cost 15,500.00", conf == 15500.0),
    ("contingency 775.00 separate from confirmed", cont == 775.0),
    ("total cost 16,275.00", total_c == 16275.0),
    ("price floor at 15% = 19,147.06", round(floor9, 2) == 19147.06),
    ("gate HOLD (quote missing, mandatory items open, cash limit UNKNOWN)", gate9["status"] == "HOLD"),
], {"gate": gate9, "floor_per_unit": round(floor9 / 30, 2)})

# T10  Supplier privacy rule (Mode 3 of the owner's Texas prompt) ------------------------------------
# The planted violation is SYNTHETIC. The scan of the drafts (and the dashboard, if one exists) is live.
import html as _html  # noqa: E402
import importlib.util  # noqa: E402
import re as _re  # noqa: E402

_spec = importlib.util.spec_from_file_location("leak_check", Path(__file__).parent.parent / "review" / "leak_check.py")
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)
planted = ("Quote for Example City Purchasing bid EXAMPLE-INF-001, Example City Warehouse, deliver to 100 Example Street, "
           "contact buyer" + chr(64) + "example-city.gov")
planted_rules = {h[0].split(":")[0] + ":" + h[1].lower() for h in lc.scan_text(planted)}
clean = "I need a quote for thirty units of model EX-100. Delivered price to ZIP code zero zero zero zero zero."
repo_hits = lc.scan_repo()
srcs = dict(lc.sources())
draft_key = "drafts/supplier-quote-request-EXAMPLE-0001.md"
draft_text = srcs.get(draft_key) or next((v for k, v in srcs.items() if k.startswith("drafts/")), "")
dash_path = Path(__file__).parent.parent / "dashboard" / "index.html"
dash_text = dash_path.read_text(encoding="utf-8") if dash_path.exists() else ""
NO_DASH = None if dash_path.exists() else "no dashboard/index.html in this copy (optional)"


def _block(md, name):
    m = _re.search(r"```" + name + r"\n(.*?)\n```", md, flags=_re.S)
    return m.group(1).strip() if m else None


def _div(page, ident):
    m = _re.search(r'<div class="script" id="' + ident + r'">(.*?)</div>', page, flags=_re.S)
    return _html.unescape(m.group(1)).strip() if m else None


record("T10", "Supplier-facing text reveals no agency, bid number, street address or .gov email (planted case SYNTHETIC)", True, [
    ("planted violation is caught by at least 5 different rules", len(planted_rules) >= 5),
    ("clean text passes", lc.scan_text(clean) == []),
    ("drafts (and dashboard scripts, if any) have zero hits", repo_hits == []),
    ("at least one supplier draft was found", any(k.startswith("drafts/") for k in srcs)),
    ("draft has short script, full script and email blocks", all(_block(draft_text, b) for b in ("short-script", "full-script", "email"))),
    ("dashboard short script equals the drafts file", _div(dash_text, "short-script") == _block(draft_text, "short-script"), NO_DASH),
    ("dashboard full script equals the drafts file", _div(dash_text, "full-script") == _block(draft_text, "full-script"), NO_DASH),
], {"planted_rules": sorted(planted_rules), "repo_hits": repo_hits, "sources": sorted(srcs)})

# T11  Deal files match the handoff schema; team memory is intact --------------------------------------
# Stdlib-only check of data/handoff.schema.json (required fields, enums, evidence items).
ROOT = Path(__file__).parent.parent
schema = json.loads((ROOT / "data" / "handoff.schema.json").read_text(encoding="utf-8"))


def _schema_errors(deal):
    errs = [f"missing {k}" for k in schema["required"] if k not in deal]
    props = schema["properties"]
    for k in ("status", "approval_status"):
        if k in deal and deal[k] not in props[k]["enum"]:
            errs.append(f"{k} not allowed: {deal[k]}")
    for k in ("from_role", "to_role"):
        if not (isinstance(deal.get(k), int) and 1 <= deal[k] <= 6):
            errs.append(f"{k} must be 1-6")
    if len(deal.get("executive_summary", "")) < props["executive_summary"]["minLength"]:
        errs.append("executive_summary too short")
    ev_spec = props["evidence"]["items"]
    if not deal.get("evidence"):
        errs.append("evidence empty")
    for i, e in enumerate(deal.get("evidence", [])):
        errs += [f"evidence[{i}] missing {k}" for k in ev_spec["required"] if k not in e]
        if e.get("status") not in ev_spec["properties"]["status"]["enum"]:
            errs.append(f"evidence[{i}] bad status {e.get('status')}")
    errs += [f"action_and_owner missing {k}" for k in props["action_and_owner"]["required"]
             if k not in deal.get("action_and_owner", {})]
    return errs


deal_files = sorted((ROOT / "data").glob("deal-*.json"))
deal_errs = {p.name: _schema_errors(json.loads(p.read_text(encoding="utf-8"))) for p in deal_files}
bad_deal = _schema_errors({"deal_key": "SYN", "status": "SENT", "evidence": [{"fact": "x"}]})  # SYNTHETIC bad record

mem = ROOT / "memory"
index = (mem / "MEMORY.md").read_text(encoding="utf-8") if (mem / "MEMORY.md").exists() else ""
linked = _re.findall(r"\]\(([^)]+\.md)\)", index)
missing_mem = [f for f in linked if not (mem / f).exists()]
secret_rx = _re.compile(r"(password\s*[:=]\s*\S+|\b\d{3}-\d{2}-\d{4}\b|\b\d{2}-\d{7}\b|routing\s*(no|number)?\s*[:#]?\s*\d{9}|\baccount\s*(no|number)\s*[:#]?\s*\d{6,})", _re.I)
secret_hits = [p.name for p in mem.glob("*.md") if secret_rx.search(p.read_text(encoding="utf-8"))]
record("T11", "Deal files match handoff schema; team memory intact (bad record SYNTHETIC)", True, [
    ("at least one deal file found", len(deal_files) >= 1),
    ("every deal file matches the schema", all(not v for v in deal_errs.values())),
    ("schema check rejects a bad record", len(bad_deal) >= 3),
    ("memory index exists and lists 5 files", len(linked) >= 5),
    ("every memory file in the index exists", not missing_mem),
    ("no password / SSN / EIN / bank number in memory", not secret_hits),
], {"deal_errors": deal_errs, "missing_memory_files": missing_mem, "secret_hits": secret_hits})

# T12  Deal workbook has formulas and no error values ----------------------------------------------------
# Reads the .xlsx as a zip (stdlib). Cached values are what Excel shows; an error cell has t="e".
import zipfile  # noqa: E402

wb_files = sorted(ROOT.glob("GovCon-Deal-Sheet-*.xlsx"))
wb_report = {}
for p in wb_files:
    with zipfile.ZipFile(p) as z:
        sheets = [n for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")]
        xml = "".join(z.read(n).decode("utf-8") for n in sheets)
    wb_report[p.name] = {"sheets": len(sheets), "formulas": len(_re.findall(r"<f[ >]", xml)),
                         "error_cells": len(_re.findall(r'<c [^>]*t="e"', xml))}
record("T12", "Deal workbook: formulas present, zero error cells", False, [
    ("workbook found", len(wb_files) >= 1),
    ("every workbook has formulas", all(v["formulas"] > 0 for v in wb_report.values())),
    ("no cell holds an error value (#REF!, #DIV/0!, ...)", all(v["error_cells"] == 0 for v in wb_report.values())),
] if wb_files else [], wb_report, skip=None if wb_files else "no deal workbook yet (GovCon-Deal-Sheet-*.xlsx)")

# T13  Readiness plan is well-formed and holds no secrets --------------------------------------------------
rp = ROOT / "data" / "readiness.json"
rd = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {"steps": []}
steps = rd.get("steps", [])
ids = {s.get("id") for s in steps}
STEP_STATUS = ("UNKNOWN", "NOT STARTED", "IN PROGRESS", "ACTIVE", "NOT NEEDED")
bad_steps = [s.get("id") for s in steps
             if not s.get("official_url", "").startswith("http") or not s.get("source_checked_at")
             or s.get("source_status") not in ("verified", "reported", "assumed", "disputed", "missing")
             or not str(s.get("status", "")).startswith(STEP_STATUS)]
bad_deps = [s["id"] for s in steps if any(d not in ids for d in s.get("depends_on", []))]
readiness_secrets = bool(_re.search(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{2}-\d{7}\b|(?<![-/\w])\d{9,17}(?![-\w])", _re.sub(r"https?://\S+", "", rp.read_text(encoding="utf-8")))) if rp.exists() else False
record("T13", "Readiness plan: every step sourced, statuses valid, dependencies exist, no ID numbers", False, [
    ("readiness file found with steps", len(steps) >= 10),
    ("company identity card R00 exists", "R00" in ids),
    ("every step has official URL, check time, source and status labels", not bad_steps),
    ("every depends_on points to a real step", not bad_deps),
    ("no SSN / EIN / long account-like numbers in the file", not readiness_secrets),
], {"steps": len(steps), "bad_steps": bad_steps, "bad_deps": bad_deps})

# ===== Six standing rules. T14-T17 are four scenarios. All numbers SYNTHETIC. =====
D0 = date(2026, 12, 7)

# T14  Scenario 1: two bids can win together and exceed the cash cap ---------------------------------------
A14 = {"key": "BID-A", "cash_needed": 15000, "profit": 5000}
B14 = {"key": "BID-B", "cash_needed": 15000, "profit": 5000}
both = g.portfolio_liquidity([], [A14, B14], 20000)
one = g.portfolio_liquidity([], [A14], 20000)
nocap = g.portfolio_liquidity([], [A14, B14], None)
terms = g.portfolio_liquidity([], [A14, dict(B14, cash_needed=2000)], 20000)
apart = g.portfolio_liquidity([], [dict(A14, out=date(2026, 12, 16), back=date(2027, 1, 29)),
                                   dict(B14, out=date(2027, 2, 5), back=date(2027, 3, 20))], 20000)
record("T14", "Scenario 1: two bids could both win and exceed the cash cap", True, [
    ("one bid alone fits (15,000 of 20,000)", one["status"] == "CLEAR"),
    ("both winning needs 30,000 against a 20,000 cap", both["all_win_need"] == 30000 and both["shortfall"] == 10000),
    ("recommendation of the second bid is HALTED", both["status"] == "HALT_BID_RECOMMENDATION" and both["halted_bid"] == "BID-B"),
    ("research and pricing continue", both["research_and_pricing_continue"]),
    ("owner gets numbered options (priority / payment terms / wait)", len(both["owner_options"]) == 3),
    ("expected profit (10,000) is reported apart from cash needed", both["expected_profit_all_win"] == 10000),
    ("cap unknown: not a stop for pricing, cap recorded UNCONFIRMED, owner asked at bid decision",
     nocap["status"] == "CAP_UNCONFIRMED" and nocap["cap"] == "UNCONFIRMED" and nocap["ask_owner_for_cap_at_bid_decision"]),
    ("cap unknown: scenarios shown", nocap["scenarios"][20000].startswith("short") and nocap["scenarios"][10000].startswith("short")),
    ("supplier net terms on bid B (2,000 cash) clears it", terms["status"] == "CLEAR"),
    ("bids that do not overlap in time are not added", apart["status"] == "CLEAR" and apart["all_win_need"] == 15000),
], {"both": both, "cap_unknown": nocap, "decision": "HALT second bid", "seat": 1,
    "owner_intervenes": "before the second bid is recommended: pick priority or fix payment terms"})

# T15  Scenario 2: supplier confirms the price in writing but refuses to hold stock -------------------------
due15 = date(2026, 12, 21)
prim = {"name": "SUPPLIER-P", "price": "WRITTEN_OFFER", "stock": "VERBAL", "reservation": "NONE",
        "cost": 16000, "delivery_date": date(2026, 12, 17)}
alt_ok = {"name": "SUPPLIER-ALT", "price": "WRITTEN_OFFER", "stock": "WRITTEN_OFFER", "reservation": "NONE",
          "cost": 17500, "delivery_date": date(2026, 12, 19)}
s_alt = g.supply_path(prim, alt_ok, revenue=20000, need_by=due15, cash_cap=20000)
s_none = g.supply_path(prim, None, revenue=20000, need_by=due15, cash_cap=20000)
s_late = g.supply_path(prim, dict(alt_ok, delivery_date=date(2026, 12, 28)), revenue=20000, need_by=due15, cash_cap=20000)
s_dear = g.supply_path(prim, dict(alt_ok, cost=20500), revenue=20000, need_by=due15, cash_cap=20000)
s_held = g.supply_path(dict(prim, reservation="CONFIRMED_HOLD"), None, revenue=20000, need_by=due15, cash_cap=20000)
s_verbal = g.supply_path(dict(prim, price="VERBAL"), None, revenue=20000, need_by=due15, cash_cap=20000)
record("T15", "Scenario 2: supplier confirms price but will not hold stock", True, [
    ("price, stock and reservation are three separate evidence levels", (prim["price"], prim["stock"], prim["reservation"]) == ("WRITTEN_OFFER", "VERBAL", "NONE")),
    ("with a usable alternate: continue, flagged, both margins shown (20.0% and 12.5%)",
     s_alt["status"] == "CONTINUE_WITH_FLAG" and s_alt["primary"]["margin"] == 0.2 and s_alt["alternate"]["margin"] == 0.125),
    ("no alternate: recommendation waits and the owner is asked", s_none["status"] == "WAIT_FOR_ITEM" and s_none["owner_needed"]),
    ("alternate misses the date: said before bidding", s_late["status"] == "WAIT_FOR_ITEM" and "misses the delivery date" in s_late["reason"]),
    ("alternate breaks the budget: said before bidding", s_dear["status"] == "WAIT_FOR_ITEM" and "no margin" in s_dear["reason"]),
    ("written stock hold: supply is OK without an alternate", s_held["status"] == "SUPPLY_OK"),
    ("only a verbal price and no alternate: STOP, no executable supply path", s_verbal["status"] == "STOP_RECOMMENDATION"),
], {"with_alternate": s_alt, "no_alternate": s_none, "decision": "no bid recommendation on an unheld single source", "seat": 4,
    "owner_intervenes": "when there is no usable alternate: wait for a hold or decide in writing to bid at stock risk"})

# T16  Scenario 3: primary supplier goes silent after the order; alternate is dearer and slower -------------
alt16 = {"lead_days": 8, "cost": 17500, "quote_valid_through": date(2026, 12, 31)}
kw = dict(buyer_due=date(2026, 12, 21), ack_due=date(2026, 12, 9), ack_received=False, promised_ship=None, shipped=False,
          alternate=alt16, revenue=20000, primary_cost=16000, primary_paid=0.0)
w_ok = g.supplier_watch(today=date(2026, 12, 8), **kw)
w_alert = g.supplier_watch(today=date(2026, 12, 10), **kw)
w_risk = g.supplier_watch(today=date(2026, 12, 12), **kw)
w_prepaid = g.supplier_watch(today=date(2026, 12, 10), **dict(kw, primary_paid=16000))
record("T16", "Scenario 3: primary supplier disappears after the order; alternate dearer and slower", True, [
    ("before the acknowledgment is due: on track", w_ok["status"] == "ON_TRACK"),
    ("last day to switch = due date - 8 lead days - 2 buffer = Dec 11", w_alert["last_switch_date"] == date(2026, 12, 11)),
    ("one day after the missed acknowledgment: early alert, 1 day left to switch", w_alert["status"] == "ALERT_EARLY" and w_alert["days_to_switch"] == 1),
    ("three numbered options are shown", len(w_alert["options"]) == 3 and w_alert["options"][1].startswith("2 activate the alternate")),
    ("margin falls from 20.0% to 12.5% with the alternate", w_alert["margin_primary"] == 0.2 and w_alert["margin_alternate"] == 0.125),
    ("if the first supplier was prepaid, switching needs 33,500 cash", w_prepaid["cash_if_switch"] == 33500),
    ("after the switch date: delivery at risk, contracting officer notice drafted", w_risk["status"] == "DELIVERY_AT_RISK" and "at risk" in w_risk["options"][2]),
    ("every purchase, cancellation or message waits for the owner", len(w_alert["owner_approval_required_for"]) == 3),
], {"alert": w_alert, "at_risk": w_risk, "decision": "alert early, then switch before Dec 11 or notify the buyer", "seat": 6,
    "owner_intervenes": "immediately at the alert: the owner picks option 1, 2 or 3; nothing is ordered or sent without the owner"})

# T17  Scenario 4: same product sold direct to the government vs to a prime contractor ----------------------
direct = {"buyer": "AGENCY-X", "contract_with": "AGENCY-X", "payer": "AGENCY-X", "our_supplier": "DISTRIBUTOR-D", "our_role": "PRIME",
          "delivery_responsible": "OUR-COMPANY", "acceptance_by": "AGENCY-X receiving", "warranty_responsible": "OUR-COMPANY",
          "payment_terms": "net 30 from acceptance", "acceptance_terms": "inspection at destination"}
via = {"buyer": "AGENCY-X", "contract_with": "PRIME-P", "payer": "PRIME-P", "our_supplier": "DISTRIBUTOR-D", "our_role": "SUPPLIER_TO_PRIME",
       "delivery_responsible": "OUR-COMPANY to PRIME-P", "acceptance_by": "PRIME-P, then AGENCY-X", "warranty_responsible": "OUR-COMPANY to PRIME-P",
       "payment_terms": "net 45 after PRIME-P is paid", "acceptance_terms": "PRIME-P inspection", "flowdowns": ["origin", "inspection"]}
pd_, pv = g.party_map(direct), g.party_map(via)
p_norole = g.party_map(dict(via, our_role="UNKNOWN"))
p_noflow = g.party_map({k: v for k, v in via.items() if k != "flowdowns"})
p_wrongpayer = g.party_map(dict(via, payer="AGENCY-X"))
live_parties = g.party_map(json.loads((ROOT / "data" / "deal-EXAMPLE-0001.json").read_text(encoding="utf-8"))["parties"])
record("T17", "Scenario 4: direct government sale vs sale to a prime (different payer and acceptance)", True, [
    ("direct sale: map complete, we are the prime, the agency pays", pd_["status"] == "COMPLETE" and pd_["chase_for_payment"] == "AGENCY-X"),
    ("via prime: map complete, the prime pays and accepts first", pv["status"] == "COMPLETE" and pv["chase_for_payment"] == "PRIME-P"),
    ("the two paths have a different payer and different acceptance", pd_["chase_for_payment"] != pv["chase_for_payment"] and pd_["chase_for_acceptance"] != pv["chase_for_acceptance"]),
    ("role not determined from the agreement: HOLD", p_norole["status"] == "HOLD"),
    ("via prime without flow-down list: HOLD", p_noflow["status"] == "HOLD"),
    ("via prime but payer written as the government: HOLD", p_wrongpayer["status"] == "HOLD"),
    ("Example EXAMPLE-INF-001: direct sale, unknown terms are labeled with who confirms and when", live_parties["status"] == "LABELED_UNKNOWN" and not live_parties["missing"]),
], {"direct": pd_, "via_prime": pv, "example_deal": live_parties, "decision": "compare both paths; HOLD until role, payer and terms are written", "seats": [2, 3],
    "owner_intervenes": "the owner chooses the path after the comparison; a prime agreement is never accepted without the owner's signature"})

# T18  One pipeline list; waiting never stops the search -----------------------------------------------------
rows18 = [{"key": f"OPP-{i}", "stage": "TRIAGE", "status": "RESEARCH", "next_date": "2026-12-08", "action_owner": "seat 2",
           "biggest_missing": "notice read", "decision_needed_now": "none"} for i in range(4)]
rows18 += [{"key": "OPP-W", "stage": "PRICING", "status": "HOLD", "next_date": "2026-12-05", "action_owner": "owner", "waiting_on": "supplier quote",
            "biggest_missing": "written quote", "decision_needed_now": "approve the email", "changes_decision": True},
           {"key": "OPP-S", "stage": "SUBMITTED", "status": "SUBMITTED WITH RECEIPT", "next_date": "2026-12-15", "action_owner": "seat 5",
            "waiting_on": "agency result", "biggest_missing": "award result", "decision_needed_now": "none"}]
pv18 = g.pipeline_view(rows18)
bad18 = g.pipeline_view(rows18 + [{"key": "OPP-BAD", "stage": "PRICING"}])
full18 = g.pipeline_view(rows18 + [dict(rows18[0], key="OPP-E", stage="EXECUTION")], execution_capacity=1)
live_pipe = json.loads((ROOT / "data" / "pipeline.json").read_text(encoding="utf-8"))
lp = g.pipeline_view(live_pipe["rows"], targets=live_pipe["targets"], execution_capacity=live_pipe["execution_capacity"])
record("T18", "One pipeline list: five stages, targets, waiting never stops the search (live list checked)", True, [
    ("targets default to triage 10, pricing 3, review 2", pv18["targets"] == {"TRIAGE": 10, "PRICING": 3, "READY_FOR_REVIEW": 2}),
    ("two rows are waiting (supplier, agency) and the search still continues", len(pv18["waiting"]) == 2 and pv18["keep_researching"]),
    ("shortfall is counted per stage (6 triage, 2 pricing)", pv18["shortfall"]["TRIAGE"] == 6 and pv18["shortfall"]["PRICING"] == 2),
    ("first action = the one that changes a decision", pv18["first_action"] == "OPP-W"),
    ("a row without next date, owner, biggest gap or decision is rejected", not bad18["ok"] and "OPP-BAD" in bad18["rows_missing_fields"]),
    ("execution capacity full blocks new bids, not research", not full18["new_bids_allowed"] and full18["keep_researching"]),
    ("data/pipeline.json: every row complete", lp["ok"] and lp["counts"]["PRICING"] >= 1),
    ("data/pipeline.json: cash cap recorded as unconfirmed, not invented", live_pipe["cash_cap"] is None and "UNCONFIRMED" in live_pipe["cash_cap_status"]),
], {"synthetic": pv18, "live": lp})

# T19  Decision card: six parts, sourced, four allowed recommendations ---------------------------------------
card_live = json.loads((ROOT / "data" / "decision-card-EXAMPLE-0001.json").read_text(encoding="utf-8"))
dc = g.decision_card(card_live)
dc_nosrc = g.decision_card(dict(card_live, quantity={"v": "30"}))
dc_badrec = g.decision_card(dict(card_live, recommendation={"v": "BID NOW", "src": "x"}))
dc_unk = g.decision_card(dict(card_live, margin_primary={"v": "UNKNOWN"}))
snap = card_live["snapshot"]
if dc["ok"]:
    (ROOT / "review" / "decision-card-EXAMPLE-0001.txt").write_text(dc["text"] + "\n", encoding="utf-8")
record("T19", "Decision card: six parts, every value sourced, re-assessed when a key input changes (example card built)", True, [
    ("example card for EXAMPLE-INF-001 builds with all six parts", dc["ok"] and all(f"{n})" in dc["text"] for n in range(1, 7))),
    ("example recommendation is one of the four allowed", dc.get("recommendation") in g.CARD_RECOMMENDATIONS),
    ("a number without a source is rejected", not dc_nosrc["ok"] and "1_sale.quantity" in dc_nosrc["missing"]),
    ("UNKNOWN without who-confirms-and-when is rejected", not dc_unk["ok"]),
    ("a recommendation outside the four is rejected", not dc_badrec["ok"]),
    ("unchanged inputs: card still valid", not g.card_is_stale(snap, dict(snap))["stale"]),
    ("supplier price or stock change: card stale, stage may not move",
     g.card_is_stale(snap, dict(snap, supplier_price="WRITTEN 560.00"))["stale"] and not g.card_is_stale(snap, dict(snap, stock_state="SOLD"))["stage_may_move"]),
    ("agency date or spec change: card stale", g.card_is_stale(snap, dict(snap, agency_due="2026-12-08"))["changed"] == ["agency_due"]),
], {"missing_when_no_source": dc_nosrc["missing"], "live_recommendation": dc.get("recommendation")})

# T20  Award is compared with the bid before any order (seat 3 + seat 6) -------------------------------------
bid20 = {"quantity": 30, "spec": "EX-100 grade A", "delivery_date": "2026-12-21", "delivery_address": "WAREHOUSE-1",
         "acceptance_terms": "at destination", "invoicing_terms": "net 30", "commitment_starts": "purchase order issued"}
a_same = g.award_vs_bid(bid20, dict(bid20, document_type="PURCHASE_ORDER"))
a_diff = g.award_vs_bid(bid20, dict(bid20, document_type="PURCHASE_ORDER", quantity=40, delivery_date="2026-12-15"))
a_rfq = g.award_vs_bid(bid20, dict(bid20, document_type="RFQ"))
record("T20", "Award vs bid: a quote request is not an order; any difference stops the supplier order", True, [
    ("identical purchase order: reconfirm with supplier, then ask the owner", a_same["status"] == "MATCHES_BID" and "reconfirm" in a_same["next"]),
    ("changed quantity and date are both found", set(a_diff["diff"]) == {"quantity", "delivery_date"} and a_diff["status"] == "STOP_REAPPROVAL"),
    ("a request for quote is not a commitment", a_rfq["status"] == "NOT_AN_ORDER"),
    ("the team never orders by itself", not a_same["may_order_from_supplier"]),
], {"same": a_same, "different": a_diff})

# T21  Team KPI scorecard is well-formed, covers every seat, holds no secrets ---------------------------
kp = ROOT / "data" / "team-kpis.json"
kd = json.loads(kp.read_text(encoding="utf-8")) if kp.exists() else {"seats": {}}
kseats = kd.get("seats", {})
VALID_BANDS = ("RETAIN", "IMPROVE", "REPLACE", "NOT YET SCORED")
REQUIRED_SEATS = {f"seat-0{n}-{s}" for n, s in [
    (1, "capture-director"), (2, "market-intel"), (3, "compliance"), (4, "sourcing-pricing"),
    (5, "proposal-quality"), (6, "fulfillment-collections"),
    (7, "quality-financial-controller"), (8, "communications-compliance"),
]}
bad_metrics = []
for sname, sdata in kseats.items():
    for mt in sdata.get("metrics", []):
        if not all(mt.get(k) for k in ("metric", "definition", "source", "cadence", "target")):
            bad_metrics.append((sname, mt.get("metric")))
        if mt.get("band") not in VALID_BANDS:
            bad_metrics.append((sname, mt.get("metric"), "bad band"))
kpi_secrets = bool(_re.search(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{2}-\d{7}\b|(?<![-/\w])\d{9,17}(?![-\w])",
                               _re.sub(r"https?://\S+", "", kp.read_text(encoding="utf-8")))) if kp.exists() else False
zt_list = kd.get("policy", {}).get("zero_tolerance_list", [])
bands_doc = kd.get("policy", {}).get("bands", {})
record("T21", "Team KPI scorecard: every seat present, every metric sourced, bands valid, no secrets", False, [
    ("KPI file found", kp.exists()),
    ("all 8 seats have a KPI entry", REQUIRED_SEATS.issubset(set(kseats.keys()))),
    ("every seat has at least one metric", all(len(sdata.get("metrics", [])) >= 1 for sdata in kseats.values())),
    ("every metric has metric/definition/source/cadence/target and a valid band", not bad_metrics),
    ("zero-tolerance list has at least 4 entries", len(zt_list) >= 4),
    ("RETAIN / IMPROVE / REPLACE bands are documented", {"RETAIN", "IMPROVE", "REPLACE"}.issubset(bands_doc.keys())),
    ("no SSN / EIN / long account-like numbers in the file", not kpi_secrets),
], {"seats_found": sorted(kseats.keys()), "bad_metrics": bad_metrics})

# T22  Seats 7-8 exist with role files, agent files, and the pre-send gate is wired into the gate doc -----
role7 = ROOT / "roles" / "07-quality-financial-controller.md"
role8 = ROOT / "roles" / "08-communications-compliance.md"
agent7 = ROOT / ".claude" / "agents" / "seat-07-quality-controller.md"
agent8 = ROOT / ".claude" / "agents" / "seat-08-communications-compliance.md"
gate_doc = (ROOT / "review" / "REVIEW-GATE.md").read_text(encoding="utf-8") if (ROOT / "review" / "REVIEW-GATE.md").exists() else ""
claude_md = (ROOT / "CLAUDE.md").read_text(encoding="utf-8") if (ROOT / "CLAUDE.md").exists() else ""


def _role_body_words(p):
    if not p.exists():
        return 0
    t = p.read_text(encoding="utf-8")
    mm = _re.search(r"<!-- ROLE-BODY-START -->(.*?)<!-- ROLE-BODY-END -->", t, _re.S)
    body = mm.group(1) if mm else ""
    body = _re.sub(r"\(https?://[^)]+\)", "", body)
    return len(_re.findall(r"[A-Za-z0-9$%][A-Za-z0-9$%'\-./,]*", body))


def _tools_line(p):
    if not p.exists():
        return ""
    mm = _re.search(r"^tools:\s*(.*)$", p.read_text(encoding="utf-8"), _re.M)
    return mm.group(1) if mm else ""


OUTBOUND_TOOL_RX = _re.compile(r"send_message|\breply\b|\bforward\b|create_event|respond_to_event|share_file", _re.I)

record("T22", "Seats 7-8: role files (5000+ words), agent files exist, pre-send gate documented", False, [
    ("roles/07 exists and has 5000+ substantive words", _role_body_words(role7) >= 5000),
    ("roles/08 exists and has 5000+ substantive words", _role_body_words(role8) >= 5000),
    ("seat-07 agent file exists", agent7.exists()),
    ("seat-08 agent file exists", agent8.exists()),
    ("seat-07 agent's tools: line has no outbound send tools", agent7.exists() and not OUTBOUND_TOOL_RX.search(_tools_line(agent7))),
    ("seat-08 agent's tools: line has no outbound send tools", agent8.exists() and not OUTBOUND_TOOL_RX.search(_tools_line(agent8))),
    ("REVIEW-GATE.md documents the no-send-without-seat-8-PASS gate", "seat-8" in gate_doc.lower() or "seat 8" in gate_doc.lower()),
    ("CLAUDE.md lists seats 7 and 8 in the team", "seat-07" in claude_md.lower() or "seat 7" in claude_md.lower()),
], {"role7_words": _role_body_words(role7), "role8_words": _role_body_words(role8),
    "tools7": _tools_line(agent7), "tools8": _tools_line(agent8)})

out = Path(__file__).parent / "test-results.json"
out.write_text(json.dumps(results, indent=2, default=str))
for r in results:
    if r["skip"]:
        print("SKIP", r["id"], r["name"], "-", r["skip"])
        continue
    print(("PASS" if r["pass"] else "FAIL"), r["id"], r["name"], "[SYNTHETIC]" if r["synthetic"] else "[LIVE-DATA]")
    for c in r["checks"]:
        print("   ", "skip" if c["skip"] else ("ok " if c["ok"] else "BAD"), c["check"], ("- " + c["skip"]) if c["skip"] else "")
n_pass = sum(1 for r in results if r["pass"] and not r["skip"])
n_skip = sum(1 for r in results if r["skip"])
n_fail = sum(1 for r in results if not r["pass"])
print(f"SUMMARY: {n_pass} pass, {n_skip} skip, {n_fail} fail")
print("ALL PASS" if not n_fail else "SOME FAILED")
sys.exit(0 if all(r["pass"] for r in results) else 1)
