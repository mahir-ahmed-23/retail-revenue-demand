# Acceptance criteria

[Decision process](README.md) · [Model inputs and calculations](../docs/methods.md)

These cases define expected results for the historical scenario. Currency comparisons use exact pence and quantities use whole units.

## Sales and demand

| Requirement | Test | Expected result |
|---|---|---|
| Count each date once | Inspect the overlap between the two source sheets. | The first sheet ends on 30 November 2010. The second begins on 1 December. Repeated lines within a sheet remain. |
| Reconcile transactions | Compare weekly units, cancellations, gross sales, cancellation value and distinct sales invoices by product. Change one amount by £0.01 and remove a different row in a test copy. | All 188,178 observed product-weeks agree in the original. Both changes surface independently. |
| Prevent future data from affecting product selection | Modify the last week and rerun selection from the first 80 weeks. | The same 24 products remain. Each has 104 weekly records, including zero sales. |
| Test the selected forecast on unseen weeks | Compare five methods on four validation periods. Evaluate the selected method against the eight-week mean on two later periods. | The median wins validation. Test error is 46.86% for the median and 46.81% for the mean, measured by total absolute error divided by actual units. |
| Bound the planning range | Add historical errors of −15, −3, 0, 1, 2 and 7 to a 12-unit forecast. | The range is 0 to 19 units after applying the zero floor. |

## Price and stock

| Requirement | Test | Expected result |
|---|---|---|
| Preserve regular prices | Set discount and volume growth to zero. | Gross profit is £27,490.58. Change is £0.00. |
| Round before adding | Apply 10% off and 20% more units. Round prices to pence and quantities to whole units, rounding ties up. | Product 22197 sells 13,512 units at £0.92. Its profit falls £427.88. The total decline is £2,702.54. |
| Find the first profitable whole percentage | Increase assumed volume in one-point steps at 10% off, before supply limits. | A 33% increase loses £12.13. A 34% increase gains £193.35. |
| Respect the cash limit | Cover forecast shortages in descending order of gross profit at risk, then safety stock. Repeat with no budget. | A £15,173 limit buys 15,562 units with £0.17 left. A zero budget buys no units. |
| Separate delivery risk from total shortage | Forecast 28 units over 28 days, with seven days to delivery, six units on hand and 22 on order. Then raise stock to seven. | Both cases cover total demand. Only the first triggers a delivery warning. |
| Check holiday sensitivity | Scale each forecast by the prior holiday ratio of 15,372 ÷ 42,478. Keep the same cash limit. | Demand falls to 11,841 units. The order costs £2,804.39. |

## Reporting

| Requirement | Test | Expected result |
|---|---|---|
| Reconcile Excel | Refresh both PivotTables and restore the default assumptions. | The 24 products total 692,815 units sold and £1,728,501.14 in net sales over 104 weeks. |
| Respect Power BI filter scope | Filter to product 22197, then clear the filter. | Proposed spend changes from £5,982.27 to £15,172.83. The budget stays at £15,173. |
| Keep digital sessions separate | Count each valid session once per stage, in strict event order, in the [Google sample](../sql/results/ga4_funnel.json). | The funnel counts 571 views, 95 carts, 43 checkouts and 16 purchases at session level. No session enters the UK forecast. |

Run `python3 ba/check_decision.py` from the repository root to recalculate pricing and both proposed orders independently from the weekly sales and inventory assumptions.
