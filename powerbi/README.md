# Power BI report

[Four-page PDF](Report-preview.pdf) · [Excel planner](../excel/Retail_Planner.xlsx) · [DAX measures](Retail.dax) · [Field map](Web-reference.md)

| Page | Finding |
|---|---|
| Sales | £1,728,501.14 net sales across 24 products and 104 weeks. Two year-end weeks have no recorded sales. |
| Forecast | Test error was 46.86% for the eight-week median and 46.81% for the mean. |
| Promotion | At 10% off and 20% more units, gross profit falls from £27,490.58 to £24,788.04 before stock limits. |
| Inventory | Modelled orders cost £15,172.83 under recent trading conditions and £2,804.39 under last year’s holiday pattern. |

The PDF captures the Power BI Service defaults. Tables show visible rows with totals for the full selection. In the interactive report, headers retain the default figures as charts, cards and tables respond to filters.

## Data model

Use one-way filters from `Products[sku]` to each related table. Preserve stock codes as text, dates as dates and money as fixed decimals.

```mermaid
flowchart TD
    P["Products · 24 stock codes"] -->|one to many| W["WeeklySales · 2,496 product weeks"]
    P -->|one to many| B["Backtest · 144 forecasts"]
    P -->|one to many| H["HolidayCase · 24 orders"]
```

| Table | Input |
|---|---|
| Products | [plan.csv](../data/processed/plan.csv) |
| WeeklySales | [weekly.csv](../data/processed/weekly.csv) |
| Backtest | [backtest.csv](../data/processed/backtest.csv) |
| HolidayCase | [holiday_sensitivity.csv](../data/processed/holiday_sensitivity.csv) |
| DiscountChoice | `pct` from 0 to 30 in steps of 5 |
| GrowthChoice | `pct` from 0 to 50 in steps of 5 |

The last two tables are disconnected. The promotion measures read their whole-number selections directly.

## Power BI Service

Run [Retail.dax](Retail.dax) in DAX query view and save the 37 measures. Compare [Acceptance.dax](Acceptance.dax) with the [14 reference results](web-check.csv). Zero discount and zero growth leave profit unchanged. Product 22197 accounts for £5,982.27 of spend. The budget stays at £15,173 when filtered.

## Power BI Desktop

Open [Retail.pbip](Retail.pbip) on Windows with both project folders. Refresh using `DataFolder = Embedded` or the absolute path to the [processed CSVs](../data/processed).

The Desktop layout passed [schema](https://github.com/microsoft/json-schemas/tree/ff6f4de9bac79146c5d1e2e5bdf8b6203efb82e2/fabric) and [theme](https://github.com/microsoft/powerbi-desktop-samples/tree/5b70f4219e748558394ecec59ba08c8fdd05e964/Report%20Theme%20JSON%20Schema) checks. Run `python powerbi/verify.py` to check inputs, measures and 43 report objects. Interactive tests covered the Service report only.

[Methods](../docs/methods.md) · [Sources](../docs/sources.md)
