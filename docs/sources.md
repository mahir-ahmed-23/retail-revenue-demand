# Sources and attribution

## UK retail sales

Daqing Chen (2012). [Online Retail II](https://doi.org/10.24432/C5CG6D). UCI Machine Learning Repository. Licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

The [original workbook](https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip) contains overlapping worksheets. The [preparation pipeline](../src/prepare.py) splits them by date, keeps UK merchandise lines, separates cancellations, standardises dates and prices, and aggregates sales by product and week. The derived tables and reports omit customer identifiers. The [extractor](../src/extract.py) records and checks the original archive’s SHA-256.

Costs, stock, delivery times, the budget and promotional volume are simulated. The [forecast and recommendation](methods.md) belong to this case study. Retain the source credit, licence and description of changes when redistributing the adapted data.

## Google Analytics 4

Google’s [obfuscated ecommerce sample](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) covers the Google Merchandise Store. This analysis uses the 31 January 2021 [public Parquet export](https://docs.cloud.google.com/lakehouse/docs/public-datasets). The [results](../sql/results/ga4_funnel.json) include the source URL, checksum and aggregate counts. The [test fixture](../sql/fixtures/ga4_edges.csv) is synthetic.

The [funnel](../sql/README.md) covers a different store and period. Google event data stay separate from the UK sales, forecast and stock calculations.
