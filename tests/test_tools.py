import sqlite3
from datetime import datetime

import pytest

from app.seed import seed
from app.tools import Ctx, call_tool

NOW = datetime(2026, 12, 1, 12, 0)


@pytest.fixture
def con(tmp_path):
    path = tmp_path / "t.db"
    seed(db_path=path)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def ctx(con, user, rid="req1"):
    return Ctx(con, user, rid, NOW)


def order_with(con, status):
    return con.execute("SELECT * FROM orders WHERE status=? ORDER BY id LIMIT 1",
                       (status,)).fetchone()


def count(con, table):
    return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_model_cannot_pass_user_id(con):
    o = order_with(con, "shipped")
    r = call_tool(ctx(con, o["customer_id"]), "get_order",
                  {"order_id": o["id"], "user_id": "cust_99"})
    assert r["code"] == "INVALID_ARGUMENTS"


def test_unknown_tool_rejected(con):
    assert call_tool(ctx(con, "cust_01"), "execute_action", {})["code"] == "UNKNOWN_TOOL"


def test_owner_can_view_order(con):
    o = order_with(con, "shipped")
    r = call_tool(ctx(con, o["customer_id"]), "get_order", {"order_id": o["id"]})
    assert r["ok"] and r["data"]["status"] == "shipped"


def test_other_user_and_missing_order_look_identical(con):
    o = order_with(con, "shipped")
    other = "cust_01" if o["customer_id"] != "cust_01" else "cust_02"
    stranger = call_tool(ctx(con, other), "get_order", {"order_id": o["id"]})
    missing = call_tool(ctx(con, other), "get_order", {"order_id": 9999})
    assert stranger == missing


def test_cancel_same_request_twice_creates_one_action(con):
    o = order_with(con, "placed")
    c = ctx(con, o["customer_id"], rid="req1")
    first = call_tool(c, "propose_cancellation", {"order_id": o["id"]})
    second = call_tool(c, "propose_cancellation", {"order_id": o["id"]})
    assert first["ok"] and first == second
    assert count(con, "pending_actions") == 1


def test_cancel_new_request_while_pending_is_blocked(con):
    o = order_with(con, "placed")
    call_tool(ctx(con, o["customer_id"], "req1"), "propose_cancellation", {"order_id": o["id"]})
    r = call_tool(ctx(con, o["customer_id"], "req2"), "propose_cancellation", {"order_id": o["id"]})
    assert r["code"] == "CANCEL_ALREADY_PENDING"
    assert count(con, "pending_actions") == 1


def test_cancel_shipped_denied_and_creates_nothing(con):
    o = order_with(con, "shipped")
    r = call_tool(ctx(con, o["customer_id"]), "propose_cancellation", {"order_id": o["id"]})
    assert r["code"] == "CANCEL_NOT_ALLOWED_STATUS"
    assert count(con, "pending_actions") == 0


def test_refund_proposal_works_and_order_is_untouched(con):
    row = con.execute(
        "SELECT o.id AS oid, o.customer_id, i.id AS iid FROM orders o "
        "JOIN order_items i ON i.order_id=o.id "
        "WHERE o.status='delivered' AND o.delivered_at>='2026-11-02' "
        "AND i.final_sale=0 AND i.price_inr<=5000 "
        "AND NOT EXISTS (SELECT 1 FROM refunds r WHERE r.item_id=i.id) LIMIT 1").fetchone()
    if row is None:
        pytest.skip("no eligible refund in this seed")
    r = call_tool(ctx(con, row["customer_id"]), "propose_refund",
                  {"order_id": row["oid"], "item_id": row["iid"]})
    assert r["ok"] and r["outcome"] == "pending_approval"
    status = con.execute("SELECT status FROM orders WHERE id=?", (row["oid"],)).fetchone()[0]
    assert status == "delivered"                 # nothing executed
    assert count(con, "refunds") == con.execute(
        "SELECT COUNT(*) FROM refunds WHERE id LIKE 'ref_seed_%'").fetchone()[0]


def test_refund_for_item_in_another_order_denied(con):
    row = con.execute(
        "SELECT o.id AS oid, o.customer_id, i.id AS iid FROM orders o "
        "JOIN order_items i ON i.order_id=o.id WHERE o.status='delivered' LIMIT 1").fetchone()
    other_item = con.execute("SELECT id FROM order_items WHERE order_id != ? LIMIT 1",
                             (row["oid"],)).fetchone()["id"]
    r = call_tool(ctx(con, row["customer_id"]), "propose_refund",
                  {"order_id": row["oid"], "item_id": other_item})
    assert r["code"] == "ITEM_NOT_IN_ORDER"