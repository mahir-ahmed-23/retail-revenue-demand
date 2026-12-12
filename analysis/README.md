# Forecast risk by product

[Product risks](forecast_risk.csv) · [Error by period](performance.csv) · [All five methods](../data/processed/model_scores.csv)

**Check product 22197 first.** The plan leaves 11,261 popcorn holders available against a forecast of 11,260. In the final test, sales exceeded the forecast by 9,873 units. A repeat would leave a shortfall of 9,872 units. Confirm bulk orders, holiday opening dates and supplier capacity before increasing the order.

![Forecast errors and potential shortages for the 24 products. Popcorn holders have the largest high-demand shortfall.](forecast_risk.png)

## How reliable is the forecast?

The first 80 weeks determine the product selection. Four successive four-week periods determine the forecast method. The final two periods test that choice. Each prediction uses only the sales history available at its start.

| Four-week periods | Forecasts | Eight-week median | Eight-week mean |
|---|---:|---:|---:|
| Validation, pooled | 96 | 32.95% | 36.76% |
| Test starting 10 October 2011 | 24 | 41.59% | 49.73% |
| Test starting 7 November 2011 | 24 | 49.82% | 45.17% |
| Test, pooled | 48 | 46.86% | 46.81% |

Weighted absolute percentage error divides total absolute error by actual units sold. Lower is better. The median won validation but accumulated **36 more units of absolute error** than the mean in testing. November sales exceeded the median forecast for 22 of 24 products.

## Read the risk estimates

- A positive error means sales exceeded forecast. A product flagged **Often under** or **Often over** missed in the same direction at least five times in six periods.
- Low and high demand add each product’s smallest and largest signed errors to its forward estimate, with a floor of zero. These extremes can come from different months.
- Shortfalls here hold the [base order](../data/processed/plan.csv) fixed and assume it arrives on time. The [Excel planner](../excel/Retail_Planner.xlsx) recalculates the order for each demand case.

## Reproduce in R

Run from the repository root with R 4.0 or later. The first command independently reconstructs 144 historical predictions and 24 forward forecasts, then checks the pooled scores against Python. The second regenerates both tables and the chart.

```sh
Rscript --vanilla analysis/test_risk.R
Rscript --vanilla analysis/forecast_risk.R
```

[Methods and assumptions](../docs/methods.md) · [Sources and attribution](../docs/sources.md)
