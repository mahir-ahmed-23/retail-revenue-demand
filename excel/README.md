# Excel order planner

[Open the workbook](Retail_Planner.xlsx) · [View the Power BI report](../powerbi/Report-preview.pdf) · [Inspect individual orders](../data/processed/plan.csv)

**Check delivery dates before placing the order.** At regular prices, £15,172.83 buys 15,562 units. That leaves a forecast gap of 839 units across eight products, worth £952.07 in gross profit. Two products, 22197 and 21621, could run out before the supplier arrives.

## Change the assumptions

Open a copy in Excel with XLOOKUP support. The editable cells on **Decision** use blue text on gold. Enter rates as percentages.

| Cell | Input | Default |
|---|---|---:|
| B7 | Demand scenario | Base |
| C7 | Purchasing limit | £15,173 |
| D7 | Safety stock | 10% |
| E7 | Discount | 10% |
| F7 | Extra units sold | 20% |
| G7 | Product to inspect | 22197 |

Changing the product updates its sales and stock details. Portfolio totals stay fixed. The promotion comparison uses base demand with unlimited stock, independent of the order scenario. Setting E7 and F7 to zero restores regular revenue and profit.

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

From the repository root, verify the saved workbook or create a separate scenario copy. Open the new copy in Excel to recalculate its formulas.

```sh
python excel/planner.py
python excel/planner.py --case Holiday --out holiday.xlsx
```

Recalculation and PivotTable refresh tests used LibreOffice Calc. Native Excel for Mac behaviour remains unverified.

[Sources and attribution](../docs/sources.md)
