import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from sales_etl.pipeline import run, report

ROOT = Path(__file__).resolve().parents[1]
CUSTOMERS = ROOT / "data/customers.csv"
ORDERS = ROOT / "data/orders.csv"

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "sales.db"

    def query(self, sql):
        with sqlite3.connect(self.db) as db:
            return db.execute(sql).fetchall()

    def test_quality_and_counts(self):
        result = run(self.db, CUSTOMERS, ORDERS)
        self.assertEqual((result["input_rows"], result["accepted_rows"], result["rejected_rows"]), (10, 6, 4))
        self.assertEqual(self.query("SELECT COUNT(*) FROM orders"), [(6,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM rejected_rows"), [(4,)])

    def test_repeat_is_idempotent(self):
        run(self.db, CUSTOMERS, ORDERS)
        result = run(self.db, CUSTOMERS, ORDERS)
        self.assertEqual((result["inserted_orders"], result["updated_orders"]), (0, 0))
        self.assertEqual(self.query("SELECT COUNT(*) FROM orders"), [(6,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM runs"), [(2,)])

    def test_incremental_update_and_insert(self):
        run(self.db, CUSTOMERS, ORDERS)
        result = run(self.db, CUSTOMERS, ROOT / "examples/orders_incremental.csv")
        self.assertEqual((result["inserted_orders"], result["updated_orders"]), (1, 1))
        self.assertEqual(self.query("SELECT quantity FROM orders WHERE order_id='O001'"), [(3,)])

    def test_report(self):
        run(self.db, CUSTOMERS, ORDERS)
        output = Path(self.temp.name) / "report.csv"
        self.assertEqual(report(self.db, output), 4)
        with output.open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["revenue_usd"], "55.00")
        self.assertEqual(sum(float(r["revenue_usd"]) for r in rows), 393.99)

    def test_invalid_header_does_not_change_existing_database(self):
        run(self.db, CUSTOMERS, ORDERS)
        bad = Path(self.temp.name) / "bad.csv"
        bad.write_text("wrong,columns\na,b\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            run(self.db, CUSTOMERS, bad)
        self.assertEqual(self.query("SELECT COUNT(*) FROM runs"), [(1,)])

    def test_invalid_prices_are_quarantined(self):
        bad = Path(self.temp.name) / "bad.csv"
        bad.write_text("order_id,customer_id,order_date,category,quantity,unit_price\n"
                       "X1,C001,2026-01-01,Books,1,NaN\n"
                       "X2,C001,2026-01-01,Books,1,1.001\n"
                       "X3,C001,2026-01-01,Books,1,-1\n", encoding="utf-8")
        result = run(self.db, CUSTOMERS, bad)
        self.assertEqual(result["rejected_rows"], 3)
        self.assertEqual(result["inserted_orders"], 0)

if __name__ == "__main__":
    unittest.main()
