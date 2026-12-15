# Sales Data Engineering Project

A complete local ETL project for an online store. It loads customer and order CSV files, checks data quality, stores clean records in SQLite, and produces a monthly sales report. It uses only the Python standard library.

## What you will learn

- **Extract** data from CSV files.
- **Transform** records by validating dates, quantities, prices and customer IDs.
- **Load** clean data into a relational database with primary and foreign keys.
- Process new or corrected orders without duplicating existing orders.
- Quarantine invalid rows and track each run.
- Query business metrics with SQL and export a report.

## Requirements

Python 3.10 or newer. No pip packages, cloud account or paid service is required. SQLite is included with standard Python installations. Extract the ZIP before running commands.

## Quick start on Windows

1. Install Python from https://www.python.org/downloads/ if needed. Enable the option to add Python to PATH during installation.
2. Extract the ZIP and open PowerShell in the `sales-data-engineering` folder.
3. Check Python and run the project.

```powershell
python --version
python -m sales_etl demo
python -m unittest discover -s tests -v
```

If your installation uses the Python launcher, replace `python` with `py`.

## Quick start on macOS or Linux

Open a terminal in the extracted project folder.

```bash
python3 --version
python3 -m sales_etl demo
python3 -m unittest discover -s tests -v
```

## Expected result

On a fresh database the demo reads 10 orders, accepts 6 and quarantines 4. It creates or updates `output/sales.db` and writes `output/monthly_sales.csv`. The included output is a completed example, so a repeat run inserts zero new orders. The report totals USD 393.99 before the incremental example.

| Month | Category | Orders | Units | Revenue USD |
|---|---|---:|---:|---:|
| 2026-01 | Books | 2 | 5 | 55.00 |
| 2026-01 | Electronics | 1 | 1 | 120.00 |
| 2026-02 | Electronics | 1 | 2 | 150.00 |
| 2026-02 | Home | 2 | 3 | 68.99 |

## Project files

| Path | Purpose |
|---|---|
| sales_etl/pipeline.py | Validation, database loading and reporting |
| sales_etl/__main__.py | Command-line interface |
| data/customers.csv | Customer source data |
| data/orders.csv | Order source data including deliberate errors |
| examples/orders_incremental.csv | New and corrected orders |
| examples/analytics.sql | SQL queries for analysis and audit |
| tests/test_pipeline.py | Automated tests |
| output/sales.db | Example SQLite database |
| output/monthly_sales.csv | Example report |
| run_pipeline.ps1 | Windows scheduling wrapper |
| run_pipeline.sh | macOS/Linux scheduling wrapper |

## Run individual steps

```bash
python -m sales_etl run
python -m sales_etl report
```

Use `python3` on macOS/Linux where needed. Supply your own files using the same column headers.

```bash
python -m sales_etl run --customers data/customers.csv --orders examples/orders_incremental.csv --db output/sales.db
python -m sales_etl report --db output/sales.db --output output/monthly_sales.csv
```

The incremental example changes O001 and inserts O010 on the first run. Repeating it makes no further order changes. Orders absent from a later file remain in the database. Existing customer IDs are updated from the customer file. Each run is recorded, including repeated runs. Within an input file the first valid occurrence of an order ID wins.

## Inspect the database

Python can query SQLite without installing a separate command-line tool.

```bash
python -c "import sqlite3; db=sqlite3.connect('output/sales.db'); print(db.execute('SELECT * FROM runs').fetchall()); db.close()"
python -c "import sqlite3; db=sqlite3.connect('output/sales.db'); print(db.execute('SELECT line_number, reason FROM rejected_rows').fetchall()); db.close()"
```

Open `examples/analytics.sql` in a SQLite-compatible database viewer for revenue by month, region and pipeline history. Prices are stored as integer cents to avoid rounding errors in order totals. The sample uses USD throughout.

## Schedule the pipeline

For Windows Task Scheduler, create a daily task with Program `powershell.exe` and arguments `-NoProfile -File "C:\\path\\to\\sales-data-engineering\\run_pipeline.ps1"`. Set the path to your extracted folder. The task account must have access to Python and write access to the output folder. If PowerShell script execution is restricted, schedule Python directly with arguments `-m sales_etl demo` and set Start in to the project folder.

For cron, an example daily schedule at 9 AM in the machine's timezone is below. Replace paths with your actual project and Python paths.

```cron
0 9 * * * /path/to/sales-data-engineering/run_pipeline.sh >> /path/to/sales-data-engineering/pipeline.log 2>&1
```

## Quality and failure handling

Invalid order rows are stored in `rejected_rows` with the source line and reason. A missing required column or invalid customer file stops the run with a nonzero exit code. Database changes for a run are committed together. The report is generated after the database commit, so a report write failure can be resolved by running the report command again.

## Reset

To start fresh without deleting the included example, use a new database path.

```bash
python -m sales_etl demo --db output/fresh.db --output output/fresh_report.csv
```

## Scope

This is a working educational local pipeline using synthetic data. It reads CSV files into memory and uses a single SQLite database. For large or concurrent production workloads, use streaming or batch ingestion, a managed warehouse, orchestration, monitoring, access controls and backups. Scheduling examples are provided for installation on your machine and are not automatically enabled.
