"""Reproduce the results shown in index.html, outside the browser.

Regression (Parts 1-4): predict White's average centipawn loss, white_acpl.
Classification (Parts 5-8): predict whether White wins, white_win.

    python3 scripts/replication.py [partition.csv] [results.json]

Both files are optional and come from the buttons at the end of the page.
- partition.csv: the training rows and folds. The script loads them, rebuilds the same
  partition from the seed, and stops if the two differ. Without a path it looks for
  data/check/partition.csv; without that file it uses the partition rebuilt from the seed.
- results.json: every value on the page, to compare with this script's. The file that
  "Rscript scripts/replication.R --save r.json" writes works too, and compares Python with R.
The seed, training share and K come from these files, and are the page's defaults without them.
The data are data/clean/acpl.csv and data/clean/games.csv. Draws are counted in
data/raw/games_raw_sample.csv, because white_win does not separate them from Black wins, and
the worked example (Figure 1.4) is the first game of data/raw/acpl_raw_sample.csv.

Needs numpy, pandas, scipy and scikit-learn. Every model is coded here by hand;
scikit-learn only checks the penalized linear and logit fits (last section).
"""

import json
import math
import re
import sys
from functools import cmp_to_key
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import log_ndtr, ndtr, ndtri
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------- settings
SETTINGS = {
    "regression": {"seed": 381, "share": 70, "k": 5},        # share in percent; k folds, or "n" for leave-one-out
    "classification": {"seed": 381, "share": 70, "k": 5},
}
KNOTS, REG_K = 3, 15                  # the spline's interior knots and segment 4's k
CLS_K, THRESHOLD = 25, 0.5            # M4's k; predict a White win when p >= threshold
TOLERANCE = 0.01                      # selection: within 1% of the best, prefer fewer parameters
TUNE_LOO_K = 10                       # folds for tuning when the benchmark uses leave-one-out
LAMBDAS = [0.0] + [float(f"{10 ** (j / 10 - 3):.12g}") for j in range(51)]    # 0, then 0.001 to 100
KNOT_GRID = list(range(6))
REG_K_GRID = list(range(1, 202, 2))
CLS_K_GRID = REG_K_GRID

files = {Path(a).suffix: Path(a) for a in sys.argv[1:]}
PAGE = None
if ".json" in files:
    PAGE = json.loads(files[".json"].read_text(encoding="utf-8"))
    for task, s in PAGE["settings"].items():
        SETTINGS[task] = {"seed": s["seed"], "share": round(100 * s["train_share"]), "k": "n" if s["leave_one_out"] else s["k"]}
    KNOTS = PAGE["results"]["part3.benchmark"]["settings"]["interior_knots"]
    REG_K = PAGE["results"]["part3.benchmark"]["settings"]["knn_k"]
EXPORT, export_path = None, files.get(".csv", ROOT / "data/check/partition.csv")
if ".csv" in files or export_path.exists():
    EXPORT = pd.read_csv(export_path)
    for task, rows in EXPORT.groupby("task"):
        first = rows.iloc[0]
        found = {"seed": int(first["seed"]), "share": round(100 * first["train_share"]), "k": "n" if first["k"] == len(rows) else int(first["k"])}
        if PAGE and found != SETTINGS[task]:
            sys.exit(f"{export_path} was exported at other {task} settings than {files['.json']}: {found} against {SETTINGS[task]}. Give the partition.csv exported at the same settings.")
        SETTINGS[task] = found
MINE = {}                             # this script's results, under the page's own keys


# ---------------------------------------------------------------- partition and folds
def mulberry32(seed):
    """The page's random numbers: a 32-bit generator with the same stream for the same seed."""
    a, mask = seed & 0xFFFFFFFF, 0xFFFFFFFF
    while True:
        a = (a + 0x6D2B79F5) & mask
        t = ((a ^ (a >> 15)) * (a | 1)) & mask
        t = ((t + (((t ^ (t >> 7)) * (t | 61)) & mask)) & mask) ^ t
        yield (t ^ (t >> 14)) / 4294967296


def shuffle(items, rng):
    """Fisher-Yates, from the last item down."""
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = int(next(rng) * (i + 1))
        items[i], items[j] = items[j], items[i]
    return items


def make_partition(n, seed, share, k):
    """The first share of the shuffled rows train. The same stream then shuffles the training
    rows, which are dealt into folds like cards. Rows are numbered from 0."""
    rng = mulberry32(seed)
    order = shuffle(range(n), rng)
    n_train = int(n * share / 100 + 0.5)
    train, holdout = sorted(order[:n_train]), sorted(order[n_train:])
    dealt = train if k == "n" else shuffle(train, rng)
    count = n_train if k == "n" else k
    return {"train": np.array(train), "holdout": np.array(holdout), "folds": [np.array(sorted(dealt[f::count])) for f in range(count)]}


def splits(part):
    """(estimation rows, left-out rows) for every fold."""
    return [(np.setdiff1d(part["train"], left), left) for left in part["folds"]]


def load_partition(n, task):
    """The partition exported from the page. Its rows and folds are numbered from 1."""
    rows = EXPORT[EXPORT["task"] == task]
    row, fold = rows["row"].to_numpy() - 1, rows["fold"].to_numpy() - 1
    return {"train": np.sort(row), "holdout": np.setdiff1d(np.arange(n), row), "folds": [np.sort(row[fold == f]) for f in range(fold.max() + 1)]}


def partitions(n, task):
    """The benchmark's partition, and the one used for tuning."""
    s = SETTINGS[task]
    part = make_partition(n, s["seed"], s["share"], s["k"])
    if EXPORT is not None:
        loaded = load_partition(n, task)
        same = all(np.array_equal(loaded[k], part[k]) for k in ("train", "holdout")) and \
            len(loaded["folds"]) == len(part["folds"]) and all(map(np.array_equal, loaded["folds"], part["folds"]))
        if not same:
            sys.exit(f"{export_path}: the {task} rows or folds differ from the partition rebuilt from seed {s['seed']}")
        part = loaded
        print(f"Partition, {task}: {len(part['train'])} training rows in {len(part['folds'])} folds loaded from {export_path.name}; they match the partition rebuilt from seed {s['seed']}")
    else:
        print(f"Partition, {task}: rebuilt from seed {s['seed']} (no partition.csv)")
    return part, make_partition(n, s["seed"], s["share"], TUNE_LOO_K) if s["k"] == "n" else part


# ---------------------------------------------------------------- shared tools
def summary(x):
    x = np.asarray(x, float)
    return {"n": len(x), "mean": x.mean(), "median": np.median(x), "sd": x.std(ddof=1), "min": x.min(), "max": x.max()}


def band_averages(x, y, k=10):
    """The mean of y in k equal-width bands of x (Figure 1.3)."""
    lo, w = x.min(), (x.max() - x.min()) / k
    band = np.minimum(k - 1, np.floor((x - lo) / w + 1e-9))
    return [{"from": lo + b * w, "to": lo + (b + 1) * w, "n": int((band == b).sum()), "mean": y[band == b].mean() if (band == b).any() else None} for b in range(k)]


def bin_edges(x, full=False):
    """The page's histogram bins over the 1st to 99th percentiles, or over the full range: a step of 1, 2 or 5 times a power of ten."""
    lo, hi = (x.min(), x.max()) if full else np.quantile(x, [0.01, 0.99])
    raw = (hi - lo) / min(30, max(8, np.ceil(np.log2(len(x)) + 1)))
    power = 10 ** np.floor(np.log10(raw))
    step = power * (10 if raw / power >= 7.5 else 5 if raw / power >= 3.5 else 2 if raw / power >= 1.5 else 1)
    edges = [np.floor(lo / step) * step]
    while edges[-1] <= hi:
        edges.append(float(f"{edges[-1] + step:.12g}"))
    return np.array(edges)


def bin_counts(x, edges):
    """Values in each bin: [a, b), with the last one closed. Values beyond the edges are left out."""
    return np.histogram(x, edges)[0]


def setting_averages(x, y):
    """The mean of y at each value of x, and how many values hold fewer than 20 games (Figure 1.3, the clock inputs)."""
    rows = [{"setting": v, "n": int((x == v).sum()), "mean": y[x == v].mean()} for v in np.unique(x)]
    rare = [r["n"] for r in rows if r["n"] < 20]
    return {"settings": rows, "rare_settings": len(rare), "rare_games": sum(rare)}


def win_rate(won):
    """Games, White wins and White's win rate in one group."""
    return {"n": len(won), "wins": int(won.sum()), "rate": won.mean() if len(won) else None}


def fold_scores(fold_acc, part):
    """Every model's cross-validated accuracy as a whole number: the games right in each fold, scaled up to a
    fold size that all the folds divide. Models are compared by it, so an exact tie is a tie."""
    sizes = [len(f) for f in part["folds"]]
    common = math.lcm(*sizes)
    return {m: sum(round(a * n) * (common // n) for a, n in zip(v, sizes)) for m, v in fold_acc.items()}


def tuned_ranking(settings, before, after, names, sign, tie):
    """The models from best to worst, as benchmarked and tuned. settings lists (model, penalty) in the order of
    before and after; sign is 1 when lower is better. A penalized model enters with its better penalty. Values
    within tie of each other are equal: ridge is named, and the models keep the order of names."""
    ids, first, last, label = list(names), {}, {}, {}
    for (m, penalty), b, a in zip(settings, before, after):
        first.setdefault(m, b)
        if m not in last or sign * (a - last[m]) < -tie:
            last[m], label[m] = a, names[m] + (f", {penalty}" if penalty else "")
    best_first = lambda cv: sorted(ids, key=cmp_to_key(lambda a, b: ids.index(a) - ids.index(b) if abs(cv[a] - cv[b]) <= tie else sign * (cv[a] - cv[b])))
    one, two = best_first(first), best_first(last)
    return {"before": one, "tuned": [label[m] for m in two], "changed": one != two}


def least_squares(X, y, w=None):
    """Least squares by QR; optional weights."""
    r = np.ones(len(y)) if w is None else np.sqrt(w)
    Q, R = np.linalg.qr(X * r[:, None])
    return np.linalg.solve(R, Q.T @ (y * r))


def add_intercept(X):
    return np.column_stack([np.ones(len(X)), X])


def signal(b0, slopes, Z):
    """b0 + sum of slope x input, one input at a time and the intercept last, as on the page.
    Do not replace this with a matrix product: it can round two identical rows differently,
    which breaks exact ties between games and moves an AUC in the fifth decimal."""
    s = np.zeros(len(Z))
    for j in range(Z.shape[1]):
        s = s + slopes[j] * Z[:, j]
    return b0 + s


class Inputs:
    """A task's inputs, with time_class as two indicators (blitz is the baseline). They are
    standardized with the mean and SD (n - 1) of the rows a model is estimated on."""

    def __init__(self, data, numeric):
        self.names = numeric + ["bullet", "rapid_classical"]
        self.X = np.column_stack([data[v].to_numpy(float) for v in numeric] +
                                 [(data["time_class"] == c).to_numpy(float) for c in ("bullet", "rapid_classical")])

    def scale(self, rows):
        return self.X[rows].mean(axis=0), self.X[rows].std(axis=0, ddof=1)

    def z(self, rows, scale):
        return (self.X[rows] - scale[0]) / scale[1]


def original_units(beta, scale):
    """Coefficients on standardized inputs, rewritten in the inputs' own units."""
    slopes = beta[1:] / scale[1]
    return np.concatenate([[beta[0] - np.sum(slopes * scale[0])], slopes])


def knn_predict(inputs, y, est, rows, ks):
    """k-nearest neighbors for every k in ks: the mean output of the k closest estimation rows.
    The distance uses the raw differences divided by each input's SD, so rows equally far from
    a game tie exactly; a tie goes to the row that comes first in the data."""
    X, inv, out = inputs.X[est], 1 / inputs.scale(est)[1], np.empty((len(ks), len(rows)))
    for t, q in enumerate(inputs.X[rows]):
        d = np.zeros(len(est))
        for j in range(X.shape[1]):
            u = (X[:, j] - q[j]) * inv[j]
            d += u * u
        total = np.cumsum(y[est][np.argsort(d, kind="stable")])
        out[:, t] = [total[min(k, len(est)) - 1] / min(k, len(est)) for k in ks]
    return out


def ridge(Xc, yc, w, lam):
    """Minimize (1/n) sum w (yc - Xc b)^2 + lam sum b^2: least squares with p extra rows sqrt(n lam) I."""
    n, p = Xc.shape
    if lam == 0:
        return least_squares(Xc, yc, w)
    return least_squares(np.vstack([Xc, np.sqrt(n * lam) * np.eye(p)]), np.concatenate([yc, np.zeros(p)]), np.concatenate([w, np.ones(p)]))


def lasso(Xc, yc, w, lam, start):
    """Minimize (1/n) sum w (yc - Xc b)^2 + lam sum |b| by coordinate descent."""
    n, p = Xc.shape
    S, s, b = (Xc * w[:, None]).T @ Xc / n, (Xc * w[:, None]).T @ yc / n, start.copy()
    for _ in range(100000):
        moved = 0.0
        for j in range(p):
            u = s[j] - S[j] @ b + S[j, j] * b[j]
            v = np.sign(u) * max(abs(u) - lam / 2, 0) / S[j, j]
            moved, b[j] = max(moved, abs(v - b[j])), v
        if moved <= 1e-12:
            return b
    raise RuntimeError("coordinate descent did not converge")


def penalized_step(Z, y, w, lam, penalty, start):
    """One penalized (weighted) least-squares problem. The intercept is not penalized: center
    the columns and the output, solve for the slopes, then give the intercept its best value."""
    xbar, ybar = (w[:, None] * Z).sum(axis=0) / w.sum(), (w * y).sum() / w.sum()
    b = ridge(Z - xbar, y - ybar, w, lam) if penalty == "ridge" else lasso(Z - xbar, y - ybar, w, lam, start)
    return np.concatenate([[ybar - b @ xbar], b])


def linear_path(Z, y, penalty):
    """Ridge or lasso at every lambda, for C(b) = the mean squared error."""
    path, b, ones = {}, np.zeros(Z.shape[1] + 1), np.ones(len(y))
    for lam in reversed(LAMBDAS):
        b = path[lam] = penalized_step(Z, y, ones, lam, penalty, b[1:])
    return [path[lam] for lam in LAMBDAS]


# ---------------------------------------------------------------- logit and probit
def terms(link, eta, y):
    """Each game's log-likelihood, its slope and minus its second derivative in eta."""
    if link == "logit":
        p = 1 / (1 + np.exp(-eta))
        return y * eta - np.logaddexp(0, eta), y - p, p * (1 - p)
    q = 2 * y - 1
    log_p = log_ndtr(q * eta)
    lam = q * np.exp(-0.5 * eta ** 2 - 0.5 * np.log(2 * np.pi) - log_p)
    return log_p, lam, lam * (lam + eta)


def probability(link, eta):
    return eta if link == "lpm" else 1 / (1 + np.exp(-eta)) if link == "logit" else ndtr(eta)


def newton(Z, y, link, lam=0.0, penalty="ridge", start=None):
    """Newton-Raphson on C(b) = -(1/n) log-likelihood, plus lam sum b^2 or lam sum |b|. Each
    step is a weighted least-squares problem on the working response, with 2 lam in place of
    lam because the second-order approximation carries a factor 1/2. A step that would raise
    the cost is halved. Stops after the first step that moves no coefficient by 1e-8. Returns the
    coefficients, and each step's largest change and C(b)."""
    def cost(b):
        size = np.sum(b[1:] ** 2) if penalty == "ridge" else np.sum(np.abs(b[1:]))
        return -terms(link, signal(b[0], b[1:], Z), y)[0].sum() / len(y) + lam * size

    b, trace = np.zeros(Z.shape[1] + 1) if start is None else start, []
    for _ in range(100):
        eta = signal(b[0], b[1:], Z)
        _, s, w = terms(link, eta, y)
        target, move, old = penalized_step(Z, eta + s / w, w, 2 * lam, penalty, b[1:]), 1.0, cost(b)
        while cost(b + move * (target - b)) > old + 1e-12 and move > 2 ** -20:
            move /= 2
        new = target if move == 1 else b + move * (target - b)
        trace.append((np.max(np.abs(new - b)), -terms(link, signal(new[0], new[1:], Z), y)[0].mean()))
        b = new
        if trace[-1][0] < 1e-8:
            return b, trace
    raise RuntimeError("Newton-Raphson did not converge")


def classifier_path(Z, y, model, penalty):
    """The coefficients at every lambda, and Newton-Raphson's number of steps for each."""
    if model == "lpm":
        return linear_path(Z, y, penalty), None
    path, steps, b = {}, {}, None
    for lam in reversed(LAMBDAS):
        b, trace = newton(Z, y, model, lam, penalty, b)
        path[lam], steps[lam] = b, len(trace)
    return [path[lam] for lam in LAMBDAS], [steps[lam] for lam in LAMBDAS]


# ================================================================ REGRESSION
acpl = pd.read_csv(ROOT / "data/clean/acpl.csv")
REG_NUMERIC = ["white_rating", "black_rating", "n_moves", "base_seconds", "increment_seconds"]
reg, reg_y, rating = Inputs(acpl, REG_NUMERIC), acpl["white_acpl"].to_numpy(float), acpl["white_rating"].to_numpy(float)
rmse = lambda pred, rows: np.sqrt(np.mean((pred - reg_y[rows]) ** 2))
mse = lambda pred, rows: np.mean((pred - reg_y[rows]) ** 2)

print("Part 1. Regression: the data")
columns = ["white_acpl"] + REG_NUMERIC
corr = np.corrcoef(acpl[columns].to_numpy(float).T)
MINE["part1.summary"] = {c: summary(acpl[c]) for c in columns}
MINE["part1.correlation"] = {"matrix": corr, "key_input_r": corr[0][1 + np.argmax(np.abs(corr[0][1:]))]}
MINE["part1.band_averages"] = {c: band_averages(acpl[c].to_numpy(float), reg_y) for c in REG_NUMERIC}
MINE["part1.time_class_counts"] = {c: int((acpl["time_class"] == c).sum()) for c in ("bullet", "blitz", "rapid_classical")}
MINE["part1.distinct_values"] = {c: acpl[c].nunique() for c in columns}
MINE["part1.histograms"] = {}
for c in columns:                                                        # Figure 1.1
    x = acpl[c].to_numpy(float)
    MINE["part1.histograms"][c] = {"edges": bin_edges(x, full=True), "counts": bin_counts(x, bin_edges(x, full=True))}
MINE["part1.clock_averages"] = {c: setting_averages(acpl[c].to_numpy(float), reg_y) for c in ("base_seconds", "increment_seconds")}
for c, r in zip(columns, corr[0]):
    s = MINE["part1.summary"][c]
    print(f"  {c:18s} mean {s['mean']:9.2f}  median {s['median']:8.2f}  SD {s['sd']:7.2f}  r with white_acpl {r:+.3f}")
# Figure 1.4: the first game of the raw sample. An evaluation follows each move, White's and Black's in turn, in pawns
# from White's side; a forced mate ("#3", "#-3") counts as the cap. White's first move has no evaluation before it.
movetext = pd.read_csv(ROOT / "data/raw/acpl_raw_sample.csv", usecols=["movetext"], nrows=1)["movetext"][0]
evals = [(-1000 if v[1] == "-" else 1000) if v[0] == "#" else max(-1000, min(1000, round(100 * float(v)))) for v in re.findall(r"\[%eval (\S+?)\]", movetext)]
losses = [max(0, evals[i - 1] - evals[i]) for i in range(2, len(evals), 2)]
MINE["part1.example_game"] = {"row": 1, "evaluations": evals, "losses": losses, "sum_of_losses": sum(losses), "scored_moves": len(losses), "moves_without_loss": losses.count(0), "white_acpl": sum(losses) / len(losses)}
if abs(sum(losses) / len(losses) - reg_y[0]) > 1e-9:
    sys.exit("The first game of data/raw/acpl_raw_sample.csv does not give the white_acpl of row 1 in data/clean/acpl.csv")
print(f"  Row 1 worked (Figure 1.4): {sum(losses)} centipawns lost over {len(losses)} scored moves = {sum(losses) / len(losses):.4f}")
print("  white_acpl by band of white_rating (Figure 1.3):", ", ".join("none" if b["mean"] is None else f"{b['mean']:.2f}" for b in MINE["part1.band_averages"]["white_rating"]))
for c, a in MINE["part1.clock_averages"].items():
    print(f"  white_acpl by {c} (Figure 1.3, settings with 20 games or more):", ", ".join(f"{b['setting']:.0f}: {b['mean']:.2f}" for b in a["settings"] if b["n"] >= 20))


# ---------------------------------------------------------------- the models of Part 2
def poly_columns(z, degree):
    return np.column_stack([z ** j for j in range(degree + 1)])


def spline_columns(z, xi):
    """The natural cubic spline basis (Elements of Statistical Learning, eq. 5.4-5.5)."""
    cube = lambda u: np.maximum(u, 0) ** 3
    d = lambda k: (cube(z - xi[k]) - cube(z - xi[-1])) / (xi[-1] - xi[k])
    return np.column_stack([np.ones(len(z)), z] + [d(k) - d(len(xi) - 2) for k in range(len(xi) - 2)])


def fit_key(rows, columns_of):
    """Least squares on functions of z, White's rating standardized with the rows' mean and SD."""
    m, sd = rating[rows].mean(), rating[rows].std(ddof=1)
    beta = least_squares(columns_of((rating[rows] - m) / sd, m, sd), reg_y[rows])
    return {"beta": beta, "mean": m, "sd": sd, "params": len(beta), "predict": lambda rs: columns_of((rating[rs] - m) / sd, m, sd) @ beta,
            "curve": lambda ratings: columns_of((np.asarray(ratings, float) - m) / sd, m, sd) @ beta}


def fit_poly(rows, degree):
    return fit_key(rows, lambda z, m, sd: poly_columns(z, degree))


def fit_spline(rows, interior):
    """Knots: the rows' lowest and highest rating, and evenly spaced quantiles; ties are dropped."""
    probs = np.arange(interior + 2) / (interior + 1)
    knots = np.unique(np.quantile(rating[rows], probs))
    fit = fit_key(rows, lambda z, m, sd: spline_columns(z, (knots - m) / sd))
    return {**fit, "knots": knots, "knots_z": (knots - fit["mean"]) / fit["sd"], "probs": probs[1:-1], "dropped": interior + 2 - len(knots)}


def fit_linear(rows):
    scale = reg.scale(rows)
    beta = least_squares(add_intercept(reg.z(rows, scale)), reg_y[rows])
    return {"beta": beta, "scale": scale, "params": len(beta), "predict": lambda rs: signal(beta[0], beta[1:], reg.z(rs, scale))}


def fit_knn(rows, k):
    return {"params": len(rows) / k, "predict": lambda rs: knn_predict(reg, reg_y, rows, rs, [k])[0]}


part, tune_part = partitions(len(acpl), "regression")
reg_train = part["train"]
train, hold = part["train"], part["holdout"]
REG_MODELS = [(f"deg{d}", f"Degree {d}", lambda rows, d=d: fit_poly(rows, d)) for d in (1, 2, 3, 4)] + [
    ("spline", "Natural cubic spline", lambda rows: fit_spline(rows, KNOTS)),
    ("linear", "Multivariate linear", fit_linear),
    ("knn", "Multivariate k-nearest neighbors", lambda rows: fit_knn(rows, REG_K))]
fits = {i: f(train) for i, _, f in REG_MODELS}

s = SETTINGS["regression"]
print(f"\nPart 2. Regression: the models (seed {s['seed']}, {len(train)} training games)")
for i in ("deg1", "deg2", "deg3", "deg4", "spline", "linear"):
    print(f"  {i:7s}", " ".join(f"{b:.4f}" for b in fits[i]["beta"]))
MINE["part2.models"] = {
    "estimated_on": {"n_train": len(train)},
    "key_input": {"mean": fits["deg1"]["mean"], "sd": fits["deg1"]["sd"]},
    "polynomials": [{"degree": d, "parameters": d + 1, "beta": fits[f"deg{d}"]["beta"]} for d in (1, 2, 3, 4)],
    "spline": {"quantile_probs": fits["spline"]["probs"], "knots": fits["spline"]["knots"], "knots_z": fits["spline"]["knots_z"], "knots_dropped": fits["spline"]["dropped"],
               "parameters": fits["spline"]["params"], "beta": fits["spline"]["beta"]},
    "linear": {"parameters": fits["linear"]["params"], "beta_standardized": fits["linear"]["beta"], "beta_original_units": original_units(fits["linear"]["beta"], fits["linear"]["scale"]),
               "input_mean": reg.scale(train)[0], "input_sd": reg.scale(train)[1]},
    "knn": {"k": REG_K, "effective_parameters": len(train) / REG_K, "input_mean": reg.scale(train)[0], "input_sd": reg.scale(train)[1]}}

print(f"\nPart 3. Regression: the benchmark (RMSE in centipawns, K = {len(part['folds'])})")


def cross_validate_regression(part):
    """Every fold's MSE and the cross-validated RMSE, the square root of their mean, of all seven models."""
    fold_mse = {i: [mse(f(est)["predict"](left), left) for est, left in splits(part)] for i, _, f in REG_MODELS}
    return fold_mse, {i: np.sqrt(np.mean(v)) for i, v in fold_mse.items()}


def select_regression(cv, params):
    """Within 1% of the lowest error, the fewest parameters, then the lowest error."""
    return min((i for i in cv if cv[i] <= min(cv.values()) * (1 + TOLERANCE)), key=lambda i: (params[i], cv[i]))


fold_mse, cv = cross_validate_regression(part)
params = {i: fits[i]["params"] for i in fits}
selected = select_regression(cv, params)
degree = min((1, 2, 3, 4), key=lambda d: cv[f"deg{d}"])
rows3 = []
for i, label, _ in REG_MODELS:                                           # the holdout rows only report
    e = [rmse(fits[i]["predict"](train), train), cv[i], rmse(fits[i]["predict"](hold), hold)]
    rows3.append({"id": i, "effective_parameters" if i == "knn" else "parameters": params[i], "in_sample_rmse": e[0], "cv_rmse": e[1], "holdout_rmse": e[2]})
    if len(part["folds"]) <= 10:                                         # the page lists fold errors up to K = 10
        rows3[-1]["fold_mse"] = fold_mse[i]
    print(f"  {label:33s} parameters {params[i]:5.1f}  expected in-sample {e[0]:.4f}  cross-validated {e[1]:.4f}  holdout {e[2]:.4f}{'  <- selected' if i == selected else ''}")
average = reg_y[train].mean()                                            # the line under the table: the average as every prediction
baseline = {"in_sample_rmse": rmse(average, train), "cv_rmse": np.sqrt(np.mean([mse(reg_y[est].mean(), left) for est, left in splits(part)])), "holdout_rmse": rmse(average, hold)}
print(f"  {'Predicting the training average':50s}  expected in-sample {baseline['in_sample_rmse']:.4f}  cross-validated {baseline['cv_rmse']:.4f}  holdout {baseline['holdout_rmse']:.4f}")
MINE["part3.fold_rmse"] = {"folds": len(part["folds"])}                      # Figure 3.1's lower chart; none for leave-one-out
if len(part["folds"]) <= 10:
    MINE["part3.fold_rmse"]["rmse"] = {f"deg{d}": np.sqrt(fold_mse[f"deg{d}"]) for d in (1, 2, 3, 4)}
MINE["part3.cv_gaps"] = {"within_1_percent": TOLERANCE * min(cv.values()), "gap": {i: v - min(cv.values()) for i, v in cv.items()}}     # Figure 3.2's dot plot
MINE["part2.powers"] = {"largest_z4": np.max(np.abs(fits["spline"]["knots_z"])) ** 4}
MINE["part3.benchmark"] = {"rows": rows3, "predict_training_average": baseline, "optimal_degree": degree, "lowest_cv": min(cv, key=cv.get), "selected": selected}


def gradient_descent(d, free, start, eta, tol, max_steps):
    """b <- b - eta grad C(b) over two coefficients; the others stay at their least-squares values."""
    fit = fit_poly(train, d)
    X = poly_columns((rating[train] - fit["mean"]) / fit["sd"], d)
    G, c, q = X.T @ X / len(train), X.T @ reg_y[train] / len(train), np.mean(reg_y[train] ** 2)

    def full(b):
        beta = fit["beta"].copy()
        beta[free] = b
        return beta
    cost = lambda b: q - 2 * c @ full(b) + full(b) @ G @ full(b)
    grad = lambda b: 2 * (G @ full(b) - c)[free]
    b, first, status, steps = np.array(start, float), cost(start), "converged", 0
    while np.linalg.norm(grad(b)) >= tol:
        if steps == max_steps:
            status = "limit"
            break
        b, steps = b - eta * grad(b), steps + 1
        if not np.isfinite(cost(b)) or cost(b) > first * (1 + 1e-9):
            status = "diverged"
            break
    solution = fit["beta"][free]
    held = {f"beta{j}": v for j, v in enumerate(fit["beta"]) if j not in free}
    return {"degree": d, "held": held, "status": status, "steps": steps, "stop": b, "cost_at_stop": cost(b), "gradient_norm_at_stop": np.linalg.norm(grad(b)), "least_squares": solution, "cost_min": cost(solution),
            "distance_from_least_squares": np.linalg.norm(b - solution), "eta_limit": 1 / np.linalg.eigvalsh(G[np.ix_(free, free)])[-1]}


gd = {"eta": 0.1, "tolerance": 0.001, "max_steps": 10000}
starts = [[0, 0], [0, 0]]
if PAGE:
    saved = PAGE["results"]["part3.gradient_descent"]
    gd, starts = saved["settings"], [m["start"] for m in saved["maps"]] + [[0, 0]]
maps = [(1, [0, 1])] + ([(degree, [1, 2])] if degree >= 2 else [])       # no second map when degree 1 is optimal
MINE["part3.gradient_descent"] = {"maps": [gradient_descent(d, free, st, gd["eta"], gd["tolerance"], gd["max_steps"]) for (d, free), st in zip(maps, starts)]}
for (d, free), m in zip(maps, MINE["part3.gradient_descent"]["maps"]):
    print(f"  Gradient descent, degree {d}, (b{free[0]}, b{free[1]}): {m['status']} after {m['steps']} steps at ({m['stop'][0]:.4f}, {m['stop'][1]:.4f}); least squares ({m['least_squares'][0]:.4f}, {m['least_squares'][1]:.4f})")

shape = dict.fromkeys(("mean_z2", "mean_z3", "mean_z4", "tilt_degrees"))          # Figure 3.5's caption; no map when degree 1 is optimal
if degree >= 2:
    z = (rating[train] - rating[train].mean()) / rating[train].std(ddof=1)
    z2, z3, z4 = (np.mean(z ** p) for p in (2, 3, 4))
    tilt = abs(np.degrees(0.5 * np.arctan2(2 * z3, z2 - z4))) % 90
    shape = {"mean_z2": z2, "mean_z3": z3, "mean_z4": z4, "tilt_degrees": min(tilt, 90 - tilt)}
MINE["part3.map_shape"] = shape


# ---------------------------------------------------------------- Part 4
def key_design(rows, est):
    """z, z^2, ..., z^degree, with z standardized on the estimation rows and not standardized again."""
    return poly_columns((rating[rows] - rating[est].mean()) / rating[est].std(ddof=1), degree)[:, 1:]


def reg_curve(grid, predict):
    """predict(estimation rows, rows) gives one prediction per grid value. The lowest
    cross-validated error is the tuned value (the first on a tie)."""
    folds = np.array([[mse(p, left) for p in predict(est, left)] for est, left in splits(tune_part)]).T
    c = np.sqrt(folds.mean(axis=1))
    i = int(np.argmin(c))
    holdout = [rmse(p, hold) for p in predict(train, hold)]              # reported at every setting, used for none
    return {"fold_mse": folds, "cv_rmse": c, "in_sample_rmse": [rmse(p, train) for p in predict(train, train)], "holdout_rmse": holdout,
            "tuned_index": i, "tuned_value": grid[i], "holdout_rmse_tuned": holdout[i]}


part4 = {}
for model, design in (("polynomial", key_design), ("linear", lambda rows, est: reg.z(rows, reg.scale(est)))):
    part4[model] = {}
    for penalty in ("ridge", "lasso"):
        def predict(est, rows):
            Z = design(rows, est)
            return [signal(b[0], b[1:], Z) for b in linear_path(design(est, est), reg_y[est], penalty)]
        path = linear_path(design(train, train), reg_y[train], penalty)
        part4[model][penalty] = {**reg_curve(LAMBDAS, predict), "coefficients": {"by_lambda": path}}
part4["spline"] = reg_curve(KNOT_GRID, lambda est, rows: [fit_spline(est, g)["predict"](rows) for g in KNOT_GRID])
part4["knn"] = reg_curve(REG_K_GRID, lambda est, rows: knn_predict(reg, reg_y, est, rows, REG_K_GRID))
MINE["part4.tuning"] = part4

print(f"\nPart 4. Regression: tuning (K = {len(tune_part['folds'])})")
hold3 = {r["id"]: r["holdout_rmse"] for r in rows3}
TUNED4 = [("polynomial", "ridge", f"deg{degree}"), ("polynomial", "lasso", f"deg{degree}"), ("spline", None, "spline"), ("linear", "ridge", "linear"), ("linear", "lasso", "linear"), ("knn", None, "knn")]
rows4, zero = [], 0.0
for model, penalty, before in TUNED4:
    c = part4[model][penalty] if penalty else part4[model]
    b0 = 0 if penalty else KNOT_GRID.index(KNOTS) if model == "spline" else REG_K_GRID.index(REG_K)
    after = hold3[before] if c["tuned_index"] == b0 else c["holdout_rmse_tuned"]
    rows4.append({"tuned_value": c["tuned_value"], "part3_value": 0 if penalty else KNOTS if model == "spline" else REG_K, "cv_before": c["cv_rmse"][b0], "cv_after": c["cv_rmse"][c["tuned_index"]], "holdout_before": hold3[before], "holdout_after": after})
    print(f"  {model + (' ' + penalty if penalty else ''):17s} tuned {c['tuned_value']:<9.4g} cross-validated {c['cv_rmse'][b0]:.4f} -> {rows4[-1]['cv_after']:.4f}  holdout {hold3[before]:.4f} -> {after:.4f}")
    if penalty:
        zero = max(zero, np.max(np.abs(c["coefficients"]["by_lambda"][0] - fits[before]["beta"])))
part4["summary"] = rows4
order = tuned_ranking([(m, p) for m, p, _ in TUNED4], [r["cv_before"] for r in rows4], [r["cv_after"] for r in rows4],
                      {"polynomial": f"Optimal polynomial (degree {degree})", "spline": "Spline", "linear": "Multivariate linear", "knn": "Multivariate k-nearest neighbors"}, 1, 1e-9)
part4["ranking_cv"] = {"part3": order["before"], "tuned": order["tuned"], "changed": order["changed"]}
MINE["part4.changes"] = [{k: r[f"{k}_after"] - r[f"{k}_before"] for k in ("cv", "holdout")} for r in rows4]
map_cost = {p: np.asarray(part4["polynomial"][p]["in_sample_rmse"]) ** 2 for p in ("ridge", "lasso")}                  # C(b) at each lambda (Figure 4.3)
MINE["part4.map_cost"] = {"least_squares": np.mean((fits[f"deg{degree}"]["predict"](train) - reg_y[train]) ** 2), **map_cost}
print(f"  lambda = 0 check: largest difference from least squares {zero:.1e} ({'passes' if zero <= 1e-8 else 'FAILS'})")

# ================================================================ CLASSIFICATION
games = pd.read_csv(ROOT / "data/clean/games.csv")
CLS_NUMERIC = ["rating_diff", "avg_rating", "base_seconds", "increment_seconds"]
cls, cls_y = Inputs(games, CLS_NUMERIC), games["white_win"].to_numpy(float)
accuracy = lambda p, rows: np.mean((p >= THRESHOLD) == (cls_y[rows] == 1))


def auc(p, rows):
    """The chance that a White win gets a higher p than another result, ties counting half."""
    win = cls_y[rows] == 1
    n1, n0 = win.sum(), (~win).sum()
    return (rankdata(p)[win].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


print("\nPart 5. Classification: the data")
columns = ["white_win"] + CLS_NUMERIC
corr = np.corrcoef(games[columns].to_numpy(float).T)
share = cls_y.mean()
result = pd.read_csv(ROOT / "data/raw/games_raw_sample.csv", usecols=["Result"])["Result"]        # row i is row i of games.csv
if not np.array_equal(result == "1-0", cls_y == 1):
    sys.exit("data/raw/games_raw_sample.csv does not match white_win in data/clean/games.csv")
black_wins, draws = ({"games": int((result == r).sum()), "share": (result == r).mean()} for r in ("0-1", "1/2-1/2"))
equal_chances = (1 - draws["share"]) / 2                                 # what is left after draws, split evenly
MINE["part5.class_balance"] = {"n": len(games), "classes": [{"games": int(cls_y.sum()), "share": share}, {"games": int((1 - cls_y).sum()), "share": 1 - share}], "majority_class_accuracy": max(share, 1 - share),
                               "black_wins": black_wins, "draws": draws, "equal_chances_white_win": equal_chances}
MINE["part5.summary"] = {c: summary(games[c]) for c in columns}
MINE["part5.correlation"] = {"matrix": corr, "most_correlated_r": corr[0][1 + np.argmax(np.abs(corr[0][1:]))]}
MINE["part5.win_rate"] = {"time_class": [{"class": c, **win_rate(cls_y[games["time_class"] == c])} for c in ("bullet", "blitz", "rapid_classical")]}
for c in CLS_NUMERIC:                                                    # Figure 5.5: Figure 5.3's bins, the games beyond them in the end bands
    x = games[c].to_numpy(float)
    edges = bin_edges(x)
    band = np.searchsorted(edges[1:-1], x, side="right")
    MINE["part5.win_rate"][c] = [{"from": edges[b], "to": edges[b + 1], "mean": x[band == b].mean() if (band == b).any() else None, **win_rate(cls_y[band == b])} for b in range(len(edges) - 1)]
MINE["part5.by_class"] = {c: {str(v): {k: x for k, x in summary(games.loc[cls_y == v, c]).items() if k in ("n", "mean", "median", "sd")} for v in (0, 1)} for c in CLS_NUMERIC}
MINE["part5.distinct_values"] = {c: games[c].nunique() for c in CLS_NUMERIC}
MINE["part5.histograms"] = {}
for c in CLS_NUMERIC:                                                    # Figures 5.1 and 5.3, over both ranges
    x = games[c].to_numpy(float)
    groups, ranges = {"games": x, "white_wins": x[cls_y == 1], "other_results": x[cls_y == 0]}, {}
    for name, full in (("middle_98_percent", False), ("full_range", True)):
        edges = bin_edges(x, full)
        counts = {g: bin_counts(v, edges) for g, v in groups.items()}
        ranges[name] = {"edges": edges, "counts": counts, "beyond": {g: len(v) - int(counts[g].sum()) for g, v in groups.items()}}
    MINE["part5.histograms"][c] = ranges
print(f"  White wins {100 * share:.2f}%, any other result {100 * (1 - share):.2f}%")
print(f"  Draws {100 * draws['share']:.2f}%, so both players have equal chances when White wins with probability {equal_chances:.3f}")
for c, r in zip(CLS_NUMERIC, corr[0][1:]):
    by = MINE["part5.by_class"][c]
    print(f"  {c:18s} r with white_win {r:+.3f}   mean when White wins {by['1']['mean']:8.2f}, otherwise {by['0']['mean']:8.2f}")
print("  White's win rate by band of rating_diff (Figure 5.5):", ", ".join("none" if b["rate"] is None else f"{100 * b['rate']:.1f}%" for b in MINE["part5.win_rate"]["rating_diff"]))

part, tune_part = partitions(len(games), "classification")
train, hold = part["train"], part["holdout"]


def fit_classifier(rows, model):
    if model == "knn":
        return {"params": len(rows) / CLS_K, "predict": lambda rs: knn_predict(cls, cls_y, rows, rs, [CLS_K])[0]}
    scale, trace = cls.scale(rows), []
    if model == "lpm":
        beta = least_squares(add_intercept(cls.z(rows, scale)), cls_y[rows])
    else:
        beta, trace = newton(cls.z(rows, scale), cls_y[rows], model)
    return {"beta": beta, "scale": scale, "trace": trace, "steps": len(trace), "params": len(beta), "predict": lambda rs: probability(model, signal(beta[0], beta[1:], cls.z(rs, scale)))}


CLS_MODELS = {"lpm": "M1 Linear probability model", "logit": "M2 Logit", "probit": "M3 Probit", "knn": "M4 k-nearest neighbors"}
fits = {m: fit_classifier(train, m) for m in CLS_MODELS}
s = SETTINGS["classification"]
print(f"\nPart 6. Classification: the models (seed {s['seed']}, {len(train)} training games, standardized inputs)")
MINE["part6.models"] = {"estimated_on": {"n_train": len(train)}, "input_mean": cls.scale(train)[0], "input_sd": cls.scale(train)[1], "knn": {"k": CLS_K, "effective_parameters": len(train) / CLS_K}}
print(f"  {'term':18s} {'M1':>9s} {'M2':>9s} {'M3':>9s}  M2 / M3")
for j, name in enumerate(["(intercept)"] + cls.names):
    b = [fits[m]["beta"][j] for m in ("lpm", "logit", "probit")]
    print(f"  {name:18s} {b[0]:9.4f} {b[1]:9.4f} {b[2]:9.4f}  {b[1] / b[2]:6.2f}")
for m in ("lpm", "logit", "probit"):
    MINE["part6.models"][m] = {"parameters": fits[m]["params"], "beta_standardized": fits[m]["beta"], "beta_original_units": original_units(fits[m]["beta"], fits[m]["scale"])}
fitted = fits["lpm"]["predict"](train)
MINE["part6.models"]["lpm"].update(fitted_below_0=int((fitted < 0).sum()), fitted_above_1=int((fitted > 1).sum()), fitted_min=fitted.min(), fitted_max=fitted.max())
print(f"  M1 fitted values: {(fitted < 0).sum()} below 0 and {(fitted > 1).sum()} above 1")
for m in ("logit", "probit"):
    ll = terms(m, signal(fits[m]["beta"][0], fits[m]["beta"][1:], cls.z(train, fits[m]["scale"])), cls_y[train])[0].sum()
    MINE["part6.models"][m].update(log_likelihood=ll, cost=-ll / len(train), newton={"iterations": fits[m]["steps"], "max_abs_change": [t[0] for t in fits[m]["trace"]], "cost": [t[1] for t in fits[m]["trace"]]})
    print(f"  {CLS_MODELS[m]}: {fits[m]['steps']} Newton-Raphson steps, log-likelihood {ll:.4f}")

# The typical game of Figures 6.1 and 6.2: the training mean of avg_rating and the most common blitz
# clock (on a tie the shorter base, then the shorter increment). Along rating_diff its signal is a line.
blitz = games.loc[train][games.loc[train, "time_class"] == "blitz"]
clocks = blitz.groupby(["base_seconds", "increment_seconds"]).size().reset_index(name="games").sort_values(["games", "base_seconds", "increment_seconds"], ascending=[False, True, True])
base, inc, clock_games = (int(v) for v in clocks.iloc[0])
mean_rating = games.loc[train, "avg_rating"].mean()
MINE["part6.models"]["typical_game"] = {"avg_rating": mean_rating, "base_seconds": base, "increment_seconds": inc, "time_class": "blitz", "clock_games": clock_games, "blitz_games": len(blitz)}
line = {}
for m in ("lpm", "logit", "probit"):
    b = original_units(fits[m]["beta"], fits[m]["scale"])
    line[m] = b[0] + b[2] * mean_rating + b[3] * base + b[4] * inc, b[1]                       # the signal at rating_diff = 0, and its slope
at_zero, density = probability("logit", line["logit"][0]), np.exp(-line["probit"][0] ** 2 / 2) / np.sqrt(2 * np.pi)
rise = {"logit": 100 * at_zero * (1 - at_zero) * line["logit"][1], "probit": 100 * density * line["probit"][1], "elo": 100 * np.log(10) / (400 * 4)}
diff = games.loc[train, "rating_diff"]
grid = np.linspace(np.floor(diff.min() / 100) * 100, np.ceil(diff.max() / 100) * 100, 401)     # Figure 6.2's axis
gap = np.max(np.abs(probability("logit", line["logit"][0] + line["logit"][1] * grid) - probability("probit", line["probit"][0] + line["probit"][1] * grid)))
MINE["part6.models"]["curves"] = {"rating_diff_at_half": {m: ((0.5 if m == "lpm" else 0) - a) / b for m, (a, b) in line.items()}, "max_gap_logit_probit": gap, "rise_per_100_at_0": rise}
MINE["part6.coefficient_ratios"] = {name: np.asarray(MINE["part6.models"]["logit"][key]) / np.asarray(MINE["part6.models"]["probit"][key]) for name, key in (("standardized", "beta_standardized"), ("original_units", "beta_original_units"))}
a, b = line["lpm"]                                                       # M1's line in Figure 6.1
MINE["part6.m1_line"] = {"intercept": a, "slope": b, "rating_diff_at_0": -a / b, "rating_diff_at_1": (1 - a) / b}
print(f"  Rise per 100 rating points at rating_diff = 0: logit {rise['logit']:.4f}, probit {rise['probit']:.4f}, Elo expected score {rise['elo']:.4f}")

print(f"\nPart 7. Classification: the benchmark (threshold {THRESHOLD}, K = {len(part['folds'])})")


def cross_validate_classification(part):
    """Every fold's accuracy and the pooled left-out predictions of all four models."""
    fold_acc, pooled, at = {m: [] for m in CLS_MODELS}, {m: np.empty(len(part["train"])) for m in CLS_MODELS}, {r: i for i, r in enumerate(part["train"])}
    for est, left in splits(part):
        for m in CLS_MODELS:
            p = fit_classifier(est, m)["predict"](left)
            fold_acc[m].append(accuracy(p, left))
            pooled[m][[at[r] for r in left]] = p
    return fold_acc, pooled


def within_1_percent(score):
    return [m for m in score if 100 * score[m] >= 99 * max(score.values())]


def ranked(value):
    """From the highest down; a tie goes to the lower model number."""
    return sorted(value, key=lambda m: (-value[m], list(value).index(m)))


def select_classification(score, params):
    """Within 1% of the highest accuracy, the fewest parameters, then the highest accuracy, then the lowest model number."""
    return min(within_1_percent(score), key=lambda m: (params[m], -score[m], list(score).index(m)))


fold_acc, pooled = cross_validate_classification(part)
score = fold_scores(fold_acc, part)
cv, rows7, preds = {m: np.mean(v) for m, v in fold_acc.items()}, [], {}          # accuracy: mean over folds; AUC: pooled
for m in CLS_MODELS:
    p_in, p_ho = fits[m]["predict"](train), fits[m]["predict"](hold)
    preds[m] = p_ho
    rows7.append({"id": m, "effective_parameters" if m == "knn" else "parameters": fits[m]["params"], "in_sample_accuracy": accuracy(p_in, train), "cv_accuracy": cv[m], "holdout_accuracy": accuracy(p_ho, hold),
                  "in_sample_auc": auc(p_in, train), "cv_auc": auc(pooled[m], train), "holdout_auc": auc(p_ho, hold)})
    if len(part["folds"]) <= 10:
        rows7[-1]["fold_accuracy"] = fold_acc[m]
selected = select_classification(score, {m: fits[m]["params"] for m in fits})
for r in rows7:
    print(f"  {CLS_MODELS[r['id']]:28s} accuracy: expected in-sample {r['in_sample_accuracy']:.4f}  cross-validated {r['cv_accuracy']:.4f}  holdout {r['holdout_accuracy']:.4f}"
          f"   AUC: {r['in_sample_auc']:.4f}  {r['cv_auc']:.4f}  {r['holdout_auc']:.4f}{'  <- selected' if r['id'] == selected else ''}")
by_auc = ranked({r["id"]: r["cv_auc"] for r in rows7})
MINE["part7.benchmark"] = {"rows": rows7, "selected": selected, "highest_cv_accuracy": ranked(score)[0], "within_tolerance": within_1_percent(score),
                           "ranking_cv_accuracy": ranked(score), "ranking_cv_auc": by_auc, "auc_ranks_same": ranked(score) == by_auc}
best_cv = max(cv.values())
MINE["part7.cv_gaps"] = {"within_1_percent": 100 * TOLERANCE * best_cv, "gap": {m: 100 * (best_cv - v) for m, v in cv.items()}}      # Figure 7.1's dot plot, in points
MINE["part7.out_of_sample_error"] = {r["id"]: 1 - r["holdout_accuracy"] for r in rows7}
at = PAGE["results"]["part7.holdout"]["threshold"] if PAGE else THRESHOLD
MINE["part7.holdout"] = {"confusion": {}}
win = cls_y[hold] == 1
for m, p in preds.items():
    c = {"tn": int((~win & (p < at)).sum()), "fp": int((~win & (p >= at)).sum()), "fn": int((win & (p < at)).sum()), "tp": int((win & (p >= at)).sum())}
    MINE["part7.holdout"]["confusion"][m] = {**c, "n": len(hold), "accuracy": (c["tn"] + c["tp"]) / len(hold), "sensitivity": c["tp"] / (c["tp"] + c["fn"]), "specificity": c["tn"] / (c["tn"] + c["fp"])}
    print(f"  Holdout confusion matrix at {at}, {CLS_MODELS[m]:28s}", c)
MINE["part7.holdout_totals"] = {m: {"actual_other": c["tn"] + c["fp"], "actual_white_win": c["fn"] + c["tp"], "predicted_other": c["tn"] + c["fn"], "predicted_white_win": c["fp"] + c["tp"]}
                                for m, c in MINE["part7.holdout"]["confusion"].items()}
# The rating_diff from which M1, M2 and M3 predict a White win for the typical game (Figure 7.3's caption).
cut = {"lpm": at, "logit": np.log(at / (1 - at)), "probit": ndtri(at)} if 0 < at < 1 else {"lpm": at}
MINE["part7.region_cutoffs"] = {m: (cut[m] - line[m][0]) / line[m][1] if m in cut else None for m in line}


def calibration(p, rows, bins=10):
    """The games sorted by prediction, a tie in row order, and cut into bins of equal count: each bin's
    range and mean of the predictions, and the share of its games White won (Figure 7.6)."""
    order, cuts = np.lexsort((rows, p)), [b * len(p) // bins for b in range(bins + 1)]
    of = lambda i: {"lowest": p[i[0]], "highest": p[i[-1]], "mean_prediction": p[i].mean(), "white_wins": int(cls_y[rows[i]].sum()), "share_white_won": cls_y[rows[i]].mean()}
    return [of(order[a:b]) for a, b in zip(cuts, cuts[1:])]


per_bin = [(b + 1) * len(hold) // 10 - b * len(hold) // 10 for b in range(10)]
MINE["part7.calibration"] = {"games_per_bin": per_bin, "standard_error_points": 100 * np.sqrt(0.25 / min(per_bin)), "m4_distinct_predictions": len(np.unique(preds["knn"])), "models": {m: calibration(p, hold) for m, p in preds.items()}}
for m, bins in MINE["part7.calibration"]["models"].items():
    print(f"  Calibration, {CLS_MODELS[m]:28s} mean prediction: share White won ", ", ".join(f"{b['mean_prediction']:.3f}: {b['share_white_won']:.3f}" for b in bins))

# Part 9's table: both tasks' selected models.
best3, best7 = (next(r for r in MINE[k]["rows"] if r["id"] == MINE[k]["selected"]) for k in ("part3.benchmark", "part7.benchmark"))
MINE["part9.selected"] = {"regression": {"model": best3["id"], **{k: best3[k] for k in ("cv_rmse", "holdout_rmse")}},
                          "classification": {"model": best7["id"], **{k: best7[k] for k in ("cv_accuracy", "holdout_accuracy", "cv_auc", "holdout_auc")}}}


# ---------------------------------------------------------------- Part 8
def cls_curve(grid, predict):
    """The highest cross-validated accuracy is the tuned value; a tie goes to the last (largest)."""
    at, pooled, folds = {r: i for i, r in enumerate(train)}, np.empty((len(grid), len(train))), []
    for est, left in splits(tune_part):
        p = predict(est, left)
        folds.append([accuracy(q, left) for q in p])
        pooled[:, [at[r] for r in left]] = p
    folds = np.array(folds).T
    c = folds.mean(axis=1)
    ties = np.flatnonzero(c >= c.max() - 1e-12)
    i = int(ties[-1])
    p_in, p_ho = predict(train, train), predict(train, hold)
    return {"fold_accuracy": folds, "cv_accuracy": c, "cv_auc": [auc(q, train) for q in pooled], "tied_values": [grid[t] for t in ties],
            "white_wins_predicted": [int((a >= THRESHOLD).sum() + (b >= THRESHOLD).sum()) for a, b in zip(p_in, p_ho)], "in_sample_accuracy": [accuracy(p, train) for p in p_in], "in_sample_auc": [auc(p, train) for p in p_in],
            "holdout_accuracy": [accuracy(p, hold) for p in p_ho], "holdout_auc": [auc(p, hold) for p in p_ho], "tuned_index": i, "tuned_value": grid[i],
            "holdout_accuracy_tuned": accuracy(p_ho[i], hold), "holdout_auc_tuned": auc(p_ho[i], hold)}


part8 = {}
for m in ("lpm", "logit", "probit"):
    part8[m] = {}
    for penalty in ("ridge", "lasso"):
        def predict(est, rows):
            scale = cls.scale(est)
            Z = cls.z(rows, scale)
            return [probability(m, signal(b[0], b[1:], Z)) for b in classifier_path(cls.z(est, scale), cls_y[est], m, penalty)[0]]
        path, steps = classifier_path(cls.z(train, cls.scale(train)), cls_y[train], m, penalty)
        part8[m][penalty] = {**cls_curve(LAMBDAS, predict), "coefficients": {"by_lambda": path}, **({"newton_steps": steps} if steps else {})}
part8["knn"] = cls_curve(CLS_K_GRID, lambda est, rows: knn_predict(cls, cls_y, est, rows, CLS_K_GRID))
MINE["part8.tuning"] = part8

print(f"\nPart 8. Classification: tuning (K = {len(tune_part['folds'])})")
before7, rows8, zero = {r["id"]: r for r in rows7}, [], 0.0
for m, penalty in [(m, p) for m in ("lpm", "logit", "probit") for p in ("ridge", "lasso")] + [("knn", None)]:
    c, b = part8[m][penalty] if penalty else part8[m], before7[m]
    i, i0 = c["tuned_index"], 0 if penalty else CLS_K_GRID.index(CLS_K)
    rows8.append({"tuned_value": c["tuned_value"], "part7_value": 0 if penalty else CLS_K, "tied_settings": len(c["tied_values"]), "cv_accuracy_before": c["cv_accuracy"][i0], "cv_accuracy_after": c["cv_accuracy"][i],
                  "holdout_accuracy_before": b["holdout_accuracy"], "holdout_accuracy_after": c["holdout_accuracy"][i],
                  "holdout_auc_before": b["holdout_auc"], "holdout_auc_after": c["holdout_auc"][i]})
    r = rows8[-1]
    print(f"  {CLS_MODELS[m] + (', ' + penalty if penalty else ''):35s} tuned {c['tuned_value']:<8.3g} cross-validated {r['cv_accuracy_before']:.4f} -> {r['cv_accuracy_after']:.4f}"
          f"  holdout {r['holdout_accuracy_before']:.4f} -> {r['holdout_accuracy_after']:.4f}  holdout AUC {r['holdout_auc_before']:.4f} -> {r['holdout_auc_after']:.4f}")
    if penalty:
        zero = max(zero, np.max(np.abs(c["coefficients"]["by_lambda"][0] - fits[m]["beta"])))
part8["summary"] = rows8
order = tuned_ranking([(m, p) for m in ("lpm", "logit", "probit") for p in ("ridge", "lasso")] + [("knn", None)], [r["cv_accuracy_before"] for r in rows8], [r["cv_accuracy_after"] for r in rows8],
                      {m: CLS_MODELS[m][:2] for m in CLS_MODELS}, -1, 1e-12)
part8["ranking_cv_accuracy"] = {"part7": order["before"], "tuned": order["tuned"], "changed": order["changed"]}
MINE["part8.changes"] = {"one_training_game_points": 100 / len(train), "rows": [{"accuracy": r["holdout_accuracy_after"] - r["holdout_accuracy_before"], "auc": r["holdout_auc_after"] - r["holdout_auc_before"]} for r in rows8]}
print(f"  lambda = 0 check: largest difference from Part 6 {zero:.1e} ({'passes' if zero <= 1e-8 else 'FAILS'})")

# ================================================================ STABILITY ACROSS PARTITIONS
# The last panels of Parts 3 and 7 repeat the whole benchmark on a run of seeds. The holdout rows only report.
RATINGS = [500, 1000, 1500, 2000, 2500, 3000]                            # where results.json records each fitted curve


def stability_settings(task, key):
    """The page's settings for the panel, or None if it had not been run; without the page, 20 seeds at this script's settings."""
    if PAGE:
        return PAGE["results"].get(key, {}).get("settings")
    s = SETTINGS[task]
    if s["k"] == "n":
        return None
    own = {"interior_knots": KNOTS, "knn_k": REG_K} if task == "regression" else {"threshold": THRESHOLD, "knn_k": CLS_K}
    return {"first_seed": s["seed"], "seeds": 20, "train_share": s["share"] / 100, "leave_one_out": False, "k_folds": s["k"], **own}


def seed_partitions(n, st):
    """The partition of each seed, from the first one on (past the largest seed, on from 0)."""
    return [make_partition(n, (st["first_seed"] + i) % 2 ** 32, round(100 * st["train_share"]), "n" if st["leave_one_out"] else st["k_folds"]) for i in range(st["seeds"])]


def stability(runs, models):
    """How often each model is selected, and its values over the seeds with their median and range."""
    spread = lambda v: {"median": np.median(v), "lowest": min(v), "highest": max(v)}
    values = {k: {m: [r[k][m] for r in runs] for m in models} for k in ("cv", "holdout")}
    picked = [r["selected"] for r in runs]
    return {"selected_by_seed": picked, "selected": {m: picked.count(m) for m in models}, **values, "summary": {m: {k: spread(values[k][m]) for k in values} for m in models}}


def stability_regression(st):
    global KNOTS, REG_K
    saved, runs = (KNOTS, REG_K), []
    KNOTS, REG_K = st["interior_knots"], st["knn_k"]
    for p in seed_partitions(len(acpl), st):
        c, f = cross_validate_regression(p)[1], {i: fit(p["train"]) for i, _, fit in REG_MODELS}
        runs.append({"selected": select_regression(c, {i: f[i]["params"] for i in f}), "cv": c, "holdout": {i: rmse(f[i]["predict"](p["holdout"]), p["holdout"]) for i in f},
                     "curves": {i: f[i]["curve"](RATINGS) for i in ("deg1", "deg2", "deg3", "deg4", "spline")}})
    KNOTS, REG_K = saved
    ids, curves = [i for i, _, _ in REG_MODELS], {i: np.array([r["curves"][i] for r in runs]) for i in runs[0]["curves"]}
    return {**stability(runs, ids), "highest_cv_error": {i: sum(r["cv"][i] == max(r["cv"].values()) for r in runs) for i in ids},
            "curves": {"ratings": RATINGS, "values": curves, "span": {i: v.max(axis=0) - v.min(axis=0) for i, v in curves.items()}}}


def stability_classification(st):
    runs = []
    for p in seed_partitions(len(games), st):
        acc, f = cross_validate_classification(p)[0], {m: fit_classifier(p["train"], m) for m in CLS_MODELS}
        c = {m: np.mean(v) for m, v in acc.items()}
        runs.append({"selected": select_classification(fold_scores(acc, p), {m: f[m]["params"] for m in f}), "cv": c, "holdout": {m: accuracy(f[m]["predict"](p["holdout"]), p["holdout"]) for m in f}})
    return stability(runs, list(CLS_MODELS))


# The text of Parts 3 and 7 quotes counts over seeds 381 to 400 at the default settings.
QUOTED = {"first_seed": 381, "seeds": 20, "train_share": 0.7, "leave_one_out": False, "k_folds": 5}
quoted = {}
for task, key, run, own in (("regression", "part3.stability", stability_regression, {"interior_knots": 3, "knn_k": 15}),
                            ("classification", "part7.stability", stability_classification, {"threshold": 0.5, "knn_k": 25})):
    st = stability_settings(task, key)
    if st:
        MINE[key] = run(st)
        print(f"\nStability, {task}, seeds {st['first_seed']} to {(st['first_seed'] + st['seeds'] - 1) % 2 ** 32} (Figure{'s 3.8 and 3.9' if task == 'regression' else ' 7.5'})")
        for m, s in MINE[key]["summary"].items():
            print(f"  {m:7s} selected {MINE[key]['selected'][m]:3d} of {st['seeds']}   cross-validated median {s['cv']['median']:.4f} ({s['cv']['lowest']:.4f} to {s['cv']['highest']:.4f})"
                  f"   holdout median {s['holdout']['median']:.4f} ({s['holdout']['lowest']:.4f} to {s['holdout']['highest']:.4f})")
    quoted[task] = MINE[key] if st == {**QUOTED, **own} else run({**QUOTED, **own})
last, picks, cls_picks = quoted["regression"]["highest_cv_error"]["knn"], quoted["regression"]["selected"], quoted["classification"]["selected"]
SEEDS = {"knn_last": last, "degree_1_selected": picks["deg1"], "classifier_selected": cls_picks}
seeds_agree = last == 20 and picks["deg1"] == 18 and min(cls_picks.values()) >= 1
print("\nThe counts that the text quotes, seeds 381 to 400, 70% training rows, K = 5")
print(f"  k-nearest neighbors last by cross-validated error: {last} of 20 (text: always)")
print(f"  degree 1 selected: {SEEDS['degree_1_selected']} times (text: 18)")
print("  classifier selected:", ", ".join(f"{CLS_MODELS[m][:2]} {n}" for m, n in SEEDS["classifier_selected"].items()), "(text: each at least once)")
print(f"  {'agrees' if seeds_agree else 'DIFFERS from'} {'with ' if seeds_agree else ''}the text")
# The page's "Try this" buttons go to seeds 384 and 386, where another model than seed 381's is selected.
by_seed = {task: dict(zip(range(381, 401), q["selected_by_seed"])) for task, q in quoted.items()}
SEEDS |= {"regression_at_384": by_seed["regression"][384], "classification_at_386": by_seed["classification"][386]}
buttons_agree = SEEDS["regression_at_384"] != by_seed["regression"][381] and SEEDS["classification_at_386"] != by_seed["classification"][381]
print(f"  The seeds of the \"Try this\" buttons: {SEEDS['regression_at_384']} at 384 against {by_seed['regression'][381]} at 381, and {SEEDS['classification_at_386']} at 386 against {by_seed['classification'][381]} at 381: "
      f"{'another model is selected' if buttons_agree else 'the selected model DOES NOT CHANGE'}")
MINE["text.seeds_381_to_400"] = SEEDS

# Part 6's text also counts the clock settings, which the page doesn't compute.
clock_counts = games.groupby(["base_seconds", "increment_seconds"]).size()
CLOCKS = {"settings": len(clock_counts), "under_10_games": int((clock_counts < 10).sum())}
clocks_agree = CLOCKS == {"settings": 53, "under_10_games": 42}
print(f"\nClock settings in the classification data: {CLOCKS['settings']}, of which {CLOCKS['under_10_games']} have fewer than 10 games (text: 53 and 42): {'agrees with' if clocks_agree else 'DIFFERS from'} the text")
MINE["text.clock_settings"] = CLOCKS

# ================================================================ CHECK AGAINST SCIKIT-LEARN
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression, Ridge

print("\nscikit-learn at the tuned lambda (largest coefficient difference; allowed 1e-06)")
sklearn_agrees = True


def sk_linear(Z, y, lam, penalty):
    """scikit-learn's Ridge minimizes sum (y - yhat)^2 + alpha sum b^2, n times this page's cost,
    so alpha = n lambda. Its Lasso minimizes (1/2n) sum (y - yhat)^2 + alpha sum |b|, half this
    page's cost, so alpha = lambda / 2."""
    if lam == 0:
        return LinearRegression().fit(Z, y)
    return Ridge(alpha=len(y) * lam).fit(Z, y) if penalty == "ridge" else Lasso(alpha=lam / 2, tol=1e-12, max_iter=10 ** 6).fit(Z, y)


def sk_logit(Z, y, lam, penalty):
    """LogisticRegression minimizes sum(cross-entropy) + (alpha/2) sum b^2, or + alpha sum |b|.
    This page's cost is (1/n) sum(cross-entropy) + lambda sum b^2 or sum |b|, so alpha is
    2 n lambda for ridge and n lambda for lasso. Before version 1.10 the setting is C = 1 / alpha.
    The lasso solver visits the rows in random order, so it gets the page's seed."""
    alpha = (2 if penalty == "ridge" else 1) * len(y) * lam
    strength = {"alpha": alpha} if "alpha" in LogisticRegression().get_params() else {"C": 1 / alpha if alpha else np.inf}
    kind = {"l1_ratio": 1, "solver": "saga", "random_state": SETTINGS["classification"]["seed"]} if penalty == "lasso" and lam > 0 else {"l1_ratio": 0}
    return LogisticRegression(**strength, **kind, tol=1e-10, max_iter=10 ** 6).fit(Z, y)


Zr, Zc = reg.z(reg_train, reg.scale(reg_train)), cls.z(train, cls.scale(train))
for label, solver, Z, y, curves in (("Multivariate linear", sk_linear, Zr, reg_y[reg_train], part4["linear"]),
                                    ("M1", sk_linear, Zc, cls_y[train], part8["lpm"]), ("M2", sk_logit, Zc, cls_y[train], part8["logit"])):
    for penalty in ("ridge", "lasso"):
        c = curves[penalty]
        fit = solver(Z, y, c["tuned_value"], penalty)
        theirs = np.concatenate([np.atleast_1d(fit.intercept_), np.ravel(fit.coef_)])
        gap = np.max(np.abs(theirs - c["coefficients"]["by_lambda"][c["tuned_index"]]))
        sklearn_agrees &= gap < 1e-6
        print(f"  {label:20s} {penalty}  lambda {c['tuned_value']:<8.3g} {gap:.1e}  {'agrees' if gap < 1e-6 else 'DIFFERS'}")

# ================================================================ CHECK AGAINST THE PAGE, OR R
def compare(mine, page, path, found):
    """Walk through this script's results beside the other's; note every value's difference."""
    if isinstance(mine, dict):
        for k, v in mine.items():
            if k not in page:
                raise SystemExit(f"{path}.{k} is missing in the file: export results.json from the current page")
            compare(v, page[k], f"{path}.{k}", found)
    elif isinstance(mine, (list, tuple, np.ndarray)):
        if len(mine) != len(page):
            raise SystemExit(f"{path}: {len(mine)} values here, {len(page)} in the file")
        for i, v in enumerate(mine):
            compare(v, page[i], f"{path}[{i}]", found)
    elif mine is None or page is None or isinstance(mine, str):           # an empty band has no mean
        found.append((0.0 if mine == page else np.inf, path))
    else:
        found.append((abs(mine - page) / max(abs(page), 1e-6), path))


def numbers(value, path):
    """The path of every number in a results file."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in numbers(v, f"{path}.{k}")]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in numbers(v, f"{path}[{i}]")]
    return [path] if isinstance(value, (int, float)) and not isinstance(value, bool) else []


passed = sklearn_agrees and seeds_agree and buttons_agree and clocks_agree
if PAGE and not all(k in PAGE["results"] for k in ("part3.stability", "part7.stability")):
    print("\nThe Stability panels had not both been run when the file was exported, so the ones that had not are not compared.")
if PAGE:
    other, total, checked = PAGE.get("source", "the page"), 0, set()
    print(f"\nAgainst {other} (largest relative difference; 5e-04 is three significant digits)")
    for key, value in MINE.items():
        if key not in PAGE["results"]:
            if key.startswith("text."):                                  # counts the page has only in its text, checked above
                continue
            raise SystemExit(f"{key} is missing in the file: export results.json from the current page")
        found = []
        compare(value, PAGE["results"][key], key, found)
        gap, where = max(found)
        passed &= gap < 5e-4
        total += len(found)
        checked.update(p for _, p in found)
        print(f"  {key:24s} {len(found):5d} values  {gap:.1e}  {'agrees' if gap < 5e-4 else 'DIFFERS at ' + where}")
    rest = [p for p in numbers(PAGE["results"], "") if p[1:] not in checked]
    if rest:
        print(f"  Not compared: {len(rest):,} numbers in the file that are settings, tuning grids, solver diagnostics or repeats of what is on screen.")
    if other == "the page":
        print("  Not in the file, so not compared: the tooltips of single games and curve points, the axis limits in captions, and the data cards' counts from the full download.")
    print(f"All {total:,} values compared agree with {other} to three significant digits." if passed else f"Some values DIFFER from {other}, from the text or from scikit-learn.")
sys.exit(0 if passed else 1)
