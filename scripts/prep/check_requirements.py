#!/usr/bin/env python3
"""Check the Step 1 requirements for both clean files and print pass or fail.

    python3 scripts/prep/check_requirements.py [--min-r 0.3]

Reads data/clean/acpl.csv and data/clean/games.csv (plus the two raw samples, for the
cut and overlap checks). Writes nothing. Exit status 0 if every check passes, else 1.

Requirements
1. At least 300 rows.
2. At least 3 inputs, at least 2 of them numeric.
3. Regression: an input visibly related to the output. Reported as the highest absolute
   correlation; passes if it is at least --min-r (default 0.3). Step 1 gives no number,
   so the threshold is a choice and is printed with the result.
4. Classification: the smaller class is at least 20% of rows.
5. No leakage variables: every column is the documented output or a documented input,
   none is known only after the moment of prediction, and no input is nearly a copy of
   the output (|r| >= 0.9).
6. No missing values.
7. The binary output is not a cut of the regression output: white_acpl is not in
   games.csv, and on the 2,000 ACPL games no threshold on white_acpl reproduces white_win
   (best threshold accuracy below 100%).
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "data" / "clean"
RAW = ROOT / "data" / "raw"

SPECS = {
    "acpl.csv": {
        "task": "regression", "output": "white_acpl", "predicted": "after the game ends",
        "inputs": ["white_rating", "black_rating", "n_moves", "base_seconds", "increment_seconds",
                   "time_class"],
        # Known only after the result, or left out by instruction (Black's accuracy).
        "leaks": ["Result", "white_win", "WhiteRatingDiff", "BlackRatingDiff", "Termination",
                  "black_acpl"],
    },
    "games.csv": {
        "task": "classification", "output": "white_win", "predicted": "before the game starts",
        "inputs": ["rating_diff", "avg_rating", "base_seconds", "increment_seconds", "time_class"],
        # Known only after the game starts.
        "leaks": ["Result", "white_acpl", "WhiteRatingDiff", "BlackRatingDiff", "Termination",
                  "movetext", "n_moves", "ECO", "Opening"],
    },
}
RESULT_TO_WIN = {"1-0": 1, "0-1": 0, "1/2-1/2": 0}


def best_cut_accuracy(x, y):
    """Highest accuracy of any rule 'y = 1 iff x < c' or 'y = 1 iff x > c' over all cuts c
    between distinct values of x. 1.0 means y is a cut of x."""
    order = np.argsort(x, kind="stable")
    xs, ys = np.asarray(x)[order], np.asarray(y)[order]
    n = len(xs)
    ones_below = np.concatenate([[0], np.cumsum(ys)])                 # y = 1 among first k
    zeros_above = (n - ys.sum()) - (np.arange(n + 1) - ones_below)   # y = 0 among the rest
    acc_low = (ones_below + zeros_above) / n                         # predict 1 below the cut
    valid = np.concatenate([[True], xs[1:] != xs[:-1], [True]])      # cuts between distinct x
    acc = np.maximum(acc_low, 1 - acc_low)[valid]
    return float(acc.max())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-r", type=float, default=0.3,
                    help="smallest |r| that counts as 'visibly related' (default 0.3)")
    a = ap.parse_args()

    data = {name: pd.read_csv(CLEAN / name) for name in SPECS}
    rows = []  # (requirement, {file: (status, detail)})

    def add(req, results):
        rows.append((req, results))

    # 1. rows
    add("At least 300 rows", {f: ("PASS" if len(d) >= 300 else "FAIL", f"{len(d):,} rows")
                              for f, d in data.items()})

    # 2. inputs
    res = {}
    for f, d in data.items():
        inputs = [c for c in d.columns if c != SPECS[f]["output"]]
        numeric = [c for c in inputs if pd.api.types.is_numeric_dtype(d[c])]
        ok = len(inputs) >= 3 and len(numeric) >= 2
        res[f] = ("PASS" if ok else "FAIL", f"{len(inputs)} inputs, {len(numeric)} numeric")
    add("At least 3 inputs, 2 of them numeric", res)

    # 3. regression input related to the output; 4. class balance
    res3, res4, corr_info = {}, {}, {}
    for f, d in data.items():
        out = SPECS[f]["output"]
        numeric = [c for c in d.columns if c != out and pd.api.types.is_numeric_dtype(d[c])]
        r = {c: float(d[out].corr(d[c])) for c in numeric}
        top = max(r, key=lambda c: abs(r[c]))
        corr_info[f] = (top, r[top])
        if SPECS[f]["task"] == "regression":
            res3[f] = ("PASS" if abs(r[top]) >= a.min_r else "FAIL",
                       f"{top}: |r| = {abs(r[top]):.3f} (threshold {a.min_r})")
            res4[f] = ("n/a", "regression task")
        else:
            res3[f] = ("n/a", f"classification task (top |r| {abs(r[top]):.3f}, {top})")
            share = d[out].value_counts(normalize=True)
            ok = set(d[out].unique()) <= {0, 1} and share.min() >= 0.20
            res4[f] = ("PASS" if ok else "FAIL", f"smaller class {share.idxmin()}: {share.min():.2%}")
    add("Regression input visibly related to output", res3)
    add("Smaller class at least 20%", res4)

    # 5. leakage
    res = {}
    for f, d in data.items():
        spec = SPECS[f]
        cols = [c for c in d.columns if c != spec["output"]]
        leaks = [c for c in cols if c.lower() in {x.lower() for x in spec["leaks"]}]
        unknown = [c for c in cols if c not in spec["inputs"]]
        num = [c for c in cols if pd.api.types.is_numeric_dtype(d[c])]
        copies = [c for c in num if abs(d[spec["output"]].corr(d[c])) >= 0.9]
        problems = ([f"post-prediction: {leaks}"] if leaks else []) + \
                   ([f"undocumented: {unknown}"] if unknown else []) + \
                   ([f"|r| >= 0.9: {copies}"] if copies else [])
        res[f] = ("FAIL" if problems else "PASS",
                  "; ".join(problems) if problems else f"inputs all known {spec['predicted']}")
    add("No leakage variables", res)

    # 6. missing values
    res = {}
    for f in SPECS:
        d = pd.read_csv(CLEAN / f, dtype=str, keep_default_na=False)
        missing = int((d == "").sum().sum() + d.isin(["NA", "NaN", "nan", "null", "None"]).sum().sum())
        res[f] = ("PASS" if missing == 0 else "FAIL", f"{missing} missing cells")
    add("No missing values", res)

    # 7. binary output is not a cut of the regression output
    acpl, games = data["acpl.csv"], data["games.csv"]
    raw_acpl = pd.read_csv(RAW / "acpl_raw_sample.csv", dtype=str, keep_default_na=False)
    raw_games = pd.read_csv(RAW / "games_raw_sample.csv", dtype=str, keep_default_na=False)
    aligned = len(raw_acpl) == len(acpl)
    win = raw_acpl["Result"].map(RESULT_TO_WIN)
    cut_acc = best_cut_accuracy(acpl["white_acpl"].to_numpy(), win.to_numpy()) if aligned else float("nan")
    r_win_acpl = float(acpl["white_acpl"].corr(win)) if aligned else float("nan")
    separate = "white_acpl" not in games.columns and "white_win" not in acpl.columns
    # The committed samples have no game ID, so a shared game is one with the same date, ratings and moves.
    same = ["UTCDate", "WhiteElo", "BlackElo", "movetext"]
    overlap = len(set(map(tuple, raw_acpl[same].to_numpy())) & set(map(tuple, raw_games[same].to_numpy())))
    ok = separate and aligned and cut_acc < 1.0
    detail = (f"different source fields (Result vs evals); best cut of white_acpl reproduces "
              f"white_win for {cut_acc:.1%} of ACPL games; shared games: {overlap}")
    add("Binary output is not a cut of the regression output",
        {f: ("PASS" if ok else "FAIL", detail if f == "games.csv" else "see games.csv") for f in SPECS})

    # ------------------------------------------------------------------ table
    w_req, w_cell = 52, 7
    print(f"{'Requirement':<{w_req}} {'acpl.csv':<{w_cell}} {'games.csv':<{w_cell}}")
    print("-" * (w_req + 2 * w_cell + 2))
    for req, res in rows:
        print(f"{req:<{w_req}} {res['acpl.csv'][0]:<{w_cell}} {res['games.csv'][0]:<{w_cell}}")
    print("\nDetails")
    for req, res in rows:
        print(f"  {req}")
        for f in SPECS:
            print(f"    {f:<10} {res[f][0]:<5} {res[f][1]}")
    print(f"\n  white_acpl vs white_win on the {len(acpl):,} ACPL games: r = {r_win_acpl:+.3f}")

    failed = [req for req, res in rows if any(s == "FAIL" for s, _ in res.values())]
    print("\nAll requirements pass." if not failed else f"\nFAILED: {failed}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
