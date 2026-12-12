"""Four-week rolling forecasts, item-level stress ranges and a cash-limited order plan."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

DATA = Path(__file__).resolve().parents[1] / "data/processed"
BASE = "recent_8w"
METHODS = [BASE, "seasonal_52w", "recent_median", "pooled_forest", "seasonal_blend"]


def round_pos(x):
    """Nearest whole unit, with positive half ties rounded up."""
    return np.floor(np.asarray(x) + 0.5).astype(int)


def features(units, t):
    """Trailing statistics known at t. Each row is one product."""
    recent = units[t - 8 : t]
    angle = 2 * np.pi * t / 52
    return np.column_stack(
        [
            recent.sum(0),
            recent[-4:].sum(0),
            recent[-1],
            np.median(recent, axis=0),
            recent.std(0),
            units[t - 13 : t].sum(0),
            units[t - 26 : t].sum(0),
            np.full(recent.shape[1], np.cos(angle)),
            np.full(recent.shape[1], np.sin(angle)),
        ]
    )


def candidates(history):
    """No forward sales available inside this function. Fit only on finished windows."""
    t = len(history)
    previous = history[t - 52 : t - 48].sum(0)
    recent = history[-8:].mean(0) * 4
    x = []
    y = []
    for i in range(26, t - 3):
        x.append(features(history, i))
        y.extend(history[i : i + 4].sum(0))
    forest = RandomForestRegressor(
        n_estimators=120, min_samples_leaf=8, random_state=31, n_jobs=1
    )
    forest.fit(np.vstack(x), y)
    pred = forest.predict(features(history, t))
    proposals = [
        recent,
        previous,
        4 * np.median(history[-8:], axis=0),
        pred,
        (previous + recent) / 2,
    ]
    return {name: round_pos(v) for name, v in zip(METHODS, proposals, strict=True)}


def verify_grid(weekly):
    grid = weekly.pivot(index="week", columns="sku", values="units").sort_index()
    if (
        grid.shape != (104, 24)
        or not np.isfinite(grid.to_numpy()).all()
        or (grid < 0).any().any()
        or (grid % 1 != 0).any().any()
    ):
        raise ValueError("Expected a complete nonnegative 104 x 24 product-week grid")
    if not grid.index.equals(pd.date_range("2009-12-07", periods=104, freq="W-MON")):
        raise ValueError("History must cover the expected 104 Mondays")
    return grid


def run_forecast(weekly):
    grid = verify_grid(weekly)
    volumes = grid.to_numpy(dtype=int)
    rows = []
    for i in range(80, 104, 4):
        preds = candidates(volumes[:i])
        actual = volumes[i : i + 4].sum(0)
        for j, sku in enumerate(grid.columns):
            rows.append(
                dict(
                    sku=sku,
                    origin=grid.index[i].date(),
                    split="test" if i >= 96 else "validation",
                    actual=actual[j],
                    **{name: pred[j] for name, pred in preds.items()},
                )
            )
    scored = pd.DataFrame(rows)
    scores = []
    for split in ["validation", "test"]:
        known = scored[scored.split == split]
        if known.actual.sum() == 0:
            raise ValueError(f"Cannot calculate WAPE without sales in {split}")
        for name in METHODS:
            error = known.actual - known[name]
            scores.append(
                {
                    "split": split,
                    "method": name,
                    "actual": int(known.actual.sum()),
                    "predicted": int(known[name].sum()),
                    "absolute_error": int(error.abs().sum()),
                    "wape": float(error.abs().sum() / known.actual.sum()),
                    "mae": float(error.abs().mean()),
                    "bias": float(error.sum() / known.actual.sum()),
                }
            )
    chosen = min(
        (s for s in scores if s["split"] == "validation"),
        key=lambda s: s["absolute_error"],
    )["method"]
    back = scored[["sku", "origin", "split", "actual"]].copy()
    back["forecast"] = scored[chosen]
    back["baseline"] = scored[BASE]
    back["error"] = back.actual - back.forecast
    final = pd.DataFrame(candidates(volumes), index=grid.columns)
    final["forecast"] = final[chosen]
    extremes = back.groupby("sku").error.agg(["min", "max"])
    final["low"] = (final.forecast + extremes["min"]).clip(lower=0)
    final["high"] = (final.forecast + extremes["max"]).clip(lower=0)
    return final.reset_index(), back, scored, chosen, scores


def allocate(table, budget_pence):
    """Deterministic policy. Fill the largest total exposure first, then the buffer."""
    table = table.copy()
    if budget_pence < 0 or (table.cost_pence <= 0).any():
        raise ValueError(
            "A nonnegative budget and strictly positive unit costs are required"
        )
    table["priority_score"] = (table.forecast - table.on_hand).clip(lower=0) * (
        table.price_pence - table.cost_pence
    )
    table = table.sort_values(
        ["priority_score", "sku"], ascending=[False, True]
    ).reset_index(drop=True)
    table["priority"] = np.arange(1, len(table) + 1)
    table["need"] = (table.forecast + table.safety_stock - table.on_hand).clip(lower=0)
    table["order_qty"] = 0
    remaining = int(budget_pence)
    for target in [(table.forecast - table.on_hand).clip(lower=0), table.need]:
        for i, amount in enumerate(target):
            cost = int(table.at[i, "cost_pence"])
            added = min(int(amount - table.at[i, "order_qty"]), remaining // cost)
            table.at[i, "order_qty"] += added
            remaining -= added * cost
    table["order_cost"] = table.order_qty * table.cost_pence / 100
    table["shortfall"] = (table.forecast - table.on_hand - table.order_qty).clip(
        lower=0
    )
    table["profit_at_risk"] = (
        table.shortfall * (table.price_pence - table.cost_pence) / 100
    )
    return table


def assumptions(forecast, weekly):
    items = pd.read_csv(DATA / "selection.csv", dtype={"sku": str})
    last = weekly[weekly.week >= weekly.week.max() - pd.Timedelta(weeks=12)]
    recent = last.groupby("sku", as_index=False).agg(
        {"units": "sum", "gross_sales": "sum"}
    )
    p = (
        forecast[["sku", "forecast", "low", "high"]]
        .merge(items[["sku", "product"]], validate="one_to_one")
        .merge(recent, validate="one_to_one")
    )
    if len(p) != len(forecast) or len(p) != len(items) or p["product"].isna().any():
        raise ValueError(
            "One product record and one recent total required for each forecast"
        )
    if (p.units <= 0).any() or (p.gross_sales <= 0).any():
        raise ValueError("Recent sales must be positive to calculate prices")
    # Ratios in integer pence with half-up rounding. Prices are recent realised averages.
    cents = round_pos(p.gross_sales * 100)
    p["price_pence"] = (2 * cents + p.units) // (2 * p.units)
    p["cost_pence"] = (p.price_pence * 60 + 50) // 100
    p["price"] = p.price_pence / 100
    p["unit_cost"] = p.cost_pence / 100
    # Reproducible synthetic inputs. No inventory or lead times in the source.
    seeds = [hashlib.sha256(("stock-v1/" + s).encode()).digest() for s in p.sku]
    stock_days = np.array([4 + b[0] % 26 for b in seeds])
    p["on_hand"] = round_pos(p.units * stock_days / 91)
    p["lead_days"] = [3 + b[1] % 9 for b in seeds]
    p["safety_stock"] = (p.forecast + 9) // 10
    return p


def total_pence(qty, price):
    return int((qty * price).sum())


def promo(p, discount=10, uplift=20):
    data = p[["sku", "product", "forecast"]].copy()
    data["promo_qty"] = (p.forecast * (100 + uplift) + 50) // 100
    data["promo_pence"] = (p.price_pence * (100 - discount) + 50) // 100
    data["base_revenue_pence"] = p.forecast * p.price_pence
    data["promo_revenue_pence"] = data.promo_qty * data.promo_pence
    data["base_gp_pence"] = data.base_revenue_pence - p.forecast * p.cost_pence
    data["promo_gp_pence"] = data.promo_revenue_pence - data.promo_qty * p.cost_pence
    data["delta_gp_pence"] = data.promo_gp_pence - data.base_gp_pence
    return data


def main():
    weekly = pd.read_csv(DATA / "weekly.csv", dtype={"sku": str}, parse_dates=["week"])
    final, back, scored, chosen, scores = run_forecast(weekly)
    costs = assumptions(final, weekly)
    need = (costs.forecast + costs.safety_stock - costs.on_hand).clip(lower=0)
    full = total_pence(need, costs.cost_pence)
    budget = full * 75 // 10000
    p = allocate(costs, budget * 100)
    deal = promo(p)
    sales = weekly.groupby("week").units.sum().to_numpy()
    # Compare the equivalent four weeks one year earlier with the preceding eight.
    if sales[44:52].sum() == 0:
        raise ValueError("Holiday ratio undefined without prior sales")
    factor = float(sales[52:56].sum() / (sales[44:52].sum() / 2))
    stress = costs.copy()
    stress["forecast"] = round_pos(stress.forecast * factor)
    stress["safety_stock"] = (stress.forecast + 9) // 10
    alt = allocate(stress, budget * 100)
    metrics = {
        "selected": chosen,
        "period_start": "2011-12-05",
        "period_end": "2012-01-01",
        "budget": budget,
        "full_order_cost": full / 100,
        "spend": total_pence(p.order_qty, p.cost_pence) / 100,
        "units_ordered": int(p.order_qty.sum()),
        "forecast_units": int(p.forecast.sum()),
        "gap_units": int(p.shortfall.sum()),
        "exposed_skus": int((p.shortfall > 0).sum()),
        "lead_warnings": int((p.on_hand * 28 < p.forecast * p.lead_days).sum()),
        "risk_gbp": float(round(p.profit_at_risk.sum(), 2)),
        "base_revenue": deal.base_revenue_pence.sum().item() / 100,
        "promo_revenue": deal.promo_revenue_pence.sum().item() / 100,
        "base_gp": deal.base_gp_pence.sum().item() / 100,
        "promo_gp": deal.promo_gp_pence.sum().item() / 100,
        "change_gp": deal.delta_gp_pence.sum().item() / 100,
        "holiday_factor": factor,
        "holiday_spend": total_pence(alt.order_qty, alt.cost_pence) / 100,
        "holiday_order_qty": int(alt.order_qty.sum()),
        "scores": scores,
    }
    outputs = {
        "backtest": back,
        "model_predictions": scored,
        "model_scores": pd.DataFrame(scores),
        "forward_candidates": final,
        "promotion": deal,
    }
    plan_fields = [
        "sku",
        "product",
        "price",
        "unit_cost",
        "forecast",
        "low",
        "high",
        "on_hand",
        "lead_days",
        "safety_stock",
        "need",
        "priority",
        "order_qty",
        "order_cost",
        "shortfall",
        "profit_at_risk",
    ]
    outputs["plan"] = p[plan_fields]
    outputs["holiday_sensitivity"] = alt[plan_fields].drop(columns=["low", "high"])
    for name, df in outputs.items():
        if df.isna().any().any():
            raise ValueError(f"Missing data in {name}")
        df.to_csv(DATA / (name + ".csv"), index=False, lineterminator="\n")
    (DATA / "metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in metrics.items() if k != "scores"}, indent=2))
    print(
        pd.DataFrame(scores)[["method", "split", "wape", "bias"]].to_string(index=False)
    )


if __name__ == "__main__":
    main()
