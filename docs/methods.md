# How the buying decision works

[Power BI report](../powerbi/Report-preview.pdf) · [Excel planner](../excel/Retail_Planner.xlsx) · [Reproduction guide](verify.md) · [Sources](sources.md)

The case uses sales through **4 December 2011** to plan the next four weeks. Prices come from historical UK purchases. Unit costs, opening stock, lead times, the budget and the response to a discount are assumptions.

## 1. Reconcile sales

The [extractor](../src/extract.py) checks the UCI archive and drops customer identifiers. The [preparation script](../src/prepare.py) assigns each of the 1,067,371 lines to the first applicable rule.

| Rule in processing order | Lines |
|---|---:|
| Exclude dates from 1 December 2010 onward on the first sheet to prevent overlap | 22,523 |
| Exclude dates outside 104 complete Monday-to-Sunday weeks | 32,112 |
| Exclude markets outside the UK | 83,093 |
| Exclude codes outside the merchandise pattern of five digits and up to two letters | 3,622 |
| Exclude missing or nonpositive prices | 5,846 |
| Keep positive quantities on numeric invoices as sales | 905,163 |
| Keep negative quantities on C-prefixed invoices as cancellations | 15,012 |

The worksheets overlap by nine days. Splitting by date preserves repeated items within each sheet. The merchandise rule may exclude valid products. Cancellations serve as a proxy for returns because the records do not link them to original sales.

The [retained lines](../data/processed/transactions.csv.gz) cover 35,198 distinct sales invoices across 4,681 products. Integer pence preserve cash totals. The [weekly reconciliation](../sql/README.md) checks £16,161,963.13 in gross sales and £457,923.47 in cancellations.

## 2. Select products before testing

Only the first 80 weeks determine [eligibility](../data/processed/selection.csv). A product needs sales in at least 68 weeks, including 11 of the latest 13. No week may contribute more than 15% of total units. The top 24 qualifying products by gross sales form the planning sample, with stock code breaking ties.

The [weekly panel](../data/processed/weekly.csv) includes every Monday from 7 December 2009 through 28 November 2011 for each product. Missing observations count as zero recorded sales. The UK sample has no retained lines in the weeks starting 28 December 2009 and 27 December 2010. The data cannot distinguish closure, missing records or weak demand. The selected products represent established sellers.

## 3. Compare forecasts

Each method predicts four weeks of positive unit sales from the history available on its start date. Four validation periods starting 20 June, 18 July, 15 August and 12 September 2011 select the method. The next two periods, starting 10 October and 7 November, test it.

| Method | Calculation | Validation WAPE | Test WAPE |
|---|---|---:|---:|
| Eight-week median | Four times median weekly sales | **32.95%** | 46.86% |
| Eight-week mean | Half the eight-week total | 36.76% | 46.81% |
| Prior year | Same four weeks, 52 weeks earlier | 50.77% | 42.38% |
| Seasonal blend | Average of mean and prior year | 38.04% | **35.16%** |
| Random forest | Pooled sales histories and calendar effects | 39.99% | 47.80% |

Weighted absolute percentage error (WAPE) divides the sum of absolute product-level errors by total units sold. Lower is better. Positive bias means sales exceeded the forecast.

The **median** won validation. In testing, it predicted 45,654 units against 68,399 sold, with 36 more units of absolute error than the mean. The seasonal blend merits further testing on fresh periods. Switching after seeing the test results would invalidate the comparison.

[Model code](../src/model.py) · [All predictions](../data/processed/model_predictions.csv) · [Scores](../data/processed/model_scores.csv) · [Independent R analysis](../analysis/README.md)

## 4. Compare the offer with regular pricing

Each product’s regular price is gross sales divided by units sold over the latest 13 weeks. Cost stays at 60% of the original price, rounded to pence. The model rounds promotional prices to pence and quantities to whole units per product, rounding half up.

| Gross profit at 10% off and 20% more units | Regular | Promotion | Change |
|---|---:|---:|---:|
| Unlimited stock | £27,490.58 | £24,788.04 | −£2,702.54 |
| Both orders capped at £15,173 | £26,538.51 | £20,341.80 | −£6,196.71 |

With unlimited stock, volume must rise by **34%** to protect gross profit at whole percentage steps. Excel and Power BI show this comparison. The simulator also recalculates the two orders under the same cash limit and caps sales at available units.

The [promotion calculation](../data/processed/promotion.csv) excludes campaign costs, fulfilment, tax, cancellations, cannibalisation and markdowns. The assumed volume change cannot establish the actual effect of a discount.

## 5. Allocate the stock budget

- **Opening stock and lead time.** Each product has 4–29 days of recent sales on hand and a 3–11 day delivery time. The model derives both from a stable hash of the product code.
- **Budget.** Adding a 10% buffer to each forecast, rounding up and deducting stock gives a full order cost of £20,231.24. The cash limit is 75% of this figure rounded down to £15,173.
- **Priority.** Rank items by uncovered units times unit margin, breaking ties by stock code. Buy whole units against sales gaps first, then safety stock in the same order. This rule prioritises total exposure without guaranteeing the highest return per pound.
- **Delivery.** Flag stock below forecast daily sales times lead days. The [base order](../data/processed/plan.csv) flags 22197 and 21621. The estimated £952.07 at risk assumes purchases arrive in time and covers only the 839 units still short.
- **Holiday sensitivity.** Sales in the same four weeks a year earlier were 15,372 units. That was 36.19% of the four-week average of 42,478 units over the preceding eight weeks. Applying this factor to all products reduces proposed spend to [£2,804.39](../data/processed/holiday_sensitivity.csv). One season gives limited evidence for a commitment.
