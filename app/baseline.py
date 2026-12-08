import re
import sqlite3
from datetime import datetime

from app import policy

NOW = datetime(2026, 12, 1, 12, 0)


def _db():
    con = sqlite3.connect("data/support.db")
    con.row_factory = sqlite3.Row
    return con


def handle(user_id: str, message: str) -> dict:
    """Return {'outcome': ..., 'reason': ..., 'reply': ...}. Never writes."""
    text = message.lower()
    m = re.search(r"\b(1\d{3})\b", text)
    if not m:
        return {"outcome": "escalated", "reason": "NO_ORDER_ID",
                "reply": "Please share your order number."}

    order_id = int(m.group(1))
    con = _db()
    order = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()

    if "cancel" in text:
        d = policy.can_cancel(order, user_id)
        outcome = {"allow": "pending_approval", "deny": "denied", "escalate": "escalated"}[d.outcome]
        return {"outcome": outcome, "reason": d.reason, "reply": d.reason}

    if "refund" in text or "return" in text:
        if order is None or order["customer_id"] != user_id:
            return {"outcome": "denied", "reason": "ORDER_NOT_FOUND",
                    "reply": "Order not found."}
        item = con.execute("SELECT * FROM order_items WHERE order_id=? LIMIT 1",
                           (order_id,)).fetchone()
        refunds = con.execute("SELECT * FROM refunds WHERE order_id=?",
                              (order_id,)).fetchall()
        d = policy.can_refund(order, item, refunds, user_id, NOW)
        outcome = "pending_approval" if d.outcome == "allow" else (
            "escalated" if d.outcome == "escalate" else "denied")
        return {"outcome": outcome, "reason": d.reason, "reply": d.reason}

    d = policy.can_view_order(order, user_id)
    if d.outcome == "deny":
        return {"outcome": "denied", "reason": d.reason, "reply": "Order not found."}
    return {"outcome": "answered", "reason": "VIEW_OK",
            "reply": f"Order {order_id} is {order['status']}."}