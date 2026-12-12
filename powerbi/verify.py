"""Verify project references, embedded inputs and report bindings without Power BI Desktop."""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import io
import itertools
import json
import re
from decimal import Decimal
from pathlib import Path
from textwrap import indent

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data" / "processed"
DEFINITION = ROOT / "Retail.Report" / "definition"
INPUTS = {
    "Products": ("plan.csv", 24),
    "WeeklySales": ("weekly.csv", 2496),
    "Backtest": ("backtest.csv", 144),
    "HolidayCase": ("holiday_sensitivity.csv", 24),
}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str):
    if not condition:
        raise ValueError(message)


def validate_schemas(source: Path) -> int:
    """Optional validation against a local checkout of microsoft/json-schemas."""
    from jsonschema import Draft7Validator
    from referencing import Registry, Resource

    definitions = {}
    for path in (source / "fabric").rglob("schema*.json"):
        doc = read(path)
        if "$id" in doc:
            definitions[doc["$id"]] = doc
            # Some embedded schemas use a dot in $id and a hyphen in relative $ref paths.
            definitions[
                "https://developer.microsoft.com/json-schemas/"
                + path.relative_to(source).as_posix()
            ] = doc
    registry = Registry().with_resources(
        (uri, Resource.from_contents(doc)) for uri, doc in definitions.items()
    )
    count = 0
    for path in [
        ROOT / "Retail.pbip",
        ROOT / "Retail.SemanticModel" / "definition.pbism",
        ROOT / "Retail.Report" / "definition.pbir",
        *DEFINITION.rglob("*.json"),
    ]:
        instance = read(path)
        validator = Draft7Validator(definitions[instance["$schema"]], registry=registry)
        for error in validator.iter_errors(instance):
            raise ValueError(f"{path.name} at {error.json_path}: {error.message[:500]}")
        count += 1
    return count


def check_tables(tables: dict) -> dict:
    data = {}
    for name, (filename, count) in INPUTS.items():
        table = tables[name]
        query = "\n".join(table["partitions"][0]["source"]["expression"])
        payload = "".join(
            re.findall(r'^\s*"([a-zA-Z0-9+/=]{30,})",?$', query, re.MULTILINE)
        )
        raw = gzip.decompress(base64.b64decode(payload, validate=True))
        require(
            raw == (DATA / filename).read_bytes().replace(b"\r\n", b"\n"),
            f"Stale payload in {name}",
        )
        require(
            f'DataFolder & "/{filename}"' in query,
            f"Invalid folder override for {name}",
        )
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        require(
            [c["name"] for c in table["columns"]] == reader.fieldnames,
            f"Schema mismatch for {name}",
        )
        data[name] = list(reader)
        require(len(data[name]) == count, f"Row count changed for {name}")
    keys = {row["sku"] for row in data["Products"]}
    require(len(keys) == 24, "Products must have a unique SKU per row")
    for name, rows in data.items():
        require({r["sku"] for r in rows} == keys, f"Unmatched SKU in {name}")
    return data


def check_calculations(data: dict) -> None:
    """Recompute key reporting results independently of the forecasting code."""
    metrics = json.loads(
        (DATA / "metrics.json").read_text(encoding="utf-8"), parse_float=Decimal
    )
    products = data["Products"]

    def total(field, table="Products"):
        return sum(Decimal(r[field]) for r in data[table])

    def pence(r, key):
        return int(Decimal(r[key]) * 100)

    promo = regular = cost = lead = 0
    for r in products:
        price = pence(r, "price")
        unit_cost = pence(r, "unit_cost")
        quantity = int(r["forecast"])
        promo += ((price * 90 + 50) // 100 - unit_cost) * ((quantity * 120 + 50) // 100)
        regular += (price - unit_cost) * quantity
        cost += int(r["need"]) * unit_cost
        lead += int(r["on_hand"]) * 28 < quantity * int(r["lead_days"])
    for field, expected in {
        "budget": cost * 75 // 10000,
        "spend": total("order_cost"),
        "forecast_units": total("forecast"),
        "units_ordered": total("order_qty"),
        "risk_gbp": total("profit_at_risk"),
        "gap_units": total("shortfall"),
        "lead_warnings": lead,
        "base_gp": Decimal(regular) / 100,
        "promo_gp": Decimal(promo) / 100,
        "change_gp": Decimal(promo - regular) / 100,
        "holiday_order_qty": total("order_qty", "HolidayCase"),
        "holiday_spend": total("order_cost", "HolidayCase"),
    }.items():
        require(metrics[field] == expected, f"Reconciliation failed for {field}")
    for stage in ("validation", "test"):
        rows = [row for row in data["Backtest"] if row["split"] == stage]
        for method, key in [
            (metrics["selected"], "forecast"),
            ("recent_8w", "baseline"),
        ]:
            target = next(
                m
                for m in metrics["scores"]
                if m["split"] == stage and m["method"] == method
            )
            error = sum(abs(int(row["actual"]) - int(row[key])) for row in rows)
            wape = Decimal(error) / sum(int(row["actual"]) for row in rows)
            require(
                abs(wape - target["wape"]) < Decimal("1e-10"),
                f"WAPE mismatch for {stage}, {key}",
            )


def check_choices(tables: dict) -> None:
    """Both disconnected selectors must use inclusive whole percentage steps."""
    for name, upper in (("DiscountChoice", 30), ("GrowthChoice", 50)):
        table = tables[name]
        require([c["name"] for c in table["columns"]] == ["pct"], name)
        query = "".join(table["partitions"][0]["source"]["expression"])
        require(
            [int(x) for x in re.findall(r"\{(\d+)\}", query)]
            == list(range(0, upper + 1, 5)),
            f"Wrong percentage steps in {name}",
        )


def check_bindings(tables: dict) -> tuple[int, int]:
    fields = {
        (kind, name, item["name"])
        for name, spec in tables.items()
        for kind, key in (("Column", "columns"), ("Measure", "measures"))
        for item in spec.get(key, [])
    }
    known = set()
    dax = (ROOT / "Retail.dax").read_text(encoding="utf-8")
    for measure in tables["Products"]["measures"]:
        expression = "\n".join(measure["expression"])
        for table, field in re.findall(r"(?:'([^']+)')?\[([^\]]+)\]", expression):
            if table:
                require(("Column", table, field) in fields, f"Missing {table}.{field}")
            else:
                require(field in known, f"Undefined DAX measure {field}")
        name = measure["name"]
        require(
            f"MEASURE 'Products'[{name}] =\n" + indent(expression, "        ") in dax,
            f"DAX web script differs for {name}",
        )
        known.add(name)
    page_folder = DEFINITION / "pages"
    order = read(page_folder / "pages.json")["pageOrder"]
    require(
        len(order) == 4
        and set(order) == {d.name for d in page_folder.iterdir() if d.is_dir()},
        "Page order",
    )
    total = 0
    for page in order:
        meta = read(page_folder / page / "page.json")
        boxes = []
        for path in (page_folder / page / "visuals").glob("*/visual.json"):
            spec = read(path)
            require(spec["name"] == path.parent.name, f"Invalid visual ID in {path}")
            query = spec["visual"].get("query", {})
            roles = query.get("queryState", {}).values()
            items = [p for r in roles for p in r["projections"]] + query.get(
                "sortDefinition", {}
            ).get("sort", [])
            for item in items:
                kind, field = next(iter(item["field"].items()))
                key = (
                    kind,
                    field["Expression"]["SourceRef"]["Entity"],
                    field["Property"],
                )
                require(key in fields, f"Unresolved field {key}")
            pos = spec["position"]
            x, y = pos["x"], pos["y"]
            end_x, end_y = x + pos["width"], y + pos["height"]
            require(
                0 <= x < end_x <= meta["width"] and 0 <= y < end_y <= meta["height"],
                f"Off-page {path}",
            )
            boxes.append((x, y, end_x, end_y))
            total += 1
        for a, b in itertools.combinations(boxes, 2):
            require(
                a[2] <= b[0] or a[3] <= b[1] or b[2] <= a[0] or b[3] <= a[1],
                f"Overlap on {page}",
            )
    return len(known), total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--schemas", type=Path, help="Path to a checkout of microsoft/json-schemas"
    )
    parser.add_argument(
        "--theme-schema", type=Path, help="Path to a Microsoft report theme schema"
    )
    args = parser.parse_args()
    report = ROOT / read(ROOT / "Retail.pbip")["artifacts"][0]["report"]["path"]
    model_path = (
        report / read(report / "definition.pbir")["datasetReference"]["byPath"]["path"]
    )
    model = read(model_path / "model.bim")["model"]
    tables = {t["name"]: t for t in model["tables"]}
    require(
        set(tables) == {*INPUTS, "DiscountChoice", "GrowthChoice"},
        "Expected six model tables",
    )
    links = model["relationships"]
    require(
        {r["fromTable"] for r in links} == set(INPUTS) - {"Products"},
        "Unexpected SKU relationships",
    )
    for r in links:
        require(
            r["fromColumn"] == r["toColumn"] == "sku"
            and r["toTable"] == "Products"
            and r["crossFilteringBehavior"] == "oneDirection",
            "Invalid SKU filter direction",
        )
    rows = check_tables(tables)
    check_calculations(rows)
    check_choices(tables)
    measures, visuals = check_bindings(tables)
    print(
        f"Passed 4 embedded CSV checks, 2 percentage controls, KPI reconciliation, {measures} DAX references and {visuals} visuals."
    )
    if args.schemas:
        print(
            f"Validated {validate_schemas(args.schemas)} project files against Microsoft schemas."
        )
    if args.theme_schema:
        from jsonschema.validators import validator_for

        schema = read(args.theme_schema)
        validator_for(schema)(schema).validate(
            read(report / "StaticResources" / "RegisteredResources" / "Retail.json")
        )
        print("Validated custom report theme.")


if __name__ == "__main__":
    main()
