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
The data are data/clean/acpl.csv and data/clean/games.csv.

Needs numpy, pandas, scipy and scikit-learn. Every model is coded here by hand;
scikit-learn only checks the penalized linear and logit fits (last section).
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import log_ndtr, ndtr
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
CLS_K_GRID = list(range(1, 76, 2))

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
    the cost is halved. Stops after the first step that moves no coefficient by 1e-8."""
    def cost(b):
        size = np.sum(b[1:] ** 2) if penalty == "ridge" else np.sum(np.abs(b[1:]))
        return -terms(link, signal(b[0], b[1:], Z), y)[0].sum() / len(y) + lam * size

    b = np.zeros(Z.shape[1] + 1) if start is None else start
    for step in range(1, 101):
        eta = signal(b[0], b[1:], Z)
        _, s, w = terms(link, eta, y)
        target, move, old = penalized_step(Z, eta + s / w, w, 2 * lam, penalty, b[1:]), 1.0, cost(b)
        while cost(b + move * (target - b)) > old + 1e-12 and move > 2 ** -20:
            move /= 2
        new = target if move == 1 else b + move * (target - b)
        change, b = np.max(np.abs(new - b)), new
        if change < 1e-8:
            return b, step
    raise RuntimeError("Newton-Raphson did not converge")


def classifier_path(Z, y, model, penalty):
    if model == "lpm":
        return linear_path(Z, y, penalty)
    path, b = {}, None
    for lam in reversed(LAMBDAS):
        b, _ = newton(Z, y, model, lam, penalty, b)
        path[lam] = b
    return [path[lam] for lam in LAMBDAS]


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
MINE["part1.correlation"] = {"matrix": corr}
for c, r in zip(columns, corr[0]):
    s = MINE["part1.summary"][c]
    print(f"  {c:18s} mean {s['mean']:9.2f}  median {s['median']:8.2f}  SD {s['sd']:7.2f}  r with white_acpl {r:+.3f}")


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
    return {"beta": beta, "mean": m, "sd": sd, "params": len(beta), "predict": lambda rs: columns_of((rating[rs] - m) / sd, m, sd) @ beta}


def fit_poly(rows, degree):
    return fit_key(rows, lambda z, m, sd: poly_columns(z, degree))


def fit_spline(rows, interior):
    """Knots: the rows' lowest and highest rating, and evenly spaced quantiles; ties are dropped."""
    knots = np.unique(np.quantile(rating[rows], np.arange(interior + 2) / (interior + 1)))
    fit = fit_key(rows, lambda z, m, sd: spline_columns(z, (knots - m) / sd))
    return {**fit, "knots": knots}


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
    "key_input": {"mean": fits["deg1"]["mean"], "sd": fits["deg1"]["sd"]},
    "polynomials": [{"degree": d, "beta": fits[f"deg{d}"]["beta"]} for d in (1, 2, 3, 4)],
    "spline": {"knots": fits["spline"]["knots"], "beta": fits["spline"]["beta"]},
    "linear": {"beta_standardized": fits["linear"]["beta"], "beta_original_units": original_units(fits["linear"]["beta"], fits["linear"]["scale"])}}

print(f"\nPart 3. Regression: the benchmark (RMSE in centipawns, K = {len(part['folds'])})")
fold_mse = {i: [mse(f(est)["predict"](left), left) for est, left in splits(part)] for i, _, f in REG_MODELS}
cv = {i: np.sqrt(np.mean(v)) for i, v in fold_mse.items()}               # square root of the mean fold MSE
params = {i: fits[i]["params"] for i in fits}
near = [i for i in cv if cv[i] <= min(cv.values()) * (1 + TOLERANCE)]
selected = min(near, key=lambda i: (params[i], cv[i]))                   # fewest parameters, then lowest error
degree = min((1, 2, 3, 4), key=lambda d: cv[f"deg{d}"])
rows3 = []
for i, label, _ in REG_MODELS:                                           # the holdout rows only report
    e = [rmse(fits[i]["predict"](train), train), cv[i], rmse(fits[i]["predict"](hold), hold)]
    rows3.append({"id": i, "in_sample_rmse": e[0], "cv_rmse": e[1], "holdout_rmse": e[2]})
    print(f"  {label:33s} parameters {params[i]:5.1f}  in-sample {e[0]:.4f}  cross-validated {e[1]:.4f}  holdout {e[2]:.4f}{'  <- selected' if i == selected else ''}")
MINE["part3.benchmark"] = {"rows": rows3, "optimal_degree": degree, "lowest_cv": min(cv, key=cv.get), "selected": selected}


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
    return {"status": status, "steps": steps, "stop": b, "cost_at_stop": cost(b), "least_squares": solution, "cost_min": cost(solution),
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
    return {"cv_rmse": c, "in_sample_rmse": [rmse(p, train) for p in predict(train, train)], "tuned_index": i, "tuned_value": grid[i],
            "holdout_rmse_tuned": rmse(predict(train, hold)[i], hold)}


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
    rows4.append({"tuned_value": c["tuned_value"], "cv_before": c["cv_rmse"][b0], "cv_after": c["cv_rmse"][c["tuned_index"]], "holdout_before": hold3[before], "holdout_after": after})
    print(f"  {model + (' ' + penalty if penalty else ''):17s} tuned {c['tuned_value']:<9.4g} cross-validated {c['cv_rmse'][b0]:.4f} -> {rows4[-1]['cv_after']:.4f}  holdout {hold3[before]:.4f} -> {after:.4f}")
    if penalty:
        zero = max(zero, np.max(np.abs(c["coefficients"]["by_lambda"][0] - fits[before]["beta"])))
part4["summary"] = rows4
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
MINE["part5.class_balance"] = {"classes": [{"games": int(cls_y.sum()), "share": share}, {"games": int((1 - cls_y).sum()), "share": 1 - share}], "majority_class_accuracy": max(share, 1 - share)}
MINE["part5.summary"] = {c: summary(games[c]) for c in columns}
MINE["part5.correlation"] = {"matrix": corr}
MINE["part5.by_class"] = {c: {str(v): {k: x for k, x in summary(games.loc[cls_y == v, c]).items() if k in ("n", "mean", "median", "sd")} for v in (0, 1)} for c in CLS_NUMERIC}
print(f"  White wins {100 * share:.2f}%, any other result {100 * (1 - share):.2f}%")
for c, r in zip(CLS_NUMERIC, corr[0][1:]):
    by = MINE["part5.by_class"][c]
    print(f"  {c:18s} r with white_win {r:+.3f}   mean when White wins {by['1']['mean']:8.2f}, otherwise {by['0']['mean']:8.2f}")

part, tune_part = partitions(len(games), "classification")
train, hold = part["train"], part["holdout"]


def fit_classifier(rows, model):
    if model == "knn":
        return {"params": len(rows) / CLS_K, "predict": lambda rs: knn_predict(cls, cls_y, rows, rs, [CLS_K])[0]}
    scale, steps = cls.scale(rows), 0
    if model == "lpm":
        beta = least_squares(add_intercept(cls.z(rows, scale)), cls_y[rows])
    else:
        beta, steps = newton(cls.z(rows, scale), cls_y[rows], model)
    return {"beta": beta, "scale": scale, "steps": steps, "params": len(beta), "predict": lambda rs: probability(model, signal(beta[0], beta[1:], cls.z(rs, scale)))}


CLS_MODELS = {"lpm": "M1 Linear probability model", "logit": "M2 Logit", "probit": "M3 Probit", "knn": "M4 k-nearest neighbors"}
fits = {m: fit_classifier(train, m) for m in CLS_MODELS}
s = SETTINGS["classification"]
print(f"\nPart 6. Classification: the models (seed {s['seed']}, {len(train)} training games, standardized inputs)")
MINE["part6.models"] = {}
print(f"  {'term':18s} {'M1':>9s} {'M2':>9s} {'M3':>9s}  M2 / M3")
for j, name in enumerate(["(intercept)"] + cls.names):
    b = [fits[m]["beta"][j] for m in ("lpm", "logit", "probit")]
    print(f"  {name:18s} {b[0]:9.4f} {b[1]:9.4f} {b[2]:9.4f}  {b[1] / b[2]:6.2f}")
for m in ("lpm", "logit", "probit"):
    MINE["part6.models"][m] = {"beta_standardized": fits[m]["beta"], "beta_original_units": original_units(fits[m]["beta"], fits[m]["scale"])}
fitted = fits["lpm"]["predict"](train)
MINE["part6.models"]["lpm"].update(fitted_below_0=int((fitted < 0).sum()), fitted_above_1=int((fitted > 1).sum()), fitted_min=fitted.min(), fitted_max=fitted.max())
print(f"  M1 fitted values: {(fitted < 0).sum()} below 0 and {(fitted > 1).sum()} above 1")
for m in ("logit", "probit"):
    ll = terms(m, signal(fits[m]["beta"][0], fits[m]["beta"][1:], cls.z(train, fits[m]["scale"])), cls_y[train])[0].sum()
    MINE["part6.models"][m].update(log_likelihood=ll, cost=-ll / len(train), newton={"iterations": fits[m]["steps"]})
    print(f"  {CLS_MODELS[m]}: {fits[m]['steps']} Newton-Raphson steps, log-likelihood {ll:.4f}")

print(f"\nPart 7. Classification: the benchmark (threshold {THRESHOLD}, K = {len(part['folds'])})")
position = {r: i for i, r in enumerate(train)}
cv, rows7, preds = {}, [], {}
for m in CLS_MODELS:
    pooled, fold_acc = np.empty(len(train)), []
    for est, left in splits(part):
        p = fit_classifier(est, m)["predict"](left)
        fold_acc.append(accuracy(p, left))
        pooled[[position[r] for r in left]] = p
    p_in, p_ho = fits[m]["predict"](train), fits[m]["predict"](hold)
    cv[m], preds[m] = np.mean(fold_acc), p_ho                            # accuracy: mean over folds; AUC: pooled
    rows7.append({"id": m, "in_sample_accuracy": accuracy(p_in, train), "cv_accuracy": cv[m], "holdout_accuracy": accuracy(p_ho, hold),
                  "in_sample_auc": auc(p_in, train), "cv_auc": auc(pooled, train), "holdout_auc": auc(p_ho, hold)})
near = [m for m in cv if cv[m] >= max(cv.values()) * (1 - TOLERANCE)]
selected = min(near, key=lambda m: (fits[m]["params"], -cv[m], list(cv).index(m)))
for r in rows7:
    print(f"  {CLS_MODELS[r['id']]:28s} accuracy: in-sample {r['in_sample_accuracy']:.4f}  cross-validated {r['cv_accuracy']:.4f}  holdout {r['holdout_accuracy']:.4f}"
          f"   AUC: {r['in_sample_auc']:.4f}  {r['cv_auc']:.4f}  {r['holdout_auc']:.4f}{'  <- selected' if r['id'] == selected else ''}")
MINE["part7.benchmark"] = {"rows": rows7, "selected": selected}
at = PAGE["results"]["part7.holdout"]["threshold"] if PAGE else THRESHOLD
MINE["part7.holdout"] = {"confusion": {}}
win = cls_y[hold] == 1
for m, p in preds.items():
    c = {"tn": int((~win & (p < at)).sum()), "fp": int((~win & (p >= at)).sum()), "fn": int((win & (p < at)).sum()), "tp": int((win & (p >= at)).sum())}
    MINE["part7.holdout"]["confusion"][m] = c
    print(f"  Holdout confusion matrix at {at}, {CLS_MODELS[m]:28s}", c)


# ---------------------------------------------------------------- Part 8
def cls_curve(grid, predict):
    """The highest cross-validated accuracy is the tuned value; a tie goes to the last (largest)."""
    folds = np.array([[accuracy(p, left) for p in predict(est, left)] for est, left in splits(tune_part)]).T
    c = folds.mean(axis=1)
    i = int(np.flatnonzero(c >= c.max() - 1e-12)[-1])
    p_in, p_ho = predict(train, train), predict(train, hold)
    return {"cv_accuracy": c, "in_sample_accuracy": [accuracy(p, train) for p in p_in], "in_sample_auc": [auc(p, train) for p in p_in],
            "holdout_accuracy": [accuracy(p, hold) for p in p_ho], "holdout_auc": [auc(p, hold) for p in p_ho], "tuned_index": i, "tuned_value": grid[i]}


part8 = {}
for m in ("lpm", "logit", "probit"):
    part8[m] = {}
    for penalty in ("ridge", "lasso"):
        def predict(est, rows):
            scale = cls.scale(est)
            Z = cls.z(rows, scale)
            return [probability(m, signal(b[0], b[1:], Z)) for b in classifier_path(cls.z(est, scale), cls_y[est], m, penalty)]
        path = classifier_path(cls.z(train, cls.scale(train)), cls_y[train], m, penalty)
        part8[m][penalty] = {**cls_curve(LAMBDAS, predict), "coefficients": {"by_lambda": path}}
part8["knn"] = cls_curve(CLS_K_GRID, lambda est, rows: knn_predict(cls, cls_y, est, rows, CLS_K_GRID))
MINE["part8.tuning"] = part8

print(f"\nPart 8. Classification: tuning (K = {len(tune_part['folds'])})")
before7, rows8, zero = {r["id"]: r for r in rows7}, [], 0.0
for m, penalty in [(m, p) for m in ("lpm", "logit", "probit") for p in ("ridge", "lasso")] + [("knn", None)]:
    c, b = part8[m][penalty] if penalty else part8[m], before7[m]
    i, i0 = c["tuned_index"], 0 if penalty else CLS_K_GRID.index(CLS_K)
    rows8.append({"tuned_value": c["tuned_value"], "cv_accuracy_before": c["cv_accuracy"][i0], "cv_accuracy_after": c["cv_accuracy"][i],
                  "holdout_accuracy_before": b["holdout_accuracy"], "holdout_accuracy_after": c["holdout_accuracy"][i],
                  "holdout_auc_before": b["holdout_auc"], "holdout_auc_after": c["holdout_auc"][i]})
    r = rows8[-1]
    print(f"  {CLS_MODELS[m] + (', ' + penalty if penalty else ''):35s} tuned {c['tuned_value']:<8.3g} cross-validated {r['cv_accuracy_before']:.4f} -> {r['cv_accuracy_after']:.4f}"
          f"  holdout {r['holdout_accuracy_before']:.4f} -> {r['holdout_accuracy_after']:.4f}  holdout AUC {r['holdout_auc_before']:.4f} -> {r['holdout_auc_after']:.4f}")
    if penalty:
        zero = max(zero, np.max(np.abs(c["coefficients"]["by_lambda"][0] - fits[m]["beta"])))
part8["summary"] = rows8
print(f"  lambda = 0 check: largest difference from Part 6 {zero:.1e} ({'passes' if zero <= 1e-8 else 'FAILS'})")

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
    """Walk through this script's results beside the other's; note every number's difference."""
    if isinstance(mine, dict):
        for k, v in mine.items():
            compare(v, page[k], f"{path}.{k}", found)
    elif isinstance(mine, (list, tuple, np.ndarray)):
        if len(mine) != len(page):
            raise SystemExit(f"{path}: {len(mine)} values here, {len(page)} in the file")
        for i, v in enumerate(mine):
            compare(v, page[i], f"{path}[{i}]", found)
    elif isinstance(mine, str):
        found.append((0.0 if mine == page else np.inf, path))
    else:
        found.append((abs(mine - page) / max(abs(page), 1e-6), path))


if PAGE:
    other = PAGE.get("source", "the page")
    print(f"\nAgainst {other} (largest relative difference; 5e-04 is three significant digits)")
    passed = sklearn_agrees
    for key, value in MINE.items():
        found = []
        compare(value, PAGE["results"][key], key, found)
        gap, where = max(found)
        passed &= gap < 5e-4
        print(f"  {key:24s} {len(found):5d} values  {gap:.1e}  {'agrees' if gap < 5e-4 else 'DIFFERS at ' + where}")
    print(f"Every value agrees with {other} to three significant digits." if passed else f"Some values DIFFER from {other} or from scikit-learn.")
    sys.exit(0 if passed else 1)
sys.exit(0 if sklearn_agrees else 1)
