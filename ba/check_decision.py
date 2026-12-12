"""Independently replay the buyer's pricing and cash decisions from published CSVs.

Only the Python standard library is used. The stock and lead-time assumptions
are inputs. Sales, prices, the budget and resulting orders are recalculated.
"""

import csv
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
PENNY = Decimal("0.01")


def read_csv(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def check(label, observed, expected):
    if observed != expected:
        raise ValueError(f"{label} reported {observed}, expected {expected}")


def money(amount):
    return amount.quantize(PENNY, rounding=ROUND_HALF_UP)


def whole(amount):
    return int(amount.to_integral_value(rounding=ROUND_HALF_UP))


def reprice(prices, costs, forecasts, discount, uplift):
    """Round per product before aggregation. No stock cap in this comparison."""
    revenue = profit = Decimal(0)
    units = 0
    for sku, demand in forecasts.items():
        price = money(prices[sku] * (100 - discount) / 100)
        quantity = whole(Decimal(demand) * (100 + uplift) / 100)
        units += quantity
        revenue += quantity * price
        profit += quantity * (price - costs[sku])
    return units, revenue, profit


def verify_order(name, demand, prices, costs, stock, lead, budget):
    """Check the ranked two-pass policy against the published order, in GBP."""
    gaps = {sku: max(0, demand[sku] - stock[sku]) for sku in demand}
    reserve = {sku: (units + 9) // 10 for sku, units in demand.items()}
    need = {sku: max(0, demand[sku] + reserve[sku] - stock[sku]) for sku in demand}
    margin = {sku: prices[sku] - costs[sku] for sku in demand}
    ranked = sorted(demand, key=lambda s: (-gaps[s] * margin[s], s))
    ordered = dict.fromkeys(demand, 0)
    cash = Decimal(budget)
    for target in [gaps, need]:
        for sku in ranked:
            extra = min(target[sku] - ordered[sku], int(cash // costs[sku]))
            ordered[sku] += extra
            cash -= extra * costs[sku]
    if cash < 0:
        raise ValueError(f"{name} exceeds the cap")

    rows = read_csv(name)
    check(name + " ranking", [r["sku"] for r in rows], ranked)
    warnings = []
    for rank, row in enumerate(rows, 1):
        sku = row["sku"]
        gap = max(0, gaps[sku] - ordered[sku])
        if stock[sku] * 28 < demand[sku] * lead[sku]:
            warnings.append(sku)
        expected = {
            "forecast": demand[sku],
            "price": prices[sku],
            "unit_cost": costs[sku],
            "on_hand": stock[sku],
            "lead_days": lead[sku],
            "safety_stock": reserve[sku],
            "priority": rank,
            "need": need[sku],
            "order_qty": ordered[sku],
            "order_cost": ordered[sku] * costs[sku],
            "shortfall": gap,
            "profit_at_risk": gap * margin[sku],
        }
        for key, value in expected.items():
            check(f"{name} {sku} {key}", Decimal(row[key]), value)
    print(
        f"{name} | {sum(ordered.values()):,} units | £{budget - cash:,.2f} | lead warnings {warnings}"
    )

    if name == "holiday_sensitivity":
        return {
            "holiday_order_qty": sum(ordered.values()),
            "holiday_spend": budget - cash,
        }
    return {
        "units_ordered": sum(ordered.values()),
        "spend": budget - cash,
        "lead_warnings": len(warnings),
        "exposed_skus": sum(int(row["shortfall"]) > 0 for row in rows),
        "gap_units": sum(int(row["shortfall"]) for row in rows),
        "risk_gbp": sum(Decimal(row["profit_at_risk"]) for row in rows),
    }


def main():
    inputs = read_csv("plan")
    stock = {r["sku"]: int(r["on_hand"]) for r in inputs}
    lead = {r["sku"]: int(r["lead_days"]) for r in inputs}
    check("Product rows", len(inputs), 24)
    check("Unique products", len(stock), 24)
    weekly = read_csv("weekly")
    check("Panel rows", len(weekly), 2496)
    weeks = sorted({r["week"] for r in weekly})
    check("Calendar weeks", len(weeks), 104)
    check("First week", weeks[0], "2009-12-07")
    check("Last week", weeks[-1], "2011-11-28")
    check("Historical units", sum(int(r["units"]) for r in weekly), 692815)
    net = sum(Decimal(r["gross_sales"]) - Decimal(r["return_value"]) for r in weekly)
    check("Net sales after cancellations", net, Decimal("1728501.14"))

    prices, costs, base = {}, {}, {}
    for sku in stock:
        rows = sorted((r for r in weekly if r["sku"] == sku), key=lambda r: r["week"])
        check(sku + " coverage", [r["week"] for r in rows], weeks)
        sales = sum(Decimal(r["gross_sales"]) for r in rows[-13:])
        prices[sku] = money(sales / sum(int(r["units"]) for r in rows[-13:]))
        costs[sku] = money(prices[sku] * Decimal("0.60"))
        base[sku] = int(4 * median(int(r["units"]) for r in rows[-8:]))

    _, regular, profit = reprice(prices, costs, base, 0, 0)
    promo_units, promo, discounted = reprice(prices, costs, base, 10, 20)
    check("Promotional sales volume", promo_units, 39265)
    check("Revenue change", promo - regular, Decimal("5529.20"))
    check("Gross profit change", discounted - profit, Decimal("-2702.54"))
    # Confirm the first whole percentage of growth that improves gross profit.
    profits = [reprice(prices, costs, base, 10, step)[2] for step in range(35)]
    check("Profit at 33% growth", profits[33] - profit, Decimal("-12.13"))
    check("Profit at 34% growth", profits[34] - profit, Decimal("193.35"))
    check("Earlier profitable scenario", max(profits[:34]) > profit, False)

    full = sum(costs[s] * max(0, d + (d + 9) // 10 - stock[s]) for s, d in base.items())
    budget = int(full * Decimal("0.75"))
    previous = sum(
        int(r["units"]) for r in weekly if "2010-10-11" <= r["week"] < "2010-12-06"
    )
    holiday = sum(
        int(r["units"]) for r in weekly if "2010-12-06" <= r["week"] <= "2011-01-02"
    )
    factor = Decimal(holiday) * 2 / previous
    stress = {s: whole(factor * d) for s, d in base.items()}
    check("Holiday scenario volume", sum(stress.values()), 11841)
    print(f"Gross profit | £{profit:,.2f} regular | £{discounted:,.2f} promotion")
    print(f"Holiday ratio | {holiday:,} / ({previous:,} / 2) = {factor:.2%}")
    expected = {
        "forecast_units": sum(base.values()),
        "base_revenue": regular,
        "promo_revenue": promo,
        "base_gp": profit,
        "promo_gp": discounted,
        "change_gp": discounted - profit,
        "full_order_cost": full,
        "budget": budget,
        "holiday_factor": Decimal(str(float(factor))),
    }
    expected.update(verify_order("plan", base, prices, costs, stock, lead, budget))
    expected.update(
        verify_order("holiday_sensitivity", stress, prices, costs, stock, lead, budget)
    )
    reported = json.loads(
        (DATA / "metrics.json").read_text(encoding="utf-8"), parse_float=Decimal
    )
    check("Selected model", reported["selected"], "recent_median")
    check(
        "Spend difference",
        expected["spend"] - expected["holiday_spend"],
        Decimal("12368.44"),
    )
    for key, value in expected.items():
        check(key, reported[key], value)
    print(
        f"Decision check OK | {len(expected)} summary values and both 24-product orders"
    )


if __name__ == "__main__":
    main()
