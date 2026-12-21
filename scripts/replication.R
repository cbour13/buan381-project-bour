# Reproduce the results shown in index.html.
#
# Regression: predict a puzzle's rating.
# Classification: predict whether White wins a game.

library(readr)
library(dplyr)
library(jsonlite)

SEED <- 381  # default seed; change it to rerun every random step with another seed
