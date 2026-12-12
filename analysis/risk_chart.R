# A compact decision table with signed out-of-sample errors and shortage bars.
# Row order is inherited from forecast_risk(). Plot coordinates are layout units.
risk_chart <- function(rows, file) {
  n <- nrow(rows)
  top <- 244
  pitch <- 34
  end <- top + n * pitch
  h <- end + 124
  w <- 1610
  ink <- "#102C3A"
  muted <- "#435D67"
  teal <- "#007060"
  amber <- "#A04B14"
  rule <- "#D0DFDF"
  fmt <- function(x) formatC(x, digits = 0, format = "f", big.mark = ",")
  signed <- function(x) ifelse(x > 0, paste0("+", fmt(x)), fmt(x))
  png(file, width = as.integer(w * 1.5), height = as.integer(h * 1.5),
      pointsize = 12, res = 144, bg = "white")
  on.exit(dev.off(), add = TRUE)
  par(mar = rep(0, 4), family = "sans")
  plot.new()
  plot.window(xlim = c(0, w), ylim = c(h, 0), xaxs = "i", yaxs = "i")
  txt <- function(x, y, label, size = 1, colour = ink, bold = FALSE, align = 0) {
    text(x, y, label, cex = size, col = colour, font = if (bold) 2 else 1, adj = c(align, .5))
  }
  num <- function(x, y, label, colour = ink, bold = FALSE) {
    txt(x, y, label, 1.02, colour, bold, 1)
  }
  short_name <- function(name, max_width) {
    if (strwidth(name, cex = .97) <= max_width) return(name)
    while (strwidth(paste0(name, "..."), cex = .97) > max_width) {
      name <- substr(name, 1, nchar(name) - 1)
    }
    paste0(trimws(name), "...")
  }
  rect(0, 0, w, 7, col = teal, border = NA)
  txt(40, 39, "RETAIL    /    REPLENISHMENT REVIEW", .93, teal, TRUE)
  txt(w - 40, 39, "SOURCE     UCI Online Retail II    /    UK merchandise",
      .93, muted, FALSE, 1)
  exposed <- sum(rows$high_shortfall > 0)
  title <- if (exposed == n) sprintf("All %d products face a shortfall in their high case", n) else {
    sprintf("%d of %d products face a shortfall in their high case", exposed, n)
  }
  txt(40, 86, title, 1.96, ink, TRUE)
  txt(40, 131, paste0(
    "The base plan leaves ", sum(rows$base_shortfall > 0), " products short. ",
    "The high case holds orders fixed and adds each product's largest signed sales error to its forecast."
  ), 1.1, muted)

  col_start <- c(40, 533, 815, 1241)
  col_end <- c(504, 786, 1212, 1570)
  heads <- c("PRODUCT", "ACTUAL MINUS FORECAST", "5 DEC 2011 TO 1 JAN 2012", "HIGH CASE")
  txt(col_start, 181, heads, .92, teal, TRUE)
  segments(col_start, 201, col_end, 201, col = teal, lwd = 1.5)
  txt(c(40, 144), 222, c("SKU", "Description"), .94, muted, TRUE)
  txt(c(650, 786), 222, c("10 Oct start", "7 Nov start"), .94, muted, TRUE, 1)
  txt(c(885, 986, 1088, 1212), 222, c("Low", "Forecast", "High", "Available"),
      .94, muted, TRUE, 1)
  txt(1241, 222, "Units short after ordering", .94, muted, TRUE)
  y <- top + (seq_len(n) - .5) * pitch
  stripe <- y[seq_len(n) %% 2 == 1]
  rect(28, stripe - pitch / 2, w - 28, stripe + pitch / 2, border = NA, col = "#F0F5F4")
  segments(28, top, w - 28, top, col = rule)
  txt(40, y, rows$sku, .95, muted)
  descriptions <- vapply(gsub(" +", " ", rows$product), short_name, character(1), max_width = 360)
  txt(144, y, descriptions, .97)
  signed_colour <- function(x) ifelse(x > 0, amber, ifelse(x < 0, teal, muted))
  num(650, y, signed(rows$test_1_error), signed_colour(rows$test_1_error))
  num(786, y, signed(rows$test_2_error), signed_colour(rows$test_2_error))
  num(885, y, fmt(rows$low), muted)
  num(986, y, fmt(rows$forecast), ink, TRUE)
  num(1088, y, fmt(rows$high), muted)
  num(1212, y, fmt(rows$units_available))
  width <- 235 * rows$high_shortfall / max(1, rows$high_shortfall)
  rect(1241, y - 6, 1476, y + 6, border = NA, col = "#DDE7E5")
  rect(1241, y - 6, 1241 + width, y + 6, border = NA, col = "#BC6024")
  num(1570, y, fmt(rows$high_shortfall), ink, TRUE)
  segments(28, end, w - 28, end, col = rule)
  txt(40, end + 30, paste0(
    "Each test spans four weeks in 2011. A positive error means the product sold more units than forecast. ",
    "Available units include simulated opening stock and proposed orders."
  ), .99, ink)
  txt(40, end + 59, paste0(
    "Low and high sales apply the smallest and largest errors from six periods. Sales have a floor of zero. ",
    "These stress cases carry no probability or coverage guarantee."
  ), .99, muted)
  txt(40, end + 88, paste0(
    "Each product's largest miss can come from a different block. For the full product names and all six errors, ",
    "see forecast_risk.csv and the original backtest.csv."
  ), .99, muted)
}
