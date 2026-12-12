# Power BI field map

[Data model](README.md) · [37 DAX measures](Retail.dax) · [Service report](Report-preview.pdf)

The Desktop project uses a 1,440 × 904 canvas. Each page filters by `Products.sku`. Use unsummarised columns and raw dates. Unqualified names indicate measures.

| Display format | Measures |
|---|---|
| GBP · 2 decimals | Gross sales, Cancellations, Net sales, Regular revenue, Promo revenue, Regular profit, Promo profit, Profit change, Order spend, Profit at risk, Total budget, Portfolio spend, Holiday spend, Budget left |
| Percentage · 2 decimals | Cancelled share, WAPE, Baseline WAPE, Validation WAPE, Test WAPE, Test baseline, Discount rate, Volume growth, Profit change pct |
| Whole number | Sold units, Actual units, Model units, Baseline units, Next four weeks, Low case, High case, Promo units, In stock, Need incl buffer, Order units, Unfilled units, Early risk SKUs, Holiday order |

## 01 Sales

**Cards** · Gross sales, Cancellations, Net sales, Cancelled share

| Visual | Fields in order | Sort |
|---|---|---|
| Line | WeeklySales.week, Net sales | week ascending |
| Clustered bar | Products.sku, Gross sales | Gross sales descending |
| Table | Products.sku, Products.product, Sold units, Net sales, Cancelled share | Net sales descending |

## 02 Forecast

**Cards** · Next four weeks, Validation WAPE, Test WAPE, Test baseline

| Visual | Fields in order | Sort |
|---|---|---|
| Line | Backtest.origin, Actual units, Model units, Baseline units | origin ascending |
| Table | Backtest.origin, Backtest.split, WAPE, Baseline WAPE | origin ascending |
| Table | Products.sku, Products.product, Next four weeks, Low case, High case, Test WAPE, Test baseline | Next four weeks descending |

## 03 Promotion

**Cards** · Profit change, Regular profit, Promo profit, Profit change pct

| Visual | Fields in order | Sort |
|---|---|---|
| Dropdown | DiscountChoice.pct | — |
| Dropdown | GrowthChoice.pct | — |
| Table | Discount rate, Volume growth, Regular revenue, Promo revenue | Regular revenue descending |
| Clustered bar | Products.sku, Profit change | Profit change descending |
| Table | Products.sku, Next four weeks, Promo units, Regular profit, Promo profit, Profit change | Profit change ascending |

## 04 Inventory

**Cards** · Order spend, Holiday spend, Profit at risk, Early risk SKUs

| Visual | Fields in order | Sort |
|---|---|---|
| Clustered bar | Products.sku, Order units, Holiday order | Order units descending |
| Table | Total budget, Portfolio spend, Budget left | Portfolio spend descending |
| Table | Products.priority, Products.sku, In stock, Need incl buffer, Order units, Unfilled units, Order spend | priority ascending |
| Table | Products.sku, Products.lead_days, Early risk SKUs, Profit at risk, Holiday order, Holiday spend | Early risk SKUs descending |
