# Retail Revenue & Demand

Power BI · Excel · SQL · Python · R

[**Interactive dashboard**](https://mahir-ahmed-23.github.io/retail-revenue-demand/) · [Power BI report (PDF)](https://mahir-ahmed-23.github.io/retail-revenue-demand/Report.pdf) · [Download Excel](https://mahir-ahmed-23.github.io/retail-revenue-demand/Planner.xlsx) · [Decision brief](https://mahir-ahmed-23.github.io/retail-revenue-demand/Brief.pdf)

## Would a 10% discount pay off?

**Keep regular prices.** Across 24 products over four weeks, selling 20% more units would raise revenue by £5,529.20 while cutting gross profit by **£2,702.54**, even with unlimited stock.

[![Gross profit compared with regular pricing. At 20% volume growth, gross profit falls £2,702.54. At 34%, it rises £193.35 before inventory limits and campaign costs.](docs/price-sensitivity.svg)](https://mahir-ahmed-23.github.io/retail-revenue-demand/)

At 33% growth the offer still falls £12.13 short. At **34%**, it leaves just **£193.35** for campaign costs. In the dashboard, select **Test 34% lift** to compare the two prices.

## How much stock should the buyer order?

Confirm holiday opening dates first. Both prior year-ends included a week with no recorded sales.

| Demand scenario | Units to order | Order cost |
| --- | ---: | ---: |
| Recent trading continues | 15,562 | £15,172.83 |
| Last year’s holiday pattern repeats | 3,534 | £2,804.39 |

[Buying rules](ba/README.md) · [SQL](sql/README.md) · [Forecast](docs/methods.md) · [Power BI and DAX](powerbi/README.md) · [Verification](docs/verify.md)

Sales adapted from D. Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Costs, inventory, delivery times, budget and promotional demand are simulated. The web funnel uses a [separate dataset](docs/sources.md).
