import csv
import json
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
 customer_id TEXT PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
 order_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES customers(customer_id),
 order_date TEXT NOT NULL, category TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity > 0),
 unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents >= 0)
);
CREATE TABLE IF NOT EXISTS runs (
 run_id INTEGER PRIMARY KEY, started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 input_rows INTEGER NOT NULL, accepted_rows INTEGER NOT NULL, rejected_rows INTEGER NOT NULL,
 inserted_orders INTEGER NOT NULL, updated_orders INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS rejected_rows (
 run_id INTEGER NOT NULL REFERENCES runs(run_id), line_number INTEGER NOT NULL,
 reason TEXT NOT NULL, raw_json TEXT NOT NULL
);
"""

def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

def read_csv(path, required):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
            raise ValueError(f"{path}: required columns are {', '.join(required)}")
        return [(reader.line_num, row) for row in reader]

def clean(row, key):
    value = row.get(key)
    if value is None or not value.strip():
        raise ValueError(f"missing {key}")
    return value.strip()

def validate_order(row, customer_ids):
    oid = clean(row, "order_id")
    cid = clean(row, "customer_id")
    if cid not in customer_ids:
        raise ValueError("unknown customer_id")
    day = clean(row, "order_date")
    try:
        parsed = date.fromisoformat(day)
        if parsed.isoformat() != day:
            raise ValueError()
    except ValueError:
        raise ValueError("invalid order_date (use YYYY-MM-DD)") from None
    category = clean(row, "category")
    try:
        quantity = int(clean(row, "quantity"))
        if not 0 < quantity <= 1000000:
            raise ValueError()
    except ValueError:
        raise ValueError("invalid quantity") from None
    try:
        price = Decimal(clean(row, "unit_price"))
        if not price.is_finite() or not 0 <= price <= 1000000 or price != price.quantize(Decimal("0.01")):
            raise ValueError()
        cents = int(price * 100)
    except (ValueError, InvalidOperation):
        raise ValueError("invalid unit_price") from None
    return oid, cid, day, category, quantity, cents

def run(db_path, customers_path, orders_path):
    customers = read_csv(customers_path, ("customer_id", "name", "region"))
    orders = read_csv(orders_path, ("order_id", "customer_id", "order_date", "category", "quantity", "unit_price"))
    customer_values = []
    ids = set()
    for line, row in customers:
        values = tuple(clean(row, k) for k in ("customer_id", "name", "region"))
        if values[0] in ids:
            raise ValueError(f"duplicate customer_id at line {line}")
        ids.add(values[0])
        customer_values.append(values)
    db = connect(db_path)
    try:
        with db:
            db.executemany("""INSERT INTO customers VALUES (?,?,?)
              ON CONFLICT(customer_id) DO UPDATE SET name=excluded.name, region=excluded.region""", customer_values)
            known = {r[0] for r in db.execute("SELECT customer_id FROM customers")}
            seen, rejected, valid = set(), [], []
            for line, row in orders:
                try:
                    values = validate_order(row, known)
                    if values[0] in seen:
                        raise ValueError("duplicate order_id in input")
                    seen.add(values[0])
                    valid.append(values)
                except ValueError as exc:
                    rejected.append((line, str(exc), json.dumps(row, ensure_ascii=False)))
            inserted = updated = 0
            for values in valid:
                old = db.execute("SELECT * FROM orders WHERE order_id=?", (values[0],)).fetchone()
                if old is None:
                    inserted += 1
                elif old != values:
                    updated += 1
                else:
                    continue
                db.execute("""INSERT INTO orders VALUES (?,?,?,?,?,?)
                  ON CONFLICT(order_id) DO UPDATE SET customer_id=excluded.customer_id,
                  order_date=excluded.order_date, category=excluded.category,
                  quantity=excluded.quantity, unit_price_cents=excluded.unit_price_cents""", values)
            cursor = db.execute("""INSERT INTO runs
              (input_rows,accepted_rows,rejected_rows,inserted_orders,updated_orders)
              VALUES (?,?,?,?,?)""", (len(orders), len(valid), len(rejected), inserted, updated))
            run_id = cursor.lastrowid
            db.executemany("INSERT INTO rejected_rows VALUES (?,?,?,?)",
                           [(run_id, *r) for r in rejected])
        return dict(run_id=run_id, input_rows=len(orders), accepted_rows=len(valid),
                    rejected_rows=len(rejected), inserted_orders=inserted, updated_orders=updated)
    finally:
        db.close()

def report(db_path, output_path):
    if not Path(db_path).is_file():
        raise FileNotFoundError("Database missing. Run the pipeline first.")
    db = connect(db_path)
    try:
        rows = db.execute("""SELECT substr(order_date,1,7) AS month, category,
          COUNT(*) AS orders, SUM(quantity) AS units, SUM(quantity * unit_price_cents) AS revenue_cents
          FROM orders GROUP BY month, category ORDER BY month, category""").fetchall()
    finally:
        db.close()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["month", "category", "orders", "units", "revenue_usd"])
        for month, category, count, units, cents in rows:
            writer.writerow([month, category, count, units, f"{cents // 100}.{cents % 100:02d}"])
    return len(rows)
