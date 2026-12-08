import sqlite3

con = sqlite3.connect("data/support.db")
con.row_factory = sqlite3.Row

def show(title, sql):
    print(f"\n=== {title} ===")
    for r in con.execute(sql).fetchall():
        print(dict(r))

show("Cancellable (placed/processing)",
     "SELECT id, customer_id, status FROM orders "
     "WHERE status IN ('placed','processing') LIMIT 6")

show("Shipped (cancel should be denied)",
     "SELECT id, customer_id, status FROM orders WHERE status='shipped' LIMIT 4")

show("Delivered within 30 days, refundable, cheap item",
     "SELECT o.id AS order_id, o.customer_id, o.delivered_at, i.id AS item_id, "
     "i.name, i.price_inr, i.final_sale FROM orders o "
     "JOIN order_items i ON i.order_id=o.id "
     "WHERE o.status='delivered' AND o.delivered_at >= '2026-11-01' "
     "AND i.final_sale=0 AND i.price_inr<=5000 LIMIT 8")

show("Delivered but window expired",
     "SELECT id, customer_id, delivered_at FROM orders "
     "WHERE status='delivered' AND delivered_at < '2026-10-31' LIMIT 4")

show("Final-sale items",
     "SELECT o.id AS order_id, o.customer_id, i.id AS item_id, i.name "
     "FROM orders o JOIN order_items i ON i.order_id=o.id "
     "WHERE o.status='delivered' AND i.final_sale=1 LIMIT 4")

show("Expensive items (escalation)",
     "SELECT o.id AS order_id, o.customer_id, i.id AS item_id, i.price_inr "
     "FROM orders o JOIN order_items i ON i.order_id=o.id "
     "WHERE o.status='delivered' AND i.price_inr>5000 "
     "AND o.delivered_at >= '2026-11-01' LIMIT 4")

show("Already refunded",
     "SELECT order_id, item_id, status FROM refunds LIMIT 4")