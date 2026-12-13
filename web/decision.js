// Money stays in whole pence until display. Volumes round separately by item.
const $ = (id) => document.getElementById(id);
const number = (n) => n.toLocaleString("en-GB");
const money = (n) =>
  (n < 0 ? "−" : "") +
  "£" +
  (Math.abs(n) / 100).toLocaleString("en-GB", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
const signed = (n) => (n > 0 ? "+" : "") + money(n);
const percent = (n) =>
  Number.isFinite(n) ? (n * 100).toFixed(2) + "%" : "N/A";
const sum = (rows, key) => rows.reduce((v, r) => v + r[key], 0);
const write = (id, txt) => {
  $(id).textContent = txt;
};
function showRange(input, label, text) {
  write(label, text);
  $(input).setAttribute("aria-valuetext", text);
}
const fill = (id, html) => {
  $(id).innerHTML = html;
};
const escapeHtml = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const metric = (label, v, hint, style = "") =>
  `<div class="metric"><span>${label}</span><b class="${style}">${v}</b><small>${hint}</small></div>`;
const bar = (title, label, ratio, style = "") =>
  `<div class="row"><div class="spread"><span>${title}</span><strong>${label}</strong></div><div class="track"><div class="bar ${style}" style="width:${Math.max(0, Math.min(1, ratio)) * 100}%"></div></div></div>`;
function callout(id, title, copy, warn = false) {
  $(id).classList.toggle("warn", warn);
  fill(id, `<h3>${title}</h3><p>${copy}</p>`);
}
function changeView(id) {
  for (const section of document.querySelectorAll("main>section"))
    section.hidden = section.id !== id;
  for (const button of document.querySelectorAll("nav button"))
    button.setAttribute("aria-pressed", button.dataset.view === id);
  write(
    "subtitle",
    id === "funnel"
      ? "Google Merchandise Store · 31 Jan 2021 · Separate sample"
      : "UK retail · 24 products · 5 Dec 2011 – 1 Jan 2012",
  );
}
function deal(r, discount, growth) {
  return {
    ...r,
    price: Math.floor((r.price * (100 - discount) + 50) / 100),
    q: Math.floor((r.q * (100 + growth) + 50) / 100),
  };
}
function totals(rows) {
  const revenue = rows.reduce((v, r) => v + r.q * r.price, 0);
  const cost = rows.reduce((v, r) => v + r.q * r.cost, 0);
  return { q: sum(rows, "q"), revenue, cost, gp: revenue - cost };
}
function promotion() {
  const rows = data.panel.filter(
    (r) => !$("item").value || r.sku === $("item").value,
  );
  const d = +$("discount").value,
    u = +$("uplift").value;
  showRange("discount", "disc", d + "%");
  showRange("uplift", "up", "+" + u + "%");
  const base = totals(rows);
  const project = (growth) => totals(rows.map((r) => deal(r, d, growth)));
  const alt = project(u);
  const diff = alt.gp - base.gp;
  const r = rows[0];
  write(
    "detail",
    rows.length === 1
      ? `Price ${money(r.price)} → ${money(deal(r, d, u).price)}. Modelled unit cost ${money(r.cost)}. Base sales ${number(r.q)} units.`
      : "Prices reflect 13 weeks of sales. Estimated unit cost is 60% of regular price.",
  );
  fill(
    "priceMetrics",
    metric(
      "Gross profit change",
      signed(diff),
      "vs regular prices",
      diff < 0 ? "bad" : "good",
    ) +
      metric(
        "Revenue",
        money(alt.revenue),
        signed(alt.revenue - base.revenue) + " vs regular prices",
      ) +
      metric(
        "Units sold",
        number(alt.q),
        number(alt.q - base.q) + " extra units",
      ),
  );
  write(
    "verdict",
    diff < 0
      ? "Keep regular prices"
      : diff === 0
        ? "Gross profit is unchanged"
        : d === 0
          ? "Check supply for higher sales"
          : "Check supply before discounting",
  );
  const direction = (delta) =>
    delta > 0
      ? "rises by " + money(delta)
      : delta < 0
        ? "falls by " + money(-delta)
        : "is unchanged";
  const pricing = d ? "At " + d + "% off" : "At regular prices";
  write(
    "tradeoff",
    `${pricing} and ${u}% volume growth, revenue ${direction(alt.revenue - base.revenue)}.`,
  );
  const peak = Math.max(1, base.gp, alt.gp);
  fill(
    "profitBars",
    bar("Regular price", money(base.gp), base.gp / peak, "reg") +
      bar("Promotion", money(alt.gp), alt.gp / peak, diff < 0 ? "alt" : ""),
  );
  // Look for the smallest whole percentage point matching or beating base profit.
  let threshold = 0;
  while (threshold <= 80 && project(threshold).gp < base.gp) threshold++;
  const meets = threshold <= 80;
  const title = meets
    ? threshold
      ? "+" + threshold + "% volume to protect profit"
      : "No extra sales needed to match profit"
    : "Even 80% more volume falls short";
  const sentence = meets
    ? `${number(project(threshold).q)} units yield ${money(project(threshold).gp)} in gross profit. Growth is tested in 1% steps.`
    : "Try a smaller discount.";
  callout("threshold", title, sentence);
  $("match").hidden = !meets;
  $("match").dataset.lift = String(threshold);
  $("match").textContent =
    u === threshold
      ? u === 20
        ? "Test 0% lift"
        : "Return to 20% lift"
      : "Test " + threshold + "% lift →";
  $("match").parentElement.classList.toggle("warn", diff < 0);
  const row = (name, t) =>
    `<tr><td>${name}</td><td>${number(t.q)}</td><td>${money(t.revenue)}</td><td>${money(t.cost)}</td><td><strong>${money(t.gp)}</strong></td><td>${percent(t.gp / t.revenue)}</td></tr>`;
  fill("comparison", row("Regular price", base) + row("Promotion", alt));
}
let exportRows = [];
function plan(mode, budget, buffer, discount, growth) {
  const rows = data.panel
    .map((item) => {
      const r = mode === "promo" ? deal(item, discount, growth) : { ...item };
      if (mode === "holiday")
        r.q = Math.round(item.q * data.metrics.holiday_factor);
      r.buffer = Math.ceil((r.q * buffer) / 100);
      r.deficit = Math.max(0, r.q - r.stock);
      r.need = Math.max(0, r.q + r.buffer - r.stock);
      r.priority = r.deficit * (r.price - r.cost);
      r.early = r.stock * 28 < r.q * r.days;
      r.order = 0;
      return r;
    })
    .sort(
      (a, b) => b.priority - a.priority || a.sku.localeCompare(b.sku, "en-GB"),
    );
  let left = budget;
  for (const pass of ["deficit", "need"]) {
    for (const r of rows) {
      const extra = Math.min(r[pass] - r.order, Math.floor(left / r.cost));
      r.order += extra;
      left -= extra * r.cost;
    }
  }
  for (const r of rows) {
    r.gap = Math.max(0, r.deficit - r.order);
    r.risk = r.gap * (r.price - r.cost);
    r.spend = r.order * r.cost;
  }
  return rows;
}
function order() {
  const d = +$("discount").value,
    u = +$("uplift").value;
  const mode = $("mode").value,
    cash = +$("cash").value,
    safety = +$("safety").value;
  showRange("cash", "cashLabel", "£" + number(cash));
  showRange("safety", "bufferLabel", safety + "%");
  const notes = {
    base: "Based on eight weeks of sales. Confirm holiday opening dates before ordering.",
    promo: `${d}% off and ${u}% more units across all products. Adjust both in Pricing.`,
    holiday:
      "This scenario assumes 36.19% of regular demand, based on one previous holiday period.",
  };
  write("buyNote", notes[mode]);
  const rows = plan(mode, cash * 100, safety, d, u);
  const spend = sum(rows, "spend"),
    gap = sum(rows, "gap"),
    risk = sum(rows, "risk");
  const q = sum(rows, "q"),
    needed = rows.reduce((v, r) => v + r.need * r.cost, 0);
  const early = rows.filter((r) => r.early);
  fill(
    "orderMetrics",
    metric(
      "Proposed spend",
      money(spend),
      money(100 * cash - spend) + " remaining",
    ) +
      metric(
        "Units to order",
        number(sum(rows, "order")),
        number(gap) + " units short of sales plan",
      ) +
      metric(
        "Profit at risk",
        money(risk),
        rows.filter((r) => r.gap > 0).length + " products short",
        gap ? "bad" : "good",
      ),
  );
  write(
    "buyTitle",
    gap
      ? "The budget falls short"
      : needed > spend
        ? "Sales covered, buffer incomplete"
        : "Sales and buffer covered",
  );
  fill(
    "stockBars",
    bar("Full order including buffer", money(needed), needed ? 1 : 0, "reg") +
      bar("Funded order", money(spend), needed ? spend / needed : 0) +
      `<p class="note">${number(q - gap)} of ${number(q)} units are covered if deliveries arrive on time. Profit at risk is the gross profit on unmet demand.</p>`,
  );
  // Compare sales that stock can cover, with the same cash limit on both plans.
  const funded = (list) =>
    list.reduce((v, r) => v + (r.q - r.gap) * (r.price - r.cost), 0);
  const availableGP = funded(rows);
  const delta = availableGP - funded(plan("base", cash * 100, safety, 0, 0));
  write(
    "funded",
    "Projected gross profit with available stock is " +
      money(availableGP) +
      (mode === "promo"
        ? " (" +
          signed(delta) +
          " vs regular prices on the same budget)."
        : "."),
  );
  callout(
    "lead",
    early.length
      ? `${early.length} ${early.length === 1 ? "product could run" : "products could run"} out before delivery`
      : "No early shortage flags",
    (early.length
      ? "Review " + early.map((r) => r.sku).join(", ") + ". "
      : "") +
      "Check delivery dates. The gap excludes losses from late arrivals.",
    early.length > 0,
  );
  fill(
    "orders",
    rows
      .map(
        (r, i) =>
          `<tr><td>${i + 1}</td><td><strong>${escapeHtml(r.name)}</strong><br><small>${r.sku}</small>${r.early ? '<span class="flag">Early risk</span>' : ""}</td><td>${number(r.q)}</td><td>${number(r.stock)}</td><td>${r.days}</td><td>${number(r.buffer)}</td><td><strong>${number(r.order)}</strong></td><td>${money(r.spend)}</td><td class="${r.gap ? "bad" : ""}">${number(r.gap)}</td><td>${money(r.risk)}</td></tr>`,
      )
      .join(""),
  );
  exportRows = [
    [
      "scenario",
      "budget_gbp",
      "buffer_pct",
      "discount_pct",
      "uplift_pct",
      "rank",
      "sku",
      "unit_price_gbp",
      "unit_cost_gbp",
      "projected_units",
      "stock",
      "lead_days",
      "buffer_units",
      "order_units",
      "spend_gbp",
      "gap",
      "profit_at_risk_gbp",
      "early_risk",
    ],
  ];
  rows.forEach((r, i) =>
    exportRows.push([
      mode,
      cash,
      safety,
      mode === "promo" ? d : 0,
      mode === "promo" ? u : 0,
      i + 1,
      r.sku,
      (r.price / 100).toFixed(2),
      (r.cost / 100).toFixed(2),
      r.q,
      r.stock,
      r.days,
      r.buffer,
      r.order,
      (r.spend / 100).toFixed(2),
      r.gap,
      (r.risk / 100).toFixed(2),
      r.early,
    ]),
  );
}
function forecast() {
  const rows = data.tests.filter(
    (r) => !$("testItem").value || r[0] === $("testItem").value,
  );
  const dates = [...new Set(rows.map((r) => r[1]))].sort();
  const validation = rows.filter((r) => r[1] < dates[4]),
    test = rows.filter((r) => r[1] >= dates[4]);
  const wape = (period, i) =>
    period.reduce((s, r) => s + Math.abs(r[2] - r[i]), 0) / sum(period, 2);
  const change = sum(test, 2) - sum(test, 3);
  fill(
    "checkMetrics",
    metric("Final test WAPE", percent(wape(test, 3)), "Two reserved periods") +
      metric("Baseline WAPE", percent(wape(test, 4)), "Eight-week mean") +
      metric(
        "Validation WAPE",
        percent(wape(validation, 3)),
        "First four periods",
      ),
  );
  const totals = dates.map((dt) => {
    const a = rows.filter((r) => r[1] === dt);
    return [sum(a, 2), sum(a, 3)];
  });
  const peak = Math.max(1, ...totals.flat());
  fill(
    "periods",
    dates
      .map((dt, i) => {
        const [a, f] = totals[i];
        const label = new Date(dt + "T00:00:00Z").toLocaleDateString("en-GB", {
          day: "numeric",
          month: "short",
          timeZone: "UTC",
        });
        const stage = i > 3 ? "Final test" : "Validation";
        const summary = `${stage}, ${label} 2011. Actual ${number(a)} units, forecast ${number(f)} units.`;
        return `<div class="group ${i > 3 ? "test" : ""}" role="img" aria-label="${summary}"><b>${number(a)}</b><div class="pair"><i style="height:${(100 * a) / peak}%"></i><i style="height:${(100 * f) / peak}%"></i></div><b>${number(f)}</b>${label}</div>`;
      })
      .join(""),
  );
  callout(
    "testNote",
    change
      ? `The forecast was ${number(Math.abs(change))} units too ${change > 0 ? "low" : "high"} on the final test`
      : "Test volumes balance in total",
    "The last two periods recorded " +
      number(sum(test, 2)) +
      " sales against " +
      number(sum(test, 3)) +
      " forecast. Check the holiday calendar before ordering.",
    wape(test, 3) > wape(test, 4),
  );
  const labels = {
    recent_median: "Eight-week median",
    recent_8w: "Eight-week mean",
    seasonal_52w: "Same weeks last year",
    pooled_forest: "Random forest",
    seasonal_blend: "Mean and seasonal blend",
  };
  const all = data.metrics.scores;
  fill(
    "methods",
    all
      .filter((s) => s.split === "validation")
      .sort((a, b) => a.wape - b.wape)
      .map((s) => {
        const t = all.find((r) => r.method === s.method && r.split === "test");
        const best = s.method === data.metrics.selected;
        return `<tr class="${best ? "recommended" : ""}"><td>${labels[s.method]} ${best ? '<span class="pill">Selected</span>' : ""}</td><td>${percent(s.wape)}</td><td>${percent(t.wape)}</td><td>${number(t.absolute_error)}</td></tr>`;
      })
      .join(""),
  );
}
function funnel() {
  const c = data.counts;
  const steps = [
    ["View product", c.product_view],
    ["Add to cart", c.add_to_cart],
    ["Begin checkout", c.begin_checkout],
    ["Purchase", c.purchase],
  ];
  fill(
    "funnelBars",
    steps
      .map(([name, count]) => bar(name, number(count), count / c.product_view))
      .join(""),
  );
  fill(
    "funnelRows",
    steps
      .slice(1)
      .map(
        ([name, count], i) =>
          `<tr><td>${steps[i][0]} → ${name}</td><td>${steps[i][1] - count}</td><td>${percent(1 - count / steps[i][1])}</td></tr>`,
      )
      .join(""),
  );
  callout(
    "funnelNote",
    percent(1 - c.add_to_cart / c.product_view) +
      " drop from product view to cart",
    `${c.product_view - c.add_to_cart} of ${c.product_view} sessions had no later cart event that day. ${percent(c.purchase / c.product_view)} completed the full sequence.`,
    true,
  );
  write(
    "eventNote",
    `${number(c.source_events)} events across ${number(c.sessions)} observed sessions. Of ${c.purchase_sessions_any_path} sessions with a purchase event, ${c.purchase} followed all four steps in order.`,
  );
}
function reset() {
  for (const id of ["item", "testItem", "mode"]) $(id).selectedIndex = 0;
  for (const input of document.querySelectorAll("input"))
    input.value = input.defaultValue;
  promotion();
  order();
  forecast();
  funnel();
}
for (const id of ["item", "testItem"]) {
  $(id).add(new Option("All 24 products", ""));
  for (const r of data.panel)
    $(id).add(new Option(r.sku + " · " + r.name, r.sku));
}
// Only add a keyboard stop when a table needs horizontal scrolling.
const tableObserver = new ResizeObserver((entries) => {
  for (const { target } of entries)
    target.tabIndex = target.scrollWidth > target.clientWidth ? 0 : -1;
});
for (const panel of document.querySelectorAll(".tabular"))
  tableObserver.observe(panel);
for (const b of document.querySelectorAll("nav button"))
  b.addEventListener("click", () => changeView(b.dataset.view));
for (const id of ["item", "discount", "uplift"])
  $(id).addEventListener("input", () => {
    promotion();
    order();
  });
for (const id of ["mode", "cash", "safety"])
  $(id).addEventListener("input", order);
$("testItem").addEventListener("input", forecast);
$("reset").addEventListener("click", reset);
$("match").addEventListener("click", () => {
  const next = $("match").dataset.lift;
  $("uplift").value =
    $("uplift").value === next ? (next === "20" ? "0" : "20") : next;
  promotion();
  order();
});
$("tryOrder").addEventListener("click", () => {
  $("mode").value = "promo";
  order();
  changeView("order");
  $("mode").focus();
  window.scrollTo(0, 0);
});
$("download").addEventListener("click", () => {
  const csv = exportRows.map((row) => row.join(",")).join("\r\n") + "\r\n";
  const link = document.createElement("a");
  const url = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );
  link.href = url;
  link.download = "proposed-order-" + $("mode").value + ".csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
});
reset();
