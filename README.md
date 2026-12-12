# Retail revenue & demand

[**Explore the interactive case**](https://mahir-ahmed-23.github.io/retail-revenue-demand/) · [Power BI report](powerbi/Report-preview.pdf) · [Excel planner](excel/Retail_Planner.xlsx) · [Decision brief](briefing/Management_Brief.pdf)

**Keep regular prices.** A 10% discount would cost £2,702.54 in gross profit even if the retailer sold 20% more units. Sales volume would have to rise by 34% to protect profit, measured in whole percentage points before stock limits and campaign costs.

| Four-week scenario | Units | Revenue | Gross profit |
|---|---:|---:|---:|
| Regular prices | 32,722 | £68,671.86 | £27,490.58 |
| 10% discount | 39,265 | £74,201.06 | £24,788.04 |
| **Change** | **+6,543** | **+£5,529.20** | **−£2,702.54** |

## Inventory

Check the holiday trading calendar before committing the £15,173 buying budget. The base order costs **£15,172.83**. Repeating the previous holiday pattern reduces it to **£2,804.39**. Both prior year-ends include a week with no recorded sales.

## Analysis

| Question | Evidence |
|---|---|
| How do the sales figures reconcile? | [SQL and Spark](sql/README.md) · [Source audit](data/processed/source_audit.json) |
| Which forecast held up on unseen weeks? | [Python model](src/model.py) · [R error analysis](analysis/README.md) |
| Which products should the buyer order? | [Power BI model and DAX](powerbi/README.md) · [Excel assumptions](excel/README.md) |
| What would change the decision? | [Business rules](ba/README.md) · [Acceptance criteria](ba/acceptance.md) |

This four-week case covers 24 products and uses historical UK sales from [Online Retail II](https://doi.org/10.24432/C5CG6D) by D. Chen, adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Costs, stock, lead times, budget and promotional demand are simulated. A separate Google Analytics sample illustrates ecommerce conversion.

[Methods](docs/methods.md) · [Reproduce the analysis](docs/verify.md) · [Data sources](docs/sources.md)
