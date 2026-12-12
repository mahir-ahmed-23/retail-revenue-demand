"""Build the native Power BI model, report definition and web reconstruction guide."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from textwrap import indent

from report import DEFINITION, REPORT, SCHEMA, THEME, pages

from model import COUNT, GBP, MEASURES, RATE, semantic_model

ROOT = Path(__file__).resolve().parent


def write(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def web_reference(report_pages: list) -> str:
    """Keep the web checklist and formulas in lockstep with the PBIR project."""
    block = chr(96) * 3
    lines = [
        "# Power BI web reference",
        "",
        (
            "Follow [the import steps](README.md) first. Create measures under Products in the order shown. "
            "The last section lists the fields for each visual."
        ),
        "",
    ]
    formats = {
        GBP: "GBP, two decimals",
        COUNT: "Whole number",
        RATE: "Percentage, one decimal",
    }
    for group, measures in MEASURES.items():
        lines += ["## " + group, ""]
        for name, dax, fmt in measures:
            lines += [
                f"### {name} · {formats[fmt]}",
                "",
                block + "dax",
                f"{name} = {dax}",
                block,
                "",
            ]
    lines += [
        "## Build the pages",
        "",
        (
            "Bare field names refer to measures. Use each column as listed, "
            "with no summarization. Use the raw date field for time axes. The source report uses a "
            "1,440 × 904 canvas. All charts and tables respond to the product selector where applicable."
        ),
        "",
    ]
    types = {
        "slicer": "Dropdown",
        "tableEx": "Table",
        "cardVisual": "Card",
        "clusteredBarChart": "Clustered bar",
        "lineChart": "Line",
    }
    for page in report_pages:
        lines += [
            "### " + page.metadata["displayName"],
            "",
            "| Visual | Title | Fields in order | Sort |",
            "|---|---|---|---|",
        ]
        for item in page.visuals.values():
            vis = item["visual"]
            if "query" not in vis:
                continue
            title = vis["visualContainerObjects"]["title"][0]["properties"]["text"][
                "expr"
            ]["Literal"]["Value"]
            fields = [
                p["queryRef"] if "Column" in p["field"] else p["displayName"]
                for r in vis["query"]["queryState"].values()
                for p in r["projections"]
            ]
            order = vis["query"].get("sortDefinition", {}).get("sort", [])
            sort = ""
            if order:
                sort = (
                    next(iter(order[0]["field"].values()))["Property"]
                    + " "
                    + order[0]["direction"].lower()
                )
            lines.append(
                f"| {types[vis['visualType']]} | {title[1:-1]} | {', '.join(fields)} | {sort} |"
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
