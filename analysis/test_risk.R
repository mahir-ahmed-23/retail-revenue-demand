# Run from the project root. Requires the standard R distribution only.
source("analysis/forecast_risk.R")

expect_error <- function(expr, needle) {
  found <- tryCatch({ force(expr); "" }, error = function(e) conditionMessage(e))
  if (!grepl(needle, found, fixed = TRUE)) {
    stop("Expected failure containing '", needle, "', received '", found, "'")
  }
}

# Three controlled histories test a low bound clipped at zero, a stress
# range entirely above the point forecast, and division by zero in WAPE.
weeks <- as.character(seq(as.Date("2009-12-07"), by = "week", length.out = 104))
origins <- weeks[seq(81, 101, by = 4)]
skus <- c("00123", "123AB", "11111")
weekly <- data.frame(
  sku = rep(skus, each = 104), week = rep(weeks, length(skus)),
  units = c(rep(1, 104), rep(2, 104), rep(0, 104))
)
# The first trailing eight weeks for product 00123 total nine units. The
# half-up baseline is five and the next block's baseline returns to four.
weekly$units[73] <- 2
history <- data.frame(
  sku = rep(skus, each = 6), origin = rep(origins, 3),
  split = rep(rep(c("validation", "test"), c(4, 2)), 3),
  actual = rep(c(4, 8, 0), each = 6),
  forecast = c(12, 4, 6, 3, 1, 2, rep(5, 6), rep(0, 6)),
  baseline = c(5, rep(4, 5), rep(8, 6), rep(0, 6))
)
history$error <- history$actual - history$forecast
plan <- data.frame(
  sku = skus, product = c("A", "B", "C"), forecast = c(4, 5, 0),
  low = c(0, 8, 0), high = c(7, 8, 0), on_hand = c(2, 3, 0),
  order_qty = c(1, 2, 0), shortfall = c(1, 0, 0)
)

run_example <- function(w = weekly, h = history, p = plan) forecast_risk(w, h, p, 3L)
result <- run_example()
rows <- result$risk
scores <- subset(result$scores, split == "test" & window == "pooled")
stopifnot(
  identical(rounded(c(0.03125, -0.03125)), c(.0313, -.0313)),
  identical(rows$sku, skus),
  identical(rows$high_shortfall, c(4, 3, 0)),
  identical(rows$pattern, c("Mixed", "Often under", "Exact")),
  rows$test_wape_pct[1] == 62.5, is.na(rows$test_wape_pct[3]),
  scores$absolute_error == 11, scores$actual == 24, scores$wape_pct == 45.8333,
  scores$baseline_wape_pct == 0,
  identical(run_example(weekly[312:1, ], history[18:1, ], plan[3:1, ]), result)
)
over <- history
over$forecast[1:6] <- 10
over$error <- over$actual - over$forecast
lower <- plan
lower$high[1] <- 0
extreme <- subset(run_example(h = over, p = lower)$risk, sku == "00123")
stopifnot(extreme$low == 0, extreme$high == 0, extreme$pattern == "Often over")

expect_error(run_example(h = history[-4, ]), "Invalid dates")
expect_error(run_example(w = rbind(weekly, weekly[1, ])), "Invalid dates")
expect_error(run_example(h = transform(history, split = "test")), "Invalid dates")
expect_error(run_example(w = transform(weekly, units = -1)), "Negative quantities")
expect_error(run_example(h = transform(history, error = -error)), "Signed error")
expect_error(run_example(h = transform(history, actual = NA_real_)), "Missing required")
expect_error(run_example(h = transform(history, forecast = forecast + .5)), "whole units")
expect_error(run_example(p = transform(plan, high = high + 1)), "Order plan")
expect_error(run_example(p = transform(plan, shortfall = 0)), "Order plan")
expect_error(run_example(p = transform(plan, sku = "01234")), "product lists")
expect_error(run_example(w = transform(weekly, units = units + 1)), "baseline mismatch")
expect_error(run_example(h = transform(history, baseline = baseline - (baseline == 5))),
             "baseline mismatch")
message("All forecast risk fixtures passed.")

# Independently replay the validation winner from the project's weekly series.
# Keep this separate from the fixtures, which deliberately use arbitrary forecasts.
inputs <- read_retail_inputs()
audit <- do.call(forecast_risk, inputs)
python <- read.csv("data/processed/model_scores.csv", stringsAsFactors = FALSE)
validation <- subset(python, split == "validation")
stopifnot(validation$method[which.min(validation$wape)] == "recent_median")
for (item in inputs$plan$sku) {
  sales <- subset(inputs$weekly, sku == item)
  sales <- sales$units[order(sales$week)]
  past <- subset(inputs$history, sku == item)
  expected <- vapply(seq(80, 104, by = 4), function(end) {
    4 * median(sales[end - 0:7])
  }, numeric(1))
  observed <- c(past$forecast[order(past$origin)], inputs$plan$forecast[inputs$plan$sku == item])
  stopifnot(all(observed == expected))
}
pooled <- subset(audit$scores, window == "pooled")
for (s in c("validation", "test")) {
  reference <- subset(python, split == s & method == "recent_median")
  baseline <- subset(python, split == s & method == "recent_8w")
  r <- subset(pooled, split == s)
  stopifnot(
    nrow(r) == 1, nrow(reference) == 1, nrow(baseline) == 1,
    r$actual == reference$actual, r$forecast == reference$predicted,
    r$absolute_error == reference$absolute_error, r$mae == rounded(reference$mae),
    r$wape_pct == rounded(100 * reference$wape),
    r$baseline == baseline$predicted, r$baseline_absolute_error == baseline$absolute_error,
    r$baseline_wape_pct == rounded(100 * baseline$wape)
  )
}
message("All 168 median forecasts and pooled R scores agree with the Python exports.")
