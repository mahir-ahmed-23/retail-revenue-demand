# Pricing and inventory decisions

**Keep regular prices. Confirm holiday trading dates before ordering.**

The plan covers 24 UK products from 5 December 2011 to 1 January 2012. It uses historical sales and simulated costs, stock, lead times, budget and demand changes.

## Pricing

At 10% off, selling 20% more units reduces gross profit by **£2,702.54**. Before campaign costs and stock limits, the decision changes between 33% and 34% growth.

| Extra units sold | Change in gross profit |
|---|---:|
| 20% | −£2,702.54 |
| 33% | −£12.13 |
| 34% | +£193.35 |

Reconsider the offer only if expected growth covers both the lost margin and campaign costs.

## Inventory

| Regular-price scenario | Forecast units | Order units | Spend | Units short |
|---|---:|---:|---:|---:|
| [Recent trading continues](../data/processed/plan.csv) | 32,722 | 15,562 | £15,172.83 | 839 |
| [Prior holiday pattern repeats](../data/processed/holiday_sensitivity.csv) | 11,841 | 3,534 | £2,804.39 | 0 |

**£12,368.44 separates the orders.** Both previous year-ends include a week without recorded sales. Before committing the £15,173 budget, the demand planner should distinguish store closures from reporting gaps.

The base order leaves eight products short, putting £952.07 of gross profit at risk. The buyer should also confirm delivery dates for popcorn holders (22197) and bunting (21621). Both could sell out before delivery despite adequate four-week supply.

## Decision process

![Decision owners, checks and actions for sales reconciliation, pricing and stock](process.svg)

[Acceptance criteria](acceptance.md) · [Power BI report](../powerbi/Report-preview.pdf) · [Excel planner](../excel/Retail_Planner.xlsx) · [Methods](../docs/methods.md)
