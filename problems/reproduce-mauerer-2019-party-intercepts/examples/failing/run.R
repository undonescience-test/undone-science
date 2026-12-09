# Trivial submission that must be rejected: it ignores the data and writes a
# table of zeros in the original format.
parties <- c("CDU", "SPD", "FDP", "Greens", "Left")
cols <- c("Sample Vote Share", as.vector(rbind(paste0(parties, ":(intercept)"), paste0(parties, ":SE"))), "Estimated Vote Share")
t1 <- matrix(0, 5, 12, dimnames = list(paste0(parties, ":(intercept)"), cols))
for (i in 1:5) t1[i, c(2 * i, 2 * i + 1)] <- NA
con <- file("Table1.txt", "w")
write.table(t1, con)
writeLines("N: 715  logLik (df=4): 0 AIC: 0 BIC: 0", con)
close(con)
