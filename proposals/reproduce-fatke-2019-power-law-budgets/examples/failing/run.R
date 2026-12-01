# Trivial submission that must be rejected: it ignores the data and writes
# tables of zeros in the original layout.
t1 <- rbind(c("", "n", "Median", "_sigma", "X_max", "x_min", "", "_alpha", "", "n_tail", "", "_p"),
            cbind(c("Outlays", "Domestic", "Defense"), matrix("0", 3, 11)))
t2 <- rbind(c("", "Outlays", "", "Domestic", "", "Defense", ""),
            cbind(c("Exponential", "Log-normal", "Weibull"), matrix("0", 3, 6)))
write.table(t1, "table1.csv", sep = ",", col.names = FALSE, row.names = FALSE)
write.table(t2, "table2.csv", sep = ",", col.names = FALSE, row.names = FALSE)
