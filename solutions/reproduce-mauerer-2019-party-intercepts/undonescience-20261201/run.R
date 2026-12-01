#*****************************************************************************************
#* 2019-10-05
#* Ingrid Mauerer
#* The Neglected Role and Variability of Party Intercepts in the Spatial Valence Approach 
#* Political Analysis
#******************************************************************************************

#******************************************************************************************
# This file contains the commands to run the models and create Figure 1 in R 
# R version 3.5.1 
# Platform: x86_64-w64-mingw32/x64 (64-bit)
#******************************************************************************************


#*************
## Packages
#*************
library(mlogit)
# [Undone Science] mlogit >= 1.1 names alternative-specific intercepts "(Intercept):SPD"
# instead of "SPD:(intercept)" as in the mlogit version the author used, so every
# coef(...)["SPD:(intercept)"] below returned NA. Restore the old names on the fitted
# models; nothing else in the estimation changes.
mlogit_current <- mlogit
mlogit <- function(...) {
  m <- mlogit_current(...)
  old_name <- function(x) sub("^\\(Intercept\\):(.*)$", "\\1:(intercept)", x)
  names(m$coefficients) <- old_name(names(m$coefficients))
  dimnames(m$hessian) <- lapply(dimnames(m$hessian), old_name)
  m
}
# library(ggplot2)  # [Undone Science] only needed for Figure 1, which is not reproduced here

#*************************
## Set working directory
#*************************
# setwd("...")  # [Undone Science] placeholder path; the script runs in the working directory

#*************
# Load Data
#************
load("Election_Data.RData")

#*****************************************
#*** I.   Intercept-only models (Table 1)
#*****************************************
  
#*-------------------------------
#* CDU reference party (C)
#*-------------------------------
InterceptC<-mlogit(chosen ~ 0 | 1| 0, data=Election_Data, shape="long", alt.var="party", reflevel = "CDU")
summary(InterceptC)

# Calculation of vote shares (last column in Table 1): 

# CDU:
predictC<- 1/(1+sum(exp(coef(InterceptC))))
predictC

# SPD:
predictS<-exp(coef(InterceptC)["SPD:(intercept)"])/(1+sum(exp(coef(InterceptC))))
predictS

# FDP:
predictF<-exp(coef(InterceptC)["FDP:(intercept)"])/(1+sum(exp(coef(InterceptC))))
predictF

# Greens:
predictG<-exp(coef(InterceptC)["Greens:(intercept)"])/(1+sum(exp(coef(InterceptC))))
predictG

# Left:
predictL<-exp(coef(InterceptC)["Left:(intercept)"])/(1+sum(exp(coef(InterceptC))))
predictL

#*-------------------------------
#* SPD reference party (S)
#*-------------------------------
InterceptS<-mlogit(chosen ~ 0 | 1| 0, data=Election_Data, shape="long", alt.var="party", reflevel = "SPD")
summary(InterceptS)

#*-------------------------------
#* FDP reference party (F)
#*------------------------------- 
InterceptF<-mlogit(chosen ~ 0 | 1| 0, data=Election_Data, shape="long", alt.var="party", reflevel = "FDP")
summary(InterceptF)

#*-------------------------------
#* Greens reference party (G)
#*------------------------------- 
InterceptG<-mlogit(chosen ~ 0 | 1| 0, data=Election_Data, shape="long", alt.var="party", reflevel = "Greens")
summary(InterceptG) 

#*-------------------------------
#* Left reference party (L)
#*-------------------------------
InterceptL<-mlogit(chosen ~ 0 | 1| 0, data=Election_Data, shape="long", alt.var="party", reflevel = "Left")
summary(InterceptL) 


#*************************
#* Table 1
#*************************

InterceptCSE<-sqrt(diag(solve(-InterceptC$hessian)))
InterceptSSE<-sqrt(diag(solve(-InterceptS$hessian)))
InterceptFSE<-sqrt(diag(solve(-InterceptF$hessian)))
InterceptGSE<-sqrt(diag(solve(-InterceptG$hessian)))
InterceptLSE<-sqrt(diag(solve(-InterceptL$hessian)))

Table1<-matrix(NA,5,12)
colnames(Table1)<-c("Sample Vote Share", "CDU:(intercept)", "CDU:SE", "SPD:(intercept)", "SPD:SE", "FDP:(intercept)", "FDP:SE",
                    "Greens:(intercept)", "Greens:SE", "Left:(intercept)", "Left:SE", "Estimated Vote Share") 
rownames(Table1)<-c("CDU:(intercept)", "SPD:(intercept)", "FDP:(intercept)", "Greens:(intercept)", "Left:(intercept)") 



Table1["CDU:(intercept)","Sample Vote Share"]<-table(Election_Data$vote)["CDU"]/nrow(Election_Data)
Table1["SPD:(intercept)","Sample Vote Share"]<-table(Election_Data$vote)["SPD"]/nrow(Election_Data)
Table1["FDP:(intercept)","Sample Vote Share"]<-table(Election_Data$vote)["FDP"]/nrow(Election_Data)
Table1["Greens:(intercept)","Sample Vote Share"]<-table(Election_Data$vote)["Greens"]/nrow(Election_Data)
Table1["Left:(intercept)","Sample Vote Share"]<-table(Election_Data$vote)["Left"]/nrow(Election_Data)

Table1["SPD:(intercept)","CDU:(intercept)" ]<-coef(InterceptC)["SPD:(intercept)"]
Table1["FDP:(intercept)","CDU:(intercept)" ]<-coef(InterceptC)["FDP:(intercept)"]
Table1["Greens:(intercept)","CDU:(intercept)" ]<-coef(InterceptC)["Greens:(intercept)"]
Table1["Left:(intercept)","CDU:(intercept)" ]<-coef(InterceptC)["Left:(intercept)"]

Table1["SPD:(intercept)","CDU:SE" ]<-InterceptCSE["SPD:(intercept)"]
Table1["FDP:(intercept)","CDU:SE" ]<-InterceptCSE["FDP:(intercept)"]
Table1["Greens:(intercept)","CDU:SE" ]<-InterceptCSE["Greens:(intercept)"]
Table1["Left:(intercept)","CDU:SE" ]<-InterceptCSE["Left:(intercept)"]

Table1["CDU:(intercept)","SPD:(intercept)" ]<-coef(InterceptS)["CDU:(intercept)"]
Table1["FDP:(intercept)","SPD:(intercept)" ]<-coef(InterceptS)["FDP:(intercept)"]
Table1["Greens:(intercept)","SPD:(intercept)" ]<-coef(InterceptS)["Greens:(intercept)"]
Table1["Left:(intercept)","SPD:(intercept)" ]<-coef(InterceptS)["Left:(intercept)"]

Table1["CDU:(intercept)","SPD:SE" ]<-InterceptSSE["CDU:(intercept)"]
Table1["FDP:(intercept)","SPD:SE" ]<-InterceptSSE["FDP:(intercept)"]
Table1["Greens:(intercept)","SPD:SE" ]<-InterceptSSE["Greens:(intercept)"]
Table1["Left:(intercept)","SPD:SE" ]<-InterceptSSE["Left:(intercept)"]

Table1["CDU:(intercept)","FDP:(intercept)" ]<-coef(InterceptF)["CDU:(intercept)"]
Table1["SPD:(intercept)","FDP:(intercept)" ]<-coef(InterceptF)["SPD:(intercept)"]
Table1["Greens:(intercept)","FDP:(intercept)" ]<-coef(InterceptF)["Greens:(intercept)"]
Table1["Left:(intercept)","FDP:(intercept)" ]<-coef(InterceptF)["Left:(intercept)"]

Table1["CDU:(intercept)","FDP:SE" ]<-InterceptFSE["CDU:(intercept)"]
Table1["SPD:(intercept)","FDP:SE" ]<-InterceptFSE["SPD:(intercept)"]
Table1["Greens:(intercept)","FDP:SE" ]<-InterceptFSE["Greens:(intercept)"]
Table1["Left:(intercept)","FDP:SE" ]<-InterceptFSE["Left:(intercept)"]

Table1["CDU:(intercept)","Greens:(intercept)" ]<-coef(InterceptG)["CDU:(intercept)"]
Table1["SPD:(intercept)","Greens:(intercept)" ]<-coef(InterceptG)["SPD:(intercept)"]
Table1["FDP:(intercept)","Greens:(intercept)" ]<-coef(InterceptG)["FDP:(intercept)"]
Table1["Left:(intercept)","Greens:(intercept)" ]<-coef(InterceptG)["Left:(intercept)"]

Table1["CDU:(intercept)","Greens:SE" ]<-InterceptGSE["CDU:(intercept)"]
Table1["SPD:(intercept)","Greens:SE" ]<-InterceptGSE["SPD:(intercept)"]
Table1["FDP:(intercept)","Greens:SE" ]<-InterceptGSE["FDP:(intercept)"]
Table1["Left:(intercept)","Greens:SE" ]<-InterceptGSE["Left:(intercept)"]

Table1["CDU:(intercept)","Left:(intercept)" ]<-coef(InterceptL)["CDU:(intercept)"]
Table1["SPD:(intercept)","Left:(intercept)" ]<-coef(InterceptL)["SPD:(intercept)"]
Table1["FDP:(intercept)","Left:(intercept)" ]<-coef(InterceptL)["FDP:(intercept)"]
Table1["Greens:(intercept)","Left:(intercept)" ]<-coef(InterceptL)["Greens:(intercept)"]

Table1["CDU:(intercept)","Left:SE" ]<-InterceptLSE["CDU:(intercept)"]
Table1["SPD:(intercept)","Left:SE" ]<-InterceptLSE["SPD:(intercept)"]
Table1["FDP:(intercept)","Left:SE" ]<-InterceptLSE["FDP:(intercept)"]
Table1["Greens:(intercept)","Left:SE" ]<-InterceptLSE["Greens:(intercept)"]

Table1["CDU:(intercept)","Estimated Vote Share"]<-predictC
Table1["SPD:(intercept)","Estimated Vote Share" ]<-predictS
Table1["FDP:(intercept)","Estimated Vote Share" ]<-predictF
Table1["Greens:(intercept)","Estimated Vote Share" ]<-predictG
Table1["Left:(intercept)","Estimated Vote Share" ]<-predictL



# Calculation of BIC: 
-2*(-928.4286) + log(715)*4   # = 1883.146
AIC(InterceptC, k = log(715)) # = 1883.146

con <- file("Table1.txt", open="wt")
write.table(Table1, con)
writeLines(paste("N:", nrow(Election_Data)/5,InterceptC$df,  "logLik (df=4):", InterceptC$'logLik', "AIC:", AIC(InterceptC), "BIC:",AIC(InterceptC, k = log(715))), con)
close(con)

Table1
