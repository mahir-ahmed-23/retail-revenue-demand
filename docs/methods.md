# How the buying decision works

[Power BI report](../powerbi/Report-preview.pdf) · [Excel planner](../excel/Retail_Planner.xlsx) · [Reproduction guide](verify.md) · [Sources](sources.md)

Sales through **4 December 2011** inform the next four weeks. Costs, stock, lead times, budget and changes in demand are simulated.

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

Splitting the nine-day overlap preserves repeated items within each sheet. The code filter may exclude valid products. Cancellations approximate returns because links to original sales are missing.

The [retained lines](../data/processed/transactions.csv.gz) cover 35,198 distinct sales invoices across 4,681 products. Integer pence preserve cash totals. The [weekly reconciliation](../sql/README.md) checks £16,161,963.13 in gross sales and £457,923.47 in cancellations.

## 2. Select products before testing

The [24 products](../data/processed/selection.csv) rank highest by gross sales among those selling in at least 68 of the first 80 weeks and 11 of the last 13 of those weeks. A single week can contribute at most 15% of units. Stock code breaks ties.

The [weekly panel](../data/processed/weekly.csv) covers 104 Mondays from 7 December 2009 to 28 November 2011. Missing observations count as zero recorded sales. No UK lines qualify for the weeks starting 28 December 2009 and 27 December 2010. Closures, missing records and weak demand could all explain those gaps.

## 3. Compare forecasts

Each forecast uses only prior sales to predict four weeks of units sold. The first four periods select the method. Two later periods starting 10 October and 7 November 2011 test it.

| Method | Calculation | Validation WAPE | Test WAPE |
|---|---|---:|---:|
| Eight-week median | Four times median weekly sales | **32.95%** | 46.86% |
| Eight-week mean | Half the eight-week total | 36.76% | 46.81% |
| Prior year | Same four weeks, 52 weeks earlier | 50.77% | 42.38% |
| Seasonal blend | Average of mean and prior year | 38.04% | **35.16%** |
| Random forest | Pooled sales histories and calendar effects | 39.99% | 47.80% |

Weighted absolute percentage error (WAPE) divides the sum of absolute product-level errors by total units sold. Lower is better. Positive bias means sales exceeded the forecast.

The median won validation. It predicted 45,654 units against 68,399 sold in testing, with 36 more units of absolute error than the mean. Testing the seasonal blend on fresh data would avoid selecting a model on its test set.

[Model code](../src/model.py) · [All predictions](../data/processed/model_predictions.csv) · [Scores](../data/processed/model_scores.csv) · [Independent R analysis](../analysis/README.md)

## 4. Compare the offer with regular pricing

Regular prices equal gross sales divided by units sold over 13 weeks. Unit costs stay at 60% of regular prices. Round prices and costs to pence and quantities to whole units per product, with ties rounded up.

| Gross profit at 10% off and 20% more units | Regular | Promotion | Change |
|---|---:|---:|---:|
| Unlimited stock | £27,490.58 | £24,788.04 | −£2,702.54 |
| Both orders capped at £15,173 | £26,538.51 | £20,341.80 | −£6,196.71 |

With unlimited stock, **34%** is the first whole percentage increase that protects profit. Excel and Power BI assume unlimited supply for pricing. The simulator also restricts sales to available units under the same budget.

The [promotion](../data/processed/promotion.csv) excludes campaign costs, fulfilment, tax, cancellations, cannibalisation and markdowns. It assumes the volume change.

## 5. Allocate the stock budget

| Input | Rule |
|---|---|
| Opening stock and lead time | A stable hash of the stock code sets 4–29 days of recent sales on hand and 3–11 days to delivery. |
| Budget | Add a 10% buffer to each forecast, round up and subtract stock. The £15,173 limit is 75% of the £20,231.24 full order cost, rounded down to pounds. |
| Priority | Rank by uncovered units times unit margin, breaking ties by stock code. Cover sales gaps first, then safety stock. This rule favours total exposure without maximising return per pound. |
| Delivery | Flag stock below daily forecast times delivery days. The [base order](../data/processed/plan.csv) flags 22197 and 21621. The £952.07 at risk assumes timely delivery and covers only 839 units still short. |
| Holiday case | The previous holiday period sold 15,372 units, 36.19% of the prior four-week average of 42,478. Applying that ratio reduces spend to [£2,804.39](../data/processed/holiday_sensitivity.csv). The estimate rests on one season. |
