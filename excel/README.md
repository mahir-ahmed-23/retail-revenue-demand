# Excel order planner

[Open the workbook](Retail_Planner.xlsx) · [View the Power BI report](../powerbi/Report-preview.pdf) · [Inspect individual orders](../data/processed/plan.csv)

The base order leaves 839 units uncovered across eight products, risking £952.07 in gross profit. Confirm delivery dates for 22197 and 21621 to avoid earlier shortages.

## Change the assumptions

Use Excel with XLOOKUP. Edit the blue-on-gold cells on **Decision** and enter rates as percentages.

| Cell | Input | Default |
|---|---|---:|
| B7 | Demand scenario | Base |
| C7 | Purchasing limit | £15,173 |
| D7 | Safety stock | 10% |
| E7 | Discount | 10% |
| F7 | Extra units sold | 20% |
| G7 | Product to inspect | 22197 |

G7 changes product details only. The promotion uses base demand with unlimited stock. Set E7 and F7 to zero to restore regular pricing and volume.

## Compare the four orders

| Scenario | Forecast units | Order units | Spend | Uncovered units |
|---|---:|---:|---:|---:|
| Low | 26,156 | 14,698 | £12,929.74 | 0 |
| Base | 32,722 | 15,562 | £15,172.83 | 839 |
| High | 64,296 | 20,637 | £15,172.84 | 26,795 |
| Holiday | 11,841 | 3,534 | £2,804.39 | 0 |

Low and High apply each product’s most extreme past forecast errors. Holiday applies the previous December’s sales ratio of 36.19%. These are scenarios for 5 December 2011 to 1 January 2012. Stock, costs, lead times and the budget are simulated. See the [allocation rules](../docs/methods.md).

## Trace the workbook

- **Catalog** holds product assumptions and forecast errors. **Orders** allocates cash to sales gaps first, then to safety stock.
- **Decision** uses XLOOKUP, INDEX/MATCH, SUMIFS and COUNTIFS for the selected product.
- **Products** and **Weeks** are PivotTables from the 2,496 rows in **History**. After **Data → Refresh All**, each unfiltered pivot should show 692,815 units sold, 11,867 reversed, £1,761,326.50 in gross sales and £32,825.36 in cancellations.
- **Checks** compares the default orders with the [base plan](../data/processed/plan.csv). The budget check stays active when assumptions change.

Verify the workbook or create a holiday scenario. Recalculate the copy in Excel.

```sh
python excel/planner.py
python excel/planner.py --case Holiday --out holiday.xlsx
```

Recalculation and PivotTable refresh tests used LibreOffice Calc. Excel for Mac remains untested.

[Sources and attribution](../docs/sources.md)
