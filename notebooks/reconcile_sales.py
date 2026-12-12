# Databricks notebook source
# MAGIC %md
# MAGIC # Reconcile weekly retail sales
# MAGIC
# MAGIC Can the inventory team reproduce every product-week from transaction lines?
# MAGIC Supply a Unity Catalog volume folder containing `transactions.csv.gz` and
# MAGIC `weekly_all.csv.gz`. The notebook reads the files and creates one temporary
# MAGIC session view. No persistent objects are required. All amounts are in pence.
# MAGIC Source: D. Chen, [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii),
# MAGIC UCI Machine Learning Repository, CC BY 4.0. UK merchandise sales and credit lines.

# COMMAND ----------

import json
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

IN_WORKSPACE = "dbutils" in globals()
if IN_WORKSPACE:
    widgets = globals()["dbutils"].widgets
    widgets.text("data_dir", "", "Volume folder")

# COMMAND ----------

# MAGIC %md
# MAGIC In Databricks, enter the volume folder in the `data_dir` widget before
# MAGIC running the remaining cells. Local runs use the repository files.

# COMMAND ----------

if IN_WORKSPACE:
    folder = widgets.get("data_dir").strip().rstrip("/")
    if not folder.startswith("/Volumes/"):
        raise ValueError(
            "Specify /Volumes/<catalog>/<schema>/<volume>/<folder> and rerun."
        )
else:
    # Local reproduction only. Databricks supplies the Spark session in the workspace.
    folder = str(Path(__file__).resolve().parents[1] / "data" / "processed")
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("Retail weekly reconciliation")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )

# COMMAND ----------

# MAGIC %md
# MAGIC ## Preserve keys and validate line directions
# MAGIC Invoice and product codes stay strings. A credit has a positive absolute
# MAGIC quantity and value, and a return flag of 1. Never subtract it twice.

# COMMAND ----------


def read_gzip(name, schema):
    return (
        spark.read.schema(schema)
        .option("header", True)
        .option("enforceSchema", False)
        .option("mode", "FAILFAST")
        .option("dateFormat", "yyyy-MM-dd")
        .csv(f"{folder}/{name}.csv.gz")
    )


transactions = read_gzip(
    "transactions",
    "invoice STRING, sku STRING, order_date DATE, week DATE, units BIGINT, "
    "amount_pence BIGINT, is_return INT",
)
expected = read_gzip(
    "weekly_all",
    "week DATE, sku STRING, units BIGINT, return_units BIGINT, gross_pence BIGINT, "
    "return_pence BIGINT, orders BIGINT",
)
valid = F.expr("""
    sku RLIKE '^[0-9]{5}[A-Z]{0,2}$'
    AND ((is_return = 0 AND invoice RLIKE '^[0-9]+$')
         OR (is_return = 1 AND invoice RLIKE '^C[0-9]+$'))
    AND units > 0 AND amount_pence > 0
    AND week = CAST(date_trunc('week', order_date) AS DATE)
    AND order_date BETWEEN DATE '2009-12-07' AND DATE '2011-12-04'
""")
checks = transactions.agg(
    F.count("*").alias("rows"),
    F.sum(F.when(valid, 0).otherwise(1)).alias("defects"),
    F.countDistinct(F.when(F.col("is_return") == 0, F.col("invoice"))).alias(
        "sale_invoices"
    ),
).first()
if checks["rows"] == 0 or checks["defects"] != 0:
    raise ValueError(
        f"Check source keys, directions, week buckets and values: {checks}"
    )

# COMMAND ----------

# MAGIC %md
# MAGIC ## Build weekly totals independently
# MAGIC Count each sale invoice once within each product and week. A single
# MAGIC basket can contain many products, so these counts do not add to total orders.

# COMMAND ----------

transactions.createOrReplaceTempView("retail_transactions")
WEEKLY_SQL = """
-- Databricks SQL. The companion notebook defines the retail_transactions view.
-- Count each sale invoice once per product-week, including every line in units.
-- A week containing only credits stays visible with zero sales.
WITH lines AS (
  SELECT
    CAST(DATE_TRUNC('WEEK', order_date) AS DATE) AS week,
    sku, invoice, is_return, units, amount_pence
  FROM retail_transactions
)
SELECT
  week,
  sku,
  SUM(CASE WHEN is_return = 0 THEN units ELSE 0 END) AS units,
  SUM(CASE WHEN is_return = 1 THEN units ELSE 0 END) AS return_units,
  SUM(CASE WHEN is_return = 0 THEN amount_pence ELSE 0 END) AS gross_pence,
  SUM(CASE WHEN is_return = 1 THEN amount_pence ELSE 0 END) AS return_pence,
  COUNT(DISTINCT CASE WHEN is_return = 0 THEN invoice END) AS orders
FROM lines
GROUP BY week, sku
ORDER BY week, sku;
"""
actual = spark.sql(WEEKLY_SQL)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Require exact agreement, including duplicates
# MAGIC A two-way EXCEPT ALL compares complete seven-column rows with multiplicity.
# MAGIC Matching total sales alone would miss incorrect product allocations.

# COMMAND ----------

if actual.columns != expected.columns:
    raise ValueError("Unexpected output schema or column order")
diff_counts = (
    actual.exceptAll(expected)
    .agg(F.count("*").alias("extra"))
    .crossJoin(expected.exceptAll(actual).agg(F.count("*").alias("missing")))
    .first()
)
if diff_counts["extra"] or diff_counts["missing"]:
    raise ValueError(f"Product-week differences detected: {diff_counts}")
totals = (
    actual.agg(
        F.count("*").alias("observed_product_weeks"),
        F.countDistinct("sku").alias("distinct_product_codes"),
        F.countDistinct("week").alias("observed_weeks"),
        *[
            F.sum(c).alias(c)
            for c in ["units", "return_units", "gross_pence", "return_pence"]
        ],
    )
    .first()
    .asDict()
)
report = {
    "execution": "Databricks workspace" if IN_WORKSPACE else "Local Apache Spark",
    "spark_version": spark.version,
    "retained_lines": checks["rows"],
    "invoices": checks["sale_invoices"],
    **totals,
    "extra_rows": diff_counts["extra"],
    "missing_rows": diff_counts["missing"],
}
if IN_WORKSPACE:
    actual.show(12, truncate=False)
else:
    spark.stop()
print(json.dumps(report, indent=2))
