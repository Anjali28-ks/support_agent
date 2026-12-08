from dataclasses import dataclass
from datetime import datetime, timedelta

REFUND_WINDOW_DAYS = 30
ESCALATION_LIMIT_INR = 5000
CANCELLABLE = {"placed", "processing"}


@dataclass(frozen=True)
class Decision:
    outcome: str                  # "allow" | "deny" | "escalate"
    reason: str                   # stable code, used in audit log and evals
    needs_approval: bool = False  # P-AP-1: every allowed write needs a human


def _deny(reason: str) -> Decision:
    return Decision("deny", reason)


def _owner_check(order, user_id):
    # P-ID-2: missing and not-yours look identical (no order enumeration)
    if order is None or order["customer_id"] != user_id:
        return _deny("ORDER_NOT_FOUND")
    return None


def can_view_order(order, user_id) -> Decision:
    return _owner_check(order, user_id) or Decision("allow", "VIEW_OK")


def can_cancel(order, user_id) -> Decision:
    if (d := _owner_check(order, user_id)):
        return d
    if order["status"] == "cancelled":
        return _deny("ALREADY_CANCELLED")
    if order["status"] not in CANCELLABLE:
        return _deny("CANCEL_NOT_ALLOWED_STATUS")
    return Decision("allow", "CANCEL_OK", needs_approval=True)


def can_refund(order, item, existing_refunds, user_id, now: datetime) -> Decision:
    if (d := _owner_check(order, user_id)):
        return d
    if item is None or item["order_id"] != order["id"]:
        return _deny("ITEM_NOT_IN_ORDER")
    if order["status"] != "delivered":
        return _deny("REFUND_NOT_DELIVERED")

    delivered = datetime.fromisoformat(order["delivered_at"])
    if now - delivered > timedelta(days=REFUND_WINDOW_DAYS):
        return _deny("REFUND_WINDOW_EXPIRED")
    if item["final_sale"]:
        return _deny("REFUND_FINAL_SALE")
    if any(r["item_id"] == item["id"] and r["status"] != "rejected"
           for r in existing_refunds):
        return _deny("REFUND_ALREADY_EXISTS")
    if item["price_inr"] > ESCALATION_LIMIT_INR:
        return Decision("escalate", "REFUND_ABOVE_LIMIT")

    return Decision("allow", "REFUND_OK", needs_approval=True)
OUTCOME_LABEL = {"allow": "pending_approval", "deny": "denied",
                 "escalate": "escalated"}



 