# Prepare stage (trusted, no submitted code): builds the perturbed data for the second run.
# The last 5 years are removed from the deposited budget series.
env <- function(name, default) { v <- Sys.getenv(name); if (nzchar(v)) v else default }
DATA <- env("US_DATA", "/data")
PREP <- env("US_PREP", "/prep")

b <- utils::read.csv(file.path(DATA, "budget.csv"))
dir.create(file.path(PREP, "perturbed"))
utils::write.csv(utils::head(b, -5), file.path(PREP, "perturbed", "budget.csv"), row.names = FALSE)
