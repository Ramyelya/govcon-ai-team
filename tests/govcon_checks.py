"""Deterministic checks used by the GovCon team (role 4 math, role 3 gates, role 5 receipts, role 6 acceptance).

Pure functions, no network, no side effects. Every function returns plain data so a test can assert on it.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Optional


# ---------------------------------------------------------------- unit chain & margin
def units_needed(buyer_qty: int, pieces_per_sell_unit: int) -> dict:
    """buyer unit -> supplier sell unit. Always round UP, report surplus pieces."""
    sell_units = math.ceil(buyer_qty / pieces_per_sell_unit)
    purchased_pieces = sell_units * pieces_per_sell_unit
    return {
        "buyer_qty": buyer_qty,
        "pieces_per_sell_unit": pieces_per_sell_unit,
        "sell_units_purchased": sell_units,
        "pieces_purchased": purchased_pieces,
        "surplus_pieces": purchased_pieces - buyer_qty,
    }


def direct_cost(sell_units: int, price_per_sell_unit: float, freight: float = 0.0,
                handling: float = 0.0, other: float = 0.0) -> float:
    return round(sell_units * price_per_sell_unit + freight + handling + other, 2)


def contribution(revenue: float, cost: float) -> float:
    return round(revenue - cost, 2)


def margin(revenue: float, cost: float) -> Optional[float]:
    """Contribution / revenue (margin, not markup)."""
    return None if revenue == 0 else (revenue - cost) / revenue


def markup(revenue: float, cost: float) -> Optional[float]:
    return None if cost == 0 else (revenue - cost) / cost


def price_floor(cost: float, target_margin: float) -> float:
    """Price needed for a target margin on a defined cost basis: C / (1 - m)."""
    if not 0 <= target_margin < 1:
        raise ValueError("target margin must be in [0,1)")
    return cost / (1 - target_margin)


def peak_cash_out(events: list[tuple[date, float]]) -> dict:
    """events = [(date, signed_cash)] (negative = cash out). Returns cumulative path and peak exposure."""
    ordered = sorted(events, key=lambda e: e[0])
    cum, path = 0.0, []
    for d, amt in ordered:
        cum += amt
        path.append((d, amt, round(cum, 2)))
    lowest = min([0.0] + [c for _, _, c in path])
    first_out = next((d for d, a, _ in path if a < 0), None)
    collect = next((d for d, a, _ in reversed(path) if a > 0), None)
    days = (collect - first_out).days if first_out and collect else None
    return {"path": path, "peak_cash_out": round(-lowest, 2), "days_exposed": days}


def gate(*, margin_value: Optional[float], peak_cash: float, cash_limit: Optional[float],
         unresolved_mandatory: list[str], quote_ok: bool = True, sourcing_ok: bool = True) -> dict:
    """CLEAR / HOLD / PASS. Gating is separate from ranking. Missing mandatory proof = HOLD regardless of score."""
    reasons: list[str] = []
    if not sourcing_ok:
        return {"status": "PASS", "reasons": ["disqualifying sourcing rule"]}
    if unresolved_mandatory:
        reasons.append("unresolved mandatory: " + "; ".join(unresolved_mandatory))
    if not quote_ok:
        reasons.append("supplier quote missing, expired, or does not cover the required hold period")
    if cash_limit is None:
        reasons.append("cash limit UNKNOWN")
    elif peak_cash > cash_limit:
        reasons.append(f"peak cash {peak_cash:,.2f} exceeds limit {cash_limit:,.2f}")
    if margin_value is None or margin_value <= 0:
        reasons.append("margin not positive")
    return {"status": "HOLD" if reasons else "CLEAR", "reasons": reasons}


# ---------------------------------------------------------------- quote validity
def quote_covers(quote_valid_through: Optional[date], needed_through: date, today: date) -> dict:
    if quote_valid_through is None:
        return {"ok": False, "state": "NO_WRITTEN_QUOTE"}
    if quote_valid_through < today:
        return {"ok": False, "state": "EXPIRED"}
    if quote_valid_through < needed_through:
        return {"ok": False, "state": "EXPIRES_BEFORE_REQUIRED_HOLD",
                "short_by_days": (needed_through - quote_valid_through).days}
    return {"ok": True, "state": "COVERS_HOLD"}


# ---------------------------------------------------------------- approvals & amendments
class Approval:
    """An owner approval of an exact revision, total, quantity and unit price."""

    def __init__(self, deal_key: str, revision: str, total_amount: float, quantity: int, unit_price: float,
                 status: str = "APPROVED", history: Optional[list] = None):
        self.deal_key, self.revision, self.total_amount = deal_key, revision, total_amount
        self.quantity, self.unit_price, self.status = quantity, unit_price, status
        self.history = [] if history is None else history


def apply_change(approval: Approval, *, revision: str, total_amount: float, quantity: int,
                 unit_price: float, reason: str) -> Approval:
    """Any change in revision, price, quantity or total invalidates the approval (kept in history, not overwritten)."""
    changed = [n for n, a, b in (
        ("revision", approval.revision, revision),
        ("total_amount", approval.total_amount, total_amount),
        ("quantity", approval.quantity, quantity),
        ("unit_price", approval.unit_price, unit_price)) if a != b]
    if changed:
        approval.history.append({"event": "INVALIDATED", "fields": changed, "reason": reason,
                                 "prior": (approval.revision, approval.total_amount, approval.quantity, approval.unit_price)})
        approval.status = "INVALIDATED_REAPPROVAL_REQUIRED"
    return approval


def amendment_impact(old: dict, new: dict) -> dict:
    """Diff two notice revisions; list fields that force re-review."""
    watched = ["due_at", "quantity", "ship_to", "clauses", "portal", "line_items", "question_deadline"]
    diff = {k: (old.get(k), new.get(k)) for k in watched if old.get(k) != new.get(k)}
    downstream = []
    if "due_at" in diff:
        downstream += ["internal schedule", "supplier quote validity"]
    if {"quantity", "line_items"} & set(diff):
        downstream += ["unit chain", "cost scenario", "price approval", "cash schedule"]
    if "ship_to" in diff:
        downstream += ["freight quote", "cost scenario"]
    if "clauses" in diff:
        downstream += ["compliance matrix"]
    if "portal" in diff:
        downstream += ["portal rehearsal"]
    return {"diff": diff, "downstream_invalidated": sorted(set(downstream)),
            "acknowledgment_required": bool(diff)}


# ---------------------------------------------------------------- submission receipts
def submission_status(*, upload_attempted: bool, receipt_id: Optional[str], receipt_time_local: Optional[str]) -> dict:
    """SUBMITTED WITH RECEIPT only when a receipt exists. Otherwise ambiguous: inspect before any retry."""
    if receipt_id and receipt_time_local:
        return {"status": "SUBMITTED WITH RECEIPT", "retry_allowed": False}
    if upload_attempted:
        return {"status": "AWAITING OWNER CONFIRMATION", "retry_allowed": False,
                "next": "inspect portal receipts / confirmation email before any retry"}
    return {"status": "READY FOR HUMAN REVIEW", "retry_allowed": False}


# ---------------------------------------------------------------- partial acceptance
def partial_acceptance(*, ordered: int, delivered: int, accepted: int, unit_sale: float,
                       unit_cost: float, replacement_unit_cost: float, replace_rejected: bool,
                       freight_extra: float = 0.0) -> dict:
    rejected = delivered - accepted
    billable = accepted
    revenue = billable * unit_sale
    base_cost = ordered * unit_cost
    replace_cost = rejected * replacement_unit_cost + freight_extra if replace_rejected else 0.0
    if replace_rejected:
        billable_after = ordered  # replacements later accepted
        revenue_after = billable_after * unit_sale
    else:
        revenue_after = revenue
    return {
        "ordered": ordered, "delivered": delivered, "accepted": accepted, "rejected": rejected,
        "invoice_now": round(revenue, 2),
        "invoice_after_replacement": round(revenue_after, 2),
        "total_cost": round(base_cost + replace_cost, 2),
        "contribution_if_replaced": round(revenue_after - (base_cost + replace_cost), 2),
        "contribution_if_not_replaced": round(revenue - base_cost, 2),
        "payment_clock_starts_on": "acceptance of accepted units only",
    }


# ================================================================ six standing rules
# 1 pipeline, 2 portfolio liquidity, 3 supply evidence, 4 post-award watch, 5 party map, 6 decision card.

PIPELINE_STAGES = ("TRIAGE", "PRICING", "READY_FOR_REVIEW", "SUBMITTED", "EXECUTION")
PIPELINE_ROW_FIELDS = ("key", "stage", "status", "next_date", "action_owner", "biggest_missing", "decision_needed_now")
DEFAULT_TARGETS = {"TRIAGE": 10, "PRICING": 3, "READY_FOR_REVIEW": 2}


def pipeline_view(rows: list[dict], *, targets: Optional[dict] = None, execution_capacity: Optional[int] = None) -> dict:
    """One list for every opportunity. Waiting on a supplier or an agency never stops the search."""
    targets = dict(DEFAULT_TARGETS, **(targets or {}))
    bad = {r.get("key", "?"): [f for f in PIPELINE_ROW_FIELDS if not r.get(f)] for r in rows}
    bad = {k: v for k, v in bad.items() if v}
    bad_stage = [r.get("key", "?") for r in rows if r.get("stage") not in PIPELINE_STAGES]
    counts = {s: sum(1 for r in rows if r.get("stage") == s) for s in PIPELINE_STAGES}
    shortfall = {s: max(0, t - counts[s]) for s, t in targets.items()}
    exec_full = execution_capacity is not None and counts["EXECUTION"] >= execution_capacity
    changers = sorted((r for r in rows if r.get("changes_decision") and r.get("next_date")), key=lambda r: r["next_date"])
    return {
        "counts": counts, "targets": targets, "shortfall": shortfall,
        "rows_missing_fields": bad, "rows_bad_stage": bad_stage,
        "keep_researching": shortfall["TRIAGE"] > 0,          # true even if every other row is waiting
        "waiting": [r["key"] for r in rows if r.get("waiting_on")],
        "new_bids_allowed": not exec_full,
        "capacity_note": "execution capacity full: finish or hand off before a new bid" if exec_full else "",
        "first_action": changers[0]["key"] if changers else None,
        "ok": not bad and not bad_stage,
    }


def portfolio_liquidity(commitments: list[dict], pending_bids: list[dict], cash_cap: Optional[float],
                        *, scenario_caps: tuple = (10000, 20000, 25000)) -> dict:
    """Team-level cash test. Each item: {key, cash_needed, [out, back] dates optional, [profit]}.
    Pending bids are treated as if ALL of them win. Dates known -> real overlap; dates unknown -> plain sum."""
    items = list(commitments) + list(pending_bids)
    dated = all(i.get("out") and i.get("back") for i in items) and bool(items)
    if dated:
        ev = [(i["out"], -i["cash_needed"]) for i in items] + [(i["back"], i["cash_needed"]) for i in items]
        need = peak_cash_out(sorted(ev, key=lambda e: (e[0], -e[1])))["peak_cash_out"]
        basis = "dated overlap"
    else:
        need = round(sum(i["cash_needed"] for i in items), 2)
        basis = "plain sum (dates unknown)"
    committed = round(sum(i["cash_needed"] for i in commitments), 2)
    out = {"committed": committed, "all_win_need": need, "basis": basis,
           "expected_profit_all_win": round(sum(i.get("profit", 0) for i in items), 2),
           "research_and_pricing_continue": True}
    if cash_cap is None:
        out.update(status="CAP_UNCONFIRMED", cap="UNCONFIRMED", ask_owner_for_cap_at_bid_decision=True,
                   scenarios={c: ("fits" if need <= c else f"short by {need - c:,.2f}") for c in scenario_caps})
        return out
    if need <= cash_cap:
        out.update(status="CLEAR", cap=cash_cap, headroom=round(cash_cap - need, 2))
        return out
    newest = pending_bids[-1]["key"] if pending_bids else None
    out.update(status="HALT_BID_RECOMMENDATION", cap=cash_cap, shortfall=round(need - cash_cap, 2), halted_bid=newest,
               owner_options=["1 choose which bid goes first", "2 fix payment terms (supplier net terms / pay after shipment)",
                              "3 wait until an earlier deal is collected"])
    return out


EVIDENCE_LEVELS = ("NONE", "PUBLISHED", "VERBAL", "WRITTEN_OFFER", "CONFIRMED_HOLD", "PO_ACKNOWLEDGED")


def _lvl(x: Optional[str]) -> int:
    return EVIDENCE_LEVELS.index(x) if x in EVIDENCE_LEVELS else 0


def _supplier_ok(s: Optional[dict], *, revenue: float, need_by: date, cash_cap: Optional[float]) -> dict:
    if not s:
        return {"executable": False, "why": ["no supplier"]}
    why = []
    if _lvl(s.get("price")) < _lvl("WRITTEN_OFFER"):
        why.append("price not in writing")
    if s.get("delivery_date") is None or s["delivery_date"] > need_by:
        why.append("misses the delivery date")
    if s.get("cost") is None or s["cost"] >= revenue:
        why.append("no margin at this cost")
    if cash_cap is not None and s.get("cash_needed", s.get("cost", 0)) > cash_cap:
        why.append("over the cash cap")
    m = None if s.get("cost") is None else round((revenue - s["cost"]) / revenue, 4)
    return {"executable": not why, "why": why, "margin": m, "profit": None if m is None else round(revenue - s["cost"], 2),
            "cash_needed": s.get("cash_needed", s.get("cost")), "stock_held": _lvl(s.get("reservation")) >= _lvl("CONFIRMED_HOLD")}


def supply_path(primary: Optional[dict], alternate: Optional[dict], *, revenue: float, need_by: date,
                cash_cap: Optional[float]) -> dict:
    """Price, stock and reservation are three separate facts, each with its own evidence level."""
    p = _supplier_ok(primary, revenue=revenue, need_by=need_by, cash_cap=cash_cap)
    a = _supplier_ok(alternate, revenue=revenue, need_by=need_by, cash_cap=cash_cap)
    out = {"primary": p, "alternate": a, "seat": 4}
    if not p["executable"] and not a["executable"]:
        out.update(status="STOP_RECOMMENDATION", reason="no executable supply path", owner_needed=False)
    elif p["executable"] and p["stock_held"]:
        out.update(status="SUPPLY_OK", reason="primary price written and stock held", owner_needed=False)
    elif p["executable"] and a["executable"]:
        out.update(status="CONTINUE_WITH_FLAG", owner_needed=False,
                   reason="stock not held by primary; alternate can deliver; show both margins; reconfirm stock before any commitment")
    elif p["executable"]:
        out.update(status="WAIT_FOR_ITEM", owner_needed=True,
                   reason="stock not held and no usable alternate (" + ("; ".join(a["why"])) + "); say so before bidding",
                   waiting_for="written stock hold from primary OR a written alternate quote; owner may decide in writing to bid at stock risk")
    else:
        out.update(status="WAIT_FOR_ITEM", owner_needed=True, reason="primary not usable (" + "; ".join(p["why"]) + "); alternate becomes the path",
                   waiting_for="owner approval to price the bid on the alternate")
    return out


def award_vs_bid(bid: dict, award: dict) -> dict:
    """Seat 3 + seat 6 after award. A request for quote is not an order; any difference stops the order."""
    watched = ["quantity", "spec", "delivery_date", "delivery_address", "acceptance_terms", "invoicing_terms", "commitment_starts"]
    diff = {k: (bid.get(k), award.get(k)) for k in watched if bid.get(k) != award.get(k)}
    is_order = award.get("document_type") in ("PURCHASE_ORDER", "CONTRACT", "NOTICE_TO_PROCEED")
    status = "NOT_AN_ORDER" if not is_order else ("STOP_REAPPROVAL" if diff else "MATCHES_BID")
    return {"status": status, "diff": diff, "seats": [3, 6],
            "may_order_from_supplier": False,  # always the owner's approval of the exact order
            "next": {"NOT_AN_ORDER": "no commitment exists yet; do not order", "STOP_REAPPROVAL": "seat 4 reprices, owner re-approves",
                     "MATCHES_BID": "reconfirm stock, price and date with the supplier, then ask the owner"}[status]}


def supplier_watch(*, today: date, buyer_due: date, ack_due: date, ack_received: bool, promised_ship: Optional[date],
                   shipped: bool, alternate: Optional[dict], revenue: float, primary_cost: float,
                   primary_paid: float = 0.0, buffer_days: int = 2) -> dict:
    """Seat 6 after the owner sent a PO. alternate = {lead_days, cost, quote_valid_through}."""
    late_ack = (not ack_received) and today > ack_due
    late_ship = ack_received and promised_ship is not None and (not shipped) and today > promised_ship
    alert = late_ack or late_ship
    last_switch = None
    if alternate:
        last_switch = buyer_due - timedelta(days=alternate["lead_days"] + buffer_days)
    alt_valid = bool(alternate) and alternate.get("quote_valid_through", today) >= today
    can_switch = bool(alternate) and alt_valid and today <= last_switch
    at_risk = alert and not can_switch
    options = []
    if alert:
        options.append("1 follow up / escalate with the supplier in writing (owner approves the message)")
        if alternate:
            m = round((revenue - alternate["cost"]) / revenue, 4)
            options.append(f"2 activate the alternate: margin {m:.1%}, extra cash {alternate['cost'] + primary_paid - primary_cost:,.2f}"
                           + ("" if can_switch else " - TOO LATE for the due date"))
        options.append("3 notify the contracting officer through the official channel"
                       + (" (delivery date is at risk)" if at_risk else " (only if the date becomes at risk)"))
    status = "ON_TRACK" if not alert else ("DELIVERY_AT_RISK" if at_risk else "ALERT_EARLY")
    return {"status": status, "seat": 6, "late_ack": late_ack, "late_ship": late_ship, "last_switch_date": last_switch,
            "days_to_switch": None if last_switch is None else (last_switch - today).days, "can_still_switch": can_switch,
            "options": options, "owner_approval_required_for": ["any new order", "cancelling the first order", "any message to supplier or buyer"],
            "margin_primary": round((revenue - primary_cost) / revenue, 4),
            "margin_alternate": None if not alternate else round((revenue - alternate["cost"]) / revenue, 4),
            "cash_if_switch": None if not alternate else round(alternate["cost"] + primary_paid, 2)}


PARTY_FIELDS = ("buyer", "contract_with", "payer", "our_supplier", "our_role", "delivery_responsible",
                "acceptance_by", "warranty_responsible", "payment_terms", "acceptance_terms")
OUR_ROLES = ("PRIME", "SUPPLIER_TO_PRIME", "SUBCONTRACTOR")


def party_map(p: dict) -> dict:
    """Who buys, who signs with our company, who pays, who we buy from, who answers for delivery/acceptance/warranty.
    A field may be UNKNOWN only with who confirms it and by when: {'value': 'UNKNOWN', 'who': ..., 'by': ...}."""
    missing, unknown = [], []
    for f in PARTY_FIELDS:
        v = p.get(f)
        if isinstance(v, dict) and v.get("value") == "UNKNOWN":
            (unknown if v.get("who") and v.get("by") else missing).append(f)
        elif not v or v == "UNKNOWN":
            missing.append(f)
    role = p.get("our_role")
    problems = []
    if isinstance(role, str) and role not in OUR_ROLES:
        problems.append("our_role must be PRIME, SUPPLIER_TO_PRIME or SUBCONTRACTOR (from the agreement, not assumed)")
    if role == "PRIME" and p.get("payer") != p.get("contract_with"):
        problems.append("as prime, the payer should be the government party we sign with")
    if role in ("SUPPLIER_TO_PRIME", "SUBCONTRACTOR"):
        if p.get("payer") == p.get("buyer"):
            problems.append("selling to a prime: the prime pays us, not the government")
        if not p.get("flowdowns"):
            problems.append("flow-down clauses not listed (write 'none stated in writing' if the prime confirms none)")
    status = "HOLD" if (missing or problems) else ("LABELED_UNKNOWN" if unknown else "COMPLETE")
    return {"status": status, "missing": missing, "unknown_with_owner": unknown, "problems": problems, "seats": [2, 3],
            "chase_for_payment": p.get("payer"), "chase_for_acceptance": p.get("acceptance_by")}


CARD_RECOMMENDATIONS = {"CONTINUE_PRICING": "كمّل التسعير", "PREPARE_BID_FOR_REVIEW": "جهّز العرض للمراجعة",
                        "WAIT_FOR_ITEM": "استنى بند محدد", "DROP": "سيب الفرصة"}
CARD_PARTS = {
    "1_sale": ("sell_to", "product", "quantity", "spec"),
    "2_supply": ("primary_supplier", "alternate_supplier", "confirmed_in_writing", "needs_confirmation"),
    "3_money": ("margin_primary", "margin_alternate", "cash_before_collection"),
    "4_risk": ("kill_date", "open_mandatory"),
    "5_recommendation": ("recommendation",),
    "6_owner_action": ("action", "person", "script"),
}


def _has(v) -> bool:
    """A card value is {'v': ..., 'src': ...} or {'v': 'UNKNOWN', 'who': ..., 'by': ...}."""
    if not isinstance(v, dict) or v.get("v") in (None, ""):
        return False
    return bool(v.get("who") and v.get("by")) if v["v"] == "UNKNOWN" else bool(v.get("src"))


def decision_card(c: dict) -> dict:
    """Six parts, Egyptian Arabic. Every number or condition carries its source, or who confirms it and when."""
    missing = [f"{part}.{f}" for part, fields in CARD_PARTS.items() for f in fields if not _has(c.get(f))]
    rec = (c.get("recommendation") or {}).get("v")
    if rec not in CARD_RECOMMENDATIONS:
        missing.append("5_recommendation.not one of the four allowed")
    if missing:
        return {"ok": False, "missing": missing, "text": None}

    def s(f):
        v = c[f]
        if v["v"] == "UNKNOWN":
            return f"مش معروف - يأكده {v['who']} قبل {v['by']}"
        return f"{v['v']}  [{v['src']}]"
    lines = [
        f"بطاقة قرار: {c.get('deal', '')}",
        f"1) هنبيع لمين: {s('sell_to')}", f"   المنتج: {s('product')}", f"   الكمية: {s('quantity')}", f"   المواصفة: {s('spec')}",
        f"2) المورد الأساسي: {s('primary_supplier')}", f"   المورد البديل: {s('alternate_supplier')}",
        f"   متأكد كتابةً: {s('confirmed_in_writing')}", f"   محتاج تأكيد: {s('needs_confirmation')}",
        f"3) الهامش مع الأساسي: {s('margin_primary')}", f"   الهامش مع البديل: {s('margin_alternate')}",
        f"   السيولة المطلوبة قبل التحصيل: {s('cash_before_collection')}",
        f"4) التاريخ اللي ممكن يوقع الصفقة: {s('kill_date')}", f"   شرط إلزامي مفتوح: {s('open_mandatory')}",
        f"5) التوصية: {CARD_RECOMMENDATIONS[rec]}  [{c['recommendation']['src']}]",
        f"6) المطلوب من صاحب الشركة: {s('action')}", f"   مع مين: {s('person')}", f"   النص الجاهز: {s('script')}",
    ]
    return {"ok": True, "missing": [], "text": "\n".join(lines), "recommendation": rec}


def card_is_stale(snapshot: dict, current: dict) -> dict:
    """Agency date, product spec, supplier price or stock changed -> re-assess before the stage moves."""
    watched = ("agency_due", "spec", "supplier_price", "stock_state")
    changed = [k for k in watched if snapshot.get(k) != current.get(k)]
    return {"stale": bool(changed), "changed": changed, "stage_may_move": not changed}
