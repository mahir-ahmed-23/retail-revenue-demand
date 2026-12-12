# Acceptance criteria

[Decision process](README.md) · [Methods](../docs/methods.md)

## Sales and demand

| Check | Expected result |
|---|---|
| Split overlapping dates | Retain first-sheet rows through 30 November 2010 and second-sheet rows from 1 December. Preserve repeated lines within each sheet. |
| Reconcile weekly units, cancellations, values and invoice counts | All 188,178 product-weeks match. A one-penny change and a different missing row each trigger a discrepancy. |
| Modify the final week and repeat product selection | The first 80 weeks still yield the same 24 stock codes. Each has 104 weekly records, including zeros. |
| Compare five methods on four validation periods and two test periods | The median wins validation. Test WAPE is 46.86% for the median and 46.81% for the mean. |
| Add errors of −15, −3, 0, 1, 2 and 7 to a 12-unit forecast | Demand ranges from 0 to 19 units after applying the zero floor. |

## Pricing and inventory

| Check | Expected result |
|---|---|
| Set discount and growth to zero | Gross profit stays at £27,490.58. |
| Apply 10% off and 20% volume growth, rounding half up per product | Product 22197 sells 13,512 units at £0.92. Its profit falls £427.88. The total decline is £2,702.54. |
| Raise volume in one-point steps at 10% off with unlimited stock | 33% growth loses £12.13. 34% gains £193.35. |
| Fund sales gaps before safety stock, highest gross profit exposure first | A £15,173 budget buys 15,562 units with £0.17 left. A zero budget buys none. |
| Forecast one unit daily for 28 days, with 22 on order and delivery in seven days | Both six and seven units on hand cover total sales with the order. Only six trigger an early warning. |
| Scale demand by the prior holiday ratio of 15,372 ÷ 42,478 | Forecast demand falls to 11,841 units and the order costs £2,804.39. |

## Reporting

| Check | Expected result |
|---|---|
| Refresh both Excel PivotTables with default inputs | Each shows 692,815 units and £1,761,326.50 gross sales. Deduct £32,825.36 in cancellations to reconcile £1,728,501.14 net. |
| Filter Power BI to product 22197, then clear the filter | Spend changes from £5,982.27 to £15,172.83. The budget stays at £15,173. |
| Count [Google sessions](../sql/results/ga4_funnel.json) once per stage in strict event order | 571 product views, 95 carts, 43 checkouts and 16 purchases at session level. No session enters the UK forecast. |

Run `python ba/check_decision.py` from the repository root to recalculate prices and both orders independently.
