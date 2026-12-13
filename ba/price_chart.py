"""Render the gross profit sensitivity chart from the same SKU-level pricing rules."""

import argparse
from decimal import Decimal
from pathlib import Path

from check_decision import read_csv, reprice

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "price-sensitivity.svg"


def profit_changes():
    rows = read_csv("plan")
    prices = {r["sku"]: Decimal(r["price"]) for r in rows}
    costs = {r["sku"]: Decimal(r["unit_cost"]) for r in rows}
    units = {r["sku"]: int(r["forecast"]) for r in rows}
    base = reprice(prices, costs, units, 0, 0)[2]
    return [reprice(prices, costs, units, 10, lift)[2] - base for lift in range(51)]


def render():
    changes = profit_changes()
    threshold = next(i for i, value in enumerate(changes) if value >= 0)
    if min(changes) < -8000 or max(changes) > 4000 or threshold != 34:
        raise ValueError("Review chart bounds and labels for the updated scenario")

    def x(lift):
        return 126 + 15.8 * lift

    def y(amount):
        return 152 - float(amount) * 0.02

    def path(start, stop):
        return " ".join(
            f"{x(i):.1f},{y(changes[i]):.1f}" for i in range(start, stop + 1)
        )

    ticks = "".join(
        f'<text x="{x(i):.0f}" y="338">{i}%</text>' for i in range(0, 51, 10)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 395" width="960" height="395" role="img" aria-labelledby="title desc">
  <title id="title">Change in gross profit at a 10% discount</title>
  <desc id="desc">Profit first exceeds regular pricing at {threshold}% growth in units, tested in one-point increments. Stock is unrestricted.</desc>
  <rect width="960" height="395" rx="16" fill="#f4f8fa"/>
  <g font-family="Arial, Helvetica, sans-serif" fill="#16344a">
    <text x="34" y="45" font-size="29" font-weight="bold">Gross profit change at 10% off</text>
    <text x="920" y="44" font-size="20" text-anchor="end" fill="#425f72">24 products · Four weeks</text>
    <g fill="#425f72" font-size="20" text-anchor="end">
      <text x="100" y="79">+£4,000</text><text x="100" y="159">£0</text>
      <text x="100" y="239">−£4,000</text><text x="100" y="319">−£8,000</text>
    </g>
    <path d="M126 72H916 M126 232H916 M126 312H916" stroke="#ccdce3"/>
    <path d="M126 152H916" stroke="#6b8692" stroke-width="2" stroke-dasharray="7 5"/>
    <polyline points="{path(0, 50)}" fill="none" stroke="#173b56" stroke-width="5" stroke-linejoin="round"/>
    <g fill="none" stroke-width="2">
      <path d="M{x(20)} {y(changes[20]):.1f}v49h15" stroke="#a73e24"/>
      <path d="M{x(threshold):.1f} {y(changes[threshold]):.1f}V98h-16" stroke="#097167"/>
    </g>
    <g fill="#a73e24">
      <circle cx="{x(20)}" cy="{y(changes[20]):.1f}" r="9" stroke="white" stroke-width="3"/>
      <text x="467" y="264" font-size="24" font-weight="bold">20% growth · −£{abs(changes[20]):,.2f}</text>
    </g>
    <g fill="#00695f">
      <circle cx="{x(threshold):.1f}" cy="{y(changes[threshold]):.1f}" r="9" stroke="white" stroke-width="3"/>
      <text x="635" y="106" text-anchor="end" font-size="24" font-weight="bold">{threshold}% growth · +£{changes[threshold]:,.2f}</text>
    </g>
    <g fill="#425f72" font-size="20" text-anchor="middle">{ticks}</g>
    <text x="521" y="376" text-anchor="middle" font-size="22">Increase in units sold</text>
  </g>
</svg>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    svg = render()
    if args.check:
        if OUTPUT.read_text(encoding="utf8") != svg:
            raise SystemExit("The pricing chart is stale. Run python ba/price_chart.py")
    else:
        OUTPUT.write_text(svg, encoding="utf8", newline="\n")
