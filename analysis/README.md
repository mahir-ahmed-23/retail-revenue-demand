# Forecast risk by product

[Product errors](forecast_risk.csv) · [Period results](performance.csv) · [All five methods](../data/processed/model_scores.csv)

**Check bulk orders for popcorn holders (22197).** The base order covers 11,261 units, just one above forecast. Sales exceeded forecast by 9,873 units in November. A repeat would leave a 9,872-unit shortage.

![Forecast error and potential shortages for all 24 products](forecast_risk.png)

## Forecast accuracy

Weighted absolute percentage error (WAPE) divides total absolute error by units sold. Lower is better.

| Period | Forecasts | Eight-week median | Eight-week mean |
|---|---:|---:|---:|
| Validation, four periods | 96 | 32.95% | 36.76% |
| Test starting 10 October 2011 | 24 | 41.59% | 49.73% |
| Test starting 7 November 2011 | 24 | 49.82% | 45.17% |
| Both test periods | 48 | 46.86% | 46.81% |

The median won validation but made 36 more units of absolute error in testing. November sales exceeded its forecasts for 22 of 24 products.

## Interpreting risk

- **Often under** and **Often over** indicate errors in the same direction in at least five of six periods. Positive errors mean sales exceeded forecast.
- Low and high demand add each product’s smallest and largest past errors to forecast, floored at zero. The extremes may come from different months.
- The chart holds the [base order](../data/processed/plan.csv) fixed and assumes timely delivery. [Excel](../excel/Retail_Planner.xlsx) reallocates stock for each scenario.

## Reproduce in R

From the repository root, use R 4.0 or later to check 144 historical and 24 forward forecasts against Python, then regenerate the tables and chart.

```sh
Rscript --vanilla analysis/test_risk.R
Rscript --vanilla analysis/forecast_risk.R
```

[Methods](../docs/methods.md) · [Sources](../docs/sources.md)
