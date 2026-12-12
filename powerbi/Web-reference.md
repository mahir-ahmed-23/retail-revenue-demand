# Power BI web reference

Follow [the import steps](README.md) first. Create measures under Products in the order shown. The last section lists the fields for each visual.

## 01 Sales

### Gross sales · GBP, two decimals

```dax
Gross sales = SUM ( 'WeeklySales'[gross_sales] )
```

### Cancellations · GBP, two decimals

```dax
Cancellations = SUM ( 'WeeklySales'[return_value] )
```

### Net sales · GBP, two decimals

```dax
Net sales = [Gross sales] - [Cancellations]
```

### Cancelled share · Percentage, one decimal

```dax
Cancelled share = DIVIDE ( [Cancellations], [Gross sales] )
```

### Sold units · Whole number

```dax
Sold units = SUM ( 'WeeklySales'[units] )
```

## 02 Forecast

### Actual units · Whole number

```dax
Actual units = SUM ( 'Backtest'[actual] )
```

### Model units · Whole number

```dax
Model units = SUM ( 'Backtest'[forecast] )
```

### Baseline units · Whole number

```dax
Baseline units = SUM ( 'Backtest'[baseline] )
```

### WAPE · Percentage, one decimal

```dax
WAPE = DIVIDE (
    SUMX ( 'Backtest', ABS ( 'Backtest'[error] ) ),
    [Actual units]
)
```

### Baseline WAPE · Percentage, one decimal

```dax
Baseline WAPE = DIVIDE (
    SUMX ( 'Backtest', ABS ( 'Backtest'[actual] - 'Backtest'[baseline] ) ),
    [Actual units]
)
```

### Validation WAPE · Percentage, one decimal

```dax
Validation WAPE = CALCULATE ( [WAPE], 'Backtest'[split] = "validation" )
```

### Test WAPE · Percentage, one decimal

```dax
Test WAPE = CALCULATE ( [WAPE], 'Backtest'[split] = "test" )
```

### Test baseline · Percentage, one decimal

```dax
Test baseline = CALCULATE ( [Baseline WAPE], 'Backtest'[split] = "test" )
```

### Next four weeks · Whole number

```dax
Next four weeks = SUM ( 'Products'[forecast] )
```

### Low case · Whole number

```dax
Low case = SUM ( 'Products'[low] )
```

### High case · Whole number

```dax
High case = SUM ( 'Products'[high] )
```

## 03 Promotion

### Discount rate · Percentage, one decimal

```dax
Discount rate = DIVIDE ( SELECTEDVALUE ( 'DiscountChoice'[pct], 10 ), 100 )
```

### Volume growth · Percentage, one decimal

```dax
Volume growth = DIVIDE ( SELECTEDVALUE ( 'GrowthChoice'[pct], 20 ), 100 )
```

### Regular revenue · GBP, two decimals

```dax
Regular revenue = SUMX ( 'Products', 'Products'[forecast] * 'Products'[price] )
```

### Promo revenue · GBP, two decimals

```dax
Promo revenue = VAR CutPct = SELECTEDVALUE ( 'DiscountChoice'[pct], 10 )
VAR GrowthPct = SELECTEDVALUE ( 'GrowthChoice'[pct], 20 )
RETURN
    SUMX (
        'Products',
        VAR Pence = ROUND ( 'Products'[price] * 100, 0 )
        VAR PromoPence = QUOTIENT ( Pence * ( 100 - CutPct ) + 50, 100 )
        VAR PromoQty = QUOTIENT ( 'Products'[forecast] * ( 100 + GrowthPct ) + 50, 100 )
        RETURN DIVIDE ( PromoQty * PromoPence, 100 )
    )
```

### Regular profit · GBP, two decimals

```dax
Regular profit = SUMX (
    'Products',
    'Products'[forecast] * ( 'Products'[price] - 'Products'[unit_cost] )
)
```

### Promo units · Whole number

```dax
Promo units = VAR GrowthPct = SELECTEDVALUE ( 'GrowthChoice'[pct], 20 )
RETURN
    SUMX (
        'Products',
        QUOTIENT ( 'Products'[forecast] * ( 100 + GrowthPct ) + 50, 100 )
    )
```

### Promo profit · GBP, two decimals

```dax
Promo profit = VAR CutPct = SELECTEDVALUE ( 'DiscountChoice'[pct], 10 )
VAR GrowthPct = SELECTEDVALUE ( 'GrowthChoice'[pct], 20 )
RETURN
    SUMX (
        'Products',
        VAR Pence = ROUND ( 'Products'[price] * 100, 0 )
        VAR CostPence = ROUND ( 'Products'[unit_cost] * 100, 0 )
        VAR PromoPence = QUOTIENT ( Pence * ( 100 - CutPct ) + 50, 100 )
        VAR PromoQty = QUOTIENT ( 'Products'[forecast] * ( 100 + GrowthPct ) + 50, 100 )
        RETURN DIVIDE ( PromoQty * ( PromoPence - CostPence ), 100 )
    )
```

### Profit change · GBP, two decimals

```dax
Profit change = [Promo profit] - [Regular profit]
```

### Profit change pct · Percentage, one decimal

```dax
Profit change pct = DIVIDE ( [Profit change], [Regular profit] )
```

## 04 Replenishment

### In stock · Whole number

```dax
In stock = SUM ( 'Products'[on_hand] )
```

### Need incl buffer · Whole number

```dax
Need incl buffer = SUM ( 'Products'[need] )
```

### Order units · Whole number

```dax
Order units = SUM ( 'Products'[order_qty] )
```

### Order spend · GBP, two decimals

```dax
Order spend = SUM ( 'Products'[order_cost] )
```

### Unfilled units · Whole number

```dax
Unfilled units = SUM ( 'Products'[shortfall] )
```

### Profit at risk · GBP, two decimals

```dax
Profit at risk = SUM ( 'Products'[profit_at_risk] )
```

### Early risk SKUs · Whole number

```dax
Early risk SKUs = COUNTROWS (
    FILTER ( 'Products', 'Products'[on_hand] * 28 < 'Products'[forecast] * 'Products'[lead_days] )
) + 0
```

### Total budget · GBP, two decimals

```dax
Total budget = VAR FullNeedPence =
    SUMX ( ALL ( 'Products' ), 'Products'[need] * ROUND ( 'Products'[unit_cost] * 100, 0 ) )
RETURN
    QUOTIENT ( FullNeedPence * 75, 10000 )
```

### Portfolio spend · GBP, two decimals

```dax
Portfolio spend = CALCULATE ( [Order spend], REMOVEFILTERS ( 'Products' ) )
```

### Holiday order · Whole number

```dax
Holiday order = SUM ( 'HolidayCase'[order_qty] )
```

### Holiday spend · GBP, two decimals

```dax
Holiday spend = SUM ( 'HolidayCase'[order_cost] )
```

### Budget left · GBP, two decimals

```dax
Budget left = [Total budget] - [Portfolio spend]
```

## Build the pages

Bare field names refer to measures. Use each column as listed, with no summarization. Use the raw date field for time axes. The source report uses a 1,440 × 904 canvas. All charts and tables respond to the product selector where applicable.

### 01   Sales

| Visual | Title | Fields in order | Sort |
|---|---|---|---|
| Dropdown | Focus product | Products.sku |  |
| Card | Gross sales | Gross sales |  |
| Card | Cancellations | Cancellations |  |
| Card | Net sales | Net sales |  |
| Card | Cancelled share | Cancelled share |  |
| Line | Net sales by week  ·  GBP | WeeklySales.week, Net sales | week ascending |
| Clustered bar | Gross sales by SKU  ·  GBP | Products.sku, Gross sales | Gross sales descending |
| Table | Product mix  ·  select a row to focus the charts | Products.sku, Products.product, Sold units, Net sales, Cancelled share | Net sales descending |

### 02   Forecast

| Visual | Title | Fields in order | Sort |
|---|---|---|---|
| Dropdown | Focus product | Products.sku |  |
| Card | Next four weeks | Next four weeks |  |
| Card | Validation WAPE | Validation WAPE |  |
| Card | Test WAPE | Test WAPE |  |
| Card | Test baseline | Test baseline |  |
| Line | Unit totals by forecast start  ·  actual, recent median and eight-week mean | Backtest.origin, Actual units, Model units, Baseline units | origin ascending |
| Table | Absolute error as a share of units sold | Backtest.origin, Backtest.split, WAPE, Baseline WAPE | origin ascending |
| Table | 5 Dec 2011 – 1 Jan 2012  ·  demand in units and past error range by SKU | Products.sku, Products.product, Next four weeks, Low case, High case, Test WAPE, Test baseline | Next four weeks descending |

### 03   Promotion

| Visual | Title | Fields in order | Sort |
|---|---|---|---|
| Dropdown | Focus product | Products.sku |  |
| Card | Profit change | Profit change |  |
| Card | Regular profit | Regular profit |  |
| Card | Promo profit | Promo profit |  |
| Card | Profit change pct | Profit change pct |  |
| Dropdown | Discount %  ·  default 10 | DiscountChoice.pct |  |
| Dropdown | Unit growth %  ·  default 20 | GrowthChoice.pct |  |
| Table | Applied assumptions and revenue | Discount rate, Volume growth, Regular revenue, Promo revenue | Regular revenue descending |
| Clustered bar | Change in gross profit by SKU  ·  GBP | Products.sku, Profit change | Profit change descending |
| Table | Volume and gross profit  ·  largest losses first | Products.sku, Next four weeks, Promo units, Regular profit, Promo profit, Profit change | Profit change ascending |

### 04   Inventory

| Visual | Title | Fields in order | Sort |
|---|---|---|---|
| Dropdown | Focus product | Products.sku |  |
| Card | Order spend | Order spend |  |
| Card | Holiday spend | Holiday spend |  |
| Card | Profit at risk | Profit at risk |  |
| Card | Early risk SKUs | Early risk SKUs |  |
| Clustered bar | Order units  ·  base and holiday cases | Products.sku, Order units, Holiday order | Order units descending |
| Table | Portfolio budget  ·  fixed across SKU selections | Total budget, Portfolio spend, Budget left | Portfolio spend descending |
| Table | Purchase priorities  ·  base case in units | Products.priority, Products.sku, In stock, Need incl buffer, Order units, Unfilled units, Order spend | priority ascending |
| Table | Before ordering  ·  check cover until first delivery | Products.sku, Products.lead_days, Early risk SKUs, Profit at risk, Holiday order, Holiday spend | Early risk SKUs descending |
