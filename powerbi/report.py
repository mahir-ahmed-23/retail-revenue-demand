"""Generate editable PBIR pages with built-in report visuals and stable object IDs."""

from __future__ import annotations

import hashlib

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
DEFINITION = "item/report/definition/"
WIDTH, HEIGHT = 1440, 904
NAVY, TEAL, RUST = "#102D42", "#006E68", "#AE492B"
SKY, MINT, PALE, WHITE = "#DBEAF3", "#D5F2E9", "#F0F4F6", "#FFFFFF"
THEME = {
    "name": "Retail | Harbour",
    "dataColors": [
        TEAL,
        RUST,
        "#375997",
        "#AB7611",
        "#4D7797",
        "#733A6D",
        "#4F7731",
        "#714E39",
    ],
    "foreground": NAVY,
    "background": WHITE,
    "tableAccent": TEAL,
}
REPORT = {
    "$schema": SCHEMA + DEFINITION + "report/3.0.0/schema.json",
    "themeCollection": {
        "customTheme": {
            "name": "Retail.json",
            "type": "RegisteredResources",
            "reportVersionAtImport": {
                "visual": "2.4.0",
                "report": "3.0.0",
                "page": "2.0.0",
            },
        }
    },
    "resourcePackages": [
        {
            "name": "RegisteredResources",
            "type": "RegisteredResources",
            "items": [
                {"name": "Retail.json", "path": "Retail.json", "type": "CustomTheme"}
            ],
        }
    ],
    "settings": {"useStylableVisualContainerHeader": True, "useEnhancedTooltips": True},
}
SKU = "Products.sku"
LABELS = {
    SKU: "SKU",
    "Products.product": "Product",
    "Products.priority": "Rank",
    "Products.lead_days": "Lead days",
    "WeeklySales.week": "Week",
    "Backtest.origin": "First Monday",
    "Backtest.split": "Stage",
    "DiscountChoice.pct": "Discount (%)",
    "GrowthChoice.pct": "Unit growth (%)",
}


def identifier(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]


def literal(value: str | bool | int) -> dict:
    if isinstance(value, str):
        code = "'" + value.replace("'", "''") + "'"
    elif isinstance(value, bool):
        code = str(value).lower()
    else:
        code = f"{value}D"
    return {"expr": {"Literal": {"Value": code}}}


def color(hex_code: str) -> dict:
    return {"solid": {"color": literal(hex_code)}}


def props(default: bool = False, **properties) -> list:
    spec = {"properties": properties}
    if default:
        spec["selector"] = {"id": "default"}
    return [spec]


def binding(key: str) -> dict:
    if "." in key:
        table, name = key.split(".", 1)
        kind = "Column"
    else:
        table, name, kind = "Products", key, "Measure"
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def projection(key: str, role: str) -> dict:
    label = LABELS.get(key, key)
    spec = {
        "field": binding(key),
        "queryRef": key if "." in key else "Products." + key,
        "nativeQueryRef": label,
        "displayName": label,
    }
    if role == "Category":
        spec["active"] = True
    return spec


class Page:
    def __init__(self, number: int, name: str, title: str, subtitle: str):
        self.name = identifier(f"retail/page/{number}")
        self.metadata = {
            "$schema": SCHEMA + DEFINITION + "page/2.0.0/schema.json",
            "name": self.name,
            "displayName": f"0{number}   {name}",
            "displayOption": "FitToPage",
            "height": HEIGHT,
            "width": WIDTH,
            "objects": {
                "background": props(color=color(PALE), transparency=literal(0))
            },
        }
        self.visuals = {}
        self.text(
            (24, 20, 1092, 92),
            NAVY,
            [
                (f"0{number}    /    {title}", 21, WHITE, "bold"),
                (subtitle, 12, MINT, "normal"),
            ],
        )
        self.selector((1132, 20, 284, 92), "Focus product", SKU)

    def add(
        self, box, kind, title, roles=None, order=None, objects=None, background=WHITE
    ):
        x, y, width, height = box
        index = len(self.visuals)
        key = identifier(f"{self.name}/visual/{index}")
        container = {
            "background": props(
                show=literal(True), color=color(background), transparency=literal(0)
            ),
            "general": props(altText=literal(title)),
        }
        if kind != "textbox":
            container["title"] = props(
                show=literal(kind != "cardVisual"),
                text=literal(title),
                fontColor=color(NAVY),
                fontSize=literal(13),
                bold=literal(True),
            )
        visual = {"visualType": kind, "visualContainerObjects": container}
        if roles:
            query = {
                "queryState": {
                    role: {"projections": [projection(field, role) for field in fields]}
                    for role, fields in roles.items()
                }
            }
            if order:
                query["sortDefinition"] = {
                    "sort": [{"field": binding(order[0]), "direction": order[1]}],
                }
            visual["query"] = query
        if objects:
            visual["objects"] = objects
        self.visuals[key] = {
            "$schema": SCHEMA + DEFINITION + "visualContainer/2.4.0/schema.json",
            "name": key,
            "position": {
                "x": x,
                "y": y,
                "width": width,
                "height": height,
                "z": index * 1000,
                "tabOrder": index * 1000,
            },
            "visual": visual,
        }

    def text(self, box, background, lines):
        paragraphs = [
            {
                "textRuns": [
                    {
                        "value": line,
                        "textStyle": {
                            "fontFamily": "Segoe UI",
                            "fontSize": f"{pt}pt",
                            "color": ink,
                            "fontWeight": weight,
                        },
                    }
                ]
            }
            for line, pt, ink, weight in lines
        ]
        self.add(
            box,
            "textbox",
            " ".join(line[0] for line in lines),
            background=background,
            objects={"general": props(paragraphs=paragraphs)},
        )

    def selector(self, box, title, column):
        self.add(
            box,
            "slicer",
            title,
            {"Values": [column]},
            objects={
                "data": props(mode=literal("Dropdown")),
                "header": props(show=literal(False)),
                "selection": props(
                    singleSelect=literal(False), strictSingleSelect=literal(False)
                ),
            },
        )

    def cards(self, fields):
        for i, field in enumerate(fields):
            self.add(
                (24 + 352 * i, 128, 336, 114),
                "cardVisual",
                field,
                {"Data": [field]},
                background=MINT if i == 0 else WHITE,
                objects={
                    "fillCustom": props(show=literal(False)),
                    "value": props(True, fontSize=literal(22), fontColor=color(NAVY)),
                    "label": props(True, fontSize=literal(11), fontColor=color(TEAL)),
                },
            )

    def chart(self, box, title, x, values, kind="lineChart"):
        order = (x, "Ascending") if kind == "lineChart" else (values[0], "Descending")
        self.add(box, kind, title, {"Category": [x], "Y": values}, order)

    def table(self, box, title, fields, sort, direction="Descending"):
        self.add(box, "tableEx", title, {"Values": fields}, (sort, direction))

    def note(self, line):
        self.text((24, 818, 1392, 66), SKY, [(line, 12, NAVY, "normal")])


def sales() -> Page:
    page = Page(
        1,
        "Sales",
        "Where does revenue come from?",
        "UK merchandise     /     24 repeat sellers     /     7 Dec 2009 – 4 Dec 2011     /     GBP",
    )
    page.cards(["Gross sales", "Cancellations", "Net sales", "Cancelled share"])
    page.chart(
        (24, 258, 864, 298),
        "Net sales by week  ·  GBP",
        "WeeklySales.week",
        ["Net sales"],
    )
    page.chart(
        (904, 258, 512, 544),
        "Gross sales by SKU  ·  GBP",
        SKU,
        ["Gross sales"],
        "clusteredBarChart",
    )
    page.table(
        (24, 572, 864, 230),
        "Product mix  ·  select a row to focus the charts",
        [SKU, "Products.product", "Sold units", "Net sales", "Cancelled share"],
        "Net sales",
    )
    page.note(
        "Cancellations are a proxy for returns. Net sales subtract their recorded value from gross sales. "
        "These figures describe the selected range of products only."
    )
    return page


def forecast() -> Page:
    page = Page(
        2,
        "Forecast",
        "How reliable is the demand estimate?",
        "Four-week blocks     /     First four for model selection     /     Last two for testing     /     Lower error is better",
    )
    page.cards(["Next four weeks", "Validation WAPE", "Test WAPE", "Test baseline"])
    page.chart(
        (24, 258, 826, 274),
        "Unit totals by forecast start  ·  actual, recent median and eight-week mean",
        "Backtest.origin",
        ["Actual units", "Model units", "Baseline units"],
    )
    page.table(
        (866, 258, 550, 274),
        "Absolute error as a share of units sold",
        ["Backtest.origin", "Backtest.split", "WAPE", "Baseline WAPE"],
        "Backtest.origin",
        "Ascending",
    )
    page.table(
        (24, 548, 1392, 254),
        "5 Dec 2011 – 1 Jan 2012  ·  demand in units and past error range by SKU",
        [
            SKU,
            "Products.product",
            "Next four weeks",
            "Low case",
            "High case",
            "Test WAPE",
            "Test baseline",
        ],
        "Next four weeks",
    )
    page.note(
        "WAPE divides total absolute SKU errors by actual units. The median narrowly trails the baseline on the full test set. "
        "Low and high cases reuse each product’s past errors. Check holiday demand separately."
    )
    return page


def promotion() -> Page:
    page = Page(
        3,
        "Promotion",
        "Would a discount earn more gross profit?",
        "Illustrative pricing     /     Four weeks from 5 Dec 2011     /     No inventory cap     /     Costs assumed",
    )
    page.cards(["Profit change", "Regular profit", "Promo profit", "Profit change pct"])
    page.selector((24, 258, 310, 96), "Discount %  ·  default 10", "DiscountChoice.pct")
    page.selector(
        (350, 258, 310, 96), "Unit growth %  ·  default 20", "GrowthChoice.pct"
    )
    page.table(
        (676, 258, 740, 96),
        "Applied assumptions and revenue",
        ["Discount rate", "Volume growth", "Regular revenue", "Promo revenue"],
        "Regular revenue",
    )
    page.chart(
        (24, 370, 582, 432),
        "Change in gross profit by SKU  ·  GBP",
        SKU,
        ["Profit change"],
        "clusteredBarChart",
    )
    page.table(
        (622, 370, 794, 432),
        "Volume and gross profit  ·  largest losses first",
        [
            SKU,
            "Next four weeks",
            "Promo units",
            "Regular profit",
            "Promo profit",
            "Profit change",
        ],
        "Profit change",
        "Ascending",
    )
    page.note(
        "Choose one percentage per control. An empty or multiple selection restores that control’s default. "
        "Unit growth is an assumption. Check the gross profit change before approving a discount."
    )
    return page


def replenishment() -> Page:
    page = Page(
        4,
        "Inventory",
        "How much stock should we commit to?",
        "Illustrative orders     /     5 Dec 2011 – 1 Jan 2012     /     Simulated stock, costs and lead times",
    )
    page.cards(["Order spend", "Holiday spend", "Profit at risk", "Early risk SKUs"])
    page.chart(
        (24, 258, 510, 544),
        "Order units  ·  base and holiday cases",
        SKU,
        ["Order units", "Holiday order"],
        "clusteredBarChart",
    )
    page.table(
        (550, 258, 866, 102),
        "Portfolio budget  ·  fixed across SKU selections",
        ["Total budget", "Portfolio spend", "Budget left"],
        "Portfolio spend",
    )
    page.table(
        (550, 376, 866, 206),
        "Purchase priorities  ·  base case in units",
        [
            "Products.priority",
            SKU,
            "In stock",
            "Need incl buffer",
            "Order units",
            "Unfilled units",
            "Order spend",
        ],
        "Products.priority",
        "Ascending",
    )
    page.table(
        (550, 598, 866, 204),
        "Before ordering  ·  check cover until first delivery",
        [
            SKU,
            "Products.lead_days",
            "Early risk SKUs",
            "Profit at risk",
            "Holiday order",
            "Holiday spend",
        ],
        "Early risk SKUs",
    )
    page.note(
        "Early risk flags stock that may run out before delivery. Profit at risk assumes timely receipts. "
        "The holiday case applies last year’s slowdown. Confirm the trading calendar before committing cash."
    )
    return page


def pages() -> list[Page]:
    return [sales(), forecast(), promotion(), replenishment()]
