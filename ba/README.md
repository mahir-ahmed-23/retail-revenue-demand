# Pricing and inventory decisions

**Keep regular prices. Confirm holiday trading dates before ordering.** This case covers 24 UK products from 5 December 2011 to 1 January 2012. It uses historical sales with simulated costs, stock, lead times, budget and promotional demand.

## Would a 10% discount pay off?

| Four-week scenario | Units sold | Revenue | Gross profit |
|---|---:|---:|---:|
| Regular prices | 32,722 | £68,671.86 | £27,490.58 |
| 10% off, 20% more units | 39,265 | £74,201.06 | £24,788.04 |

Even with enough stock, the offer costs **£2,702.54 in gross profit**. At 33% more units it still falls £12.13 short. At 34% it earns just £193.35 more, before campaign costs. The category lead would need evidence of that demand and a cost estimate to reconsider.

## What can the buyer order?

| At regular prices | Forecast units | Order units | Spend | Units short |
|---|---:|---:|---:|---:|
| [Recent trading continues](../data/processed/plan.csv) | 32,722 | 15,562 | £15,172.83 | 839 |
| [Prior holiday pattern repeats](../data/processed/holiday_sensitivity.csv) | 11,841 | 3,534 | £2,804.39 | 0 |

The two orders differ by **£12,368.44**. Both previous year-ends include a week without recorded sales. A closure would change how much to buy. A reporting gap would change how to estimate demand. The demand planner should check both before the buyer commits the £15,173 budget.

The base order leaves £952.07 of gross profit at risk across eight products. Two others, Popcorn Holder (22197) and Vintage Union Jack Bunting (21621), could run out before delivery even though their orders cover the four-week forecast. The buyer should confirm arrival dates for both.

## Proposed decision process

![Sales reconciliation, gross profit and stock checks with a decision owner and an action for each failed check.](process.svg)

[Acceptance criteria](acceptance.md) · [Power BI report](../powerbi/Report-preview.pdf) · [Excel planner](../excel/Retail_Planner.xlsx) · [Methods](../docs/methods.md)
