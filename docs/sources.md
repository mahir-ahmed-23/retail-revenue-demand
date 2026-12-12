# Sources and attribution

## UK retail sales

Daqing Chen (2012). [Online Retail II](https://doi.org/10.24432/C5CG6D). UCI Machine Learning Repository. Licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

The [extractor](../src/extract.py) verifies the [archive](https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip) by SHA-256 and excludes customer identifiers. The [pipeline](../src/prepare.py) splits overlapping sheets by date, selects UK merchandise, separates cancellations, standardises dates and prices, and totals sales by product and week.

[Costs, stock, lead times, budget and promotional demand](methods.md) are simulated. Retain attribution, licence and changes when sharing adapted data.

## Google Analytics 4

Google’s [obfuscated ecommerce sample](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) covers the Google Merchandise Store. This analysis uses the 31 January 2021 [public Parquet export](https://docs.cloud.google.com/lakehouse/docs/public-datasets). The [results](../sql/results/ga4_funnel.json) include the source URL, checksum and aggregate counts. The [test fixture](../sql/fixtures/ga4_edges.csv) is synthetic.

The [funnel](../sql/README.md) is independent of UK retail forecasts and orders.
