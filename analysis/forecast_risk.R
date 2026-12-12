# Reproduce from the project root with Rscript --vanilla analysis/forecast_risk.R.
# All calculations use base R and its standard packages. Quantities are units.
# The four-week sales forecast and proposed order are inputs, supplied by Python.

read_retail_inputs <- function(folder = "data/processed") {
  load_csv <- function(file, types) {
    path <- file.path(folder, paste0(file, ".csv"))
    if (!file.exists(path)) stop("Missing input: ", path, ". Run the retail pipeline first.")
    # Keep identifiers as strings, including purely numeric SKUs and leading zeroes.
    read.csv(path, colClasses = types, na.strings = "", fileEncoding = "UTF-8",
             check.names = FALSE, stringsAsFactors = FALSE)
  }
  list(
    weekly = load_csv("weekly", c(sku = "character", week = "character")),
    history = load_csv("backtest", c(sku = "character", origin = "character")),
    plan = load_csv("plan", c(sku = "character", product = "character"))
  )
}

check_table <- function(x, keys, counts, signed = character()) {
  required <- c(keys, counts, signed)
  if (!is.data.frame(x) || nrow(x) == 0L || anyDuplicated(names(x)) ||
      !all(required %in% names(x))) stop("Empty table or unexpected columns")
  if (anyNA(x[required])) stop("Missing required observations")
  for (field in keys) {
    if (!is.character(x[[field]]) || any(!nzchar(trimws(x[[field]])))) {
      stop("Invalid text in ", field)
    }
  }
  for (field in c(counts, signed)) {
    z <- x[[field]]
    if (!is.numeric(z) || any(!is.finite(z)) || any(z != trunc(z))) {
      stop("Expected finite whole units in ", field)
    }
    if (field %in% counts && any(z < 0)) stop("Negative quantities in ", field)
  }
}

# WAPE pools unit errors before division. The metric is undefined at zero sales.
wape <- function(actual, predicted) {
  if (sum(actual) == 0) return(NA_real_)
  100 * sum(abs(actual - predicted)) / sum(actual)
}

# Present four decimals using Excel's convention for half ties (away from zero).
rounded <- function(x) sign(x) * floor(abs(x) * 10000 + .5) / 10000

performance_row <- function(rows, window) {
  e <- rows$actual - rows$forecast
  naive_e <- rows$actual - rows$baseline
  data.frame(
    split = rows$split[1], window = window, product_periods = nrow(rows),
    actual = sum(rows$actual), forecast = sum(rows$forecast),
    baseline = sum(rows$baseline), signed_error = sum(e),
    absolute_error = sum(abs(e)), baseline_absolute_error = sum(abs(naive_e)),
    mae = rounded(mean(abs(e))),
    wape_pct = rounded(wape(rows$actual, rows$forecast)),
    baseline_wape_pct = rounded(wape(rows$actual, rows$baseline))
  )
}

# Validate the frozen 104-week retail snapshot, including its chronology. Each
# origin is an inclusive Monday. An order placed in the replay sees no future weeks.
forecast_risk <- function(weekly, history, plan, expected_skus = 24L) {
  check_table(weekly, c("sku", "week"), "units")
  check_table(history, c("sku", "origin", "split"),
              c("actual", "forecast", "baseline"), "error")
  check_table(plan, c("sku", "product"),
              c("forecast", "low", "high", "on_hand", "order_qty", "shortfall"))
  weeks <- as.character(seq(as.Date("2009-12-07"), by = "week", length.out = 104))
  start <- seq(81, 101, by = 4)
  origins <- weeks[start]
  splits <- rep(c("validation", "test"), c(4L, 2L))

  if (anyDuplicated(plan$sku) || nrow(plan) != expected_skus ||
      !setequal(weekly$sku, plan$sku) || !setequal(history$sku, plan$sku)) {
    stop("The product lists do not match the planning cohort")
  }
  if (any(history$error != history$actual - history$forecast)) {
    stop("Signed error must equal actual minus forecast")
  }
  cases <- lapply(seq_len(nrow(plan)), function(i) {
    p <- plan[i, ]
    sales <- weekly[weekly$sku == p$sku, ]
    h <- history[history$sku == p$sku, ]
    sales <- sales[order(sales$week), ]
    h <- h[order(h$origin), ]
    if (!identical(sales$week, weeks) || !identical(h$origin, origins) ||
        !identical(h$split, splits)) stop("Invalid dates, splits or repeated rows for ", p$sku)

    # Reconstruct the actual and baseline from weekly data. Under half-up
    # rounding, 0.5 of one unit becomes one unit, unlike R's default round().
    for (j in seq_along(start)) {
      first <- start[j]
      observed <- sum(sales$units[first + 0:3])
      naive <- floor(sum(sales$units[first - 1:8]) / 2 + 0.5)
      if (h$actual[j] != observed || h$baseline[j] != naive) {
        stop("Historical sales or baseline mismatch at ", p$sku, " / ", h$origin[j])
      }
    }

    # Stress the next forecast with the two most extreme signed misses for this
    # product. Either or both values can lie on the same side of the forecast.
    e <- h$actual - h$forecast
    bounds <- pmax(0, p$forecast + range(e))
    available <- p$on_hand + p$order_qty
    gap <- pmax(0, c(p$forecast, bounds) - available)
    if (p$low != bounds[1] || p$high != bounds[2] || p$shortfall != gap[1]) {
      stop("Order plan disagrees with the recomputed stress cases for ", p$sku)
    }
    test <- h[h$split == "test", ]
    pattern <- "Mixed"
    if (sum(e > 0) >= 5) pattern <- "Often under"
    if (sum(e < 0) >= 5) pattern <- "Often over"
    if (all(e == 0)) pattern <- "Exact"
    data.frame(
      sku = p$sku, product = p$product, above_forecast = sum(e > 0),
      below_forecast = sum(e < 0), equal_forecast = sum(e == 0),
      pattern = pattern, min_error = min(e), max_error = max(e),
      mean_error = rounded(mean(e)), mae = rounded(mean(abs(e))),
      test_1_error = test$error[1], test_2_error = test$error[2],
      test_wape_pct = rounded(wape(test$actual, test$forecast)),
      forecast = p$forecast, low = bounds[1], high = bounds[2],
      units_available = available, base_shortfall = gap[1],
      low_shortfall = gap[2], high_shortfall = gap[3]
    )
  })
  risk <- do.call(rbind, cases)
  risk <- risk[order(-risk$high_shortfall, risk$sku, method = "radix"), ]
  rownames(risk) <- NULL

  scores <- lapply(unique(splits), function(s) {
    sample <- history[history$split == s, ]
    periods <- lapply(origins[splits == s], function(origin) {
      performance_row(sample[sample$origin == origin, ], origin)
    })
    do.call(rbind, c(periods, list(performance_row(sample, "pooled"))))
  })
  list(risk = risk, scores = do.call(rbind, scores))
}

run_risk_analysis <- function() {
  result <- do.call(forecast_risk, read_retail_inputs())
  write.csv(result$risk, "analysis/forecast_risk.csv", na = "", row.names = FALSE,
            fileEncoding = "UTF-8")
  write.csv(result$scores, "analysis/performance.csv", na = "", row.names = FALSE)
  source("analysis/risk_chart.R", local = TRUE)
  risk_chart(result$risk, "analysis/forecast_risk.png")
  print(subset(result$scores, window == "pooled"), row.names = FALSE)
  message("Risk and baseline checks passed for ", nrow(result$risk), " products.")
}

if (sys.nframe() == 0L) run_risk_analysis()
