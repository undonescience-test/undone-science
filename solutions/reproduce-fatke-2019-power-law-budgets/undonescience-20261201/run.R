# R (3.5.1) code to replicate
# How to assess power law behavior using stochastic process methods: A note of caution
# matthias.fatke@uni-konstanz.de
# 15.05.2019

# Please note:
# The code is adapted from vignettes of the poweRlaw package by Gillespie (2015) 
# available at https://rdrr.io/cran/poweRlaw/
# and from the replication material by Breunig and Jones (2011)
# available at https://www.polver.uni-konstanz.de/breunig/team/breunig/
# Credit belongs to them.

##################################################################################################


# loading packages
library(poweRlaw)
library(magrittr)  # [Undone Science] the main part only uses %>% from the tidyverse
library(MASS)

set.seed(42)

# loading data
  ## Available from Christian Breunig's website at
  ## https://www.polver.uni-konstanz.de/typo3temp/secure_downloads/75510/0/42923788b4733eabb6e2e9024ad610c1542fb94c/Replication-ES2011.zip
dat_budget<-read.csv("budget.csv", na.strings = "NA", header=TRUE)

# Please note:
# To obtain the results in the paper using a version of R later than 3.6 it is necessary to revert to
# the old version of the sample function. Running an analysis for your own purpose, I strongly recommend
# using the most current version of R (and the sample function).
RNGkind(sample.kind="Rounding")

# creating power law objects for outlays, domestic, defense
pl_out <- c(NA,abs(diff(log(dat_budget$outlays)))+1) %>% na.omit()%>% conpl$new()
  (pl_out$setXmin(estimate_xmin(pl_out)))
  (pl_out$setPars(estimate_pars(pl_out)))

pl_dom <- c(NA,abs(diff(log(dat_budget$realdom)))+1) %>% na.omit()%>% conpl$new()
  (pl_dom$setXmin(estimate_xmin(pl_dom)))
  (pl_dom$setPars(estimate_pars(pl_dom)))

pl_def <- c(NA,abs(diff(log(dat_budget$realdef)))+1) %>% na.omit()%>% conpl$new()
  (pl_def$setXmin(estimate_xmin(pl_def)))
  (pl_def$setPars(estimate_pars(pl_def)))

# estimating uncertainty of power law parameters via bootstrap
bs_out   = bootstrap(pl_out, no_of_sims=1000, threads=7)
bs_p_out = bootstrap_p(pl_out, no_of_sims=1000, threads=7)

bs_dom   = bootstrap(pl_dom, no_of_sims=1000, threads=7)
bs_p_dom = bootstrap_p(pl_dom, no_of_sims=1000, threads=7)

bs_def   = bootstrap(pl_def, no_of_sims=1000, threads=7)
bs_p_def = bootstrap_p(pl_def, no_of_sims=1000, threads=7)

# Table 1: Statistics and parameter estimates for budget changes
tab1 = cbind(c("", "Outlays", "Domestic", "Defense"),
             c("n",      length(pl_out$dat), length(pl_dom$dat), length(pl_def$dat)),
             c("Median", round(median(pl_out$dat), 3), round(median(pl_dom$dat), 3), round(median(pl_def$dat), 3)),
             c("_sigma", round(sd(pl_out$dat), 3),     round(sd(pl_dom$dat), 3),     round(sd(pl_def$dat), 3)),
             c("X_max",  round(max(pl_out$dat), 3),    round(max(pl_dom$dat), 3),    round(max(pl_def$dat), 3)),
             c("x_min",  round(pl_out$getXmin(), 3),   round(pl_dom$getXmin(), 3),   round(pl_def$getXmin(), 3)),
             c("", paste0("(",round(sd(bs_out$bootstraps[,2]), 3),")"), paste0("(",round(sd(bs_dom$bootstraps[,2]), 3),")"), paste0("(",round(sd(bs_def$bootstraps[,2]), 3),")")),
             c("_alpha",  round(pl_out$getPars(), 3),   round(pl_dom$getPars(), 3),   round(pl_def$getPars(), 3)),
             c("", paste0("(",round(sd(bs_out$bootstraps[,3]), 3),")"), paste0("(",round(sd(bs_dom$bootstraps[,3]), 3),")"), paste0("(",round(sd(bs_def$bootstraps[,3]), 3),")")),
             c("n_tail",  round(get_ntail(pl_out), 3),   round(get_ntail(pl_dom), 3),   round(get_ntail(pl_def), 3)),
             c("", paste0("(",round(sd(bs_out$bootstraps[,4]), 0),")"), paste0("(",round(sd(bs_dom$bootstraps[,4]), 0),")"), paste0("(",round(sd(bs_def$bootstraps[,4]), 0),")")),
             c("_p",  round(bs_p_out$p, 3),   round(bs_p_dom$p, 3),   round(bs_p_def$p, 3)) ); tab1
write.table(tab1, "table1.csv", sep = ",", col.names=FALSE, row.names = FALSE)

# comparing to alternative heavy-tailed distributions

  ## Exponential 
ep_out = c(NA,abs(diff(log(dat_budget$outlays)))+1) %>% na.omit() %>% conexp$new()
  (ep_out$setXmin(pl_out$getXmin()))
  (ep_out$setPars(estimate_pars(ep_out)))

ep_dom = c(NA,abs(diff(log(dat_budget$realdom)))+1) %>% na.omit() %>% conexp$new()
  (ep_dom$setXmin(pl_dom$getXmin()))
  (ep_dom$setPars(estimate_pars(ep_dom)))

ep_def = c(NA,abs(diff(log(dat_budget$realdef)))+1) %>% na.omit() %>% conexp$new()
  (ep_def$setXmin(pl_def$getXmin()))
  (ep_def$setPars(estimate_pars(ep_def)))

  ## Log normal
ln_out = c(NA,abs(diff(log(dat_budget$outlays)))+1) %>% na.omit() %>% conlnorm$new()
  (ln_out$setXmin(pl_out$getXmin()))
  (ln_out$setPars(estimate_pars(ln_out)))

ln_dom = c(NA,abs(diff(log(dat_budget$realdom)))+1) %>% na.omit() %>% conlnorm$new()
  (ln_dom$setXmin(pl_dom$getXmin()))
  (ln_dom$setPars(estimate_pars(ln_dom)))

ln_def = c(NA,abs(diff(log(dat_budget$realdef)))+1) %>% na.omit() %>% conlnorm$new()
  (ln_def$setXmin(pl_def$getXmin()))
  (ln_def$setPars(estimate_pars(ln_def)))

  ## Weibull 
we_out = c(NA,abs(diff(log(dat_budget$outlays)))+1) %>% na.omit() %>% conweibull$new()
  (we_out$setXmin(pl_out$getXmin()))
  (we_out$setPars(estimate_pars(we_out)))

we_dom = c(NA,abs(diff(log(dat_budget$realdom)))+1) %>% na.omit() %>% conweibull$new()
  (we_dom$setXmin(pl_dom$getXmin()))
  (we_dom$setPars(estimate_pars(we_dom)))

we_def = c(NA,abs(diff(log(dat_budget$realdef)))+1) %>% na.omit() %>% conweibull$new()
  (we_def$setXmin(pl_def$getXmin()))
  (we_def$setPars(estimate_pars(we_def)))


# Figure 1: CDFs of budget changes and corresponding fits
pdf("figure1.pdf", width=12, height=3.3)
par(mai=c(.5 , .75 , .5 , .25 ), mgp = c(2.5, .75 ,0), mfrow=c(1,3))

  ## (a) Outlays
plot(pl_out, ylab="CDF", xlab="", main="")
  lines(pl_out, col="#e41a1c", lwd=2)
  lines(ep_out, col="#377eb8", lwd=2, lty=2)
  lines(ln_out, col="#4daf4a", lwd=2, lty=3)
  lines(we_out, col="#984ea3", lwd=2, lty=4)
  legend("topright", 1, c("Power law", "Exponential","Log normal", "Weibull"),
         lty=c(1, 2, 3, 4), lwd=2, col=c("#e41a1c", "#377eb8", "#4daf4a", "#984ea3"), bty="n") 

  ## (b) Domestic
plot(pl_dom, ylab="CDF", xlab="", main="")
  lines(pl_dom, col="#e41a1c", lwd=2)
  lines(ep_dom, col="#377eb8", lwd=2, lty=2)
  lines(ln_dom, col="#4daf4a", lwd=2, lty=3)
  lines(we_dom, col="#984ea3", lwd=2, lty=4)
  legend("topright", 1, c("Power law", "Exponential","Log normal", "Weibull"),
         lty=c(1, 2, 3, 4), lwd=2, col=c("#e41a1c", "#377eb8", "#4daf4a", "#984ea3"), bty="n")

  ## (c) Defense
plot(pl_def, ylab="CDF", xlab="", main="")
  lines(pl_def, col="#e41a1c", lwd=2)
  lines(ep_def, col="#377eb8", lwd=2, lty=2)
  lines(ln_def, col="#4daf4a", lwd=2, lty=3)
  lines(we_def, col="#984ea3", lwd=2, lty=4)
  legend("topright", 1, c("Power law", "Exponential","Log normal", "Weibull"),
         lty=c(1, 2, 3, 4), lwd=2, col=c("#e41a1c", "#377eb8", "#4daf4a", "#984ea3"), bty="n") 
dev.off()

# Table 2:	Log-likelihood ratios and p values for budget change data compared to power law fits
tab2 = cbind(c("", "Exponential", "Log-normal", "Weibull"),
             c("Outlays", round(compare_distributions(pl_out, ep_out)$test_statistic,3),
               round(compare_distributions(pl_out, ln_out)$test_statistic,3),
               round(compare_distributions(pl_out, we_out)$test_statistic,3)),
             c("", paste0("(",round(compare_distributions(pl_out, ep_out)$p_two_sided,3),")"),
               paste0("(",round(compare_distributions(pl_out, ln_out)$p_two_sided,3),")"),
               paste0("(",round(compare_distributions(pl_out, we_out)$p_two_sided,3),")")),
             c("Domestic",  round(compare_distributions(pl_dom, ep_dom)$test_statistic,3),
               round(compare_distributions(pl_dom, ln_dom)$test_statistic,3),
               round(compare_distributions(pl_dom, we_dom)$test_statistic,3)),
             c("", paste0("(",round(compare_distributions(pl_dom, ep_dom)$p_two_sided,3),")"),
               paste0("(",round(compare_distributions(pl_dom, ln_dom)$p_two_sided,3),")"),
               paste0("(",round(compare_distributions(pl_dom, we_dom)$p_two_sided,3),")")),
             c("Defense",  round(compare_distributions(pl_def, ep_def)$test_statistic,3),
               round(compare_distributions(pl_def, ln_def)$test_statistic,3),
               round(compare_distributions(pl_def, we_def)$test_statistic,3)),
             c("", paste0("(",round(compare_distributions(pl_def, ep_def)$p_two_sided,3),")"),
               paste0("(",round(compare_distributions(pl_def, ln_def)$p_two_sided,3),")"),
               paste0("(",round(compare_distributions(pl_def, we_def)$p_two_sided,3),")")) ); tab2
write.table(tab2, "table2.csv", sep = ",", col.names=FALSE, row.names = FALSE)
