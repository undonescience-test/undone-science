# Judge for reproduce-fatke-2019-power-law-budgets (reproducible-computation).
#
# Stages (docs/CONTRACTS.md, "Stages"):
#   prepare.R    trusted: builds the perturbed data (the last 5 years removed)
#   run_stage.R  untrusted: installs the vendored packages and runs run.R twice, in /work
#   verify.R     this file: reads what /work holds, as plain data, and decides. It never
#                runs or loads anything from the submission.
#
# The judge compares table1.csv and table2.csv of the first run with the authors' deposited
# tables (reference/):
#   - deterministic values (n, n_tail exactly; median, sigma, x_max, x_min, alpha and all of
#     table 2 within 0.002, i.e. the printed 3 decimals), except the log-normal comparison
#     for Outlays and Domestic (test statistic and p, within 0.015): that fit does not converge,
#     so the point where the optimiser stops, and the 3rd decimal, are not stable;
#   - bootstrap standard errors within 30 % relative, bootstrap p within 0.07.
# The second run, on data without the last 5 years, must follow the data: n, median, sigma
# and x_max are recomputed here.

env <- function(name, default) { v <- Sys.getenv(name); if (nzchar(v)) v else default }
PROBLEM <- env("US_PROBLEM", "/problem")
SUBMISSION <- env("US_SUBMISSION", "/submission")
DATA <- env("US_DATA", "/data")
WORK <- env("US_WORK", "/work")
OUT <- env("US_OUT", "/out")
DET_TOL <- 0.002
LN_TOL <- 0.015    # table 2, log-normal row, Outlays and Domestic only
SE_REL_TOL <- 0.30
P_TOL <- 0.07
EPS <- 1e-9        # floating-point slack: "within 0.002" includes 0.002

json_str <- function(x) {
  x <- gsub("\\\\", "\\\\\\\\", x); x <- gsub("\"", "\\\\\"", x)
  x <- gsub("[\r\n\t]", " ", x); x <- gsub("[[:cntrl:]]", "", x)
  paste0("\"", x, "\"")
}
verdict <- function(pass, summary, score = NULL) {
  p <- if (is.na(pass)) "null" else if (pass) "true" else "false"
  s <- if (is.null(score)) "null" else format(score, digits = 15)
  writeLines(sprintf("{\"schema_version\": 1, \"pass\": %s, \"score\": %s, \"summary\": %s}",
                     p, s, json_str(substr(summary, 1, 900))), file.path(OUT, "verdict.json"))
  quit(save = "no", status = 0)
}
tail_of <- function(path, n = 8) if (file.exists(path)) paste(utils::tail(readLines(path, warn = FALSE), n), collapse = " | ") else ""

if (!file.exists(file.path(SUBMISSION, "run.R"))) verdict(FALSE, "run.R not found in the submission")
if (file.exists(file.path(WORK, "install_failed.txt")))
  verdict(FALSE, substr(paste(readLines(file.path(WORK, "install_failed.txt"), n = 1, warn = FALSE), collapse = " "), 1, 600))
OUTPUTS <- c("table1.csv", "table2.csv")

# The directory of a run in /work, or a rejection if it did not finish or did not write the tables.
run_result <- function(name, label) {
  rc_file <- file.path(WORK, paste0(name, ".rc"))
  rc <- suppressWarnings(as.integer(if (file.exists(rc_file)) readLines(rc_file, n = 1, warn = FALSE) else NA))
  if (is.na(rc)) verdict(FALSE, sprintf("run.R did not finish %s", label))
  if (rc == 124L) verdict(FALSE, sprintf("run.R exceeded its time limit %s", label))
  if (rc != 0L) verdict(FALSE, sprintf("run.R failed %s(exit %s): %s", label, rc, tail_of(file.path(WORK, paste0(name, ".log")))))
  dir <- file.path(WORK, name)
  for (f in OUTPUTS) if (!file.exists(file.path(dir, f))) verdict(FALSE, sprintf("run.R did not write %s %s", f, label))
  dir
}

# Tables are written with write.table(col.names = FALSE, row.names = FALSE): a header row, then data rows.
read_tab <- function(path) {
  t <- as.matrix(utils::read.csv(path, header = FALSE, colClasses = "character", check.names = FALSE))
  list(head = t[1, ], body = t[-1, , drop = FALSE])
}
num <- function(x) suppressWarnings(as.numeric(gsub("[()]", "", x)))

ref1 <- read_tab(file.path(PROBLEM, "reference", "table1.csv"))
ref2 <- read_tab(file.path(PROBLEM, "reference", "table2.csv"))
w1 <- run_result("w1", "")
got1 <- tryCatch(read_tab(file.path(w1, "table1.csv")), error = function(e) NULL)
got2 <- tryCatch(read_tab(file.path(w1, "table2.csv")), error = function(e) NULL)
if (is.null(got1) || !identical(dim(got1$body), dim(ref1$body))) verdict(FALSE, "table1.csv does not have the original layout (header + 3 rows, 12 columns)")
if (is.null(got2) || !identical(dim(got2$body), dim(ref2$body))) verdict(FALSE, "table2.csv does not have the original layout (header + 3 rows, 7 columns)")
if (!identical(got1$body[, 1], ref1$body[, 1]) || !identical(got2$body[, 1], ref2$body[, 1]))
  verdict(FALSE, "row labels differ from the original tables")

problems <- character(0)
check <- function(label, got, ref, ok) if (!isTRUE(ok)) problems <<- c(problems, sprintf("%s: %s vs original %s", label, got, ref))
# table1 columns: 1 label, 2 n, 3 Median, 4 sigma, 5 X_max, 6 x_min, 7 (se x_min), 8 alpha, 9 (se alpha), 10 n_tail, 11 (se n_tail), 12 p
for (i in seq_len(nrow(ref1$body))) {
  row <- ref1$body[i, 1]
  for (j in 2:12) {
    g <- num(got1$body[i, j]); r <- num(ref1$body[i, j])
    lab <- sprintf("table1 %s col %d", row, j)
    if (is.na(g)) { problems <- c(problems, sprintf("%s: not a number (%s)", lab, got1$body[i, j])); next }
    ok <- switch(as.character(j),
                 "2" = g == r, "10" = g == r,
                 "7" = , "9" = , "11" = abs(g - r) <= SE_REL_TOL * abs(r) + 1e-9,
                 "12" = abs(g - r) <= P_TOL + EPS,
                 abs(g - r) <= DET_TOL + EPS)
    check(lab, got1$body[i, j], ref1$body[i, j], ok)
  }
}
for (i in seq_len(nrow(ref2$body))) for (j in 2:7) {
  g <- num(got2$body[i, j]); r <- num(ref2$body[i, j])
  # columns: 1 label, 2-3 Outlays (statistic, p), 4-5 Domestic, 6-7 Defense
  tol <- if (ref2$body[i, 1] == "Log-normal" && j <= 5) LN_TOL else DET_TOL
  check(sprintf("table2 %s col %d", ref2$body[i, 1], j), got2$body[i, j], ref2$body[i, j], !is.na(g) && abs(g - r) <= tol + EPS)
}
if (length(problems) > 0)
  verdict(FALSE, sprintf("%d values differ beyond tolerance; first: %s", length(problems), paste(utils::head(problems, 3), collapse = "; ")))

# Perturbation run: the last 5 years were dropped by the prepare stage. n, median, sigma and
# x_max must follow the data.
w2 <- run_result("w2", "on perturbed data ")
b <- utils::head(utils::read.csv(file.path(DATA, "budget.csv")), -5)
p1 <- tryCatch(read_tab(file.path(w2, "table1.csv")), error = function(e) NULL)
if (is.null(p1)) verdict(FALSE, "on perturbed data, table1.csv is unreadable")
for (k in seq_along(c("outlays", "realdom", "realdef"))) {
  d <- abs(diff(log(b[[c("outlays", "realdom", "realdef")[k]]]))) + 1
  d <- d[!is.na(d)]
  expect <- c(length(d), round(median(d), 3), round(sd(d), 3), round(max(d), 3))
  got <- num(p1$body[k, 2:5])
  if (any(is.na(got)) || abs(got[1] - expect[1]) > 0.5 || any(abs(got[2:4] - expect[2:4]) > DET_TOL + EPS))
    verdict(FALSE, sprintf("on perturbed data (last 5 years removed), %s descriptive statistics do not follow the data: got %s, expected %s",
                           p1$body[k, 1], paste(got, collapse = "/"), paste(expect, collapse = "/")))
}

verdict(TRUE, "table1.csv and table2.csv match the original (deterministic values to 3 decimals; the unstable log-normal comparisons and the bootstrap values within tolerance); results follow perturbed data")
