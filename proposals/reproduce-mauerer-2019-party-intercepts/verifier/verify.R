# Verifier for reproduce-mauerer-2019-party-intercepts (reproducible-computation).
#
# 1. Copies the deposited data and the submission into a writable work directory.
# 2. Installs the submission's vendored R packages offline (vendor/, order in vendor/ORDER).
# 3. Runs `Rscript run.R` there (time limit), which must write Table1.txt.
# 4. Compares Table1.txt with the authors' deposited Table1.txt: the same NA
#    pattern, every number within 1e-6 + 1e-4 * |reference|, and the footer
#    (N, logLik, AIC, BIC) within the same tolerance.

env <- function(name, default) { v <- Sys.getenv(name); if (nzchar(v)) v else default }
PROBLEM <- env("US_PROBLEM", "/problem")
SUBMISSION <- env("US_SUBMISSION", "/submission")
DATA <- env("US_DATA", "/data")
OUT <- env("US_OUT", "/out")
RUN_TIMEOUT <- 60 * 60
ABS_TOL <- 1e-6
REL_TOL <- 1e-4

json_str <- function(x) {
  x <- gsub("\\\\", "\\\\\\\\", x)
  x <- gsub("\"", "\\\\\"", x)
  x <- gsub("[\r\n\t]", " ", x)
  x <- gsub("[[:cntrl:]]", "", x)
  paste0("\"", x, "\"")
}
verdict <- function(pass, summary, score = NULL) {
  p <- if (is.na(pass)) "null" else if (pass) "true" else "false"
  s <- if (is.null(score)) "null" else format(score, digits = 15)
  writeLines(sprintf("{\"schema_version\": 1, \"pass\": %s, \"score\": %s, \"summary\": %s}",
                     p, s, json_str(substr(summary, 1, 900))), file.path(OUT, "verdict.json"))
  quit(save = "no", status = 0)
}
tail_of <- function(path, n = 8) {
  if (!file.exists(path)) return("")
  paste(utils::tail(readLines(path, warn = FALSE), n), collapse = " | ")
}

if (!file.exists(file.path(SUBMISSION, "run.R"))) verdict(FALSE, "run.R not found in the submission")

work <- file.path(tempdir(), "work")
lib <- file.path(tempdir(), "rlib")
dir.create(work); dir.create(lib)
file.copy(list.files(DATA, full.names = TRUE), work, recursive = TRUE)
sub_files <- setdiff(list.files(SUBMISSION, full.names = TRUE), file.path(SUBMISSION, "vendor"))
file.copy(sub_files, work, recursive = TRUE, overwrite = TRUE)
unlink(file.path(work, "Table1.txt"))  # never accept a pre-written result

vendor <- file.path(SUBMISSION, "vendor")
if (dir.exists(vendor)) {
  order_file <- file.path(vendor, "ORDER")
  pkgs <- if (file.exists(order_file)) trimws(readLines(order_file, warn = FALSE)) else list.files(vendor, pattern = "\\.tar\\.gz$")
  pkgs <- pkgs[nzchar(pkgs)]
  for (p in pkgs) {
    log <- file.path(tempdir(), "install.log")
    rc <- system2(file.path(R.home("bin"), "R"), c("CMD", "INSTALL", "--no-docs", "--no-html", paste0("--library=", lib),
                  shQuote(file.path(vendor, p))), stdout = log, stderr = log, env = paste0("R_LIBS=", lib))
    if (rc != 0) verdict(FALSE, sprintf("vendored package %s failed to install offline: %s", p, tail_of(log)))
  }
}

run_log <- file.path(tempdir(), "run.log")
owd <- setwd(work)
rc <- system2(file.path(R.home("bin"), "Rscript"), "run.R", stdout = run_log, stderr = run_log,
              env = paste0("R_LIBS=", lib), timeout = RUN_TIMEOUT)
setwd(owd)
if (rc != 0) verdict(FALSE, sprintf("run.R failed (exit %s): %s", rc, tail_of(run_log)))
produced <- file.path(work, "Table1.txt")
if (!file.exists(produced)) verdict(FALSE, "run.R did not write Table1.txt")

read_table1 <- function(path) {
  lines <- readLines(path, warn = FALSE)
  m <- as.matrix(utils::read.table(text = lines[1:6], header = TRUE, check.names = FALSE))
  footer <- as.numeric(regmatches(lines[7], gregexpr("-?[0-9]+(\\.[0-9]+)?([eE][-+]?[0-9]+)?", lines[7]))[[1]])
  footer <- footer[!footer %in% c(4)]  # drop the "4" in "logLik (df=4)"
  list(m = m, footer = footer)
}
ref <- tryCatch(read_table1(file.path(PROBLEM, "reference", "Table1.txt")), error = function(e) NULL)
if (is.null(ref)) stop("reference table unreadable")  # a verifier fault, not a rejection
got <- tryCatch(read_table1(produced), error = function(e) NULL)
if (is.null(got)) verdict(FALSE, "Table1.txt is not in the original format (5 rows, 12 columns, footer line)")
if (!identical(dim(got$m), dim(ref$m))) verdict(FALSE, sprintf("Table1 has dimensions %s, expected %s",
                                                    paste(dim(got$m), collapse = "x"), paste(dim(ref$m), collapse = "x")))
if (!identical(is.na(got$m), is.na(ref$m))) verdict(FALSE, "Table1 has missing values in different cells than the original")

close_enough <- function(a, b) abs(a - b) <= ABS_TOL + REL_TOL * abs(b)
cells <- !is.na(ref$m)
bad <- which(cells & !close_enough(got$m, ref$m), arr.ind = TRUE)
if (length(ref$footer) != length(got$footer)) verdict(FALSE, "the footer line (N, logLik, AIC, BIC) does not match the original format")
bad_footer <- which(!close_enough(got$footer, ref$footer))
worst <- max(abs(got$m[cells] - ref$m[cells]) / pmax(abs(ref$m[cells]), 1e-12))
if (nrow(bad) > 0 || length(bad_footer) > 0) {
  first <- if (nrow(bad) > 0) sprintf("cell [%s, %s]: %.10g vs original %.10g", rownames(ref$m)[bad[1, 1]],
                                      colnames(ref$m)[bad[1, 2]], got$m[bad], ref$m[bad])[1]
           else sprintf("footer value %d: %.10g vs original %.10g", bad_footer[1], got$footer[bad_footer[1]], ref$footer[bad_footer[1]])
  verdict(FALSE, sprintf("%d table cells and %d footer values differ beyond tolerance; first: %s", nrow(bad), length(bad_footer), first), worst)
}

# Second run on perturbed data: the last 5 respondents are removed. A genuine
# analysis must follow the data (N = 710, sample vote shares recomputed here,
# estimates that move); a script that only prints the original numbers will not.
work2 <- file.path(tempdir(), "work2")
dir.create(work2)
file.copy(list.files(DATA, full.names = TRUE), work2, recursive = TRUE)
file.copy(sub_files, work2, recursive = TRUE, overwrite = TRUE)
unlink(file.path(work2, "Table1.txt"))
e <- new.env()
load(file.path(DATA, "Election_Data.RData"), envir = e)
ed <- e$Election_Data
drop_ids <- utils::tail(unique(ed$id), 5)
Election_Data <- ed[!ed$id %in% drop_ids, ]
save(Election_Data, file = file.path(work2, "Election_Data.RData"))
owd <- setwd(work2)
rc <- system2(file.path(R.home("bin"), "Rscript"), "run.R", stdout = run_log, stderr = run_log,
              env = paste0("R_LIBS=", lib), timeout = RUN_TIMEOUT)
setwd(owd)
if (rc != 0) verdict(FALSE, sprintf("run.R failed on perturbed data (exit %s): %s", rc, tail_of(run_log)))
got2 <- tryCatch(read_table1(file.path(work2, "Table1.txt")), error = function(e) NULL)
if (is.null(got2)) verdict(FALSE, "on perturbed data, run.R did not write a readable Table1.txt")
n2 <- length(unique(Election_Data$id))
if (abs(got2$footer[1] - n2) > 0.5) verdict(FALSE, sprintf("on perturbed data N should be %d, Table1 reports %s", n2, got2$footer[1]))
voters <- Election_Data[Election_Data$chosen == 1, ]
share <- table(factor(voters$party, levels = c("CDU", "SPD", "FDP", "Greens", "Left"))) / n2
if (any(abs(got2$m[, "Sample Vote Share"] - as.numeric(share)) > 1e-9))
  verdict(FALSE, "on perturbed data, the sample vote shares do not follow the data")
if (max(abs(got2$m[cells] - ref$m[cells])) < 1e-8)
  verdict(FALSE, "on perturbed data the estimates did not change: the table does not appear to be computed from the data")

verdict(TRUE, sprintf("all %d table values and the footer match the original within 1e-6 + 1e-4 relative (largest relative difference %.2g); results follow perturbed data",
                      sum(cells), worst), worst)
