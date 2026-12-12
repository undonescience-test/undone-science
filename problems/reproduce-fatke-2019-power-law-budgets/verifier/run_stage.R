# Run stage (untrusted). Executes the submission twice, on the deposited data and on the
# perturbed data from the prepare stage, and leaves what it produced in /work.
# It cannot write a verdict: the judge (verify.R) reads /work as plain data.
#
#   work/install_failed.txt   set if a vendored package failed to install
#   work/w1/, work/w2/        the working directories of the two runs (table1.csv, table2.csv)
#   work/w1.rc, work/w1.log   exit code and output of each run (124 = time limit)

env <- function(name, default) { v <- Sys.getenv(name); if (nzchar(v)) v else default }
SUBMISSION <- env("US_SUBMISSION", "/submission")
DATA <- env("US_DATA", "/data")
PREP <- env("US_PREP", "/prep")
WORK <- env("US_WORK", "/work")
RUN_TIMEOUT <- 120 * 60

tail_of <- function(path, n = 8) {
  if (!file.exists(path)) return("")
  paste(utils::tail(readLines(path, warn = FALSE), n), collapse = " | ")
}

lib <- file.path(tempdir(), "rlib")
dir.create(lib)
vendor <- file.path(SUBMISSION, "vendor")
if (dir.exists(vendor)) {
  order_file <- file.path(vendor, "ORDER")
  pkgs <- if (file.exists(order_file)) trimws(readLines(order_file, warn = FALSE)) else list.files(vendor, pattern = "[.]tar[.]gz$")
  for (p in pkgs[nzchar(pkgs)]) {
    log <- file.path(tempdir(), "install.log")
    rc <- system2(file.path(R.home("bin"), "R"), c("CMD", "INSTALL", "--no-docs", "--no-html", paste0("--library=", lib),
                  shQuote(file.path(vendor, p))), stdout = log, stderr = log, env = paste0("R_LIBS=", lib))
    if (rc != 0) {
      writeLines(sprintf("vendored package %s failed to install offline: %s", p, tail_of(log)), file.path(WORK, "install_failed.txt"))
      quit(save = "no", status = 0)
    }
  }
}
sub_files <- setdiff(list.files(SUBMISSION, full.names = TRUE), vendor)

run_in <- function(name, perturbed) {
  dir <- file.path(WORK, name)
  dir.create(dir)
  file.copy(list.files(DATA, full.names = TRUE), dir, recursive = TRUE)
  if (perturbed) file.copy(list.files(file.path(PREP, "perturbed"), full.names = TRUE), dir, recursive = TRUE, overwrite = TRUE)
  file.copy(sub_files, dir, recursive = TRUE, overwrite = TRUE)
  unlink(file.path(dir, c("table1.csv", "table2.csv")))  # never accept pre-written results
  log <- file.path(WORK, paste0(name, ".log"))
  owd <- setwd(dir)
  rc <- system2(file.path(R.home("bin"), "Rscript"), "run.R", stdout = log, stderr = log,
                env = paste0("R_LIBS=", lib), timeout = RUN_TIMEOUT)
  setwd(owd)
  writeLines(as.character(rc), file.path(WORK, paste0(name, ".rc")))
}

if (file.exists(file.path(SUBMISSION, "run.R"))) {
  run_in("w1", FALSE)
  run_in("w2", TRUE)
}
