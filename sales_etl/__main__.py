import argparse
import json
import sqlite3
from .pipeline import run, report

def main():
    parser = argparse.ArgumentParser(description="Sales data ETL pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "demo"):
        p = sub.add_parser(name)
        p.add_argument("--db", default="output/sales.db")
        p.add_argument("--customers", default="data/customers.csv")
        p.add_argument("--orders", default="data/orders.csv")
        if name == "demo":
            p.add_argument("--output", default="output/monthly_sales.csv")
    p = sub.add_parser("report")
    p.add_argument("--db", default="output/sales.db")
    p.add_argument("--output", default="output/monthly_sales.csv")
    args = parser.parse_args()
    try:
        if args.command in ("run", "demo"):
            print(json.dumps(run(args.db, args.customers, args.orders), indent=2))
        if args.command in ("report", "demo"):
            count = report(args.db, args.output)
            print(f"Wrote {count} report rows to {args.output}")
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Error: {exc}\n")

if __name__ == "__main__":
    main()
