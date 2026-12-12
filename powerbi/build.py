"""Generate the Power BI model, report, DAX query and field map."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from textwrap import indent

from report import DEFINITION, HEIGHT, REPORT, SCHEMA, SKU, THEME, WIDTH, pages

from model import COUNT, GBP, MEASURES, RATE, semantic_model

ROOT = Path(__file__).resolve().parent


def write(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def web_reference(report_pages: list) -> str:
    """Document the native project without duplicating the DAX query."""
    count = sum(len(group) for group in MEASURES.values())
    lines = [
        "# Power BI field map",
        "",
        f"[Data model](README.md) · [{count} DAX measures](Retail.dax) · [Service report](Report-preview.pdf)",
        "",
        (
            f"The Desktop project uses a {WIDTH:,} × {HEIGHT:,} canvas. Each page filters by `{SKU}`. "
            "Use unsummarised columns and raw dates. Unqualified names indicate measures."
        ),
        "",
        "| Display format | Measures |",
        "|---|---|",
    ]
    for fmt, label in (
        (GBP, "GBP · 2 decimals"),
        (RATE, "Percentage · 2 decimals"),
        (COUNT, "Whole number"),
    ):
        fields = [
            name
            for measures in MEASURES.values()
            for name, _, unit in measures
            if unit == fmt
        ]
        lines.append(f"| {label} | {', '.join(fields)} |")
    lines.append("")
    types = {
        "slicer": "Dropdown",
        "tableEx": "Table",
        "clusteredBarChart": "Clustered bar",
        "lineChart": "Line",
    }
    for page in report_pages:
        visuals = [item["visual"] for item in page.visuals.values()]
        cards = [
            vis["query"]["queryState"]["Data"]["projections"][0]["displayName"]
            for vis in visuals
            if vis["visualType"] == "cardVisual"
        ]
        lines += [
            "## " + " ".join(page.metadata["displayName"].split()),
            "",
            "**Cards** · " + ", ".join(cards),
            "",
            "| Visual | Fields in order | Sort |",
            "|---|---|---|",
        ]
        for vis in visuals:
            if vis["visualType"] not in types:
                continue
            fields = [
                p["queryRef"] if "Column" in p["field"] else p["displayName"]
                for r in vis["query"]["queryState"].values()
                for p in r["projections"]
            ]
            if vis["visualType"] == "slicer" and fields == [SKU]:
                continue
            order = vis["query"].get("sortDefinition", {}).get("sort", [])
            sort = "—"
            if order:
                sort = (
                    next(iter(order[0]["field"].values()))["Property"]
                    + " "
                    + order[0]["direction"].lower()
                )
            lines.append(
                f"| {types[vis['visualType']]} | {', '.join(fields)} | {sort} |"
            )
        lines.append("")
    return "\n".join(lines)


def web_query() -> str:
    """Define all measures at once and expose their initial values for inspection."""
    statements = ["DEFINE"]
    fields = []
    for group, measures in MEASURES.items():
        statements.append("    // " + group)
        for name, dax, _ in measures:
            statements.extend(
                [f"    MEASURE 'Products'[{name}] =", indent(dax, "        "), ""]
            )
            fields.append(f'    "{name}", [{name}]')
    statements.extend(["EVALUATE", "ROW (", ",\n".join(fields), ")", ""])
    return "\n".join(statements)


def build(root: Path = ROOT) -> None:
    report = root / "Retail.Report"
    model = root / "Retail.SemanticModel"
    definition = report / "definition"
    report_pages = pages()
    write(
        root / "Retail.pbip",
        {
            "$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": report.name}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    write(
        report / "definition.pbir",
        {
            "$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../" + model.name}},
        },
    )
    write(
        model / "definition.pbism",
        {
            "$schema": SCHEMA
            + "item/semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "4.0",
            "settings": {},
        },
    )
    write(model / "model.bim", semantic_model())
    write(report / "StaticResources" / "RegisteredResources" / "Retail.json", THEME)
    write(
        definition / "version.json",
        {
            "$schema": SCHEMA + DEFINITION + "versionMetadata/1.0.0/schema.json",
            "version": "2.0.0",
        },
    )
    write(definition / "report.json", REPORT)
    write(
        definition / "pages" / "pages.json",
        {
            "$schema": SCHEMA + DEFINITION + "pagesMetadata/1.0.0/schema.json",
            "pageOrder": [p.name for p in report_pages],
            "activePageName": report_pages[0].name,
        },
    )
    for page in report_pages:
        folder = definition / "pages" / page.name
        write(folder / "page.json", page.metadata)
        for name, visual in page.visuals.items():
            write(folder / "visuals" / name / "visual.json", visual)
    (root / "Retail.dax").write_text(web_query(), encoding="utf-8")
    (root / "Web-reference.md").write_text(
        web_reference(report_pages), encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT,
        help="Use a clean folder to compare revisions.",
    )
    build(parser.parse_args().output)
