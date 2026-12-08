import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

NOW = datetime(2026, 12, 1, 12, 0)          # frozen "current time"
DB_PATH = Path("data/support.db")
SCHEMA = Path(__file__).with_name("schema.sql")

PRODUCTS = [
    ("Wireless Mouse", 899), ("Phone Case", 399), ("Bluetooth Speaker", 2499),
    ("Running Shoes", 3999), ("Laptop Stand", 1799), ("Smartwatch", 8999),
    ("Backpack", 1499), ("Desk Lamp", 1299),
]
STATUSES = ["placed", "processing", "shipped", "delivered", "cancelled"]
WEIGHTS = [15, 15, 20, 40, 10]


def seed(db_path=DB_PATH, n_customers=20, n_orders=100, seed_value=42):
    rng = random.Random(seed_value)
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA.read_text())

    for i in range(1, n_customers + 1):
        con.execute("INSERT INTO customers VALUES (?,?,?)",
                    (f"cust_{i:02d}", f"Customer {i}", f"user{i}@example.com"))

    for n in range(n_orders):
        order_id = 1000 + n
        cust = f"cust_{rng.randint(1, n_customers):02d}"
        status = rng.choices(STATUSES, WEIGHTS)[0]

        delivered_at = None
        if status == "delivered":
            delivered_dt = NOW - timedelta(days=rng.randint(1, 60))
            placed_dt = delivered_dt - timedelta(days=4)
            delivered_at = delivered_dt.isoformat()
        else:
            placed_dt = NOW - timedelta(days=rng.randint(0, 10))

        items = []
        for _ in range(rng.randint(1, 3)):
            name, price = rng.choice(PRODUCTS)
            items.append((name, price, 1 if rng.random() < 0.1 else 0))
        total = sum(p for _, p, _ in items)

        con.execute("INSERT INTO orders VALUES (?,?,?,?,?,?)",
                    (order_id, cust, status, placed_dt.isoformat(),
                     delivered_at, total))

        item_ids = []
        for name, price, final in items:
            cur = con.execute(
                "INSERT INTO order_items (order_id,name,price_inr,final_sale)"
                " VALUES (?,?,?,?)", (order_id, name, price, final))
            item_ids.append((cur.lastrowid, price))

        if status in ("shipped", "delivered"):
            con.execute("INSERT INTO shipments VALUES (?,?,?,?,?)",
                        (order_id, rng.choice(["BlueDart", "Delhivery", "Ecom"]),
                         f"TRK{order_id}IN",
                         "delivered" if status == "delivered" else "in_transit",
                         (delivered_at or NOW.isoformat())))

        # ~8% of delivered orders already have a refund (for duplicate tests)
        if status == "delivered" and rng.random() < 0.08:
            item_id, price = item_ids[0]
            con.execute("INSERT INTO refunds VALUES (?,?,?,?,?,?)",
                        (f"ref_seed_{order_id}", order_id, item_id, price,
                         "executed", NOW.isoformat()))

    con.commit()
    con.close()
    print(f"Seeded {n_orders} orders into {db_path}")


if __name__ == "__main__":
    seed()