CREATE TABLE customers (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT NOT NULL
);

CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(id),
  status TEXT NOT NULL CHECK (status IN
    ('placed','processing','shipped','delivered','cancelled')),
  placed_at TEXT NOT NULL,
  delivered_at TEXT,
  total_inr INTEGER NOT NULL
);

CREATE TABLE order_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id),
  name TEXT NOT NULL,
  price_inr INTEGER NOT NULL,
  final_sale INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE shipments (
  order_id INTEGER PRIMARY KEY REFERENCES orders(id),
  carrier TEXT NOT NULL,
  tracking_no TEXT NOT NULL,
  status TEXT NOT NULL,
  last_update TEXT NOT NULL
);

CREATE TABLE refunds (
  id TEXT PRIMARY KEY,
  order_id INTEGER NOT NULL REFERENCES orders(id),
  item_id INTEGER NOT NULL REFERENCES order_items(id),
  amount_inr INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN
    ('pending_approval','approved','rejected','executed')),
  created_at TEXT NOT NULL
);

CREATE TABLE pending_actions (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL CHECK (type IN ('cancel','refund')),
  order_id INTEGER NOT NULL,
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','approved','rejected','executed','failed')),
  created_at TEXT NOT NULL,
  decided_at TEXT,
  decided_by TEXT
);

CREATE TABLE audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  actor TEXT NOT NULL,          -- 'agent' | 'policy' | 'human:<id>' | 'system'
  event TEXT NOT NULL,
  details_json TEXT NOT NULL
);

CREATE TABLE idempotency_keys (
  key TEXT PRIMARY KEY,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE conversation_state (
  session_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  state TEXT NOT NULL,
  data_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);