"""Run the GA4 funnel locally using Google's single-day Iceberg export.

No raw tracking data is saved in the repository. The public input is pinned by
SHA-256 and may also be supplied as a local path. The BigQuery-specific source
projection is the only part of the funnel changed for local SQL execution.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import tempfile
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from urllib.request import urlopen

import duckdb
import sqlglot

HERE = Path(__file__).resolve().parent
SQL = HERE / "ga4_funnel_bigquery.sql"
REPORT = HERE / "results" / "ga4_funnel.json"
URL = (
    "https://storage.googleapis.com/lakehouse-public-data/"
    "ga4_obfuscated_sample_ecommerce/events_20210131/1nwbba6a9sdeqcm2/"
    "data/00000-0-71894f14-e510-4ea1-b5ff-9fc83f0b92d7-0-00001.parquet"
)
SHA256 = "97d494888388ae9ba780d0bfa195abfc4ae044d95c4f55c54067d3585d8fa618"
STAGES = ("product_view", "add_to_cart", "begin_checkout", "purchase")
EVENTS = ("view_item", *STAGES[1:])
MISSING = {"", "<other>", "(not set)", "null"}
FIXTURE = {
    "source_events": 34,
    "valid_events": 29,
    "observed_visitor_ids": 7,
    "purchase_events": 7,
    "purchase_events_missing_id": 3,
    "identifiable_order_ids": 2,
    "repeated_purchase_ids_beyond_first": 2,
    "sessions": 9,
    "purchase_sessions_any_path": 4,
    "product_view": 7,
    "add_to_cart": 4,
    "begin_checkout": 3,
    "purchase": 2,
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def independently_count(rows: list[tuple]) -> dict[str, int]:
    """Group rows by visitor, session and timestamp. Advance at most once per time."""
    grouped = defaultdict(lambda: defaultdict(set))
    orders = []
    visitors = set()
    valid = 0
    for visitor, session, ts, event, order_id in rows:
        if (
            (visitor or "").strip().lower() in MISSING
            or (session or 0) <= 0
            or (ts or 0) <= 0
        ):
            continue
        visitors.add(visitor)
        valid += 1
        grouped[visitor, session][ts].add(event)
        if event == "purchase":
            orders.append((order_id or "").strip())
    known = [oid for oid in orders if oid.lower() not in MISSING]
    counts = dict.fromkeys(STAGES, 0)
    any_purchase = 0
    for timeline in grouped.values():
        index = 0
        any_purchase += any("purchase" in names for names in timeline.values())
        for ts in sorted(timeline):
            if EVENTS[index] in timeline[ts]:
                counts[STAGES[index]] += 1
                index += 1
                if index == len(STAGES):
                    break
    return {
        "source_events": len(rows),
        "valid_events": valid,
        "observed_visitor_ids": len(visitors),
        "purchase_events": len(orders),
        "purchase_events_missing_id": len(orders) - len(known),
        "identifiable_order_ids": len(set(known)),
        "repeated_purchase_ids_beyond_first": len(known) - len(set(known)),
        "sessions": len(grouped),
        "purchase_sessions_any_path": any_purchase,
        **counts,
    }


def calculate(db, common_sql: str) -> dict[str, int]:
    result = db.execute("WITH " + common_sql)
    metrics = dict(
        zip([col[0] for col in result.description], result.fetchone(), strict=True)
    )
    rows = db.execute(
        "SELECT visitor_id, session_id, event_us, event_name, transaction_id FROM raw_events"
    ).fetchall()
    independent = independently_count(rows)
    require(
        metrics == independent,
        f"SQL and independent counts differ: {metrics} vs {independent}",
    )
    return metrics


def load_day(db, path: Path) -> None:
    require(
        hashlib.sha256(path.read_bytes()).hexdigest() == SHA256,
        "Google sample differs from the pinned Parquet. Review the source before proceeding.",
    )
    db.execute(
        """
        CREATE OR REPLACE TEMP TABLE raw_events AS
        SELECT
            user_pseudo_id AS visitor_id,
            event_params['ga_session_id'].int_value AS session_id,
            event_timestamp AS event_us,
            event_name,
            ecommerce.transaction_id AS transaction_id
        FROM read_parquet(?)
        WHERE event_date = '20210131'
    """,
        [str(path)],
    )


def summarize(metrics: dict[str, int]) -> dict:
    steps = []
    for start, end in pairwise(STAGES):
        n, k = metrics[start], metrics[end]
        steps.append(
            {
                "from": start,
                "to": end,
                "starting_sessions": n,
                "continuing_sessions": k,
                "lost_sessions": n - k,
                "drop_pct": round((n - k) * 100 / n, 2) if n else None,
            }
        )
    return {
        "source": "Google Cloud Lakehouse, GA4 obfuscated sample ecommerce",
        "date": "2021-01-31",
        "url": URL,
        "sha256": SHA256,
        "execution": "DuckDB on Google Parquet, verified with a separate Python event scan",
        "bigquery_service_run": False,
        "counts": metrics,
        "transitions": steps,
        "view_to_purchase_pct": round(
            100 * metrics["purchase"] / metrics["product_view"], 2
        ),
        "limits": [
            "Observed session keys on a single day. Sessions may cross the daily boundary.",
            "Only strictly increasing timestamps qualify. Product identity may change within a session.",
            "Purchase events lack usable transaction IDs. Unique order and revenue claims are excluded.",
            "This Google sample is separate from UCI retail sales.",
        ],
    }


def run(db, args) -> None:
    query = SQL.read_text(encoding="utf-8")
    sqlglot.parse_one(query, read="bigquery")
    marker = "-- Common session logic begins here."
    require(query.count(marker) == 1, "Cannot locate the shared SQL body")
    common_sql = query.partition(marker)[2].split("\n", 1)[1]
    db.execute(
        "CREATE TEMP TABLE raw_events AS SELECT * FROM read_csv_auto(?)",
        [str(HERE / "fixtures" / "ga4_edges.csv")],
    )
    require(
        calculate(db, common_sql) == FIXTURE,
        "Funnel fixture disagrees with its expected counts",
    )
    db.execute("DELETE FROM raw_events")
    require(
        not any(calculate(db, common_sql).values()),
        "Empty source should have zero counts",
    )
    print("GA4 boundary fixtures passed")
    if args.fixtures_only:
        return
    with tempfile.TemporaryDirectory() as temp:
        path = args.parquet
        if path is None:
            path = Path(temp) / "sample.parquet"
            with urlopen(URL, timeout=90) as source:
                path.write_bytes(source.read(2_000_000))
        load_day(db, path)
        summary = summarize(calculate(db, common_sql))
    if args.write:
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    else:
        require(
            summary == json.loads(REPORT.read_text(encoding="utf-8")),
            "Funnel output differs from the saved record",
        )
    if args.export:
        with args.export.open("r", encoding="utf-8-sig", newline="") as data:
            rows = csv.DictReader(data)
            require(
                rows.fieldnames == list(summary["counts"]),
                "Unexpected GA4 export header",
            )
            expected = {key: str(value) for key, value in summary["counts"].items()}
            require(
                list(rows) == [expected], "The GA4 export differs from the local sample"
            )
        print("Supplied export matches all event and funnel counts")
    print("Ordered session counts", [summary["counts"][key] for key in STAGES])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parquet", type=Path, help="Use the pinned Parquet file from disk"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--fixtures-only", action="store_true", help="Test edge cases without network"
    )
    mode.add_argument(
        "--export", type=Path, help="Also compare a one-row GA4 CSV query result"
    )
    mode.add_argument(
        "--write", action="store_true", help="Replace the reviewed summary"
    )
    args = parser.parse_args()
    if args.parquet and args.fixtures_only:
        parser.error("--parquet requires a full run")
    with duckdb.connect() as connection:
        run(connection, args)
