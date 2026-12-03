# Prepare stage (trusted, no submitted code): builds the perturbed data for the second run.
# The last 5 respondents are removed from the deposited data.
env <- function(name, default) { v <- Sys.getenv(name); if (nzchar(v)) v else default }
DATA <- env("US_DATA", "/data")
PREP <- env("US_PREP", "/prep")

e <- new.env()
load(file.path(DATA, "Election_Data.RData"), envir = e)
ed <- e$Election_Data
drop_ids <- utils::tail(unique(ed$id), 5)
Election_Data <- ed[!ed$id %in% drop_ids, ]
dir.create(file.path(PREP, "perturbed"))
save(Election_Data, file = file.path(PREP, "perturbed", "Election_Data.RData"))
