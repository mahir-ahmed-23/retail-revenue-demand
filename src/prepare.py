"""Partition, reconcile and sanitise the original Online Retail II transaction lines."""

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed"
RAW = ROOT / "data/raw/lines.csv"
EXPECTED_ROWS = 1_067_371
GZIP = {"method": "gzip", "compresslevel": 6, "mtime": 0}


def save(df, name):
    df.to_csv(
        OUTPUT / name,
        index=False,
        lineterminator="\n",
        compression=GZIP if name.endswith(".gz") else None,
    )


def prepare():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect(config={"threads": 3})
    db.execute(
        """
    CREATE TEMP TABLE lines AS
    SELECT sheet,invoice,upper(trim(sku)) sku,trim(product) product,qty::INTEGER qty,
           day::DATE AS order_date, price::DECIMAL(18,6) price, country
    FROM read_csv(?,all_varchar=true, header=true);
    """,
        [str(RAW)],
    )
    db.execute("""
    CREATE TEMP TABLE checked AS
    SELECT *, CASE
       WHEN sheet='1' AND order_date>=DATE '2010-12-01' THEN 'overlap'
       WHEN order_date NOT BETWEEN DATE '2009-12-07' AND DATE '2011-12-04' THEN 'partial_week'
       WHEN country IS DISTINCT FROM 'United Kingdom' THEN 'other_market'
       WHEN sku IS NULL OR NOT regexp_full_match(sku,'[0-9]{5}[A-Z]{0,2}') THEN 'non_merchandise_code'
       WHEN price IS NULL OR price<=0 THEN 'nonpositive_price'
       WHEN qty>0 AND regexp_full_match(invoice,'[0-9]+') THEN 'sale'
       WHEN qty<0 AND regexp_full_match(invoice,'C[0-9]+') THEN 'cancellation'
       ELSE 'irregular_direction' END AS disposition FROM lines;
    """)
    sizes = dict(
        db.execute(
            "SELECT disposition,count(*) FROM checked GROUP BY 1 ORDER BY 1"
        ).fetchall()
    )
    if sum(sizes.values()) != EXPECTED_ROWS:
        raise ValueError("Review the source row count")
    if db.execute(
        "SELECT count(*) FROM checked WHERE disposition IN ('sale','cancellation') AND price*100<>round(price*100)"
    ).fetchone()[0]:
        raise ValueError("Unexpected sub-penny charge")
    db.execute("""
    CREATE TEMP TABLE facts AS
    SELECT invoice,sku,order_date,date_trunc('week',order_date)::date AS week,abs(qty) AS units,
          (abs(qty)*price*100)::BIGINT amount_pence,(disposition='cancellation')::INTEGER is_return, product
    FROM checked WHERE disposition IN ('sale','cancellation');
    """)
    facts = db.sql("""SELECT * EXCLUDE (product) FROM facts
        ORDER BY order_date,invoice,sku,units,amount_pence,is_return""").df()
    save(facts, "transactions.csv.gz")
    weekly = db.sql("""
    SELECT week,sku,
      sum(units*(1-is_return))::BIGINT units,
      sum(units*is_return)::BIGINT return_units,
      sum(amount_pence*(1-is_return))::BIGINT gross_pence,
      sum(amount_pence*is_return)::BIGINT return_pence,
      count(DISTINCT CASE WHEN is_return=0 THEN invoice END) orders
    FROM facts GROUP BY week,sku ORDER BY week,sku
    """).df()
    save(weekly, "weekly_all.csv.gz")
    first_test = pd.Timestamp("2009-12-07") + pd.Timedelta(weeks=80)
    # Select a stable monitoring panel without consulting the reserved evaluation weeks.
    t = weekly[weekly.week < first_test]
    stats = t.groupby("sku").agg(
        active=("units", lambda x: (x > 0).sum()),
        peak=("units", "max"),
        volume=("units", "sum"),
        sales=("gross_pence", "sum"),
    )
    recent = t[t.week >= first_test - pd.Timedelta(weeks=13)]
    stats["recent"] = recent[recent.units > 0].groupby("sku").size()
    panel = (
        stats.query("active >= 68 & recent >= 11 & peak <= 0.15 * volume")
        .reset_index()
        .sort_values(["sales", "sku"], ascending=[False, True])
        .head(24)
    )
    if len(panel) != 24:
        raise ValueError("Fewer than 24 products qualify for the panel")
    grid = pd.MultiIndex.from_product(
        [pd.date_range("2009-12-07", periods=104, freq="W-MON"), sorted(panel.sku)],
        names=["week", "sku"],
    )
    focus = weekly.set_index(["week", "sku"]).reindex(grid, fill_value=0).reset_index()
    focus["gross_sales"] = focus.pop("gross_pence") / 100
    focus["return_value"] = focus.pop("return_pence") / 100
    save(
        focus[
            [
                "week",
                "sku",
                "units",
                "return_units",
                "gross_sales",
                "return_value",
                "orders",
            ]
        ],
        "weekly.csv",
    )
    desc = db.sql("""
      SELECT sku, product FROM facts WHERE is_return=0 AND product IS NOT NULL
      QUALIFY row_number() OVER (PARTITION BY sku ORDER BY order_date DESC, invoice DESC,product)=1
    """).df()
    save(
        panel[["sku", "active", "recent", "volume", "peak", "sales"]]
        .merge(desc, on="sku")
        .rename(columns={"sales": "selection_gross_pence"}),
        "selection.csv",
    )
    audit = {
        "source_rows": sum(sizes.values()),
        "dispositions": sizes,
        "retained_lines": len(facts),
        "distinct_product_codes": int(weekly.sku.nunique()),
        "observed_product_weeks": len(weekly),
        "selection_end_exclusive": str(first_test.date()),
        "observed_weeks": int(weekly.week.nunique()),
        "calendar_weeks": 104,
        "weeks_without_activity": [
            str(d.date()) for d in grid.levels[0].difference(weekly.week.unique())
        ],
        "gross_pence": int(weekly.gross_pence.sum()),
        "return_pence": int(weekly.return_pence.sum()),
        "units": int(weekly.units.sum()),
        "return_units": int(weekly.return_units.sum()),
        "invoices": int(facts.loc[facts.is_return == 0, "invoice"].nunique()),
    }
    if (
        len(facts) != sizes.get("sale", 0) + sizes.get("cancellation", 0)
        or facts.amount_pence.sum() != audit["gross_pence"] + audit["return_pence"]
    ):
        raise ValueError(
            "Transaction totals did not reconcile to weekly sales and cancellations"
        )
    if focus.shape != (2496, 7) or focus.isna().any().any():
        raise ValueError("Incomplete product-week panel")
    (OUTPUT / "source_audit.json").write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(audit, indent=2))
    db.close()


if __name__ == "__main__":
    prepare()
