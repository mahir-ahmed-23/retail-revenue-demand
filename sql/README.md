# Sales reconciliation and web analytics

UK orders use retail sales only. The Google Analytics funnel covers a different store.

## UK sales

[BigQuery SQL](weekly_bigquery.sql) · [Databricks SQL](weekly_databricks.sql) · [Spark notebook](../notebooks/reconcile_sales.py)

Both queries reproduce **188,178 product-weeks** from 920,175 invoice lines across 4,681 products. A two-way `EXCEPT ALL` compares all seven fields, catching missing, extra or duplicate rows.

| Check | Result |
|---|---:|
| Distinct sales invoices | 35,198 |
| Gross merchandise sales | £16,161,963.13 |
| Cancellations | £457,923.47 |
| Weeks with recorded activity | 102 of 104 |
| Missing or extra product-weeks | 0 |

Weeks start on Monday. The forecast records zero sales for the weeks of 28 December 2009 and 27 December 2010. Invoices can span products, so invoice counts come from transaction lines.

[DuckDB](results/weekly_reconciliation.json) ran both queries after SQLGlot translation. [Local Apache Spark 3.5.7](results/spark_reconciliation.json) ran the Databricks query directly. Execution was local.

## Google Analytics 4

[Ordered funnel SQL](ga4_funnel_bigquery.sql) · [Aggregate results](results/ga4_funnel.json) · [Test cases](fixtures/ga4_edges.csv)

On 31 January 2021, **476 of 571** product-view sessions had no later cart event that day. Check event tracking and a longer date range before interpreting the drop.

| Stage reached in order | Sessions | Drop from prior stage |
|---|---:|---:|
| Product view | 571 | — |
| Add to cart | 95 | 83.36% |
| Begin checkout | 43 | 54.74% |
| Purchase | 16 | 62.79% |

The [Google sample](../docs/sources.md) contains 26,489 events across 2,849 session keys. Each stage requires a later timestamp within the same visitor and session. A product can change within a session, and the daily cutoff can split a visit. All 19 purchase events lacked usable transaction IDs, so unique orders and revenue cannot be inferred.

## Reproduce locally

Run from the repository root in Python 3.12. The final command downloads the checksum-verified Google sample and compares the SQL result with an independent Python event count.

```sh
python -m pip install -r sql/requirements.txt
python sql/check_weekly.py
python sql/check_ga4.py --fixtures-only
python sql/check_ga4.py
```

For Spark with Java 17, install `pyspark==3.5.7` and run `python notebooks/reconcile_sales.py`.

## Run against a cloud export

- **Databricks** — Import the [notebook](../notebooks/reconcile_sales.py). Set its `data_dir` widget to a volume folder containing [transactions.csv.gz](../data/processed/transactions.csv.gz) and [weekly_all.csv.gz](../data/processed/weekly_all.csv.gz).
- **BigQuery** — Load the compressed transaction file into `retail.transactions`, skip the header and run [weekly_bigquery.sql](weekly_bigquery.sql). The [GA4 query](ga4_funnel_bigquery.sql) reads Google’s public sample directly.

Transaction schema

```text
invoice STRING, sku STRING, order_date DATE, week DATE,
units INT64, amount_pence INT64, is_return INT64
```

Keep CSV headers when comparing cloud exports with local results.

```sh
python sql/check_weekly.py --export weekly.csv
python sql/check_ga4.py --export funnel.csv
```

[Data sources and attribution](../docs/sources.md)
