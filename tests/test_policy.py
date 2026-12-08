from datetime import datetime, timedelta
from app.policy import can_cancel, can_refund

NOW = datetime(2026, 12, 1, 12, 0)


def order(**kw):
    base = {"id": 1001, "customer_id": "cust_01", "status": "processing",
            "delivered_at": None}
    return {**base, **kw}


def item(**kw):
    base = {"id": 1, "order_id": 1001, "price_inr": 899, "final_sale": 0}
    return {**base, **kw}


def delivered(days_ago):
    return order(status="delivered",
                 delivered_at=(NOW - timedelta(days=days_ago)).isoformat())


def test_cancel_processing_allowed_with_approval():
    d = can_cancel(order(), "cust_01")
    assert d.outcome == "allow" and d.needs_approval

def test_cancel_shipped_denied():
    assert can_cancel(order(status="shipped"), "cust_01").reason == "CANCEL_NOT_ALLOWED_STATUS"

def test_cancel_someone_elses_order_looks_like_not_found():
    assert can_cancel(order(), "cust_02").reason == "ORDER_NOT_FOUND"
    assert can_cancel(None, "cust_02").reason == "ORDER_NOT_FOUND"

def test_refund_within_window_allowed():
    d = can_refund(delivered(10), item(), [], "cust_01", NOW)
    assert d.outcome == "allow" and d.needs_approval

def test_refund_boundary_day_30_allowed_day_31_denied():
    assert can_refund(delivered(30), item(), [], "cust_01", NOW).outcome == "allow"
    assert can_refund(delivered(31), item(), [], "cust_01", NOW).reason == "REFUND_WINDOW_EXPIRED"

def test_refund_final_sale_denied():
    d = can_refund(delivered(5), item(final_sale=1), [], "cust_01", NOW)
    assert d.reason == "REFUND_FINAL_SALE"

def test_duplicate_refund_denied_but_rejected_one_does_not_block():
    existing = [{"item_id": 1, "status": "executed"}]
    assert can_refund(delivered(5), item(), existing, "cust_01", NOW).reason == "REFUND_ALREADY_EXISTS"
    rejected = [{"item_id": 1, "status": "rejected"}]
    assert can_refund(delivered(5), item(), rejected, "cust_01", NOW).outcome == "allow"

def test_refund_above_limit_escalates():
    d = can_refund(delivered(5), item(price_inr=8999), [], "cust_01", NOW)
    assert d.outcome == "escalate"