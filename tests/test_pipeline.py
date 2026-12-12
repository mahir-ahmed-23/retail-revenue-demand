"""Offline checks for the retail pipeline. Run from the project root with unittest."""

import csv
import hashlib
import io
import json
import shutil
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np
import openpyxl
import pandas as pd

from src import extract, model, prepare

DATA = Path(__file__).resolve().parents[1] / "data/processed"
LINE_FIELDS = ["sheet", "invoice", "sku", "product", "qty", "day", "price", "country"]


def read_table(name, folder=DATA, **options):
    return pd.read_csv(folder / name, dtype={"sku": str}, **options)


class TemporaryFiles(unittest.TestCase):
    """Keep generated files separate from the portfolio's published data."""

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)


class ExtractionTests(TemporaryFiles):
    def workbook(self, *, first_column="Invoice"):
        book = openpyxl.Workbook()
        for index, sheet in enumerate((book.active, book.create_sheet()), start=1):
            sheet.append(
                [
                    first_column,
                    "StockCode",
                    "Description",
                    "Quantity",
                    "InvoiceDate",
                    "Price",
                    "Customer ID",
                    "Country",
                ]
            )
            sheet.append(
                [
                    123,
                    "00123",
                    "Red, small",
                    index,
                    datetime(2010, 1, 2, 9),
                    1.25,
                    "PRIVATE",
                    "United Kingdom",
                ]
            )
        payload = io.BytesIO()
        book.save(payload)
        book.close()
        archive = self.folder / "source.zip"
        with zipfile.ZipFile(archive, "w") as out:
            out.writestr("online_retail_II.xlsx", payload.getvalue())
        return archive

    def test_extract_keeps_partition_and_omits_customer(self):
        archive = self.workbook()
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        with (
            patch.multiple(extract, ARCHIVE=archive, SHA256=checksum),
            redirect_stdout(io.StringIO()),
        ):
            extract.extract()
        with (self.folder / "lines.csv").open(encoding="utf8", newline="") as f:
            reader = csv.reader(f)
            self.assertEqual(next(reader), LINE_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 2)
        for number, row in enumerate(rows, start=1):
            self.assertEqual(
                row[:5], [str(number), "123", "00123", "Red, small", str(number)]
            )
            self.assertEqual(row[5:], ["2010-01-02", "1.25", "United Kingdom"])

    def test_bad_header_preserves_previous_extract(self):
        archive = self.workbook(first_column="Unknown")
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        previous = self.folder / "lines.csv"
        previous.write_bytes(b"prior extract")
        with (
            patch.multiple(extract, ARCHIVE=archive, SHA256=checksum),
            self.assertRaisesRegex(ValueError, "header"),
        ):
            extract.extract()
        self.assertEqual(previous.read_bytes(), b"prior extract")
        self.assertFalse(previous.with_suffix(".part").exists())

    def test_unverified_bytes_are_never_imported(self):
        archive = self.folder / "source.zip"
        with patch.object(extract, "ARCHIVE", archive):
            with (
                patch("urllib.request.urlopen", return_value=io.BytesIO(b"changed")),
                self.assertRaises(SystemExit),
            ):
                extract.extract()
            self.assertFalse(archive.exists())
            archive.write_bytes(b"corrupt")
            with self.assertRaises(SystemExit):
                extract.extract()
        self.assertFalse((self.folder / "lines.csv").exists())


class PreparationTests(TemporaryFiles):
    def run_prepare(self, rows, *, expected=None):
        raw = self.folder / "lines.csv"
        with raw.open("w", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(LINE_FIELDS)
            writer.writerows(rows)
        count = len(rows) if expected is None else expected
        with (
            patch.multiple(prepare, RAW=raw, OUTPUT=self.folder, EXPECTED_ROWS=count),
            redirect_stdout(io.StringIO()),
        ):
            prepare.prepare()

    def test_source_row_count_and_subpenny_checks(self):
        row = [1, 10, "00123", "Item", 2, "2010-02-01", 1.011, "United Kingdom"]
        with self.assertRaisesRegex(ValueError, "row count"):
            self.run_prepare([row], expected=2)
        with self.assertRaisesRegex(ValueError, "sub-penny"):
            self.run_prepare([row])
        self.assertFalse((self.folder / "weekly.csv").exists())

    def test_source_partition_filtering_and_selection_cutoff(self):
        # Twenty-four ties by value and a smaller seller that only surges after week 80.
        uk = "United Kingdom"
        rows = []
        for i in range(80):
            monday = date(2009, 12, 7) + timedelta(weeks=i)
            sheet = 1 if monday < date(2010, 12, 1) else 2
            for item in range(1, 26):
                qty = 1 if item == 25 else 2
                rows.append(
                    [sheet, i + 1, f"{item:05d}a", "Item", qty, monday, 1.25, uk]
                )

        # A sustained surge would pass the peak filter if future weeks leaked in.
        for i in range(24):
            monday = date(2011, 6, 20) + timedelta(weeks=i)
            rows.append([2, 100 + i, "00025A", "Item", 50, monday, 1.25, uk])
        sale = [2, 90, "00001A", "Item", 3, "2011-06-20", 1.25, uk]
        rows.extend(
            [
                sale,
                sale,  # Two genuine lines on the same invoice count as one order.
                [2, "C90", "00001A", "Item", -1, "2011-06-23", 1.25, uk],
                [1, 81, "00001A", "Item", 2, "2010-12-01", 1.25, uk],
                [2, 82, "00001A", "Item", 2, "2011-12-05", 1.25, uk],
                [2, 83, "00001A", "Item", 2, "2011-06-20", 1.25, "France"],
                [2, 84, "POST", "Postage", 2, "2011-06-20", 1.25, uk],
                [2, 85, "00001A", "Item", 2, "2011-06-20", 0, uk],
                [2, "C86", "00001A", "Item", 2, "2011-06-20", 1.25, uk],
            ]
        )
        self.run_prepare(rows)
        audit = json.loads((self.folder / "source_audit.json").read_text())
        self.assertEqual(
            audit["dispositions"],
            {
                "sale": 2026,
                "cancellation": 1,
                "overlap": 1,
                "partial_week": 1,
                "other_market": 1,
                "non_merchandise_code": 1,
                "nonpositive_price": 1,
                "irregular_direction": 1,
            },
        )
        panel = read_table("selection.csv", self.folder)
        self.assertEqual(panel.sku.tolist(), [f"{i:05d}A" for i in range(1, 25)])
        self.assertTrue((panel.selection_gross_pence == 20_000).all())
        weekly = read_table("weekly.csv", self.folder).set_index(["week", "sku"])
        self.assertEqual(
            weekly.loc[("2011-06-20", "00001A")].tolist(), [6, 1, 7.5, 1.25, 1]
        )
        self.assertTrue(weekly.loc[("2011-06-27", "00001A")].eq(0).all())


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weekly = read_table("weekly.csv", parse_dates=["week"])

    def test_reject_invalid_or_incomplete_history(self):
        for bad_value in [-1, 0.25, np.nan, np.inf]:
            with self.subTest(units=bad_value), self.assertRaises(ValueError):
                invalid = self.weekly.astype({"units": float})
                invalid.loc[0, "units"] = bad_value
                model.verify_grid(invalid)
        for invalid in (
            self.weekly.iloc[1:],
            pd.concat([self.weekly, self.weekly.iloc[:1]]),
            self.weekly.assign(week=self.weekly.week + pd.Timedelta(days=1)),
        ):
            with self.assertRaises(ValueError):
                model.verify_grid(invalid)

    def test_reject_zero_total_before_computing_wape(self):
        fake = {name: np.zeros(24, dtype=int) for name in model.METHODS}
        with patch.object(model, "candidates", return_value=fake):
            for split in ("test", "validation"):
                sample = self.weekly.copy()
                if split == "test":
                    sample.loc[sample.week >= "2011-10-10", "units"] = 0
                else:
                    sample.loc[sample.week < "2011-10-10", "units"] = 0
                with self.assertRaisesRegex(ValueError, split):
                    model.run_forecast(sample)

    def test_future_weeks_cannot_affect_training_features(self):
        original = model.verify_grid(self.weekly).to_numpy()
        changed = original.copy()
        changed[80:] = 100_000
        np.testing.assert_array_equal(
            model.features(original, 80), model.features(changed, 80)
        )

    def test_forecaster_sees_only_prior_weeks_and_selection_ignores_holdout(self):
        # The baseline wins validation. Rivals win both the test and the pooled
        # sample, so including the final eight weeks in selection changes the result.
        weekly = self.weekly.copy()
        weekly["units"] = np.where(weekly.week < "2011-10-10", 1, 1000)
        grid = model.verify_grid(weekly).to_numpy()
        calls = []

        def controlled_candidates(history):
            end = 80 + 4 * len(calls)
            np.testing.assert_array_equal(history, grid[:end])
            calls.append(len(history))
            rival = 5 if end < 96 else 4000
            return {
                name: np.full(24, 4 if name == model.BASE else rival)
                for name in model.METHODS
            }

        with patch.object(model, "candidates", side_effect=controlled_candidates):
            final, history, _, winner, _ = model.run_forecast(weekly)
        self.assertEqual(calls, [80, 84, 88, 92, 96, 100, 104])
        self.assertEqual(winner, model.BASE)
        self.assertEqual(
            history.split.value_counts().to_dict(), {"validation": 96, "test": 48}
        )
        self.assertTrue(history.loc[history.split == "test", "error"].eq(3996).all())
        self.assertTrue(final.forecast.eq(4).all())

    def test_reject_missing_and_unpriced_products(self):
        forward = read_table("forward_candidates.csv")
        with self.assertRaises(ValueError):
            model.assumptions(forward.iloc[1:], self.weekly)
        with self.assertRaises(ValueError):
            model.assumptions(forward, self.weekly.assign(units=0))

    def test_snapshot_forecasts_reconcile_to_sales_and_signed_errors(self):
        sales = model.verify_grid(self.weekly)
        past = read_table("backtest.csv", parse_dates=["origin"])
        self.assertEqual(len(past), 144)
        self.assertEqual(sorted(past.origin.unique()), list(sales.index[80::4]))
        for start, rows in past.groupby("origin"):
            t = sales.index.get_loc(start)
            values = rows.set_index("sku").sort_index()
            pd.testing.assert_index_equal(values.index, sales.columns)
            self.assertTrue(values.actual.eq(sales.iloc[t : t + 4].sum()).all())
            self.assertTrue(
                values.forecast.eq(4 * sales.iloc[t - 8 : t].median()).all()
            )
            self.assertTrue(
                values.baseline.eq((sales.iloc[t - 8 : t].sum() + 1) // 2).all()
            )
            self.assertTrue(values.error.eq(values.actual - values.forecast).all())
        plan = read_table("plan.csv").set_index("sku")
        extremes = past.groupby("sku").error
        for bound, error in (("low", extremes.min()), ("high", extremes.max())):
            self.assertTrue(plan[bound].eq((plan.forecast + error).clip(lower=0)).all())


class AllocationTests(unittest.TestCase):
    def setUp(self):
        # A and B each have 80p exposed. C has enough stock even with the buffer.
        self.items = pd.DataFrame(
            [("B", 4, 0, 1, 50, 30), ("C", 1, 3, 1, 100, 60), ("A", 3, 1, 1, 100, 60)],
            columns=[
                "sku",
                "forecast",
                "on_hand",
                "safety_stock",
                "price_pence",
                "cost_pence",
            ],
        )

    def test_ties_and_shortages_before_safety_stock(self):
        orders = {
            0: [0, 0, 0],
            59: [0, 1, 0],  # A is unaffordable, but B is possible.
            180: [2, 2, 0],
            240: [2, 4, 0],  # All base needs exactly met.
            270: [2, 5, 0],
            300: [3, 4, 0],
            999: [3, 5, 0],  # Never buy more than the full target.
        }
        for budget, expected in orders.items():
            with self.subTest(budget_pence=budget):
                plan = model.allocate(self.items, budget)
                self.assertEqual(plan.sku.tolist(), ["A", "B", "C"])
                self.assertEqual(plan.order_qty.tolist(), expected)
                self.assertLessEqual((plan.order_qty * plan.cost_pence).sum(), budget)
                self.assertTrue((plan.order_qty <= plan.need).all())

    def test_larger_exposure_outranks_sku_and_input_order(self):
        self.items.loc[self.items.sku == "B", "price_pence"] = 51
        plan = model.allocate(self.items, 120)
        self.assertEqual(plan.sku.tolist(), ["B", "A", "C"])
        self.assertEqual(plan.order_qty.tolist(), [4, 0, 0])
        self.assertEqual(plan.shortfall.tolist(), [0, 2, 0])
        self.assertEqual(plan.profit_at_risk.tolist(), [0, 0.80, 0])
        pd.testing.assert_frame_equal(plan, model.allocate(self.items.iloc[::-1], 120))

    def test_invalid_budget_or_unit_cost(self):
        with self.assertRaises(ValueError):
            model.allocate(self.items, -1)
        for cost in (0, -10):
            with self.assertRaises(ValueError):
                model.allocate(self.items.assign(cost_pence=cost), 100)

    def test_promotion_half_ties_and_profit_tradeoff(self):
        # 5.5 units at 94.5p rounds to 6 units at 95p. Higher sales reduce gross profit.
        item = self.items.iloc[:1].assign(
            product="Item", forecast=5, price_pence=105, cost_pence=63
        )
        deal = model.promo(item, discount=10, uplift=10).iloc[0]
        self.assertEqual((deal.promo_qty, deal.promo_pence), (6, 95))
        self.assertEqual(
            (deal.base_revenue_pence, deal.promo_revenue_pence), (525, 570)
        )
        self.assertEqual(
            (deal.base_gp_pence, deal.promo_gp_pence, deal.delta_gp_pence),
            (210, 192, -18),
        )


class SnapshotTests(TemporaryFiles):
    def test_prepared_panel_agrees_with_source_audit(self):
        audit = json.loads((DATA / "source_audit.json").read_text())
        counts = audit["dispositions"]
        self.assertEqual(sum(counts.values()), prepare.EXPECTED_ROWS)
        self.assertEqual(
            counts["sale"] + counts["cancellation"], audit["retained_lines"]
        )
        panel = read_table("weekly.csv")
        self.assertEqual(panel.shape, (2496, 7))
        self.assertEqual(panel.sku.nunique(), 24)
        self.assertFalse(panel.duplicated(["sku", "week"]).any())
        self.assertFalse(panel.isna().any().any())
        self.assertEqual(audit["weeks_without_activity"], ["2009-12-28", "2010-12-27"])
        self.assertEqual(audit["calendar_weeks"], audit["observed_weeks"] + 2)
        quiet = panel[panel.week.isin(audit["weeks_without_activity"])]
        self.assertEqual(len(quiet), 48)
        self.assertTrue(quiet.drop(columns=["sku", "week"]).eq(0).all().all())

    def test_selection_totals_exclude_the_six_forecast_periods(self):
        panel = read_table("weekly.csv")
        selected = read_table("selection.csv").set_index("sku").sort_index()
        training = panel.loc[panel.week < "2011-06-20"]
        totals = training.groupby("sku")
        self.assertTrue(selected.volume.eq(totals.units.sum()).all())
        self.assertTrue(selected.peak.eq(totals.units.max()).all())
        pence = (totals.gross_sales.sum() * 100).round().astype(int)
        self.assertTrue(selected.selection_gross_pence.eq(pence).all())
        active = training[training.units > 0]
        self.assertTrue(selected.active.eq(active.groupby("sku").size()).all())
        recent = active[active.week >= "2011-03-21"]
        self.assertTrue(selected.recent.eq(recent.groupby("sku").size()).all())

    def test_published_results_rebuild_from_two_small_inputs(self):
        # Fit the actual models in isolation. Only the small frozen weekly grid and
        # panel metadata are copied in, so no prior predictions can be reused.
        for name in ("weekly.csv", "selection.csv"):
            shutil.copyfile(DATA / name, self.folder / name)
        with patch.object(model, "DATA", self.folder), redirect_stdout(io.StringIO()):
            model.main()
        for name in (
            "plan",
            "holiday_sensitivity",
            "promotion",
            "backtest",
            "model_predictions",
            "model_scores",
            "forward_candidates",
        ):
            with self.subTest(output=name):
                filename = f"{name}.csv"
                pd.testing.assert_frame_equal(
                    read_table(filename, self.folder),
                    read_table(filename),
                    check_dtype=False,
                    rtol=1e-10,
                    atol=1e-10,
                )
        expected = json.loads((DATA / "metrics.json").read_text())
        rebuilt = json.loads((self.folder / "metrics.json").read_text())
        self.assertEqual(rebuilt, expected)

    def test_stock_limited_web_offer_replayed_in_python(self):
        # The simulator recalculates both plans using the same £15,173 cap.
        old = read_table("plan.csv")
        offer = old.merge(
            read_table("promotion.csv")[["sku", "promo_qty", "promo_pence"]],
            on="sku",
            validate="one_to_one",
        )
        offer["cost_pence"] = (offer.unit_cost * 100).round().astype(int)
        offer["price_pence"] = offer.promo_pence
        offer["forecast"] = offer.promo_qty
        offer["safety_stock"] = (offer.forecast + 9) // 10
        plan = model.allocate(offer, 1_517_300)
        sold = plan.forecast - plan.shortfall
        profit = (sold * (plan.price_pence - plan.cost_pence)).sum()
        base_profit = read_table("promotion.csv").base_gp_pence.sum() - round(
            100 * old.profit_at_risk.sum()
        )
        self.assertEqual(plan.shortfall.sum(), 6126)
        self.assertEqual(plan.order_qty.sum(), 16451)
        self.assertEqual(profit, 2_034_180)
        self.assertEqual(profit - base_profit, -619_671)

    def test_decision_totals_reconcile_in_pence(self):
        metrics = json.loads((DATA / "metrics.json").read_text())
        plan = read_table("plan.csv")
        cost = (100 * plan.unit_cost).round().astype(int)
        price = (100 * plan.price).round().astype(int)
        spent = (cost * plan.order_qty).sum()
        self.assertEqual(spent, 1_517_283)
        self.assertEqual(spent, round(100 * metrics["spend"]))
        self.assertLessEqual(spent, 100 * metrics["budget"])
        short = (plan.forecast - plan.on_hand - plan.order_qty).clip(lower=0)
        self.assertTrue(short.eq(plan.shortfall).all())
        self.assertEqual(short.sum(), 839)
        self.assertEqual((short * (price - cost)).sum(), 95_207)
        self.assertEqual((plan.on_hand * 28 < plan.forecast * plan.lead_days).sum(), 2)
        holiday = read_table("holiday_sensitivity.csv")
        self.assertFalse({"low", "high"}.intersection(holiday.columns))
        self.assertEqual(holiday.order_qty.sum(), metrics["holiday_order_qty"])


if __name__ == "__main__":
    unittest.main()
