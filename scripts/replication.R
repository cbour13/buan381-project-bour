# Reproduce the results shown in index.html, outside the browser.
#
# Regression (Parts 1-4): predict White's average centipawn loss, white_acpl.
# Classification (Parts 5-8): predict whether White wins, white_win.
#
#   Rscript scripts/replication.R [partition.csv] [results.json] [--save r.json]
#
# The two files are optional and come from the buttons at the end of the page.
# - partition.csv: the training rows and folds. The script loads them, rebuilds the same
#   partition from the seed, and stops if the two differ. Without a path it looks for
#   data/check/partition.csv; without that file it uses the partition rebuilt from the seed.
# - results.json: every value on the page, to compare with this script's.
# The seed, training share and K come from these files, and are the page's defaults without them.
# --save writes this script's results in the format of results.json, so that
# "python3 scripts/replication.py r.json" compares Python with R.
# The data are data/clean/acpl.csv and data/clean/games.csv. Draws are counted in
# data/raw/games_raw_sample.csv, because white_win does not separate them from Black wins, and
# the worked example (Figure 1.4) is the first game of data/raw/acpl_raw_sample.csv.
#
# Every model is coded here by hand in base R. jsonlite is needed only for the .json files.
# Rows are numbered from 1 here and in the page's downloads.

args <- commandArgs(trailingOnly = TRUE)
file_arg <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
root <- if (length(file_arg)) dirname(dirname(normalizePath(file_arg[1]))) else "."

# ---------------------------------------------------------------- settings
settings <- list(regression = list(seed = 381, share = 70, k = 5),        # share in percent; k folds, or "n" for leave-one-out
                 classification = list(seed = 381, share = 70, k = 5))
knots <- 3; reg_k <- 15                    # the spline's interior knots and segment 4's k
cls_k <- 25; threshold <- 0.5              # M4's k; predict a White win when p >= threshold
tolerance <- 0.01                          # selection: within 1% of the best, prefer fewer parameters
tune_loo_k <- 10                           # folds for tuning when the benchmark uses leave-one-out
lambdas <- c(0, signif(10^((0:50) / 10 - 3), 12))                         # 0, then 0.001 to 100
knot_grid <- 0:5
reg_k_grid <- seq(1, 201, by = 2)
cls_k_grid <- reg_k_grid

save_at <- match("--save", args)
save_to <- if (is.na(save_at)) NULL else args[save_at + 1]
files <- if (is.na(save_at)) args else args[-c(save_at, save_at + 1)]
json_file <- grep("[.]json$", files, value = TRUE); csv_file <- grep("[.]csv$", files, value = TRUE)
page <- NULL
if (length(json_file)) {
  page <- jsonlite::fromJSON(json_file[1], simplifyVector = FALSE)
  for (task in names(page$settings)) {
    s <- page$settings[[task]]
    settings[[task]] <- list(seed = s$seed, share = round(100 * s$train_share), k = if (s$leave_one_out) "n" else s$k)
  }
  knots <- page$results$part3.benchmark$settings$interior_knots
  reg_k <- page$results$part3.benchmark$settings$knn_k
}
export <- NULL
if (!length(csv_file) && file.exists(file.path(root, "data/check/partition.csv"))) csv_file <- file.path(root, "data/check/partition.csv")
if (length(csv_file)) {
  export <- split(read.csv(csv_file[1]), ~task)
  for (task in names(export)) {
    e <- export[[task]]
    found <- list(seed = e$seed[1], share = round(100 * e$train_share[1]), k = if (e$k[1] == nrow(e)) "n" else e$k[1])
    if (!is.null(page) && !isTRUE(all.equal(found, settings[[task]]))) stop(csv_file[1], " was exported at other ", task, " settings than ", json_file[1], ". Give the partition.csv exported at the same settings.")
    settings[[task]] <- found
  }
}
mine <- list()                             # this script's results, under the page's own keys
say <- function(...) cat(sprintf(...), "\n", sep = "")

# ---------------------------------------------------------------- partition and folds
# The page's random numbers: mulberry32, a 32-bit generator. R has no unsigned 32-bit
# integers, so they are kept as doubles and combined in 16-bit halves.
two32 <- 4294967296
bits <- function(f, a, b) f(a %/% 65536, b %/% 65536) * 65536 + f(a %% 65536, b %% 65536)
xor32 <- function(a, b) bits(bitwXor, a, b)
or32 <- function(a, b) bits(bitwOr, a, b)
times32 <- function(a, b) ((((a %/% 65536) * b) %% 65536) * 65536 + (a %% 65536) * b) %% two32
mulberry32 <- function(seed) {
  a <- seed %% two32
  function() {
    a <<- (a + 1831565813) %% two32                                       # 0x6D2B79F5
    t <- times32(xor32(a, a %/% 2^15), or32(a, 1))
    t <- xor32((t + times32(xor32(t, t %/% 2^7), or32(t, 61))) %% two32, t)
    xor32(t, t %/% 2^14) / two32
  }
}
shuffle <- function(items, rng) {                                         # Fisher-Yates, from the last item down
  for (i in length(items):2) {
    j <- floor(rng() * i) + 1
    items[c(i, j)] <- items[c(j, i)]
  }
  items
}
# The first share of the shuffled rows train. The same stream then shuffles the training rows,
# which are dealt into folds like cards.
make_partition <- function(n, seed, share, k) {
  rng <- mulberry32(seed)
  order <- shuffle(1:n, rng)
  n_train <- floor(n * share / 100 + 0.5)
  train <- sort(order[1:n_train])
  dealt <- if (k == "n") train else shuffle(train, rng)
  count <- if (k == "n") n_train else k
  list(train = train, holdout = sort(order[(n_train + 1):n]), folds = lapply(1:count, function(f) sort(dealt[seq(f, n_train, by = count)])))
}
partitions <- function(n, task) {                                         # the benchmark's partition, and the one for tuning
  s <- settings[[task]]
  part <- make_partition(n, s$seed, s$share, s$k)
  if (!is.null(export)) {                                                 # the partition exported from the page
    e <- export[[task]]
    loaded <- list(train = sort(e$row), holdout = setdiff(1:n, e$row), folds = lapply(1:max(e$fold), function(f) sort(e$row[e$fold == f])))
    if (!isTRUE(all.equal(loaded, part))) stop(csv_file[1], ": the ", task, " rows or folds differ from the partition rebuilt from seed ", s$seed)
    part <- loaded
    say("Partition, %s: %d training rows in %d folds loaded from %s; they match the partition rebuilt from seed %.0f", task, length(part$train), length(part$folds), basename(csv_file[1]), s$seed)
  } else say("Partition, %s: rebuilt from seed %.0f (no partition.csv)", task, s$seed)
  list(part = part, tune = if (s$k == "n") make_partition(n, s$seed, s$share, tune_loo_k) else part)
}
estimation <- function(part, left) setdiff(part$train, left)              # fold rows left out: estimate on the others

# ---------------------------------------------------------------- shared tools
summarize <- function(x) list(n = length(x), mean = mean(x), median = median(x), sd = sd(x), min = min(x), max = max(x))
# Values in each bin: [a, b), with the last one closed. Values beyond the edges are left out.
bin_counts <- function(x, edges) tabulate(findInterval(x[x >= edges[1] & x <= tail(edges, 1)], edges, rightmost.closed = TRUE), length(edges) - 1)
# The mean of y at each value of x, and how many values hold fewer than 20 games (Figure 1.3, the clock inputs).
setting_averages <- function(x, y) {
  rows <- lapply(sort(unique(x)), function(v) list(setting = v, n = sum(x == v), mean = mean(y[x == v])))
  n <- sapply(rows, `[[`, "n")
  list(settings = rows, rare_settings = sum(n < 20), rare_games = sum(n[n < 20]))
}
# The mean of y in k equal-width bands of x (Figure 1.3).
band_averages <- function(x, y, k = 10) {
  lo <- min(x); w <- (max(x) - lo) / k
  band <- pmin(k - 1, floor((x - lo) / w + 1e-9))
  lapply(0:(k - 1), function(b) list(from = lo + b * w, to = lo + (b + 1) * w, n = sum(band == b), mean = if (any(band == b)) mean(y[band == b]) else NA))
}
# The page's histogram bins over the 1st to 99th percentiles, or over the full range: a step of 1, 2 or 5 times a power of ten.
bin_edges <- function(x, full = FALSE) {
  q <- if (full) range(x) else unname(quantile(x, c(0.01, 0.99), type = 7))
  raw <- (q[2] - q[1]) / min(30, max(8, ceiling(log2(length(x)) + 1)))
  power <- 10^floor(log10(raw)); m <- raw / power
  step <- power * (if (m >= 7.5) 10 else if (m >= 3.5) 5 else if (m >= 1.5) 2 else 1)
  edges <- floor(q[1] / step) * step
  while (tail(edges, 1) <= q[2]) edges <- c(edges, signif(tail(edges, 1) + step, 12))
  edges
}
# The models from best to worst, as benchmarked and tuned. models and penalties name the rows of before and
# after; sign is 1 when lower is better. A penalized model enters with its better penalty. Values within tie
# of each other are equal: ridge is named, and the models keep the order of names.
tuned_ranking <- function(models, penalties, before, after, names, sign, tie) {
  best_first <- function(cv) { out <- character(); for (m in base::names(names)) out <- append(out, m, sum(vapply(out, function(o) sign * (cv[[o]] - cv[[m]]) <= tie, TRUE))); out }
  first <- last <- label <- list()
  for (i in seq_along(models)) {
    m <- models[i]
    if (is.null(first[[m]])) first[[m]] <- before[i]
    if (is.null(last[[m]]) || sign * (after[i] - last[[m]]) < -tie) { last[[m]] <- after[i]; label[[m]] <- paste0(names[[m]], if (is.na(penalties[i])) "" else paste0(", ", penalties[i])) }
  }
  one <- best_first(first); two <- best_first(last)
  list(before = one, tuned = unlist(label[two], use.names = FALSE), changed = !identical(one, two))
}
# A cross-validated accuracy as a whole number: the games right in each fold, scaled up to a fold size
# that all the folds divide. Models are compared by it, so an exact tie is a tie.
fold_score <- function(fold_accuracy, sizes) {
  gcd <- function(a, b) if (b == 0) a else gcd(b, a %% b)
  common <- Reduce(function(a, b) a / gcd(a, b) * b, sizes)
  sum(round(fold_accuracy * sizes) * (common / sizes))
}
# Games, White wins and White's win rate in one group.
win_rate <- function(won) list(n = length(won), wins = sum(won), rate = if (length(won)) mean(won) else NA)
least_squares <- function(X, y, w = rep(1, length(y))) unname(qr.solve(X * sqrt(w), y * sqrt(w)))

# b0 + sum of slope x input, one input at a time and the intercept last, as on the page. Do not
# replace this with a matrix product: it can round two identical rows differently, which breaks
# exact ties between games and moves an AUC in the fifth decimal.
signal <- function(b, Z) {
  s <- numeric(nrow(Z))
  for (j in seq_len(ncol(Z))) s <- s + b[j + 1] * Z[, j]
  b[1] + s
}

# A task's inputs, with time_class as two indicators (blitz is the baseline). They are
# standardized with the mean and SD (n - 1) of the rows a model is estimated on.
input_matrix <- function(data, numeric) unname(cbind(as.matrix(data[numeric]), data$time_class == "bullet", data$time_class == "rapid_classical") * 1)
scale_of <- function(X, rows) list(mean = colMeans(X[rows, ]), sd = apply(X[rows, ], 2, sd))
standardize <- function(X, rows, sc) t((t(X[rows, , drop = FALSE]) - sc$mean) / sc$sd)
original_units <- function(b, sc) c(b[1] - sum(b[-1] * sc$mean / sc$sd), b[-1] / sc$sd)

# k-nearest neighbors for every k in ks: the mean output of the k closest estimation rows. The
# distance uses the raw differences divided by each input's SD, so rows equally far from a game
# tie exactly; a tie goes to the row that comes first in the data. One row of the result per k.
knn_predict <- function(X, y, est, rows, ks) {
  E <- X[est, ]; inv <- 1 / apply(E, 2, sd); ks <- pmin(ks, length(est))
  out <- vapply(rows, function(i) {
    d <- numeric(length(est))
    for (j in seq_len(ncol(E))) d <- d + ((E[, j] - X[i, j]) * inv[j])^2
    cumsum(y[est][order(d)])[ks] / ks                                     # order() keeps tied rows in data order
  }, numeric(length(ks)))
  matrix(out, nrow = length(ks))
}

# Ridge: minimize (1/n) sum w (yc - Xc b)^2 + lam sum b^2, which is least squares with p extra
# rows sqrt(n lam) I.
ridge <- function(Xc, yc, w, lam) {
  if (lam == 0) return(least_squares(Xc, yc, w))
  p <- ncol(Xc)
  least_squares(rbind(Xc, sqrt(nrow(Xc) * lam) * diag(p)), c(yc, numeric(p)), c(w, rep(1, p)))
}
# Lasso: minimize (1/n) sum w (yc - Xc b)^2 + lam sum |b| by coordinate descent.
lasso <- function(Xc, yc, w, lam, b) {
  S <- crossprod(Xc * w, Xc) / nrow(Xc); s <- drop(crossprod(Xc * w, yc)) / nrow(Xc)
  for (sweep in 1:100000) {
    moved <- 0
    for (j in seq_along(b)) {
      u <- s[j] - sum(S[, j] * b) + S[j, j] * b[j]
      v <- sign(u) * max(abs(u) - lam / 2, 0) / S[j, j]
      moved <- max(moved, abs(v - b[j])); b[j] <- v
    }
    if (moved <= 1e-12) return(b)
  }
  stop("coordinate descent did not converge")
}
# One penalized (weighted) least-squares problem. The intercept is not penalized: center the
# columns and the output, solve for the slopes, then give the intercept its best value.
penalized_step <- function(Z, y, w, lam, penalty, start) {
  xbar <- colSums(w * Z) / sum(w); ybar <- sum(w * y) / sum(w)
  Xc <- t(t(Z) - xbar)
  b <- if (penalty == "ridge") ridge(Xc, y - ybar, w, lam) else lasso(Xc, y - ybar, w, lam, start)
  c(ybar - sum(b * xbar), b)
}

# ---------------------------------------------------------------- logit and probit
# Each game's log-likelihood, its slope and minus its second derivative in eta.
terms_of <- function(link, eta, y) {
  if (link == "logit") {
    p <- plogis(eta)
    return(list(ll = ifelse(y == 1, plogis(eta, log.p = TRUE), plogis(-eta, log.p = TRUE)), s = y - p, w = p * (1 - p)))
  }
  q <- 2 * y - 1
  log_p <- pnorm(q * eta, log.p = TRUE)
  lam <- q * exp(dnorm(eta, log = TRUE) - log_p)
  list(ll = log_p, s = lam, w = lam * (lam + eta))
}
probability <- function(model, eta) switch(model, lpm = eta, logit = plogis(eta), probit = pnorm(eta))

# Newton-Raphson on C(b) = -(1/n) log-likelihood, plus lam sum b^2 or lam sum |b|. Each step is a
# weighted least-squares problem on the working response, with 2 lam in place of lam because the
# second-order approximation carries a factor 1/2. A step that would raise the cost is halved.
# Stops after the first step that moves no coefficient by 1e-8. Returns the coefficients, and each
# step's largest change and C(b).
newton <- function(Z, y, link, lam = 0, penalty = "ridge", b = numeric(ncol(Z) + 1)) {
  cost <- function(b) -mean(terms_of(link, signal(b, Z), y)$ll) + lam * sum(if (penalty == "ridge") b[-1]^2 else abs(b[-1]))
  changes <- costs <- NULL
  for (step in 1:100) {
    eta <- signal(b, Z); t <- terms_of(link, eta, y)
    target <- penalized_step(Z, eta + t$s / t$w, t$w, 2 * lam, penalty, b[-1])
    move <- 1; old <- cost(b)
    while (cost(b + move * (target - b)) > old + 1e-12 && move > 2^-20) move <- move / 2
    new <- if (move == 1) target else b + move * (target - b)
    change <- max(abs(new - b)); b <- new
    changes <- c(changes, change); costs <- c(costs, -mean(terms_of(link, signal(b, Z), y)$ll))
    if (change < 1e-8) return(list(beta = b, steps = step, changes = changes, costs = costs))
  }
  stop("Newton-Raphson did not converge")
}

# The coefficients at every lambda, from the largest down, each fit starting from the one before.
# "lpm" is any linear model: its cost is the mean squared error. The attribute "steps" holds
# Newton-Raphson's number of steps at each lambda.
penalized_path <- function(Z, y, model, penalty) {
  path <- vector("list", length(lambdas)); b <- numeric(ncol(Z) + 1); steps <- integer(length(lambdas))
  for (i in length(lambdas):1) {
    if (model == "lpm") b <- penalized_step(Z, y, rep(1, length(y)), lambdas[i], penalty, b[-1]) else {
      fit <- newton(Z, y, model, lambdas[i], penalty, b); b <- fit$beta; steps[i] <- fit$steps
    }
    path[[i]] <- b
  }
  structure(path, steps = steps)
}

# ================================================================ REGRESSION
acpl <- read.csv(file.path(root, "data/clean/acpl.csv"))
reg_numeric <- c("white_rating", "black_rating", "n_moves", "base_seconds", "increment_seconds")
reg_X <- input_matrix(acpl, reg_numeric); reg_y <- acpl$white_acpl; rating <- acpl$white_rating
mse <- function(pred, rows) mean((pred - reg_y[rows])^2)
rmse <- function(pred, rows) sqrt(mse(pred, rows))

cat("Part 1. Regression: the data\n")
columns <- c("white_acpl", reg_numeric)
corr <- unname(cor(acpl[columns]))
mine$part1.summary <- lapply(acpl[columns], summarize)
strongest <- function(r) r[which.max(abs(r))]
mine$part1.correlation <- list(matrix = lapply(1:6, function(i) corr[i, ]), key_input_r = strongest(corr[1, -1]))
mine$part1.band_averages <- lapply(acpl[reg_numeric], band_averages, y = reg_y)
mine$part1.time_class_counts <- lapply(c(bullet = "bullet", blitz = "blitz", rapid_classical = "rapid_classical"), function(c) sum(acpl$time_class == c))
mine$part1.distinct_values <- lapply(acpl[columns], function(x) length(unique(x)))
mine$part1.histograms <- lapply(acpl[columns], function(x) { edges <- bin_edges(x, full = TRUE); list(edges = edges, counts = bin_counts(x, edges)) })     # Figure 1.1
mine$part1.clock_averages <- lapply(acpl[c("base_seconds", "increment_seconds")], setting_averages, y = reg_y)
for (i in 1:6) with(mine$part1.summary[[i]], say("  %-18s mean %9.2f  median %8.2f  SD %7.2f  r with white_acpl %+.3f", columns[i], mean, median, sd, corr[1, i]))

# Figure 1.4: the first game of the raw sample. An evaluation follows each move, White's and Black's in turn, in pawns
# from White's side; a forced mate ("#3", "#-3") counts as the cap. White's first move has no evaluation before it.
movetext <- read.csv(file.path(root, "data/raw/acpl_raw_sample.csv"), nrows = 1)$movetext
evals <- sapply(regmatches(movetext, gregexpr("(?<=\\[%eval )\\S+?(?=\\])", movetext, perl = TRUE))[[1]], function(v)
  if (startsWith(v, "#")) (if (startsWith(v, "#-")) -1000 else 1000) else max(-1000, min(1000, round(100 * as.numeric(v)))), USE.NAMES = FALSE)
whites <- seq(3, length(evals), by = 2); losses <- pmax(0, evals[whites - 1] - evals[whites])
mine$part1.example_game <- list(row = 1, evaluations = evals, losses = losses, sum_of_losses = sum(losses), scored_moves = length(losses), moves_without_loss = sum(losses == 0), white_acpl = mean(losses))
if (abs(mean(losses) - reg_y[1]) > 1e-9) stop("The first game of data/raw/acpl_raw_sample.csv does not give the white_acpl of row 1 in data/clean/acpl.csv")
say("  Row 1 worked (Figure 1.4): %d centipawns lost over %d scored moves = %.4f", sum(losses), length(losses), mean(losses))

one_line <- function(values, format) paste(ifelse(is.na(values), "none", sprintf(format, values)), collapse = ", ")
say("  white_acpl by band of white_rating (Figure 1.3): %s", one_line(sapply(mine$part1.band_averages$white_rating, `[[`, "mean"), "%.2f"))
for (c in names(mine$part1.clock_averages)) {
  common <- Filter(function(b) b$n >= 20, mine$part1.clock_averages[[c]]$settings)
  say("  white_acpl by %s (Figure 1.3, settings with 20 games or more): %s", c, paste(sapply(common, function(b) sprintf("%.0f: %.2f", b$setting, b$mean)), collapse = ", "))
}

# ---------------------------------------------------------------- the models of Part 2
poly_columns <- function(z, degree) outer(z, 0:degree, "^")
# The natural cubic spline basis (Elements of Statistical Learning, eq. 5.4-5.5).
spline_columns <- function(z, xi) {
  K <- length(xi)
  cube <- function(u) pmax(u, 0)^3
  d <- function(k) (cube(z - xi[k]) - cube(z - xi[K])) / (xi[K] - xi[k])
  cbind(1, z, if (K > 2) matrix(sapply(1:(K - 2), function(k) d(k) - d(K - 1)), nrow = length(z)), deparse.level = 0)
}
# Least squares on functions of z, White's rating standardized with the rows' mean and SD.
fit_key <- function(rows, columns_of) {
  m <- mean(rating[rows]); s <- sd(rating[rows])
  X <- function(rs) { z <- (rating[rs] - m) / s; matrix(columns_of(z, m, s), nrow = length(z)) }
  beta <- least_squares(X(rows), reg_y[rows])
  list(beta = beta, mean = m, sd = s, params = length(beta), predict = function(rs) drop(X(rs) %*% beta),
       curve = function(ratings) { z <- (ratings - m) / s; drop(matrix(columns_of(z, m, s), nrow = length(z)) %*% beta) })
}
fit_poly <- function(rows, degree) fit_key(rows, function(z, m, s) poly_columns(z, degree))
# Knots: the rows' lowest and highest rating, and evenly spaced quantiles; ties are dropped.
fit_spline <- function(rows, interior) {
  probs <- (0:(interior + 1)) / (interior + 1)
  kn <- unique(unname(quantile(rating[rows], probs, type = 7)))
  fit <- fit_key(rows, function(z, m, s) spline_columns(z, (kn - m) / s))
  c(fit, list(knots = kn, knots_z = (kn - fit$mean) / fit$sd, probs = probs[-c(1, interior + 2)], dropped = interior + 2 - length(kn)))
}
fit_linear <- function(rows) {
  sc <- scale_of(reg_X, rows)
  beta <- least_squares(cbind(1, standardize(reg_X, rows, sc)), reg_y[rows])
  list(beta = beta, scale = sc, params = length(beta), predict = function(rs) signal(beta, standardize(reg_X, rs, sc)))
}
fit_knn <- function(rows, k) list(params = length(rows) / k, predict = function(rs) knn_predict(reg_X, reg_y, rows, rs, k)[1, ])

both <- partitions(nrow(acpl), "regression")
part <- both$part; tune_part <- both$tune; train <- part$train; hold <- part$holdout
reg_models <- list(deg1 = function(r) fit_poly(r, 1), deg2 = function(r) fit_poly(r, 2), deg3 = function(r) fit_poly(r, 3), deg4 = function(r) fit_poly(r, 4),
                   spline = function(r) fit_spline(r, knots), linear = fit_linear, knn = function(r) fit_knn(r, reg_k))
fits <- lapply(reg_models, function(f) f(train))

say("\nPart 2. Regression: the models (seed %.0f, %d training games)", settings$regression$seed, length(train))
for (i in names(fits)[1:6]) say("  %-7s %s", i, paste(sprintf("%.4f", fits[[i]]$beta), collapse = " "))
mine$part2.models <- list(
  estimated_on = list(n_train = length(train)),
  key_input = list(mean = fits$deg1$mean, sd = fits$deg1$sd),
  polynomials = lapply(1:4, function(d) list(degree = d, parameters = d + 1, beta = fits[[d]]$beta)),
  spline = with(fits$spline, list(quantile_probs = as.list(probs), knots = knots, knots_z = knots_z, knots_dropped = dropped, parameters = params, beta = beta)),
  linear = list(parameters = fits$linear$params, beta_standardized = fits$linear$beta, beta_original_units = original_units(fits$linear$beta, fits$linear$scale),
                input_mean = scale_of(reg_X, train)$mean, input_sd = scale_of(reg_X, train)$sd),
  knn = list(k = reg_k, effective_parameters = length(train) / reg_k, input_mean = scale_of(reg_X, train)$mean, input_sd = scale_of(reg_X, train)$sd))

say("\nPart 3. Regression: the benchmark (RMSE in centipawns, K = %d)", length(part$folds))
# Every fold's MSE; the cross-validated RMSE is the square root of their mean.
cross_validate_regression <- function(part) lapply(reg_models, function(f) sapply(part$folds, function(left) mse(f(estimation(part, left))$predict(left), left)))
# Within 1% of the lowest error, the fewest parameters, then the lowest error.
select_regression <- function(cv, params) { near <- names(cv)[cv <= min(cv) * (1 + tolerance)]; near[order(params[near], cv[near])][1] }
fold_mse <- cross_validate_regression(part); cv <- sapply(fold_mse, function(v) sqrt(mean(v)))
params <- sapply(fits, function(f) f$params)
selected <- select_regression(cv, params)
degree <- unname(which.min(cv[1:4]))
# The parameter count under the page's key: k-nearest neighbors has an effective number instead.
count_of <- function(id, n) setNames(list(n), if (id == "knn") "effective_parameters" else "parameters")
rows3 <- lapply(names(fits), function(i) c(list(id = i), count_of(i, params[[i]]), list(in_sample_rmse = rmse(fits[[i]]$predict(train), train), cv_rmse = cv[[i]],
                                              holdout_rmse = rmse(fits[[i]]$predict(hold), hold)),       # the holdout rows only report
                                           if (length(part$folds) <= 10) list(fold_mse = fold_mse[[i]])))  # the page lists fold errors up to K = 10
for (r in rows3) say("  %-7s parameters %5.1f  expected in-sample %.4f  cross-validated %.4f  holdout %.4f%s", r$id, params[[r$id]], r$in_sample_rmse, r$cv_rmse, r$holdout_rmse, if (r$id == selected) "  <- selected" else "")
average <- mean(reg_y[train])                                             # the line under the table: the average as every prediction
baseline <- list(in_sample_rmse = rmse(average, train), cv_rmse = sqrt(mean(sapply(part$folds, function(left) mse(mean(reg_y[estimation(part, left)]), left)))), holdout_rmse = rmse(average, hold))
with(baseline, say("  Predicting the training average  expected in-sample %.4f  cross-validated %.4f  holdout %.4f", in_sample_rmse, cv_rmse, holdout_rmse))
mine$part3.fold_rmse <- c(list(folds = length(part$folds)), if (length(part$folds) <= 10) list(rmse = lapply(fold_mse[1:4], sqrt)))      # Figure 3.1's lower chart; none for leave-one-out
mine$part3.cv_gaps <- list(within_1_percent = tolerance * min(cv), gap = as.list(cv - min(cv)))                 # Figure 3.2's dot plot
mine$part2.powers <- list(largest_z4 = max(abs(fits$spline$knots_z))^4)
mine$part3.benchmark <- list(rows = rows3, predict_training_average = baseline, optimal_degree = degree, lowest_cv = names(which.min(cv)), selected = selected)

# b <- b - eta grad C(b) over two coefficients; the others stay at their least-squares values.
gradient_descent <- function(d, free, b, eta, tol, max_steps) {
  fit <- fit_poly(train, d)
  X <- poly_columns((rating[train] - fit$mean) / fit$sd, d)
  G <- crossprod(X) / length(train); g0 <- drop(crossprod(X, reg_y[train])) / length(train); q <- mean(reg_y[train]^2)
  full <- function(b) replace(fit$beta, free, b)
  cost <- function(b) q - 2 * sum(g0 * full(b)) + drop(full(b) %*% G %*% full(b))
  grad <- function(b) 2 * (drop(G %*% full(b)) - g0)[free]
  first <- cost(b); status <- "converged"; steps <- 0
  while (sqrt(sum(grad(b)^2)) >= tol) {
    if (steps == max_steps) { status <- "limit"; break }
    b <- b - eta * grad(b); steps <- steps + 1
    if (!is.finite(cost(b)) || cost(b) > first * (1 + 1e-9)) { status <- "diverged"; break }
  }
  solution <- fit$beta[free]
  held <- fit$beta[-free]
  list(degree = d, held = setNames(as.list(held), paste0("beta", (0:d)[-free], recycle0 = TRUE)), status = status, steps = steps, stop = b, cost_at_stop = cost(b), gradient_norm_at_stop = sqrt(sum(grad(b)^2)), least_squares = solution, cost_min = cost(solution),
       distance_from_least_squares = sqrt(sum((b - solution)^2)), eta_limit = 1 / max(eigen(G[free, free])$values))
}
gd <- list(eta = 0.1, tolerance = 0.001, max_steps = 10000); starts <- list(c(0, 0), c(0, 0))
if (!is.null(page)) {
  gd <- page$results$part3.gradient_descent$settings
  starts <- lapply(page$results$part3.gradient_descent$maps, function(m) unlist(m$start))
}
maps <- list(list(d = 1, free = 1:2))                                     # b0 and b1
if (degree >= 2) maps[[2]] <- list(d = degree, free = 2:3)                # b1 and b2; no second map when degree 1 is optimal
mine$part3.gradient_descent <- list(maps = lapply(seq_along(maps), function(i) gradient_descent(maps[[i]]$d, maps[[i]]$free, starts[[i]], gd$eta, gd$tolerance, gd$max_steps)))
for (i in seq_along(maps)) with(mine$part3.gradient_descent$maps[[i]], say("  Gradient descent, degree %d, (b%d, b%d): %s after %d steps at (%.4f, %.4f); least squares (%.4f, %.4f)",
  as.integer(maps[[i]]$d), maps[[i]]$free[1] - 1L, maps[[i]]$free[2] - 1L, status, as.integer(steps), stop[1], stop[2], least_squares[1], least_squares[2]))

# Figure 3.5's caption; no map when degree 1 is optimal.
mine$part3.map_shape <- if (degree >= 2) {
  z <- (rating[train] - mean(rating[train])) / sd(rating[train])
  tilt <- abs(0.5 * atan2(2 * mean(z^3), mean(z^2) - mean(z^4)) * 180 / pi) %% 90
  list(mean_z2 = mean(z^2), mean_z3 = mean(z^3), mean_z4 = mean(z^4), tilt_degrees = min(tilt, 90 - tilt))
} else list(mean_z2 = NA, mean_z3 = NA, mean_z4 = NA, tilt_degrees = NA)

# ---------------------------------------------------------------- Part 4
# z, z^2, ..., z^degree, with z standardized on the estimation rows and not standardized again.
key_design <- function(rows, est) poly_columns((rating[rows] - mean(rating[est])) / sd(rating[est]), degree)[, -1, drop = FALSE]
linear_design <- function(rows, est) standardize(reg_X, rows, scale_of(reg_X, est))
# predict(estimation rows, rows) gives one row of predictions per grid value. The lowest
# cross-validated error is the tuned value (the first on a tie).
reg_curve <- function(grid, predict) {
  folds <- sapply(tune_part$folds, function(left) apply(predict(estimation(tune_part, left), left), 1, mse, rows = left))
  cv <- sqrt(rowMeans(folds)); i <- which.min(cv)
  holdout <- apply(predict(train, hold), 1, rmse, rows = hold)            # reported at every setting, used for none
  list(fold_mse = rows_of(folds), cv_rmse = cv, in_sample_rmse = apply(predict(train, train), 1, rmse, rows = train), holdout_rmse = holdout,
       tuned_index = i - 1, tuned_value = grid[i], holdout_rmse_tuned = holdout[i])
}
by_row <- function(items) do.call(rbind, items)
rows_of <- function(m) lapply(seq_len(nrow(m)), function(i) m[i, ])
part4 <- list()
for (model in c("polynomial", "linear")) for (penalty in c("ridge", "lasso")) {
  design <- if (model == "polynomial") key_design else linear_design
  curve <- reg_curve(lambdas, function(est, rows) { Z <- design(rows, est); by_row(lapply(penalized_path(design(est, est), reg_y[est], "lpm", penalty), signal, Z = Z)) })
  part4[[model]][[penalty]] <- c(curve, list(coefficients = list(by_lambda = penalized_path(design(train, train), reg_y[train], "lpm", penalty))))
}
part4$spline <- reg_curve(knot_grid, function(est, rows) by_row(lapply(knot_grid, function(g) fit_spline(est, g)$predict(rows))))
part4$knn <- reg_curve(reg_k_grid, function(est, rows) knn_predict(reg_X, reg_y, est, rows, reg_k_grid))

say("\nPart 4. Regression: tuning (K = %d)", length(tune_part$folds))
hold3 <- setNames(sapply(rows3, `[[`, "holdout_rmse"), names(fits)); best_poly <- paste0("deg", degree); zero <- 0
part4$summary <- lapply(list(c("polynomial", "ridge", best_poly), c("polynomial", "lasso", best_poly), c("spline", NA, "spline"),
                             c("linear", "ridge", "linear"), c("linear", "lasso", "linear"), c("knn", NA, "knn")), function(m) {
  cur <- if (is.na(m[2])) part4[[m[1]]] else part4[[m[1]]][[m[2]]]
  i <- cur$tuned_index + 1; i0 <- if (!is.na(m[2])) 1 else if (m[1] == "spline") match(knots, knot_grid) else match(reg_k, reg_k_grid)
  after <- if (i == i0) hold3[[m[3]]] else cur$holdout_rmse_tuned
  say("  %-17s tuned %-9.4g cross-validated %.4f -> %.4f  holdout %.4f -> %.4f", paste(m[1], if (is.na(m[2])) "" else m[2]), cur$tuned_value, cur$cv_rmse[i0], cur$cv_rmse[i], hold3[[m[3]]], after)
  if (!is.na(m[2])) zero <<- max(zero, abs(cur$coefficients$by_lambda[[1]] - fits[[m[3]]]$beta))
  list(tuned_value = cur$tuned_value, part3_value = if (!is.na(m[2])) 0 else if (m[1] == "spline") knots else reg_k, cv_before = cur$cv_rmse[i0], cv_after = cur$cv_rmse[i], holdout_before = hold3[[m[3]]], holdout_after = after)
})
order4 <- tuned_ranking(c("polynomial", "polynomial", "spline", "linear", "linear", "knn"), c("ridge", "lasso", NA, "ridge", "lasso", NA), sapply(part4$summary, `[[`, "cv_before"), sapply(part4$summary, `[[`, "cv_after"),
                        list(polynomial = sprintf("Optimal polynomial (degree %d)", as.integer(degree)), spline = "Spline", linear = "Multivariate linear", knn = "Multivariate k-nearest neighbors"), 1, 1e-9)
part4$ranking_cv <- list(part3 = order4$before, tuned = order4$tuned, changed = order4$changed)
mine$part4.tuning <- part4
mine$part4.changes <- lapply(part4$summary, function(r) list(cv = r$cv_after - r$cv_before, holdout = r$holdout_after - r$holdout_before))
mine$part4.map_cost <- c(list(least_squares = mse(fits[[degree]]$predict(train), train)), lapply(part4$polynomial, function(p) p$in_sample_rmse^2))       # C(b) at each lambda (Figure 4.3)
say("  lambda = 0 check: largest difference from least squares %.1e (%s)", zero, if (zero <= 1e-8) "passes" else "FAILS")

# ================================================================ CLASSIFICATION
games <- read.csv(file.path(root, "data/clean/games.csv"))
cls_numeric <- c("rating_diff", "avg_rating", "base_seconds", "increment_seconds")
cls_X <- input_matrix(games, cls_numeric); cls_y <- games$white_win
accuracy <- function(p, rows) mean((p >= threshold) == (cls_y[rows] == 1))
# AUC: the chance that a White win gets a higher p than another result, ties counting half.
auc <- function(p, rows) {
  win <- cls_y[rows] == 1; n1 <- sum(win); n0 <- sum(!win)
  (sum(rank(p)[win]) - n1 * (n1 + 1) / 2) / (n1 * n0)
}

cat("\nPart 5. Classification: the data\n")
columns <- c("white_win", cls_numeric)
corr <- unname(cor(games[columns])); share <- mean(cls_y)
result <- read.csv(file.path(root, "data/raw/games_raw_sample.csv"))$Result        # row i is row i of games.csv
if (!identical(result == "1-0", cls_y == 1)) stop("data/raw/games_raw_sample.csv does not match white_win in data/clean/games.csv")
outcome <- function(r) list(games = sum(result == r), share = mean(result == r))
draws <- outcome("1/2-1/2")
equal_chances <- (1 - draws$share) / 2                                    # what is left after draws, split evenly
mine$part5.class_balance <- list(n = nrow(games), classes = list(list(games = sum(cls_y), share = share), list(games = sum(1 - cls_y), share = 1 - share)), majority_class_accuracy = max(share, 1 - share),
                                 black_wins = outcome("0-1"), draws = draws, equal_chances_white_win = equal_chances)
mine$part5.summary <- lapply(games[columns], summarize)
mine$part5.correlation <- list(matrix = lapply(1:5, function(i) corr[i, ]), most_correlated_r = strongest(corr[1, -1]))
# White's win rate by band (Figure 5.5): Figure 5.3's bins, with the games beyond them in the end bands.
mine$part5.win_rate <- c(lapply(games[cls_numeric], function(x) {
  edges <- bin_edges(x); nb <- length(edges) - 1; band <- findInterval(x, edges[2:nb]) + 1
  lapply(1:nb, function(b) c(list(from = edges[b], to = edges[b + 1], mean = if (any(band == b)) mean(x[band == b]) else NA), win_rate(cls_y[band == b])))
}), list(time_class = lapply(c("bullet", "blitz", "rapid_classical"), function(c) c(list(class = c), win_rate(cls_y[games$time_class == c])))))
mine$part5.by_class <- lapply(games[cls_numeric], function(x) list(`0` = summarize(x[cls_y == 0])[1:4], `1` = summarize(x[cls_y == 1])[1:4]))
mine$part5.distinct_values <- lapply(games[cls_numeric], function(x) length(unique(x)))
mine$part5.histograms <- lapply(games[cls_numeric], function(x) {         # Figures 5.1 and 5.3, over both ranges
  groups <- list(games = x, white_wins = x[cls_y == 1], other_results = x[cls_y == 0])
  over <- function(edges) { counts <- lapply(groups, bin_counts, edges = edges); list(edges = edges, counts = counts, beyond = mapply(function(g, n) length(g) - sum(n), groups, counts, SIMPLIFY = FALSE)) }
  list(middle_98_percent = over(bin_edges(x)), full_range = over(bin_edges(x, full = TRUE)))
})
say("  White wins %.2f%%, any other result %.2f%%", 100 * share, 100 * (1 - share))
say("  Draws %.2f%%, so both players have equal chances when White wins with probability %.3f", 100 * draws$share, equal_chances)
for (i in 1:4) with(mine$part5.by_class[[i]], say("  %-18s r with white_win %+.3f   mean when White wins %8.2f, otherwise %8.2f", cls_numeric[i], corr[1, i + 1], `1`$mean, `0`$mean))

say("  White's win rate by band of rating_diff (Figure 5.5): %s", one_line(100 * sapply(mine$part5.win_rate$rating_diff, `[[`, "rate"), "%.1f%%"))

both <- partitions(nrow(games), "classification")
part <- both$part; tune_part <- both$tune; train <- part$train; hold <- part$holdout
cls_z <- function(rows, est) standardize(cls_X, rows, scale_of(cls_X, est))
fit_classifier <- function(rows, model) {
  if (model == "knn") return(list(params = length(rows) / cls_k, predict = function(rs) knn_predict(cls_X, cls_y, rows, rs, cls_k)[1, ]))
  fit <- if (model == "lpm") list(beta = least_squares(cbind(1, cls_z(rows, rows)), cls_y[rows]), steps = 0) else newton(cls_z(rows, rows), cls_y[rows], model)
  c(fit, list(params = length(fit$beta), predict = function(rs) probability(model, signal(fit$beta, cls_z(rs, rows)))))
}
cls_models <- c(lpm = "M1 Linear probability model", logit = "M2 Logit", probit = "M3 Probit", knn = "M4 k-nearest neighbors")
fits <- sapply(names(cls_models), function(m) fit_classifier(train, m), simplify = FALSE)

say("\nPart 6. Classification: the models (seed %.0f, %d training games, standardized inputs)", settings$classification$seed, length(train))
say("  %-18s %9s %9s %9s  M2 / M3", "term", "M1", "M2", "M3")
term_names <- c("(intercept)", cls_numeric, "bullet", "rapid_classical")
for (j in 1:7) say("  %-18s %9.4f %9.4f %9.4f  %6.2f", term_names[j], fits$lpm$beta[j], fits$logit$beta[j], fits$probit$beta[j], fits$logit$beta[j] / fits$probit$beta[j])
mine$part6.models <- lapply(fits[1:3], function(f) list(parameters = f$params, beta_standardized = f$beta, beta_original_units = original_units(f$beta, scale_of(cls_X, train))))
fitted_lpm <- fits$lpm$predict(train)
mine$part6.models$lpm <- c(mine$part6.models$lpm, list(fitted_below_0 = sum(fitted_lpm < 0), fitted_above_1 = sum(fitted_lpm > 1), fitted_min = min(fitted_lpm), fitted_max = max(fitted_lpm)))
say("  M1 fitted values: %d below 0 and %d above 1", sum(fitted_lpm < 0), sum(fitted_lpm > 1))
for (m in c("logit", "probit")) {
  ll <- sum(terms_of(m, signal(fits[[m]]$beta, cls_z(train, train)), cls_y[train])$ll)
  mine$part6.models[[m]] <- c(mine$part6.models[[m]], list(log_likelihood = ll, cost = -ll / length(train), newton = list(iterations = fits[[m]]$steps, max_abs_change = fits[[m]]$changes, cost = fits[[m]]$costs)))
  say("  %s: %d Newton-Raphson steps, log-likelihood %.4f", cls_models[[m]], fits[[m]]$steps, ll)
}

mine$part6.models <- c(mine$part6.models, list(estimated_on = list(n_train = length(train)), input_mean = scale_of(cls_X, train)$mean, input_sd = scale_of(cls_X, train)$sd,
                                             knn = list(k = cls_k, effective_parameters = length(train) / cls_k)))
# The typical game of Figures 6.1 and 6.2: the training mean of avg_rating and the most common blitz
# clock (on a tie the shorter base, then the shorter increment). Along rating_diff its signal is a line.
blitz <- games[train, ][games$time_class[train] == "blitz", ]
clocks <- aggregate(list(games = blitz$white_win), blitz[c("base_seconds", "increment_seconds")], length)
clocks <- clocks[order(-clocks$games, clocks$base_seconds, clocks$increment_seconds), ][1, ]
mean_rating <- mean(games$avg_rating[train])
line <- lapply(fits[1:3], function(f) { b <- original_units(f$beta, scale_of(cls_X, train)); c(b[1] + b[3] * mean_rating + b[4] * clocks$base_seconds + b[5] * clocks$increment_seconds, b[2]) })   # the signal at rating_diff = 0, and its slope
at_zero <- plogis(line$logit[1])
rise <- list(logit = 100 * at_zero * (1 - at_zero) * line$logit[2], probit = 100 * dnorm(line$probit[1]) * line$probit[2], elo = 100 * log(10) / (400 * 4))
diffs <- range(games$rating_diff[train])
grid <- seq(floor(diffs[1] / 100) * 100, ceiling(diffs[2] / 100) * 100, length.out = 401)     # Figure 6.2's axis
mine$part6.models$typical_game <- list(avg_rating = mean_rating, base_seconds = clocks$base_seconds, increment_seconds = clocks$increment_seconds, time_class = "blitz", clock_games = clocks$games, blitz_games = nrow(blitz))
mine$part6.models$curves <- list(rating_diff_at_half = list(lpm = (0.5 - line$lpm[1]) / line$lpm[2], logit = -line$logit[1] / line$logit[2], probit = -line$probit[1] / line$probit[2]),
  max_gap_logit_probit = max(abs(plogis(line$logit[1] + line$logit[2] * grid) - pnorm(line$probit[1] + line$probit[2] * grid))), rise_per_100_at_0 = rise)
mine$part6.coefficient_ratios <- with(mine$part6.models, list(standardized = logit$beta_standardized / probit$beta_standardized, original_units = logit$beta_original_units / probit$beta_original_units))
mine$part6.m1_line <- with(list(a = unname(line$lpm[1]), b = unname(line$lpm[2])), list(intercept = a, slope = b, rating_diff_at_0 = -a / b, rating_diff_at_1 = (1 - a) / b))     # Figure 6.1
say("  Rise per 100 rating points at rating_diff = 0: logit %.4f, probit %.4f, Elo expected score %.4f", rise$logit, rise$probit, rise$elo)

say("\nPart 7. Classification: the benchmark (threshold %s, K = %d)", threshold, length(part$folds))
# Every fold's left-out predictions, for each model.
cross_validate_classification <- function(part) sapply(names(cls_models), function(m) lapply(part$folds, function(left) fit_classifier(estimation(part, left), m)$predict(left)), simplify = FALSE)
# Within 1% of the highest accuracy, the fewest parameters, then the highest accuracy, then the lowest model number.
within_1_percent <- function(score) names(score)[100 * score >= 99 * max(score)]
select_classification <- function(score, params) { near <- within_1_percent(score); near[order(params[near], -score[near], match(near, names(score)))][1] }
ranked <- function(value) names(value)[order(-value, seq_along(value))]    # from the highest down; a tie goes to the lower model number
left_out_by <- cross_validate_classification(part)
rows7 <- lapply(names(cls_models), function(m) {
  left_out <- left_out_by[[m]]
  pooled <- unlist(left_out)[order(unlist(part$folds))]                   # accuracy: mean over folds; AUC: pooled
  p_in <- fits[[m]]$predict(train); p_ho <- fits[[m]]$predict(hold)
  fold_accuracy <- mapply(accuracy, left_out, part$folds)
  c(list(id = m), count_of(m, fits[[m]]$params), if (length(part$folds) <= 10) list(fold_accuracy = fold_accuracy), list(in_sample_accuracy = accuracy(p_in, train), cv_accuracy = mean(fold_accuracy), holdout_accuracy = accuracy(p_ho, hold),
       in_sample_auc = auc(p_in, train), cv_auc = auc(pooled, train), holdout_auc = auc(p_ho, hold)))
})
cv <- setNames(sapply(rows7, `[[`, "cv_accuracy"), names(cls_models)); params <- sapply(fits, function(f) f$params)
score <- sapply(left_out_by, function(left_out) fold_score(mapply(accuracy, left_out, part$folds), lengths(part$folds)))
selected <- select_classification(score, params)
for (r in rows7) say("  %-28s accuracy: expected in-sample %.4f  cross-validated %.4f  holdout %.4f   AUC: %.4f  %.4f  %.4f%s", cls_models[[r$id]], r$in_sample_accuracy, r$cv_accuracy,
                     r$holdout_accuracy, r$in_sample_auc, r$cv_auc, r$holdout_auc, if (r$id == selected) "  <- selected" else "")
by_auc <- ranked(setNames(sapply(rows7, `[[`, "cv_auc"), names(cls_models)))
mine$part7.benchmark <- list(rows = rows7, selected = selected, highest_cv_accuracy = ranked(score)[1], within_tolerance = as.list(within_1_percent(score)), ranking_cv_accuracy = ranked(score), ranking_cv_auc = by_auc, auc_ranks_same = identical(ranked(score), by_auc))
mine$part7.cv_gaps <- list(within_1_percent = 100 * tolerance * max(cv), gap = as.list(100 * (max(cv) - cv)))      # Figure 7.1's dot plot, in points
mine$part7.out_of_sample_error <- setNames(lapply(rows7, function(r) 1 - r$holdout_accuracy), names(cls_models))
at <- if (is.null(page)) threshold else page$results$part7.holdout$threshold
win <- cls_y[hold] == 1
mine$part7.holdout <- list(confusion = lapply(fits, function(f) { p <- f$predict(hold); cm <- list(tn = sum(!win & p < at), fp = sum(!win & p >= at), fn = sum(win & p < at), tp = sum(win & p >= at))
  c(cm, list(n = length(hold), accuracy = (cm$tn + cm$tp) / length(hold), sensitivity = cm$tp / (cm$tp + cm$fn), specificity = cm$tn / (cm$tn + cm$fp))) }))
mine$part7.holdout_totals <- lapply(mine$part7.holdout$confusion, function(cm) list(actual_other = cm$tn + cm$fp, actual_white_win = cm$fn + cm$tp, predicted_other = cm$tn + cm$fn, predicted_white_win = cm$fp + cm$tp))
# The rating_diff from which M1, M2 and M3 predict a White win for the typical game (Figure 7.3's caption).
cut <- list(lpm = at, logit = qlogis(at), probit = qnorm(at))
mine$part7.region_cutoffs <- lapply(c(lpm = "lpm", logit = "logit", probit = "probit"), function(m) if (is.finite(cut[[m]])) unname((cut[[m]] - line[[m]][1]) / line[[m]][2]) else NA)
# The games sorted by prediction, a tie in row order, and cut into bins of equal count: each bin's range
# and mean of the predictions, and the share of its games White won (Figure 7.6).
cuts <- (0:10 * length(hold)) %/% 10
calibration <- function(p) { sorted <- order(p, hold); lapply(1:10, function(b) { i <- sorted[(cuts[b] + 1):cuts[b + 1]]; won <- cls_y[hold[i]]
  list(lowest = p[i[1]], highest = p[tail(i, 1)], mean_prediction = mean(p[i]), white_wins = sum(won), share_white_won = mean(won)) }) }
holdout_p <- lapply(fits, function(f) unname(f$predict(hold)))
mine$part7.calibration <- list(games_per_bin = diff(cuts), standard_error_points = 100 * sqrt(0.25 / min(diff(cuts))), m4_distinct_predictions = length(unique(holdout_p$knn)), models = lapply(holdout_p, calibration))
for (m in names(cls_models)) say("  Calibration, %-28s mean prediction: share White won  %s", cls_models[[m]], paste(sapply(mine$part7.calibration$models[[m]], function(b) sprintf("%.3f: %.3f", b$mean_prediction, b$share_white_won)), collapse = ", "))
# Part 9's table: both tasks' selected models.
picked <- function(bench) Filter(function(r) r$id == bench$selected, bench$rows)[[1]]
best3 <- picked(mine$part3.benchmark); best7 <- picked(mine$part7.benchmark)
mine$part9.selected <- list(regression = c(list(model = best3$id), best3[c("cv_rmse", "holdout_rmse")]), classification = c(list(model = best7$id), best7[c("cv_accuracy", "holdout_accuracy", "cv_auc", "holdout_auc")]))
for (m in names(cls_models)) with(mine$part7.holdout$confusion[[m]], say("  Holdout confusion matrix at %s, %-28s TN %d  FP %d  FN %d  TP %d", at, cls_models[[m]], tn, fp, fn, tp))

# ---------------------------------------------------------------- Part 8
# The highest cross-validated accuracy is the tuned value; a tie goes to the last (largest).
cls_curve <- function(grid, predict) {
  left_out <- lapply(tune_part$folds, function(left) predict(estimation(tune_part, left), left))
  folds <- mapply(function(p, left) apply(p, 1, accuracy, rows = left), left_out, tune_part$folds)
  pooled <- do.call(cbind, left_out)[, order(unlist(tune_part$folds))]
  cv <- rowMeans(folds); ties <- which(cv >= max(cv) - 1e-12); i <- max(ties)
  p_in <- predict(train, train); p_ho <- predict(train, hold)
  list(fold_accuracy = rows_of(folds), cv_accuracy = cv, cv_auc = apply(pooled, 1, auc, rows = train), tied_values = as.list(grid[ties]),
       white_wins_predicted = rowSums(p_in >= threshold) + rowSums(p_ho >= threshold), holdout_accuracy_tuned = accuracy(p_ho[i, ], hold), holdout_auc_tuned = auc(p_ho[i, ], hold), in_sample_accuracy = apply(p_in, 1, accuracy, rows = train), in_sample_auc = apply(p_in, 1, auc, rows = train),
       holdout_accuracy = apply(p_ho, 1, accuracy, rows = hold), holdout_auc = apply(p_ho, 1, auc, rows = hold), tuned_index = i - 1, tuned_value = grid[i])
}
part8 <- list()
for (m in c("lpm", "logit", "probit")) for (penalty in c("ridge", "lasso")) {
  curve <- cls_curve(lambdas, function(est, rows) { Z <- cls_z(rows, est); by_row(lapply(penalized_path(cls_z(est, est), cls_y[est], m, penalty), function(b) probability(m, signal(b, Z)))) })
  path <- penalized_path(cls_z(train, train), cls_y[train], m, penalty)
  part8[[m]][[penalty]] <- c(curve, list(coefficients = list(by_lambda = path)), if (m != "lpm") list(newton_steps = attr(path, "steps")))
}
part8$knn <- cls_curve(cls_k_grid, function(est, rows) knn_predict(cls_X, cls_y, est, rows, cls_k_grid))

say("\nPart 8. Classification: tuning (K = %d)", length(tune_part$folds))
zero <- 0; before7 <- setNames(rows7, names(cls_models))
part8$summary <- lapply(list(c("lpm", "ridge"), c("lpm", "lasso"), c("logit", "ridge"), c("logit", "lasso"), c("probit", "ridge"), c("probit", "lasso"), c("knn", NA)), function(m) {
  cur <- if (is.na(m[2])) part8[[m[1]]] else part8[[m[1]]][[m[2]]]
  b <- before7[[m[1]]]; i <- cur$tuned_index + 1; i0 <- if (is.na(m[2])) match(cls_k, cls_k_grid) else 1
  if (!is.na(m[2])) zero <<- max(zero, abs(cur$coefficients$by_lambda[[1]] - fits[[m[1]]]$beta))
  say("  %-35s tuned %-8.3g cross-validated %.4f -> %.4f  holdout %.4f -> %.4f  holdout AUC %.4f -> %.4f", paste0(cls_models[[m[1]]], if (is.na(m[2])) "" else paste0(", ", m[2])), cur$tuned_value,
      cur$cv_accuracy[i0], cur$cv_accuracy[i], b$holdout_accuracy, cur$holdout_accuracy[i], b$holdout_auc, cur$holdout_auc[i])
  list(tuned_value = cur$tuned_value, part7_value = if (is.na(m[2])) cls_k else 0, tied_settings = length(cur$tied_values), cv_accuracy_before = cur$cv_accuracy[i0], cv_accuracy_after = cur$cv_accuracy[i], holdout_accuracy_before = b$holdout_accuracy,
       holdout_accuracy_after = cur$holdout_accuracy[i], holdout_auc_before = b$holdout_auc, holdout_auc_after = cur$holdout_auc[i])
})
order8 <- tuned_ranking(c("lpm", "lpm", "logit", "logit", "probit", "probit", "knn"), c("ridge", "lasso", "ridge", "lasso", "ridge", "lasso", NA), sapply(part8$summary, `[[`, "cv_accuracy_before"), sapply(part8$summary, `[[`, "cv_accuracy_after"),
                        as.list(substr(cls_models, 1, 2)), -1, 1e-12)
part8$ranking_cv_accuracy <- list(part7 = order8$before, tuned = order8$tuned, changed = order8$changed)
mine$part8.tuning <- part8
mine$part8.changes <- list(one_training_game_points = 100 / length(train), rows = lapply(part8$summary, function(r) list(accuracy = r$holdout_accuracy_after - r$holdout_accuracy_before, auc = r$holdout_auc_after - r$holdout_auc_before)))
say("  lambda = 0 check: largest difference from Part 6 %.1e (%s)", zero, if (zero <= 1e-8) "passes" else "FAILS")

# ================================================================ STABILITY ACROSS PARTITIONS
# The last panels of Parts 3 and 7 repeat the whole benchmark on a run of seeds. The holdout rows only report.
ratings_at <- c(500, 1000, 1500, 2000, 2500, 3000)                        # where results.json records each fitted curve
# The page's settings for the panel, or NULL if it had not been run; without the page, 20 seeds at this script's settings.
stability_settings <- function(task, key) {
  if (!is.null(page)) return(page$results[[key]]$settings)
  s <- settings[[task]]
  if (s$k == "n") return(NULL)
  c(list(first_seed = s$seed, seeds = 20, train_share = s$share / 100, leave_one_out = FALSE, k_folds = s$k),
    if (task == "regression") list(interior_knots = knots, knn_k = reg_k) else list(threshold = threshold, knn_k = cls_k))
}
# The partition of each seed, from the first one on (past the largest seed, on from 0).
seed_partitions <- function(n, st) lapply(seq_len(st$seeds) - 1, function(i) make_partition(n, (st$first_seed + i) %% two32, round(100 * st$train_share), if (st$leave_one_out) "n" else st$k_folds))
# How often each model is selected, and its values over the seeds with their median and range.
stability <- function(runs, models) {
  values <- function(k) sapply(models, function(m) sapply(runs, function(r) r[[k]][[m]]), simplify = FALSE)
  cv <- values("cv"); holdout <- values("holdout"); picked <- sapply(runs, `[[`, "selected")
  spread <- function(v) list(median = median(v), lowest = min(v), highest = max(v))
  list(selected_by_seed = picked, selected = sapply(models, function(m) sum(picked == m), simplify = FALSE), cv = cv, holdout = holdout,
       summary = sapply(models, function(m) list(cv = spread(cv[[m]]), holdout = spread(holdout[[m]])), simplify = FALSE))
}
stability_regression <- function(st) {
  kept <- c(knots, reg_k); knots <<- st$interior_knots; reg_k <<- st$knn_k
  runs <- lapply(seed_partitions(nrow(acpl), st), function(p) {
    cv <- sapply(cross_validate_regression(p), function(v) sqrt(mean(v))); f <- lapply(reg_models, function(fit) fit(p$train))
    list(selected = select_regression(cv, sapply(f, function(x) x$params)), cv = cv, holdout = sapply(f, function(x) rmse(x$predict(p$holdout), p$holdout)), curves = lapply(f[1:5], function(x) x$curve(ratings_at)))
  })
  knots <<- kept[1]; reg_k <<- kept[2]
  values <- sapply(names(reg_models)[1:5], function(m) lapply(runs, function(r) r$curves[[m]]), simplify = FALSE)
  c(stability(runs, names(reg_models)), list(highest_cv_error = sapply(names(reg_models), function(m) sum(sapply(runs, function(r) r$cv[[m]] == max(r$cv))), simplify = FALSE),
    curves = list(ratings = ratings_at, values = values, span = lapply(values, function(v) apply(do.call(rbind, v), 2, function(x) max(x) - min(x))))))
}
stability_classification <- function(st) stability(lapply(seed_partitions(nrow(games), st), function(p) {
  fold_accuracy <- lapply(cross_validate_classification(p), function(left_out) mapply(accuracy, left_out, p$folds)); cv <- sapply(fold_accuracy, mean); f <- sapply(names(cls_models), function(m) fit_classifier(p$train, m), simplify = FALSE)
  list(selected = select_classification(sapply(fold_accuracy, fold_score, sizes = lengths(p$folds)), sapply(f, function(x) x$params)), cv = cv, holdout = sapply(f, function(x) accuracy(x$predict(p$holdout), p$holdout)))
}), names(cls_models))

# The text of Parts 3 and 7 quotes counts over seeds 381 to 400 at the default settings.
quoted_at <- list(first_seed = 381, seeds = 20, train_share = 0.7, leave_one_out = FALSE, k_folds = 5)
stability_at <- list()
stability_check <- function(task, key, run, own, figure) {
  st <- stability_settings(task, key); want <- c(quoted_at, own)
  if (!is.null(st)) {
    mine[[key]] <<- run(st); stability_at[[key]] <<- st
    say("\nStability, %s, seeds %.0f to %.0f (%s)", task, st$first_seed, (st$first_seed + st$seeds - 1) %% two32, figure)
    for (m in names(mine[[key]]$summary)) with(mine[[key]]$summary[[m]], say("  %-7s selected %3d of %d   cross-validated median %.4f (%.4f to %.4f)   holdout median %.4f (%.4f to %.4f)", m, mine[[key]]$selected[[m]], as.integer(st$seeds),
      cv$median, cv$lowest, cv$highest, holdout$median, holdout$lowest, holdout$highest))
    if (isTRUE(all.equal(unlist(st[names(want)]), unlist(want)))) return(mine[[key]])
  }
  run(want)
}
quoted_reg <- stability_check("regression", "part3.stability", stability_regression, list(interior_knots = 3, knn_k = 15), "Figures 3.8 and 3.9")
quoted_cls <- stability_check("classification", "part7.stability", stability_classification, list(threshold = 0.5, knn_k = 25), "Figure 7.5")
seeds <- list(knn_last = quoted_reg$highest_cv_error$knn, degree_1_selected = quoted_reg$selected$deg1, classifier_selected = quoted_cls$selected)
seeds_agree <- seeds$knn_last == 20 && seeds$degree_1_selected == 18 && min(unlist(quoted_cls$selected)) >= 1
cat("\nThe counts that the text quotes, seeds 381 to 400, 70% training rows, K = 5\n")
say("  k-nearest neighbors last by cross-validated error: %d of 20 (text: always)", seeds$knn_last)
say("  degree 1 selected: %d times (text: 18)", seeds$degree_1_selected)
say("  classifier selected: %s (text: each at least once)", paste(substr(cls_models, 1, 2), unlist(quoted_cls$selected), collapse = ", "))
say("  %s the text", if (seeds_agree) "agrees with" else "DIFFERS from")
# The page's "Try this" buttons go to seeds 384 and 386, where another model than seed 381's is selected.
at_seed <- function(quoted, seed) unlist(quoted$selected_by_seed)[seed - 380]
seeds$regression_at_384 <- at_seed(quoted_reg, 384); seeds$classification_at_386 <- at_seed(quoted_cls, 386)
buttons_agree <- seeds$regression_at_384 != at_seed(quoted_reg, 381) && seeds$classification_at_386 != at_seed(quoted_cls, 381)
say("  The seeds of the \"Try this\" buttons: %s at 384 against %s at 381, and %s at 386 against %s at 381: %s", seeds$regression_at_384, at_seed(quoted_reg, 381), seeds$classification_at_386, at_seed(quoted_cls, 381),
    if (buttons_agree) "another model is selected" else "the selected model DOES NOT CHANGE")
mine$text.seeds_381_to_400 <- seeds

# Part 6's text also counts the clock settings, which the page doesn't compute.
clock_counts <- table(paste(games$base_seconds, games$increment_seconds))
mine$text.clock_settings <- list(settings = length(clock_counts), under_10_games = sum(clock_counts < 10))
clocks_agree <- length(clock_counts) == 53 && sum(clock_counts < 10) == 42
say("\nClock settings in the classification data: %d, of which %d have fewer than 10 games (text: 53 and 42): %s the text", length(clock_counts), sum(clock_counts < 10), if (clocks_agree) "agrees with" else "DIFFERS from")

# ================================================================ SAVE, AND CHECK AGAINST THE PAGE
if (!is.null(save_to)) {
  out <- mine
  out$part3.benchmark$settings <- list(interior_knots = knots, knn_k = reg_k)
  out$part3.gradient_descent$settings <- gd
  for (i in seq_along(maps)) out$part3.gradient_descent$maps[[i]]$start <- starts[[i]]
  out$part7.holdout$threshold <- at
  for (key in names(stability_at)) out[[key]]$settings <- stability_at[[key]]
  saved <- lapply(settings, function(s) list(seed = s$seed, train_share = s$share / 100, k = s$k, leave_one_out = s$k == "n"))
  jsonlite::write_json(list(source = "scripts/replication.R", settings = saved, results = out), save_to, auto_unbox = TRUE, digits = NA, na = "null", null = "null")
  say("\nSaved to %s", save_to)
}
# Walk through this script's results beside the page's, and return every value's difference.
compare <- function(mine, theirs, path) {
  if (is.list(mine) && !is.null(names(mine))) return(unlist(lapply(names(mine), function(k) {
    if (!k %in% names(theirs)) stop(path, ".", k, " is missing in the file: export results.json from the current page")
    compare(mine[[k]], theirs[[k]], paste0(path, ".", k))
  })))
  if (is.list(mine) || length(mine) > 1) {
    if (length(mine) != length(theirs)) stop(sprintf("%s: %d values here, %d on the page", path, length(mine), length(theirs)))
    return(unlist(lapply(seq_along(mine), function(i) compare(mine[[i]], theirs[[i]], paste0(path, "[", i - 1, "]")))))
  }
  theirs <- unlist(theirs)
  gap <- if (is.null(theirs) || is.na(mine)) (if (is.null(theirs) && is.na(mine)) 0 else Inf)        # an empty band has no mean
    else if (is.character(mine)) (if (mine == theirs) 0 else Inf) else abs(mine - theirs) / max(abs(theirs), 1e-6)
  setNames(gap, path)
}
# The path of every number in a results file.
numbers <- function(value, path) {
  if (is.list(value)) {
    at <- if (is.null(names(value))) paste0("[", seq_along(value) - 1, "]") else paste0(".", names(value))
    return(unlist(lapply(seq_along(value), function(i) numbers(value[[i]], paste0(path, at[i])))))
  }
  if (is.numeric(value)) path
}
passed <- seeds_agree && buttons_agree && clocks_agree
if (!is.null(page) && !all(c("part3.stability", "part7.stability") %in% names(page$results))) cat("\nThe Stability panels had not both been run when the file was exported, so the ones that had not are not compared.\n")
if (!is.null(page)) {
  cat("\nAgainst the page (largest relative difference; 5e-04 is three significant digits)\n")
  total <- 0; checked <- NULL
  for (key in names(mine)) {
    if (!key %in% names(page$results)) {
      if (startsWith(key, "text.")) next                                  # counts the page has only in its text, checked above
      stop(key, " is missing in the file: export results.json from the current page")
    }
    gaps <- compare(mine[[key]], page$results[[key]], key); ok <- max(gaps) < 5e-4; passed <- passed && ok
    total <- total + length(gaps); checked <- c(checked, names(gaps))
    say("  %-24s %5d values  %.1e  %s", key, length(gaps), max(gaps), if (ok) "agrees" else paste("DIFFERS at", names(which.max(gaps))))
  }
  rest <- setdiff(substring(numbers(page$results, ""), 2), checked)
  if (length(rest)) say("  Not compared: %s numbers in the file that are settings, tuning grids, solver diagnostics or repeats of what is on screen.", format(length(rest), big.mark = ","))
  cat("  Not in the file, so not compared: the tooltips of single games and curve points, the axis limits in captions, and the data cards' counts from the full download.\n")
  cat(if (passed) sprintf("All %s values compared agree with the page to three significant digits.\n", format(total, big.mark = ",")) else "Some values DIFFER from the page or from the text.\n")
}
quit(status = if (passed) 0 else 1)
