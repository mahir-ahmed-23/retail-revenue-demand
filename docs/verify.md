# Reproduce the analysis

[Methods](methods.md) · [Sources](sources.md) · [Power BI report](../powerbi/Report-preview.pdf) · [Excel planner](../excel/Retail_Planner.xlsx)

## Verify the included data

From the repository root, create a Python 3.12 environment. The checks run offline after installation.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify.py
```

In Windows PowerShell, replace the first two lines with `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1`.

| Check | Expected result |
|---|---|
| [Forecasting](../src/model.py) | The median wins validation. Test error is 46.86% against the mean’s 46.81%. |
| [Weekly sales](../sql/README.md) | Both translated SQL queries match all 188,178 observed product-weeks. |
| [Excel](../excel/README.md) | Two PivotTables reconcile to 2,496 product-weeks. The 24 orders cost £15,172.83. |
| [Power BI](../powerbi/README.md) | Embedded data match the four CSV files. The model contains 37 measures. |
| [Promotion](../data/processed/promotion.csv) | Without inventory constraints, the default offer reduces gross profit by £2,702.54. |

The [automated workflow](../.github/workflows/quality.yml) defines Python checks for Linux, macOS and Windows. The workbook and Power BI checks examine saved files. Native Excel and Power BI Desktop interactions require separate application tests.

## Additional checks

R checks 168 median forecasts independently. Playwright tests the simulator in Chromium. The final command retrieves Google’s single-day sample and verifies the funnel counts.

```sh
Rscript --vanilla analysis/test_risk.R
python -m pip install playwright
python -m playwright install chromium
python tests/browser_checks.py
python sql/check_ga4.py
```

The [SQL guide](../sql/README.md) covers local Spark and cloud export comparisons. The [Power BI acceptance query](../powerbi/Acceptance.dax) runs against the saved measures and returns [14 reference values](../powerbi/web-check.csv).

## Rebuild from the original archive

Use a fresh copy. These commands download the UCI archive, check its SHA-256 and regenerate the processed tables, simulator and R outputs.

```sh
python src/extract.py
python src/prepare.py
python src/model.py
python web/build.py
Rscript --vanilla analysis/forecast_risk.R
python verify.py
```

The workbook, Power BI files and management brief are snapshots. Changes to the underlying data require a separate refresh and review of those files.
