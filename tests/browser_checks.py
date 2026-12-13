"""Exercise the offline simulator in an isolated browser. Optional Playwright dependency."""

import csv
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"


def validate_export(page, file):
    with page.expect_download() as event:
        page.locator("#download").click()
    with event.value.path().open(encoding="utf8") as f:
        actual = list(csv.DictReader(f))
    with (DATA / file).open(encoding="utf8") as f:
        expected = list(csv.DictReader(f))
    assert len(expected) == len(actual) == 24
    for a, b in zip(actual, expected, strict=True):
        assert a["sku"] == b["sku"]
        for left, right in [
            ("rank", "priority"),
            ("projected_units", "forecast"),
            ("order_units", "order_qty"),
            ("gap", "shortfall"),
            ("spend_gbp", "order_cost"),
            ("profit_at_risk_gbp", "profit_at_risk"),
        ]:
            assert float(a[left]) == float(b[right]), (a, b)


def check_keyboard_navigation(page):
    """Follow the discount scenario into the inventory table without a pointer."""
    page.set_viewport_size({"width": 390, "height": 845})
    discount = page.get_by_role("slider", name="Discount", exact=True)
    discount.press("Home")
    assert discount.get_attribute("aria-valuetext") == "0%"
    assert "regular prices" in page.inner_text("#tradeoff")
    assert "discounting" not in page.inner_text("#verdict")
    page.get_by_role("button", name="Reset all scenarios").press("Enter")
    assert discount.get_attribute("aria-valuetext") == "10%"

    page.locator("#tryOrder").press("Enter")
    assert page.locator("#mode").evaluate("el => el === document.activeElement")
    assert page.locator("#cash").get_attribute("aria-valuetext") == "£15,173"
    table = page.get_by_role("region", name="Order details")
    page.wait_for_selector('#order .tabular[tabindex="0"]')
    page.locator("#download").press("Tab")
    assert table.evaluate("el => el === document.activeElement")
    page.keyboard.press("ArrowRight")
    page.wait_for_function("document.querySelector('#order .tabular').scrollLeft > 0")

    page.get_by_role("button", name="Forecast", exact=True).press("Enter")
    assert page.locator("#checkMetrics").get_attribute("aria-live") == "polite"
    periods = page.locator("#periods").get_by_role("img")
    assert periods.count() == 6
    assert periods.last.get_attribute("aria-label") == (
        "Final test, 7 Nov 2011. Actual 43,826 units, forecast 22,444 units."
    )
    page.get_by_role("button", name="Reset all scenarios").press("Enter")
    page.get_by_role("button", name="Pricing", exact=True).press("Enter")


def exercise(page):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "request",
        lambda req: (
            errors.append(req.url)
            if not req.url.startswith(("file:", "blob:", "data:"))
            else None
        ),
    )
    page.goto((ROOT / "web/index.html").as_uri())
    page.set_default_timeout(3000)
    check_keyboard_navigation(page)
    assert "−£2,702.54" in page.inner_text("#priceMetrics")
    assert "+34%" in page.inner_text("#threshold")
    page.locator("#match").click()
    assert page.input_value("#uplift") == "34"
    assert "+£193.35" in page.inner_text("#priceMetrics")
    page.locator("#uplift").press("ArrowLeft")
    assert "−£12.13" in page.inner_text("#priceMetrics")
    page.locator("#reset").click()
    assert page.input_value("#uplift") == "20"
    for width in (1360, 840, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 990 if width > 800 else 845})
        for view in ["price", "order", "check", "funnel"]:
            page.locator(f"button[data-view={view}]").click()
            active = page.locator('nav button[aria-pressed="true"]')
            assert active.get_attribute("aria-controls") == view
            assert page.locator("#" + view).is_visible()
            page.wait_for_function("""() => {
                const panel = document.querySelector('section:not([hidden]) .tabular');
                return panel.tabIndex === (panel.scrollWidth > panel.clientWidth ? 0 : -1);
            }""")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                view,
            )
            assert not page.evaluate("""[...document.querySelectorAll('section:not([hidden]) .metric b,section:not([hidden]) .spark,nav')]
              .some(el=>el.scrollWidth>el.clientWidth+1)"""), (width, view)
            if os.environ.get("SCREEN_DIR") and width in {1360, 390}:
                page.screenshot(
                    path=str(
                        Path(os.environ["SCREEN_DIR"]) / f"view_{view}_{width}.png"
                    )
                )
    page.set_viewport_size({"width": 1360, "height": 990})
    page.locator("[data-view=order]").click()
    validate_export(page, "plan.csv")
    page.select_option("#mode", "holiday")
    validate_export(page, "holiday_sensitivity.csv")
    page.select_option("#mode", "base")
    page.locator("#cash").press("Home")
    assert "£0.00" in page.inner_text("#orderMetrics")
    page.locator("#cash").press("End")
    assert "£20,231.24" in page.inner_text("#orderMetrics")
    page.locator("#reset").click()
    page.locator("[data-view=price]").click()
    page.locator("#uplift").press("End")
    assert "Check supply" in page.inner_text("#verdict")
    page.locator("#discount").press("End")
    assert "falls short" in page.inner_text("#threshold")
    page.locator("#discount").press("Home")
    page.locator("#uplift").press("Home")
    assert "unchanged" in page.inner_text("#verdict")
    page.locator("#reset").click()
    page.locator("#tryOrder").click()
    assert page.input_value("#mode") == "promo" and page.locator("#order").is_visible()
    assert "10% off" in page.inner_text("#buyNote")
    assert "£20,341.80" in page.inner_text("#funded")
    assert "−£6,196.71" in page.inner_text("#funded")
    for section, select in [("price", "item"), ("check", "testItem")]:
        page.locator("[data-view=" + section + "]").click()
        for i in range(25):
            page.select_option("#" + select, index=i)
            summary = page.inner_text("#" + section)
            assert all(
                token not in summary for token in ("NaN", "undefined", "Infinity")
            )
    page.locator("[data-view=funnel]").click()
    assert "83.36%" in page.inner_text("#funnelNote")
    assert not errors, errors
    print(
        "Passed keyboard navigation, 20 viewport checks, 50 product selections, "
        "2 CSV comparisons and scenario controls."
    )


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            exercise(browser.new_page(offline=True))
        finally:
            browser.close()
