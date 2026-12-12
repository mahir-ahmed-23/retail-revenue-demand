"""Reconcile both weekly SQL queries locally and optionally verify a cloud CSV export."""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

import duckdb
import sqlglot
from sqlglot import exp

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "processed"
NOTEBOOK = HERE.parent / "notebooks" / "reconcile_sales.py"
REPORT = HERE / "results" / "weekly_reconciliation.json"
LINES = {
    "invoice": "VARCHAR",
    "sku": "VARCHAR",
    "order_date": "DATE",
    "week": "DATE",
    "units": "BIGINT",
    "amount_pence": "BIGINT",
    "is_return": "INTEGER",
}
WEEKLY = {
    "week": "DATE",
    "sku": "VARCHAR",
    "units": "BIGINT",
    "return_units": "BIGINT",
    "gross_pence": "BIGINT",
    "return_pence": "BIGINT",
    "orders": "BIGINT",
}


def local_queries() -> dict[str, str]:
    """Parse each original dialect and map its calendar semantics to DuckDB."""
    assignments = [
        ast.literal_eval(node.value)
        for node in ast.parse(NOTEBOOK.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "WEEKLY_SQL" for t in node.targets)
    ]
    queries = {}
    for dialect in ("bigquery", "databricks"):
        sql = (HERE / f"weekly_{dialect}.sql").read_text(encoding="utf-8")
        if dialect == "databricks" and [s.strip() for s in assignments] != [
            sql.strip()
        ]:
            raise ValueError("Notebook and standalone Databricks SQL differ")
        tree = sqlglot.parse_one(sql, read=dialect)
        if dialect == "bigquery":
            # BigQuery WEEK defaults to Sunday. DuckDB WEEK starts on Monday.
            truncation = tree.find(exp.DateTrunc)
            if truncation is None or truncation.args["unit"].name.upper() != "ISOWEEK":
                raise ValueError("Expected Monday-based GoogleSQL ISOWEEK")
            truncation.set("unit", exp.Literal.string("WEEK"))
        queries[dialect] = tree.sql(
            dialect="duckdb", unsupported_level=sqlglot.ErrorLevel.RAISE
        )
    return queries


def load_csv(db, path: Path, columns: dict[str, str], table: str) -> None:
    # Types preserve leading zeros and keep cash denominated in integer pence.
    csv = db.read_csv(str(path), header=True, all_varchar=True)
    if csv.columns != list(columns):
        raise ValueError(f"Unexpected CSV schema in {path.name}: {csv.columns}")
    # DuckDB can round a decimal field while reading BIGINT. Reject it before casting.
    projections = []
    for field, kind in columns.items():
        if kind in {"INTEGER", "BIGINT"}:
            projections.append(
                f"CASE WHEN regexp_full_match({field}, '[0-9]+') "
                f"THEN {field}::{kind} ELSE error('Expected whole number in {field}') "
                f"END AS {field}"
            )
        else:
            projections.append(f"{field}::{kind} AS {field}")
    csv.project(", ".join(projections)).create(table)


def compare(db, label: str) -> dict[str, int]:
    columns = [
        field[0] for field in db.execute("SELECT * FROM actual LIMIT 0").description
    ]
    if columns != list(WEEKLY):
        raise ValueError(f"Unexpected columns for {label}: {columns}")
    extra, missing = db.execute("""
        SELECT
          (SELECT COUNT(*) FROM (TABLE actual EXCEPT ALL TABLE expected)),
          (SELECT COUNT(*) FROM (TABLE expected EXCEPT ALL TABLE actual))
    """).fetchone()
    if extra or missing:
        raise ValueError(f"{label} has {extra} extra and {missing} missing rows")
    return {"extra_rows": extra, "missing_rows": missing}


def reconcile(
    lines: Path, weekly: Path, queries: dict, export: Path | None = None
) -> dict:
    with duckdb.connect(config={"threads": 2}) as db:
        load_csv(db, lines, LINES, "source_lines")
        load_csv(db, weekly, WEEKLY, "expected")
        invalid = db.execute("""
            SELECT COUNT(*) FROM source_lines
            WHERE (
              regexp_full_match(sku, '[0-9]{5}[A-Z]{0,2}')
              AND ((is_return = 0 AND regexp_full_match(invoice, '[0-9]+'))
                   OR (is_return = 1 AND regexp_full_match(invoice, 'C[0-9]+')))
              AND week = date_trunc('week', order_date)
              AND units > 0 AND amount_pence > 0
            ) IS NOT TRUE
        """).fetchone()[0]
        if invalid:
            raise ValueError(f"{lines.name} contains {invalid} invalid rows")
        db.execute("CREATE SCHEMA retail")
        db.execute("CREATE VIEW retail.transactions AS SELECT * FROM source_lines")
        db.execute("CREATE VIEW retail_transactions AS SELECT * FROM source_lines")
        comparisons = {}
        for dialect, query in queries.items():
            db.execute("CREATE OR REPLACE TEMP TABLE actual AS " + query)
            comparisons[dialect] = compare(db, dialect)
        result = db.execute("""
            SELECT
              (SELECT COUNT(*) FROM source_lines) AS retained_lines,
              (SELECT COUNT(DISTINCT invoice) FROM source_lines WHERE is_return = 0) AS invoices,
              COUNT(*) AS observed_product_weeks,
              COUNT(DISTINCT sku) AS distinct_product_codes,
              COUNT(DISTINCT week) AS observed_weeks,
              SUM(units) AS units, SUM(return_units) AS return_units,
              SUM(gross_pence) AS gross_pence, SUM(return_pence) AS return_pence
            FROM actual
        """)
        totals = dict(
            zip([c[0] for c in result.description], result.fetchone(), strict=True)
        )
        if export is not None:
            db.execute("DROP TABLE actual")
            load_csv(db, export, WEEKLY, "actual")
            compare(db, export.name)
            print(
                f"Supplied export matches all {totals['observed_product_weeks']:,} rows"
            )
        return {"totals": totals, "local_checks": comparisons}


def run(args: argparse.Namespace) -> None:
    queries = local_queries()
    edges = HERE / "fixtures"
    fixture = reconcile(
        edges / "retail_edges.csv", edges / "retail_expected.csv", queries
    )
    print("Retail boundary fixtures passed")
    if args.fixtures_only:
        return
    full = reconcile(
        DATA / "transactions.csv.gz", DATA / "weekly_all.csv.gz", queries, args.export
    )
    for control in (
        DATA / "source_audit.json",
        HERE / "results" / "spark_reconciliation.json",
    ):
        record = json.loads(control.read_text(encoding="utf-8"))
        if record.get("extra_rows", 0) or record.get("missing_rows", 0):
            raise ValueError(f"Unresolved differences in {control.name}")
        for key, value in full["totals"].items():
            if value != record[key]:
                raise ValueError(
                    f"{key} disagrees with {control.name}: {value} vs {record[key]}"
                )
    report = {
        "execution": "DuckDB after SQLGlot dialect conversion, without cloud execution",
        "duckdb": duckdb.__version__,
        "sqlglot": sqlglot.__version__,
        "fixture": fixture,
        "uci": full,
    }
    if args.write:
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    else:
        # Keep tool versions for provenance. Compare the results across runtimes.
        saved = json.loads(REPORT.read_text(encoding="utf-8"))
        for subset in ("fixture", "uci"):
            if report[subset] != saved[subset]:
                raise ValueError(f"Local {subset} results differ from the saved report")
    print(
        f"Both weekly queries match all {full['totals']['observed_product_weeks']:,} rows"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--fixtures-only", action="store_true", help="Test boundary conditions only"
    )
    mode.add_argument(
        "--export", type=Path, help="Also compare a seven-column weekly CSV export"
    )
    mode.add_argument(
        "--write", action="store_true", help="Replace the reviewed summary"
    )
    run(parser.parse_args())
