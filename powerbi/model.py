"""Power Query sources and reviewed DAX definitions for the retail model."""

from __future__ import annotations

import base64
import csv
import gzip
import textwrap
import uuid
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
FILES = {
    "Products": "plan.csv",
    "WeeklySales": "weekly.csv",
    "Backtest": "backtest.csv",
    "HolidayCase": "holiday_sensitivity.csv",
}
CHOICES = {"DiscountChoice": range(0, 31, 5), "GrowthChoice": range(0, 51, 5)}
DATE = {"week", "origin"}
TEXT = {"sku", "product", "split"}
MONEY = {
    "price",
    "unit_cost",
    "order_cost",
    "profit_at_risk",
    "gross_sales",
    "return_value",
}

GBP = '"£"#,0.00;-"£"#,0.00;"£"0.00'
COUNT = "#,0;-#,0;0"
RATE = "0.0%;-0.0%;0.0%"
DATE_FORMAT = "dd MMM yyyy"


def columns(table: str) -> list[str]:
    if table in CHOICES:
        return ["pct"]
    with (DATA / FILES[table]).open(encoding="utf-8-sig", newline="") as source:
        return next(csv.reader(source))


def value_type(column: str) -> tuple[str, str, str]:
    """Tabular type, corresponding M type and model format string."""
    if column in TEXT:
        return "string", "type text", ""
    if column in DATE:
        return "dateTime", "type date", DATE_FORMAT
    if column in MONEY:
        return "decimal", "Currency.Type", GBP
    return "int64", "Int64.Type", COUNT


def column_spec(column: str) -> dict:
    dtype, _, fmt = value_type(column)
    spec = {
        "name": column,
        "sourceColumn": column,
        "dataType": dtype,
        "summarizeBy": "none",
    }
    if fmt:
        spec["formatString"] = fmt
    if column in DATE:
        spec["annotations"] = [{"name": "UnderlyingDateTimeDataType", "value": "Date"}]
    return spec


def source_query(table: str) -> list[str]:
    """Default to the same CSV bytes as the repository. A folder override enables refresh."""
    if table in CHOICES:
        values = ", ".join("{" + str(v) + "}" for v in CHOICES[table])
        return ["#table(type table [pct = Int64.Type], {" + values + "})"]
    filename = FILES[table]
    raw = (DATA / filename).read_bytes().replace(b"\r\n", b"\n")
    payload = base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii")
    parts = [f'            "{p}"' for p in textwrap.wrap(payload, 12000)]
    types = ", ".join('{"' + k + '", ' + value_type(k)[1] + "}" for k in columns(table))
    return [
        "let",
        '    Input = if DataFolder = "Embedded" then',
        "        Binary.Decompress(Binary.FromText(Text.Combine({",
        *[p + ("," if i < len(parts) - 1 else "") for i, p in enumerate(parts)],
        "        }), BinaryEncoding.Base64), Compression.GZip)",
        f'    else File.Contents(DataFolder & "/{filename}"),',
        '    Data = Csv.Document(Input, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Headers = Table.PromoteHeaders(Data, [PromoteAllScalars=true]),",
        "    Typed = Table.TransformColumnTypes(Headers, {" + types + '}, "en-GB")',
        "in",
        "    Typed",
    ]


# Dependencies precede their uses so the formulas can also be entered in the web model editor.
MEASURES = {
    "01 Sales": [
        ("Gross sales", "SUM ( 'WeeklySales'[gross_sales] )", GBP),
        ("Cancellations", "SUM ( 'WeeklySales'[return_value] )", GBP),
        ("Net sales", "[Gross sales] - [Cancellations]", GBP),
        ("Cancelled share", "DIVIDE ( [Cancellations], [Gross sales] )", RATE),
        ("Sold units", "SUM ( 'WeeklySales'[units] )", COUNT),
    ],
    "02 Forecast": [
        ("Actual units", "SUM ( 'Backtest'[actual] )", COUNT),
        ("Model units", "SUM ( 'Backtest'[forecast] )", COUNT),
        ("Baseline units", "SUM ( 'Backtest'[baseline] )", COUNT),
        (
            "WAPE",
            """DIVIDE (
    SUMX ( 'Backtest', ABS ( 'Backtest'[error] ) ),
    [Actual units]
)""",
            RATE,
        ),
        (
            "Baseline WAPE",
            """DIVIDE (
    SUMX ( 'Backtest', ABS ( 'Backtest'[actual] - 'Backtest'[baseline] ) ),
    [Actual units]
)""",
            RATE,
        ),
        (
            "Validation WAPE",
            """CALCULATE ( [WAPE], 'Backtest'[split] = "validation" )""",
            RATE,
        ),
        ("Test WAPE", """CALCULATE ( [WAPE], 'Backtest'[split] = "test" )""", RATE),
        (
            "Test baseline",
            """CALCULATE ( [Baseline WAPE], 'Backtest'[split] = "test" )""",
            RATE,
        ),
        ("Next four weeks", "SUM ( 'Products'[forecast] )", COUNT),
        ("Low case", "SUM ( 'Products'[low] )", COUNT),
        ("High case", "SUM ( 'Products'[high] )", COUNT),
    ],
    "03 Promotion": [
        (
            "Discount rate",
            "DIVIDE ( SELECTEDVALUE ( 'DiscountChoice'[pct], 10 ), 100 )",
            RATE,
        ),
        (
            "Volume growth",
            "DIVIDE ( SELECTEDVALUE ( 'GrowthChoice'[pct], 20 ), 100 )",
            RATE,
        ),
        (
            "Regular revenue",
            "SUMX ( 'Products', 'Products'[forecast] * 'Products'[price] )",
            GBP,
        ),
        (
            "Promo revenue",
            """VAR CutPct = SELECTEDVALUE ( 'DiscountChoice'[pct], 10 )
VAR GrowthPct = SELECTEDVALUE ( 'GrowthChoice'[pct], 20 )
RETURN
    SUMX (
        'Products',
        VAR Pence = ROUND ( 'Products'[price] * 100, 0 )
        VAR PromoPence = QUOTIENT ( Pence * ( 100 - CutPct ) + 50, 100 )
        VAR PromoQty = QUOTIENT ( 'Products'[forecast] * ( 100 + GrowthPct ) + 50, 100 )
        RETURN DIVIDE ( PromoQty * PromoPence, 100 )
    )""",
            GBP,
        ),
        (
            "Regular profit",
            """SUMX (
    'Products',
    'Products'[forecast] * ( 'Products'[price] - 'Products'[unit_cost] )
)""",
            GBP,
        ),
        # Exact half-up rounding in integer pence and whole units for non-negative scenarios.
        (
            "Promo units",
            """VAR GrowthPct = SELECTEDVALUE ( 'GrowthChoice'[pct], 20 )
RETURN
    SUMX (
        'Products',
        QUOTIENT ( 'Products'[forecast] * ( 100 + GrowthPct ) + 50, 100 )
    )""",
            COUNT,
        ),
        (
            "Promo profit",
            """VAR CutPct = SELECTEDVALUE ( 'DiscountChoice'[pct], 10 )
VAR GrowthPct = SELECTEDVALUE ( 'GrowthChoice'[pct], 20 )
RETURN
    SUMX (
        'Products',
        VAR Pence = ROUND ( 'Products'[price] * 100, 0 )
        VAR CostPence = ROUND ( 'Products'[unit_cost] * 100, 0 )
        VAR PromoPence = QUOTIENT ( Pence * ( 100 - CutPct ) + 50, 100 )
        VAR PromoQty = QUOTIENT ( 'Products'[forecast] * ( 100 + GrowthPct ) + 50, 100 )
        RETURN DIVIDE ( PromoQty * ( PromoPence - CostPence ), 100 )
    )""",
            GBP,
        ),
        ("Profit change", "[Promo profit] - [Regular profit]", GBP),
        ("Profit change pct", "DIVIDE ( [Profit change], [Regular profit] )", RATE),
    ],
    "04 Replenishment": [
        ("In stock", "SUM ( 'Products'[on_hand] )", COUNT),
        ("Need incl buffer", "SUM ( 'Products'[need] )", COUNT),
        ("Order units", "SUM ( 'Products'[order_qty] )", COUNT),
        ("Order spend", "SUM ( 'Products'[order_cost] )", GBP),
        ("Unfilled units", "SUM ( 'Products'[shortfall] )", COUNT),
        ("Profit at risk", "SUM ( 'Products'[profit_at_risk] )", GBP),
        (
            "Early risk SKUs",
            """COUNTROWS (
    FILTER ( 'Products', 'Products'[on_hand] * 28 < 'Products'[forecast] * 'Products'[lead_days] )
) + 0""",
            COUNT,
        ),
        (
            "Total budget",
            """VAR FullNeedPence =
    SUMX ( ALL ( 'Products' ), 'Products'[need] * ROUND ( 'Products'[unit_cost] * 100, 0 ) )
RETURN
    QUOTIENT ( FullNeedPence * 75, 10000 )""",
            GBP,
        ),
        (
            "Portfolio spend",
            "CALCULATE ( [Order spend], REMOVEFILTERS ( 'Products' ) )",
            GBP,
        ),
        ("Holiday order", "SUM ( 'HolidayCase'[order_qty] )", COUNT),
        ("Holiday spend", "SUM ( 'HolidayCase'[order_cost] )", GBP),
        ("Budget left", "[Total budget] - [Portfolio spend]", GBP),
    ],
}


def semantic_model() -> dict:
    tables = []
    for table in [*FILES, *CHOICES]:
        entry = {
            "name": table,
            "columns": [column_spec(name) for name in columns(table)],
            "partitions": [
                {
                    "name": table,
                    "mode": "import",
                    "source": {"type": "m", "expression": source_query(table)},
                }
            ],
        }
        if table == "Products":
            entry["measures"] = [
                {
                    "name": name,
                    "expression": dax.splitlines(),
                    "formatString": fmt,
                    "displayFolder": group,
                }
                for group, measures in MEASURES.items()
                for name, dax, fmt in measures
            ]
        tables.append(entry)
    return {
        "name": "Retail",
        "compatibilityLevel": 1600,
        "model": {
            "culture": "en-GB",
            "sourceQueryCulture": "en-GB",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "expressions": [
                {
                    "name": "DataFolder",
                    "kind": "m",
                    "expression": '"Embedded" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
                }
            ],
            "tables": tables,
            "relationships": [
                {
                    "name": str(
                        uuid.uuid5(uuid.NAMESPACE_URL, f"urn:retail:{fact}:sku")
                    ),
                    "fromTable": fact,
                    "fromColumn": "sku",
                    "toTable": "Products",
                    "toColumn": "sku",
                    "fromCardinality": "many",
                    "toCardinality": "one",
                    "crossFilteringBehavior": "oneDirection",
                }
                for fact in ("WeeklySales", "Backtest", "HolidayCase")
            ],
            "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "0"}],
        },
    }
