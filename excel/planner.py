"""Verify the distributed Excel model or create a new scenario from its template.

Only the Python standard library is needed. Spreadsheet calculations run in Excel.
"""

import argparse
import csv
import gzip
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

FOLDER = Path(__file__).resolve().parent
TEMPLATE = FOLDER / "Retail_Planner.xlsx"
DATA = FOLDER.parent / "data" / "processed"
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
S = "{" + NS + "}"
ET.register_namespace("x", NS)
ET.register_namespace(
    "r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
)


def records(filename):
    with (DATA / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check(actual, expected, label):
    # Currency calculations in the XLSX use IEEE doubles. Allow only sub-penny noise.
    if isinstance(expected, str):
        matches = actual == expected
    else:
        matches = actual is not None and abs(
            Decimal(actual) - Decimal(str(expected))
        ) < Decimal("0.000001")
    require(matches, f"{label} expected {expected} but found {actual}")


def cells(book, index):
    root = ET.fromstring(book.read(f"xl/worksheets/sheet{index}.xml"))
    result = {}
    for c in root.iter(S + "c"):
        ref, value = c.get("r"), c.findtext(S + "v")
        require(c.get("t") != "e", f"Workbook error on sheet {index} at {ref}")
        if c.find(S + "f") is not None:
            require(value is not None, f"No formula result for sheet {index} at {ref}")
        result[ref] = value
    return result


def sql_totals(selected):
    """Read the selected rows of the SQL reconciliation target, converting pence once."""
    observed = {}
    path = DATA / "weekly_all.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["sku"] not in selected:
                continue
            key = (row["week"], row["sku"])
            require(key not in observed, f"Duplicate SQL output row {key}")
            observed[key] = [
                int(row["units"]),
                int(row["return_units"]),
                Decimal(row["gross_pence"]) / 100,
                Decimal(row["return_pence"]) / 100,
                int(row["orders"]),
            ]
    return observed


def verify_ledger(book):
    """Compare the source, shared cache and all displayed pivot groups independently."""
    history = cells(book, 7)
    definition = ET.fromstring(book.read("pivotCache/pivotCacheDefinition1.xml"))
    data = ET.fromstring(book.read("pivotCache/pivotCacheRecords1.xml"))
    source = definition.find(".//" + S + "worksheetSource")
    require(
        source.get("sheet") == "History" and source.get("ref") == "B8:H2504",
        "Unexpected pivot source",
    )
    dimensions = [
        [entry.get("v") for entry in field.find(S + "sharedItems")]
        for field in definition.find(S + "cacheFields")[:2]
    ]
    weekly = sorted(records("weekly.csv"), key=lambda r: (r["week"], r["sku"]))
    require(len(weekly) == len(data) == 2496, "Expected 2,496 product-weeks")
    require(
        len({(r["week"], r["sku"]) for r in weekly}) == len(weekly),
        "Duplicate product-week",
    )
    observed = sql_totals({r["sku"] for r in weekly})
    measures = ("units", "return_units", "gross_sales", "return_value", "orders")
    products, weeks = (
        defaultdict(lambda: [Decimal(0)] * 4),
        defaultdict(lambda: [Decimal(0)] * 4),
    )
    for i, (row, cached) in enumerate(zip(weekly, data), 9):
        week, sku = row["week"], row["sku"]
        serial = (date.fromisoformat(week) - date(1899, 12, 30)).days
        values = [Decimal(row[k]) for k in measures]
        # The workbook includes empty weeks left out of the observed-only output.
        require(
            observed.pop((week, sku), [0] * 5) == values,
            f"SQL mismatch for {week} {sku}",
        )
        for col, expected in zip("BCDEFGH", [serial, sku, *values]):
            check(history[f"{col}{i}"], expected, f"History!{col}{i}")
        check(dimensions[0][int(cached[0].get("v"))][:10], week, f"Cache week {i}")
        check(dimensions[1][int(cached[1].get("v"))], sku, f"Cache SKU {i}")
        for j, value in enumerate(values):
            check(cached[2 + j].get("v"), value, f"Cache row {i} {measures[j]}")
            if j < 4:
                products[sku][j] += value
                weeks[serial][j] += value

    require(not observed, "The workbook omitted observed product-weeks")
    for sheet, groups, part, name, count in [
        (8, products, "", "SKU", 24),
        (9, weeks, "2", "Week", 104),
    ]:
        require(len(groups) == count, f"Unexpected number of {name} groups")
        pivot = ET.fromstring(book.read(f"xl/pivotTables/pivotTable{part}.xml"))
        require(
            pivot.get("cacheId") == "1" and pivot.get("name") == "SalesBy" + name,
            f"Invalid {name} pivot",
        )
        display = cells(book, sheet)
        for i, key in enumerate(sorted(groups), 9):
            check(display[f"B{i}"], key, f"{name} group {i}")
            for col, total in zip("CDEF", groups[key]):
                check(display[f"{col}{i}"], total, f"{name} total {key} {col}")
        for j, col in enumerate("CDEF"):
            check(
                display[f"{col}{9 + count}"],
                sum(row[j] for row in groups.values()),
                f"{name} grand total {col}",
            )


def verify_plan(book):
    summary, orders, demand, offer, checks = (cells(book, i) for i in (1, 2, 4, 5, 10))
    metrics = json.loads((DATA / "metrics.json").read_text(encoding="utf-8"))
    for cell, key in {
        "C7": "budget",
        "B12": "forecast_units",
        "C12": "units_ordered",
        "D12": "spend",
        "F12": "gap_units",
        "G12": "risk_gbp",
        "C24": "base_revenue",
        "D24": "promo_revenue",
        "C25": "base_gp",
        "D25": "promo_gp",
        "E25": "change_gp",
    }.items():
        check(summary[cell], metrics[key], "Decision!" + cell)
    check(summary["E12"], metrics["budget"] - metrics["spend"], "Cash left")
    check(orders["E35"], metrics["lead_warnings"], "Lead time warnings")
    check(demand["K6"], metrics["holiday_factor"], "Holiday sensitivity")
    plan = records("plan.csv")
    promo = {p["sku"]: p for p in records("promotion.csv")}
    require(len(plan) == len(promo) == 24, "Expected 24 products")
    for i, row in enumerate(sorted(plan, key=lambda p: int(p["priority"])), 9):
        for col, key in {
            "B": "priority",
            "C": "sku",
            "D": "product",
            "E": "forecast",
            "F": "need",
            "G": "order_qty",
            "H": "order_cost",
            "I": "shortfall",
            "J": "profit_at_risk",
        }.items():
            value = row[key] if key in {"sku", "product"} else Decimal(row[key])
            check(orders[f"{col}{i}"], value, f"Orders!{col}{i}")
    for i, row in enumerate(sorted(plan, key=lambda p: p["sku"]), 9):
        for col, key in {
            "G": "low",
            "H": "forecast",
            "I": "high",
            "K": "safety_stock",
        }.items():
            check(demand[f"{col}{i}"], int(row[key]), f"Demand!{col}{i}")
        product = promo[row["sku"]]
        check(offer[f"B{i}"], row["sku"], f"Promotion!B{i}")
        check(offer[f"G{i}"], int(product["promo_qty"]), f"Promotion!G{i}")
        for col, key in {
            "F": "promo_pence",
            "H": "base_revenue_pence",
            "I": "promo_revenue_pence",
            "J": "base_gp_pence",
            "K": "promo_gp_pence",
        }.items():
            check(
                offer[f"{col}{i}"], Decimal(product[key]) / 100, f"Promotion!{col}{i}"
            )
    for cell in [
        "C42",
        *[f"H{i}" for i in range(17, 41)],
        *[f"G{i}" for i in range(8, 12)],
    ]:
        check(checks[cell], "Pass", "Checks!" + cell)
    return {row["sku"] for row in plan}


def generate(target, changes):
    """Copy the verified model while preserving native PivotTable and validation parts."""
    require(target.suffix.lower() == ".xlsx", "Output must end in .xlsx")
    require(
        not target.exists(),
        "Choose a new file. Existing workbooks are never overwritten.",
    )
    with (
        ZipFile(TEMPLATE) as source,
        ZipFile(target, "x", compression=ZIP_DEFLATED) as out,
    ):
        for path in source.namelist():
            raw = source.read(path)
            if path == "xl/workbook.xml":
                root = ET.fromstring(raw)
                root.find(S + "calcPr").attrib.update(
                    {"fullCalcOnLoad": "1", "forceFullCalc": "1", "calcMode": "auto"}
                )
            elif path.startswith("xl/worksheets/sheet") and path.endswith(".xml"):
                root = ET.fromstring(raw)
                for cell in root.iter(S + "c"):
                    ref = cell.get("r")
                    if path == "xl/worksheets/sheet1.xml" and ref in changes:
                        cell.find(S + "v").text = str(changes[ref])
                    # Never present old scenario results as current. Excel rebuilds these on open.
                    if (
                        cell.find(S + "f") is not None
                        and cell.find(S + "v") is not None
                    ):
                        cell.remove(cell.find(S + "v"))
                        cell.attrib.pop("t", None)
            else:
                out.writestr(path, raw)
                continue
            out.writestr(
                path, ET.tostring(root, encoding="utf-8", xml_declaration=True)
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--out", type=Path, help="Optional destination for a fresh scenario workbook"
    )
    cli.add_argument("--case", choices=["Base", "Low", "High", "Holiday"])
    cli.add_argument("--budget", type=Decimal, help="GBP, maximum two decimal places")
    cli.add_argument("--safety", type=Decimal, help="Safety stock percentage, e.g. 10")
    cli.add_argument(
        "--discount", type=Decimal, help="Price reduction percentage, e.g. 10"
    )
    cli.add_argument(
        "--uplift", type=Decimal, help="Assumed increase in units, e.g. 20"
    )
    cli.add_argument("--sku")
    opt = cli.parse_args()
    with ZipFile(TEMPLATE) as book:
        verify_ledger(book)
        skus = verify_plan(book)
    print(
        "Verified the distributed workbook against 2,496 weekly records, two PivotTables and 24 order and promotion rows."
    )
    if opt.sku is not None and opt.sku not in skus:
        cli.error("Choose a SKU from plan.csv")
    changes = {"B7": opt.case, "G7": opt.sku}
    for cell, value, limit in [
        ("C7", opt.budget, 100_000_000),
        ("D7", opt.safety, 100),
        ("E7", opt.discount, 100),
        ("F7", opt.uplift, 300),
    ]:
        if value is None:
            continue
        if (
            not value.is_finite()
            or not 0 <= value <= limit
            or value.as_tuple().exponent < -2
        ):
            cli.error(
                f"Decision!{cell} requires 0 to {limit} with at most two decimal places"
            )
        changes[cell] = value if cell == "C7" else value / 100
    changes = {k: v for k, v in changes.items() if v is not None}
    if changes and not opt.out:
        cli.error("Provide --out to save a scenario.")
    if opt.out:
        generate(opt.out, changes)
        print(f"Open {opt.out} in Excel to calculate your scenario.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError) as exc:
        raise SystemExit(f"Planner error: {exc}") from exc
