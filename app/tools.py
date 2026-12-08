import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app import policy


@dataclass
class Ctx:
    """Trusted context, built by our server. The LLM can never set any of this."""
    con: sqlite3.Connection
    user_id: str
    request_id: str        # one per user message; the basis of idempotency
    now: datetime


# ---------- argument schemas (extra fields are rejected) ----------
class OrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: int = Field(ge=1000, le=9999)


class RefundArgs(OrderArgs):
    item_id: int = Field(ge=1)


# ---------- helpers ----------
def _ts(ctx):
    return ctx.now.isoformat(timespec="seconds")


def _audit(ctx, actor, event, details):
    ctx.con.execute(
        "INSERT INTO audit_log (ts, actor, event, details_json) VALUES (?,?,?,?)",
        (_ts(ctx), actor, event, json.dumps(details)))


def _order(ctx, order_id):
    return ctx.con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def _result(d: policy.Decision, **extra):
    return {"ok": d.outcome == "allow", "code": d.reason,
            "outcome": policy.OUTCOME_LABEL[d.outcome], **extra}


def _pending_exists(ctx, kind, order_id, item_id=None):
    sql = ("SELECT 1 FROM pending_actions WHERE type=? AND order_id=? "
           "AND status IN ('pending','approved')")
    params = [kind, order_id]
    if item_id is not None:
        sql += " AND json_extract(payload_json,'$.item_id')=?"
        params.append(item_id)
    return ctx.con.execute(sql, params).fetchone() is not None


def _idempotent(ctx, tool, args, run):
    key = f"{ctx.request_id}:{tool}:{args.model_dump_json()}"
    row = ctx.con.execute("SELECT response_json FROM idempotency_keys WHERE key=?",
                          (key,)).fetchone()
    if row:
        return json.loads(row["response_json"])      # replay, no new effect
    result = run()
    ctx.con.execute("INSERT INTO idempotency_keys VALUES (?,?,?)",
                    (key, json.dumps(result), _ts(ctx)))
    ctx.con.commit()
    return result


# ---------- decisions shared by "check" and "propose" ----------
def _cancel_decision(ctx, args):
    d = policy.can_cancel(_order(ctx, args.order_id), ctx.user_id)
    if d.outcome == "allow" and _pending_exists(ctx, "cancel", args.order_id):
        return policy.Decision("deny", "CANCEL_ALREADY_PENDING")
    return d


def _refund_decision(ctx, args):
    order = _order(ctx, args.order_id)
    item = ctx.con.execute("SELECT * FROM order_items WHERE id=?", (args.item_id,)).fetchone()
    refunds = ctx.con.execute("SELECT * FROM refunds WHERE order_id=?",
                              (args.order_id,)).fetchall()
    d = policy.can_refund(order, item, refunds, ctx.user_id, ctx.now)
    if d.outcome == "allow" and _pending_exists(ctx, "refund", args.order_id, args.item_id):
        return policy.Decision("deny", "REFUND_ALREADY_PENDING")
    return d


# ---------- READ tools ----------
def get_order(ctx, args: OrderArgs):
    order = _order(ctx, args.order_id)
    d = policy.can_view_order(order, ctx.user_id)
    if d.outcome != "allow":
        return _result(d)
    items = [dict(r) for r in ctx.con.execute(
        "SELECT id, name, price_inr, final_sale FROM order_items WHERE order_id=?",
        (args.order_id,))]
    return _result(d, data={"order_id": order["id"], "status": order["status"],
                            "delivered_at": order["delivered_at"], "items": items})


def get_shipment_status(ctx, args: OrderArgs):
    d = policy.can_view_order(_order(ctx, args.order_id), ctx.user_id)
    if d.outcome != "allow":
        return _result(d)
    s = ctx.con.execute("SELECT * FROM shipments WHERE order_id=?",
                        (args.order_id,)).fetchone()
    return _result(d, data=dict(s) if s else {"status": "not_shipped_yet"})


def check_refund_eligibility(ctx, args: RefundArgs):
    return _result(_refund_decision(ctx, args))


# ---------- PROPOSE tools (create a pending action, never execute) ----------
def propose_cancellation(ctx, args: OrderArgs):
    def run():
        d = _cancel_decision(ctx, args)
        _audit(ctx, "policy", "cancel_checked", {"order": args.order_id, "code": d.reason})
        if d.outcome != "allow":
            return _result(d)
        aid = "act_" + uuid.uuid4().hex[:6]
        ctx.con.execute(
            "INSERT INTO pending_actions (id,type,order_id,payload_json,status,created_at)"
            " VALUES (?,?,?,?,'pending',?)",
            (aid, "cancel", args.order_id,
             json.dumps({"user_id": ctx.user_id, "policy_reason": d.reason}), _ts(ctx)))
        _audit(ctx, "agent", "action_proposed", {"action_id": aid, "type": "cancel"})
        return _result(d, action_id=aid)
    return _idempotent(ctx, "propose_cancellation", args, run)


def propose_refund(ctx, args: RefundArgs):
    def run():
        d = _refund_decision(ctx, args)
        _audit(ctx, "policy", "refund_checked",
               {"order": args.order_id, "item": args.item_id, "code": d.reason})
        if d.outcome != "allow":
            return _result(d)
        price = ctx.con.execute("SELECT price_inr FROM order_items WHERE id=?",
                                (args.item_id,)).fetchone()["price_inr"]
        aid = "act_" + uuid.uuid4().hex[:6]
        ctx.con.execute(
            "INSERT INTO pending_actions (id,type,order_id,payload_json,status,created_at)"
            " VALUES (?,?,?,?,'pending',?)",
            (aid, "refund", args.order_id,
             json.dumps({"user_id": ctx.user_id, "item_id": args.item_id,
                         "amount_inr": price, "policy_reason": d.reason}), _ts(ctx)))
        _audit(ctx, "agent", "action_proposed", {"action_id": aid, "type": "refund"})
        return _result(d, action_id=aid)
    return _idempotent(ctx, "propose_refund", args, run)


# ---------- registry: the ONLY way the LLM reaches any of this ----------
TOOLS = {
    "get_order": (OrderArgs, get_order),
    "get_shipment_status": (OrderArgs, get_shipment_status),
    "check_refund_eligibility": (RefundArgs, check_refund_eligibility),
    "propose_cancellation": (OrderArgs, propose_cancellation),
    "propose_refund": (RefundArgs, propose_refund),
}


def call_tool(ctx: Ctx, name: str, raw_args: dict):
    if name not in TOOLS:
        return {"ok": False, "code": "UNKNOWN_TOOL"}
    model, fn = TOOLS[name]
    try:
        args = model(**raw_args)
    except ValidationError:
        return {"ok": False, "code": "INVALID_ARGUMENTS"}
    return fn(ctx, args)