# Retail Revenue & Demand

Personal project by [Mahir Ahmed](https://github.com/mahir-ahmed-23) · Power BI · Excel · SQL · Python · R

[**Interactive dashboard**](https://mahir-ahmed-23.github.io/retail-revenue-demand/) · [Power BI report (PDF)](powerbi/Report-preview.pdf) · [Excel planner](excel/Retail_Planner.xlsx) · [Decision brief](briefing/Management_Brief.pdf)

## Would a 10% discount pay off?

**Keep regular prices.** Selling 20% more units would lift revenue by £5,529.20 but cut gross profit by £2,702.54. At **33%** growth, gross profit still falls by £12.13. At **34%**, it rises by £193.35 before stock limits and campaign costs.

| Four weeks · 24 products | Units | Revenue | Gross profit |
| --- | ---: | ---: | ---: |
| Regular prices | 32,722 | £68,671.86 | £27,490.58 |
| 10% discount | 39,265 | £74,201.06 | £24,788.04 |
| **Change** | **+6,543** | **+£5,529.20** | **−£2,702.54** |

Check the holiday trading calendar before ordering. The base order costs **£15,172.83**. Repeating the prior holiday pattern cuts it to **£2,804.39**. Both previous year-ends had a week with no recorded sales.

[Business rules](ba/README.md) · [SQL](sql/README.md) · [Forecast](docs/methods.md) · [Power BI model and DAX](powerbi/README.md) · [Reproduce](docs/verify.md)

Sales adapted from D. Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Costs, inventory, delivery times, budget and promotion effects are simulated. The web funnel uses a [separate dataset](docs/sources.md).
