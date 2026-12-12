# Power BI report

[View the four pages](Report-preview.pdf) · [Explore all 24 products in Excel](../excel/Retail_Planner.xlsx) · [Inspect the DAX](Retail.dax)

**The proposed discount costs £2,702.54 in gross profit**, even if sales volume rises 20% and stock is unlimited. The inventory decision depends on how many days the retailer will trade over the holidays.

| Page | What the report shows |
|---|---|
| Sales | Net sales of £1,728,501.14 across 104 weeks. Two weeks at year-end have no recorded sales. |
| Forecast | The eight-week median produces 46.86% test error. The simple mean performs slightly better at 46.81%. |
| Promotion | At 10% off, gross profit falls from £27,490.58 to £24,788.04. |
| Inventory | The base order costs £15,172.83. A quieter holiday period would reduce it to £2,804.39. |

The PDF shows the saved Power BI Service report. Each header gives the default figure across all products. The interactive charts, cards and tables respond to selections in Power BI. The PDF shows only the visible table rows and includes every selected row in the totals.

## Data model

Power Query loads six tables. A single product selection filters all three related tables by stock code. The discount and volume selectors have no relationships. The promotion measures read their values directly.

```mermaid
flowchart TD
    P["Products · 24 stock codes"] -->|one to many| W["WeeklySales · 2,496 product weeks"]
    P -->|one to many| B["Backtest · 144 forecasts"]
    P -->|one to many| H["HolidayCase · 24 orders"]
```

## Reproduce the measures in Power BI Service

1. Load [plan.csv](../data/processed/plan.csv), [weekly.csv](../data/processed/weekly.csv), [backtest.csv](../data/processed/backtest.csv) and [holiday_sensitivity.csv](../data/processed/holiday_sensitivity.csv) as Products, WeeklySales, Backtest and HolidayCase. Keep stock codes as text, dates as dates and currency as fixed decimals. Add two disconnected tables with a whole-number column named `pct`. Use steps of 5 from 0 to 30 for DiscountChoice and 0 to 50 for GrowthChoice.
2. Create the three single-direction relationships above using `Products[sku]`. Leave `DiscountChoice` and `GrowthChoice` disconnected.
3. Where web editing is enabled, run [Retail.dax](Retail.dax) in DAX query view and save the 37 measures. The [reference](Web-reference.md) lists individual formulas and formats.
4. Run [Acceptance.dax](Acceptance.dax) and compare the output with [14 observed Service values](web-check.csv). A zero discount and zero volume change produce £0.00 profit change. Filtering to product 22197 shows £5,982.27 spend while the full budget stays at £15,173.

## Desktop project

[Retail.pbip](Retail.pbip) provides an alternative layout with the same measures. Open it in Power BI Desktop on Windows with both project folders alongside it. Refresh with `DataFolder` set to `Embedded`, or point that parameter to an absolute path containing the [processed CSVs](../data/processed).

Run `python powerbi/verify.py` from the repository root to check inputs, formulas, field references and the 43 visual definitions. The project passed [Fabric schema](https://github.com/microsoft/json-schemas/tree/ff6f4de9bac79146c5d1e2e5bdf8b6203efb82e2/fabric) and [theme](https://github.com/microsoft/powerbi-desktop-samples/tree/5b70f4219e748558394ecec59ba08c8fdd05e964/Report%20Theme%20JSON%20Schema) validation. Interactive testing covered the Service report. Desktop refresh and rendering remain unverified.

[Methods and assumptions](../docs/methods.md) · [Data sources](../docs/sources.md)
