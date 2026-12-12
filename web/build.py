"""Compile a self-contained decision tool from published model outputs. No network."""

import csv
import json
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data/processed"


def records(name):
    with (DATA / f"{name}.csv").open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def render() -> str:
    panel = []
    for row in records("plan"):
        panel.append(
            {
                "sku": row["sku"],
                "name": row["product"].capitalize(),
                "q": int(row["forecast"]),
                "stock": int(row["on_hand"]),
                "days": int(row["lead_days"]),
                "price": int(Decimal(row["price"]) * 100),
                "cost": int(Decimal(row["unit_cost"]) * 100),
            }
        )
    tests = [
        [
            r["sku"],
            r["origin"],
            int(r["actual"]),
            int(r["forecast"]),
            int(r["baseline"]),
        ]
        for r in records("backtest")
    ]
    metrics = json.loads((DATA / "metrics.json").read_text(encoding="utf8"))
    if metrics["selected"] != "recent_median":
        raise ValueError("Review labels and decision commentary before changing method")
    ga = json.loads(
        (HERE.parent / "sql/results/ga4_funnel.json").read_text(encoding="utf8")
    )
    payload = {
        "panel": panel,
        "tests": tests,
        "metrics": metrics,
        "counts": ga["counts"],
    }
    template = (HERE / "layout.html").read_text(encoding="utf8")
    encoded = json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")
    template = template.replace(
        "STYLES_PLACEHOLDER", (HERE / "style.css").read_text(encoding="utf8")
    )
    html = template.replace("PAYLOAD_PLACEHOLDER", encoded).replace(
        "SCRIPT_PLACEHOLDER", (HERE / "decision.js").read_text(encoding="utf8")
    )
    return html


if __name__ == "__main__":
    (HERE / "index.html").write_text(render(), encoding="utf8", newline="\n")
