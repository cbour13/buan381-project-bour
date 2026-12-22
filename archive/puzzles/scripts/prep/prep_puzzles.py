#!/usr/bin/env python3
"""Prepare the Lichess puzzle data for the regression task (predict a puzzle's rating).

Run from anywhere; paths are relative to the project root. Two stages:

  1. explore  Download lichess_db_puzzle.csv.zst to data/raw/ (or use the copy
              already there), stream it, print the distributions of
              RatingDeviation and NbPlays, and suggest a filter that keeps only
              puzzles with settled ratings.

        python3 scripts/prep/prep_puzzles.py explore

  2. build    Apply the chosen filter, draw a seeded random sample, save it
              untouched as data/raw/untouched/puzzles_raw_sample.csv and, without
              GameUrl, as data/raw/puzzles_raw_sample.csv, build
              data/clean/puzzles.csv, and write the checks to data/check/.

        python3 scripts/prep/prep_puzzles.py build --max-rd R --min-plays P [--seed 381] [--n 2000]

The full file is never held in memory: both stages read it in chunks.

Every input is computed from the position the solver faces, i.e. after the
opponent's first move (Moves[0]) is played on FEN, except material_balance,
which is computed on the FEN as given. The solver is the side not to move in
the raw FEN. RatingDeviation and NbPlays are used only to select puzzles with
settled ratings; like Popularity, they exist only after people play the puzzle,
so as inputs they would be leakage.
"""

import argparse
import hashlib
import json
import math
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import chess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
CHECK = ROOT / "data" / "check"

URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
ZST = RAW / "lichess_db_puzzle.csv.zst"
META = RAW / "puzzles_download.json"
RAW_SAMPLE = RAW / "puzzles_raw_sample.csv"                    # committed, without GameUrl
UNTOUCHED = RAW / "untouched" / "puzzles_raw_sample.csv"       # not committed: git ignores untouched/
CLEAN_OUT = CLEAN / "puzzles.csv"
LOG_OUT = CHECK / "puzzles_prep_log.json"

COLUMNS = ["PuzzleId", "FEN", "Moves", "Rating", "RatingDeviation", "Popularity",
           "NbPlays", "Themes", "GameUrl", "OpeningTags", "DailyDate"]
DEFAULT_SEED = 381
DEFAULT_N = 2000
CHUNK = 250_000

PIECE_VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
               chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
PHASES = ("opening", "middlegame", "endgame")
NUMERIC_INPUTS = ["solution_moves", "n_pieces", "material_balance", "move_number", "n_legal_moves"]
CLEAN_COLUMNS = ["rating"] + NUMERIC_INPUTS + ["is_mate", "phase", "solver_color"]  # is_mate: 0/1

PLAY_EDGES = [0, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000, math.inf]
PCTS = [0, 1, 5, 10, 25, 50, 75, 90, 95, 99, 100]


# --------------------------------------------------------------------------- download

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def ensure_file():
    """Use the copy in data/raw/ if there is one; otherwise download it. Return its metadata."""
    RAW.mkdir(parents=True, exist_ok=True)
    if ZST.exists():
        if META.exists():
            meta = json.loads(META.read_text())
            if meta.get("bytes") == ZST.stat().st_size:
                return meta
        mtime = datetime.fromtimestamp(ZST.stat().st_mtime, timezone.utc)
        meta = {"source": URL, "license": "CC0",
                "obtained": "local copy already in data/raw/ (not downloaded by this script)",
                "downloaded_at_utc": None,
                "file_modified_utc": mtime.isoformat(timespec="seconds"),
                "bytes": ZST.stat().st_size, "sha256": sha256(ZST)}
        META.write_text(json.dumps(meta, indent=2) + "\n")
        return meta

    print(f"Downloading {URL}")
    part = ZST.with_name(ZST.name + ".part")
    req = urllib.request.Request(URL, headers={"User-Agent": "course-project-data-prep"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        last_modified = r.headers.get("Last-Modified")
        done, next_pct = 0, 10
        while block := r.read(1 << 20):
            f.write(block)
            h.update(block)
            done += len(block)
            if total and done * 100 >= next_pct * total:
                print(f"  {next_pct:3d}%  {done / 1e6:,.0f} MB")
                next_pct += 10
    if total and done != total:
        raise SystemExit(f"Download incomplete: {done} of {total} bytes. Delete {part} and rerun.")
    part.rename(ZST)
    meta = {"source": URL, "license": "CC0", "obtained": "downloaded by this script",
            "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "server_last_modified": last_modified, "bytes": done, "sha256": h.hexdigest()}
    META.write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def check_header():
    header = list(pd.read_csv(ZST, compression="zstd", nrows=0).columns)
    if header != COLUMNS:
        missing = [c for c in COLUMNS if c not in header]
        print(f"WARNING: header differs from the expected columns.\n  file:     {header}\n"
              f"  expected: {COLUMNS}")
        if missing:
            raise SystemExit(f"Missing columns: {missing}")
    return header


def rel(path):
    """Path relative to the project root when it is inside it."""
    path = Path(path)
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


def chunks(**kw):
    return pd.read_csv(ZST, compression="zstd", chunksize=CHUNK, **kw)


# --------------------------------------------------------------------------- stage 1: explore

def quantiles(counts, pcts):
    """Exact percentiles (lower interpolation) from a value -> count table."""
    s = pd.Series(counts).sort_index()
    cum = s.cumsum().to_numpy()
    n = cum[-1]
    out = {}
    for p in pcts:
        k = min(int(math.floor(p / 100 * (n - 1))), n - 1)  # 0-based rank
        out[p] = s.index[np.searchsorted(cum, k + 1)]
    return out


def explore():
    meta = ensure_file()
    check_header()
    rd_counts, plays_counts = Counter(), Counter()
    joint = None  # per (RD value, NbPlays bucket): count, sum and sum of squares of Rating
    n = phase_none = phase_multi = 0
    for c in chunks(usecols=["Rating", "RatingDeviation", "NbPlays", "Themes"]):
        n += len(c)
        rd_counts.update(c["RatingDeviation"].value_counts().to_dict())
        plays_counts.update(c["NbPlays"].value_counts().to_dict())
        bucket = np.searchsorted(PLAY_EDGES, c["NbPlays"].to_numpy(), side="right") - 1
        y = c["Rating"].astype(float)
        g = pd.DataFrame({"rd": c["RatingDeviation"], "bucket": bucket, "y": y, "y2": y * y})
        agg = g.groupby(["rd", "bucket"]).agg(k=("y", "size"), s=("y", "sum"), s2=("y2", "sum"))
        joint = agg if joint is None else joint.add(agg, fill_value=0)
        k = sum(c["Themes"].fillna("").str.contains(rf"(?:^|\s){p}(?:\s|$)", regex=True).astype(int)
                for p in PHASES)
        phase_none += int((k == 0).sum())
        phase_multi += int((k > 1).sum())
        print(f"  read {n:,} rows", end="\r", file=sys.stderr)
    print(file=sys.stderr)

    print(f"\nFile: {rel(ZST)}  ({meta['bytes'] / 1e6:,.0f} MB, sha256 {meta['sha256'][:12]}...)")
    print(f"Puzzles: {n:,}\n")

    for name, counts in [("RatingDeviation", rd_counts), ("NbPlays", plays_counts)]:
        q = quantiles(counts, PCTS)
        print(f"{name} percentiles:")
        print("  " + "  ".join(f"p{p}={q[p]:,}" for p in PCTS))
    print()

    rd = pd.Series(rd_counts).sort_index()
    print("RatingDeviation: most common values")
    for v, k in rd.sort_values(ascending=False).head(8).items():
        print(f"  {v:>5}: {k:>9,}  ({k / n:6.1%})")
    print("RatingDeviation: share of puzzles at or below each value")
    for v in [x for x in (rd.index.min(), 70, 75, 76, 77, 78, 80, 85, 90, 100, 120, 150, 200, 300)
              if x >= rd.index.min()]:
        print(f"  <= {v:>4}: {rd[rd.index <= v].sum() / n:6.1%}")
    print()

    plays = pd.Series(plays_counts).sort_index()
    print("NbPlays: share of puzzles with at least each count")
    for t in PLAY_EDGES[:-1]:
        print(f"  >= {t:>6,}: {plays[plays.index >= t].sum() / n:6.1%}")
    print()

    # Filters of the form RD <= r AND NbPlays >= t, evaluated from the joint table.
    jt = joint.reset_index()
    jt["lo"] = [PLAY_EDGES[int(b)] for b in jt["bucket"]]

    def kept(r, t):
        sel = jt[(jt.rd <= r) & (jt.lo >= t)]
        k, s, s2 = sel.k.sum(), sel.s.sum(), sel.s2.sum()
        mean = s / k
        return int(k), mean, math.sqrt((s2 - k * mean * mean) / (k - 1))

    rd_q = quantiles(rd_counts, [1, 5, 10, 25, 50, 75, 90])
    floor = int(rd_q[5])                 # where RD piles up: the practical Glicko-2 floor
    sug_rd, sug_plays = floor + 5, 100   # suggested filter
    rd_cuts = sorted({int(v) for v in rd_q.values()} | {sug_rd})
    play_cuts = [0, 50, 100, 250, 500, 1000, 2500]
    print("Puzzles kept (thousands) by RatingDeviation <= row AND NbPlays >= column")
    print("  RD <=  " + "".join(f"{t:>10,}" for t in play_cuts))
    for r in rd_cuts:
        print(f"  {r:>5}  " + "".join(f"{kept(r, t)[0] / 1000:>10,.0f}" for t in play_cuts))
    print()

    print("Rating of the puzzles each filter keeps (mean, SD with n - 1)")
    candidates = [(math.inf, 0), (sug_rd, 0), (sug_rd, sug_plays), (sug_rd, 500), (sug_rd, 1000),
                  (floor + 1, sug_plays)]
    for r, t in candidates:
        k, m, sd = kept(r, t)
        label = "no filter" if r == math.inf else f"RD <= {r:>3}, NbPlays >= {t:>5,}"
        print(f"  {label:<30} kept {k:>9,} ({k / n:5.1%})   mean {m:7.1f}   SD {sd:6.1f}")
    print()

    print(f"Themes with no phase tag (opening/middlegame/endgame): {phase_none:,} ({phase_none / n:.1%})")
    print(f"Themes with more than one phase tag:                    {phase_multi:,}")

    k, m, sd = kept(sug_rd, sug_plays)
    print(f"""
SUGGESTED FILTER: RatingDeviation <= {sug_rd} and NbPlays >= {sug_plays}  (keeps {k:,} puzzles, {k / n:.1%})
  - RD piles up between {int(rd_q[1])} and about {sug_rd}: Glicko-2 adds a little uncertainty back
    each rating period, so about {floor} (the 5th percentile) is the practical floor. Within
    5 points of it a rating is as settled as Lichess ratings get: rating +/- 2 RD is
    +/- {2 * sug_rd} points or less.
  - Under Glicko-2 a puzzle's RD can fall near the floor after a few dozen attempts.
    Requiring {sug_plays} plays makes each kept rating rest on many results.
  - Stricter cuts keep plenty of puzzles for a sample of {DEFAULT_N:,}, but they favour puzzles
    Lichess serves often; compare the rating mean and SD above before tightening.""")

    summary = {"rows": n, "rd_percentiles": {str(k): int(v) for k, v in quantiles(rd_counts, PCTS).items()},
               "nbplays_percentiles": {str(k): int(v) for k, v in quantiles(plays_counts, PCTS).items()},
               "phase_none": phase_none, "phase_multi": phase_multi,
               "suggested_filter": {"max_rd": sug_rd, "min_plays": sug_plays, "kept": k}}
    CHECK.mkdir(parents=True, exist_ok=True)
    (CHECK / "puzzles_explore.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"\nSaved {rel(CHECK / 'puzzles_explore.json')}")
    print("\nNext: choose the filter, then run\n"
          "  python3 scripts/prep/prep_puzzles.py build --max-rd R --min-plays P")


# --------------------------------------------------------------------------- stage 2: build

def is_mate_theme(t):
    return t == "mate" or t.startswith("mateIn") or t.endswith("Mate")


def material(board, color):
    return sum(PIECE_VALUE[p.piece_type] for p in board.piece_map().values() if p.color == color)


def features(fen, moves_str, themes_str, rating):
    """Inputs for one puzzle. Raises ValueError on a row that cannot be used.

    material_balance is computed on the FEN as given (before the opponent's first move);
    every other input is computed on the position after the opponent's first move.
    """
    moves = moves_str.split()
    if len(moves) < 2:
        raise ValueError("fewer than two moves")
    board = chess.Board(fen)
    solver = not board.turn                      # the side NOT to move in the raw FEN
    balance = material(board, solver) - material(board, not solver)

    first = chess.Move.from_uci(moves[0])
    if first not in board.legal_moves:
        raise ValueError("opponent's first move is illegal in FEN")
    board.push(first)                            # the position the solver faces

    line = board.copy(stack=False)
    for u in moves[1:]:
        m = chess.Move.from_uci(u)
        if m not in line.legal_moves:
            raise ValueError("solution line contains an illegal move")
        line.push(m)

    themes = themes_str.split()
    phase = [t for t in themes if t in PHASES]
    if len(phase) > 1:
        raise ValueError("more than one phase theme")
    return {
        "rating": int(rating),
        "solution_moves": math.ceil((len(moves) - 1) / 2),
        "n_pieces": len(board.piece_map()),
        "material_balance": balance,
        "move_number": board.fullmove_number,
        "n_legal_moves": board.legal_moves.count(),
        "is_mate": int(any(is_mate_theme(t) for t in themes)),
        "phase": phase[0] if phase else "",
        "solver_color": "white" if solver == chess.WHITE else "black",
    }


def build(max_rd, min_plays, seed, n_sample):
    meta = ensure_file()
    header = check_header()
    rng = np.random.default_rng(seed)
    keep = None
    total = n_ok = drop_rd = drop_plays = drop_both = 0
    for c in chunks(dtype=str, keep_default_na=False):
        rows = np.arange(total, total + len(c))
        total += len(c)
        rd = pd.to_numeric(c["RatingDeviation"], errors="coerce")
        plays = pd.to_numeric(c["NbPlays"], errors="coerce")
        bad_rd = ~(rd <= max_rd)          # NaN fails too
        bad_plays = ~(plays >= min_plays)
        drop_both += int((bad_rd & bad_plays).sum())
        drop_rd += int((bad_rd & ~bad_plays).sum())
        drop_plays += int((~bad_rd & bad_plays).sum())
        ok = (~bad_rd & ~bad_plays).to_numpy()
        n_ok += int(ok.sum())
        # One uniform key per filtered row, drawn in file order; the n smallest keys form
        # a simple random sample without replacement. Independent of the chunk size.
        f = c[ok].copy()
        f["_row"] = rows[ok]
        f["_key"] = rng.random(len(f))
        keep = f if keep is None else pd.concat([keep, f])
        keep = keep.nsmallest(n_sample, "_key")
        print(f"  read {total:,} rows", end="\r", file=sys.stderr)
    print(file=sys.stderr)
    if n_ok < n_sample:
        raise SystemExit(f"Only {n_ok:,} puzzles pass the filter; cannot sample {n_sample:,}.")

    sample = keep.sort_values("_row")            # file order
    UNTOUCHED.parent.mkdir(parents=True, exist_ok=True)
    sample[header].to_csv(UNTOUCHED, index=False, lineterminator="\n")
    sample[header].drop(columns="GameUrl").to_csv(RAW_SAMPLE, index=False, lineterminator="\n")

    # Build the clean file from the saved raw sample, so it depends on nothing else.
    raw = pd.read_csv(RAW_SAMPLE, dtype=str, keep_default_na=False)
    out, dropped = [], []
    for r in raw.itertuples(index=False):
        try:
            out.append(features(r.FEN, r.Moves, r.Themes, r.Rating))
        except ValueError as e:
            dropped.append({"PuzzleId": r.PuzzleId, "reason": str(e)})
    clean = pd.DataFrame(out, columns=CLEAN_COLUMNS)
    CLEAN.mkdir(parents=True, exist_ok=True)
    clean.to_csv(CLEAN_OUT, index=False, lineterminator="\n")

    report(clean, raw, meta, dict(max_rd=max_rd, min_plays=min_plays, seed=seed, n=n_sample),
           dict(total=total, kept=n_ok, rd_only=drop_rd, plays_only=drop_plays, both=drop_both),
           dropped)


# --------------------------------------------------------------------------- verification

def working(row):
    """material_balance and n_legal_moves for one raw puzzle, with every step shown."""
    name = {chess.WHITE: "White", chess.BLACK: "Black"}
    board = chess.Board(row.FEN)
    solver = not board.turn
    out = [f"Puzzle {row.PuzzleId}  (rating {row.Rating})",
           f"  Raw FEN: {row.FEN}",
           f"  {name[board.turn]} is to move in the raw FEN, so the solver is {name[solver]}.",
           "", *("    " + s for s in str(board).splitlines()), "",
           "  material_balance, on the raw FEN (P=1, N=3, B=3, R=5, Q=9; kings count 0):"]
    totals = {}
    for role, color in (("solver", solver), ("opponent", not solver)):
        terms = []
        for pt, sym in ((chess.QUEEN, "Q"), (chess.ROOK, "R"), (chess.BISHOP, "B"),
                        (chess.KNIGHT, "N"), (chess.PAWN, "P")):
            k = len(board.pieces(pt, color))
            if k:
                terms.append(f"{k}{sym}x{PIECE_VALUE[pt]}")
        totals[role] = material(board, color)
        out.append(f"    {role:<8} ({name[color]}): {' + '.join(terms) or 'no pieces'} = {totals[role]}")
    out.append(f"    material_balance = {totals['solver']} - {totals['opponent']} = "
               f"{totals['solver'] - totals['opponent']:+d}")

    uci = row.Moves.split()[0]
    move = chess.Move.from_uci(uci)
    san = board.san(move)
    board.push(move)
    legal = sorted(board.san(m) for m in board.legal_moves)
    out += ["", f"  n_legal_moves, after the opponent's first move {uci} ({san}):",
            f"    FEN: {board.fen()}", "", *("    " + s for s in str(board).splitlines()), "",
            f"    {name[solver]}'s legal moves ({len(legal)}):"]
    for i in range(0, len(legal), 12):
        out.append("      " + ", ".join(legal[i:i + 12]))
    out.append(f"    n_legal_moves = {len(legal)}")
    return "\n".join(out)


def knot_sets(x, max_k=5):
    """Interior knots at evenly spaced quantiles: K knots at probabilities j/(K+1), j = 1..K.

    Quantiles use linear interpolation (numpy's default, the same as R's quantile type 7).
    """
    return {k: np.quantile(x, [j / (k + 1) for j in range(1, k + 1)]) for k in range(1, max_k + 1)}


def degeneracy(x, y, knots):
    """Rank and fitted values of the cubic splines (truncated-power basis) and the degree-4
    polynomial. x is rescaled to [0, 1] for numerical stability only; this changes neither
    the column space nor the fitted values."""
    lo, hi = float(x.min()), float(x.max())
    z = (x - lo) / (hi - lo)
    group_mean = y.groupby(x).transform("mean").to_numpy()

    def fit(cols):
        X = np.column_stack(cols)
        beta, *_ = np.linalg.lstsq(X, y.to_numpy(float), rcond=None)
        return X.shape[1], int(np.linalg.matrix_rank(X)), X @ beta

    poly = fit([z ** p for p in range(5)])
    rows, prev = [], None
    for k, kn in knots.items():
        kz = (kn - lo) / (hi - lo)
        ncol, rank, fitted = fit([z ** p for p in range(4)] + [np.clip(z - t, 0, None) ** 3 for t in kz])
        rows.append({"K": k, "knots": kn.tolist(), "columns": ncol, "rank": rank,
                     "vs_group_means": float(np.abs(fitted - group_mean).max()),
                     "vs_poly4": float(np.abs(fitted - poly[2]).max()),
                     "vs_previous_K": None if prev is None else float(np.abs(fitted - prev).max())})
        prev = fitted
    return {"spline": rows, "poly4": {"columns": poly[0], "rank": poly[1],
                                      "vs_group_means": float(np.abs(poly[2] - group_mean).max())}}


def fmt(v):
    return f"{v:g}"


def explain(name, x, knots, deg):
    d = int(x.nunique())
    counts = x.value_counts().sort_index()
    tied = {k: kn for k, kn in knots.items() if len(np.unique(kn)) < len(kn)}
    lo, hi = x.min(), x.max()
    edge = {k: kn for k, kn in knots.items() if np.any(kn <= lo) or np.any(kn >= hi)}
    same = 1e-6  # rating points: below this two fits are identical

    L = ["", "=" * 78, f"STOP: the key input {name} needs a decision before any spline or",
         "polynomial is fitted. Raise it with the instructor.", "=" * 78, "",
         f"{name} takes {d} distinct values in {len(x):,} puzzles:",
         "  " + ", ".join(f"{fmt(v)} (n = {c:,})" for v, c in counts.items())]
    if tied:
        L.append("Knot sets with ties: " + "; ".join(
            f"K = {k}: {', '.join(fmt(t) for t in kn)}" for k, kn in tied.items()))
    else:
        L.append("No knot set has ties.")
    if edge:
        L.append("Knot sets with a knot on the smallest or largest value "
                 f"({fmt(lo)} or {fmt(hi)}): " + ", ".join(f"K = {k}" for k in edge))

    L += ["", "The spline (cubic, truncated-power basis 1, x, x^2, x^3, (x - k1)+^3, ..., (x - kK)+^3,",
          "so 4 + K columns; for another degree the column counts change, the logic does not):",
          "- Tied knots: two knots at the same value give two identical columns (x - k)+^3.",
          "  The design matrix loses rank, so C(beta) has no unique minimiser: the two betas",
          "  are not identified, only their sum. A ridge penalty (lambda > 0) would pick a",
          "  split, but the fit is still that of a spline with fewer distinct knots. Asking",
          "  for K knots silently fits fewer.",
          "- A knot on the largest value gives a column of zeros; a knot on the smallest gives",
          "  (x - min)^3, a cubic already in the basis. Neither adds anything.",
          f"- With {d} distinct values, no function of x alone can take more than {d} different",
          f"  fitted values, so any basis with more than {d} columns is rank-deficient here.",
          "- (In a B-spline basis a repeated knot does not duplicate a column; it lowers the",
          "  smoothness at that knot, a kink or a jump. That is a different model, not a",
          "  more flexible one.)", "",
          f"  Fitted by least squares on all {len(x):,} puzzles (a diagnostic, not model selection):",
          "  K  knots                     columns  rank  max |fit - mean rating at each value|  "
          "max |fit - fit with K - 1|"]
    for r in deg["spline"]:
        prev = "" if r["vs_previous_K"] is None else (
            "identical" if r["vs_previous_K"] < same else f"{r['vs_previous_K']:.2f}")
        g = "identical" if r["vs_group_means"] < same else f"{r['vs_group_means']:.2f}"
        L.append(f"  {r['K']}  {', '.join(fmt(t) for t in r['knots']):<25} {r['columns']:>7}  "
                 f"{r['rank']:>4}  {g:>38}  {prev:>26}")

    p = deg["poly4"]
    pg = "identical" if p["vs_group_means"] < same else f"{p['vs_group_means']:.2f}"
    L += ["", f"The degree-4 polynomial (1, x, x^2, x^3, x^4: {p['columns']} columns, rank {p['rank']} here):"]
    if d == 5:
        L += ["- With exactly 5 distinct values it is saturated: it passes through the mean rating",
              f"  at each value (max difference: {pg}). Every spline above with rank 5 gives",
              "  the identical fitted values. So the polynomial and those splines have the same",
              "  expected in-sample error, and the same cross-validated error in every fold whose",
              "  training partition contains all 5 values. Comparing them tells you nothing."]
    elif d < 5:
        L += [f"- With only {d} distinct values it is rank-deficient: C(beta) has no unique",
              "  minimiser, and it fits the mean rating at each value, like every spline here."]
    else:
        L += [f"- With {d} distinct values it is not saturated (rank 5 of {d} possible), but a cubic",
              f"  spline saturates at {d - 4} distinct interior knots; past that, more knots give",
              "  identical fits."]
    rare = counts[counts < 10]
    if len(rare):
        single = [fmt(v) for v, c in counts.items() if c == 1]
        L += [f"- Rare values: {', '.join(f'{fmt(v)} (n = {c})' for v, c in rare.items())}.",
              f"  These {int(rare.sum())} puzzles alone set the shape of x^3 and x^4 (and of any knot",
              "  above them) at the end of the range, so they have high leverage."]
        if single:
            L += [f"  A value with a single puzzle ({', '.join(single)}) is never in the training",
                  "  partition of the fold that validates it, so its prediction there is always an",
                  "  extrapolation of the polynomial or spline."]
        if d - len(rare) < 5:
            L += [f"  If a training partition kept fewer than 5 distinct values, the polynomial would",
                  "  also lose rank."]
    L += ["", "STOP."]
    return "\n".join(L)


def scatter(clean, x, r):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    ink, ink2, grid, mark = "#191919", "#666666", "#e6e6e6", "#6a4ce2"
    fig, ax = plt.subplots(figsize=(7, 4.6), dpi=150)
    ax.scatter(clean[x], clean["rating"], s=16, c=mark, alpha=0.35,
               edgecolors="#ffffff", linewidths=0.9)
    ax.set_xlabel(x, color=ink)
    ax.set_ylabel("rating (Lichess puzzle rating points)", color=ink)
    ax.set_title(f"Puzzle rating against {x}  (n = {len(clean):,}, r = {r:+.3f})",
                 color=ink, fontsize=11, loc="left")
    ax.grid(True, color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(grid)
    ax.tick_params(colors=ink2)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))  # inputs are counts
    fig.tight_layout()
    path = CHECK / f"puzzles_rating_vs_{x}.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def report(clean, raw, meta, params, filt, dropped):
    CHECK.mkdir(parents=True, exist_ok=True)
    print(f"\nFilter: RatingDeviation <= {params['max_rd']:g} and NbPlays >= {params['min_plays']}")
    print(f"  file rows {filt['total']:,}; kept {filt['kept']:,}; dropped {filt['total'] - filt['kept']:,} "
          f"(RD only {filt['rd_only']:,}, NbPlays only {filt['plays_only']:,}, both {filt['both']:,})")
    print(f"Sample: {len(raw):,} rows, seed {params['seed']} -> {rel(RAW_SAMPLE)}")
    print(f"Rows dropped while building features: {len(dropped)}")
    for d in dropped:
        print(f"  {d['PuzzleId']}: {d['reason']}")
    print(f"\nRows in {rel(CLEAN_OUT)}: {len(clean):,}\n")

    num = clean[["rating"] + NUMERIC_INPUTS + ["is_mate"]]
    desc = num.describe().T
    desc["std"] = num.std(ddof=1)
    print("Summary statistics (std uses n - 1):")
    print(desc.to_string(float_format=lambda v: f"{v:,.2f}"))

    cats = {}
    print()
    for col in ["phase", "solver_color"]:
        vc = clean[col].replace("", "(none)").value_counts()
        cats[col] = vc.to_dict()
        print(f"  {col}: " + ", ".join(f"{k} {v:,} ({v / len(clean):.1%})" for k, v in vc.items()))
    phase_none = int((clean["phase"] == "").sum())
    print(f"  is_mate (0/1 indicator): 1 for {int(clean['is_mate'].sum()):,} "
          f"({clean['is_mate'].mean():.1%}), 0 for {int((clean['is_mate'] == 0).sum()):,}")

    themes = raw["Themes"].str.split()
    no_mate_tag = int(sum(1 for t in themes if "mate" not in t and any(is_mate_theme(x) for x in t)))
    print(f"  is_mate check: puzzles with a mate pattern theme but no 'mate' tag: {no_mate_tag}")

    corr = {c: float(clean["rating"].corr(clean[c])) for c in NUMERIC_INPUTS}
    distinct = {c: int(clean[c].nunique()) for c in NUMERIC_INPUTS}
    quart = {c: [float(v) for v in clean[c].quantile([0.25, 0.5, 0.75])] for c in NUMERIC_INPUTS}
    print("\nNumeric inputs, by |correlation with rating|  (quartiles: linear interpolation)")
    print(f"  {'input':<17} {'r':>7}  {'distinct':>8}  {'Q1':>6} {'median':>6} {'Q3':>6}")
    for c in sorted(NUMERIC_INPUTS, key=lambda c: -abs(corr[c])):
        q = quart[c]
        print(f"  {c:<17} {corr[c]:+.3f}  {distinct[c]:>8}  {q[0]:>6g} {q[1]:>6g} {q[2]:>6g}")
    r_mate = float(clean["rating"].corr(clean["is_mate"]))
    print(f"  (is_mate is a 0/1 indicator, not a numeric input: r = {r_mate:+.3f}, "
          "left out of the key-input choice)")

    print("\nHand check: the first two puzzles in the sample\n")
    dropped_ids = {d["PuzzleId"] for d in dropped}
    clean_ids = [p for p in raw["PuzzleId"] if p not in dropped_ids]   # clean row i <-> this id
    for r in [r for r in raw.itertuples(index=False) if r.PuzzleId not in dropped_ids][:2]:
        print(working(r))
        row = clean.iloc[clean_ids.index(r.PuzzleId)]
        print(f"  -> {rel(CLEAN_OUT)} has material_balance = {row['material_balance']}, "
              f"n_legal_moves = {row['n_legal_moves']}\n")

    key = max(NUMERIC_INPUTS, key=lambda c: abs(corr[c]))
    path = scatter(clean, key, corr[key])
    print(f"Key input: {key} (r = {corr[key]:+.3f}, the highest |r| among the numeric inputs)")
    print(f"Scatter saved to {rel(path)}")

    knots = knot_sets(clean[key])
    print(f"\nInterior knots for {key} at evenly spaced quantiles j/(K+1) "
          "(linear interpolation, as R's quantile type 7):")
    for k, kn in knots.items():
        tie = "   <- ties" if len(np.unique(kn)) < len(kn) else ""
        probs = ", ".join(f"{j / (k + 1):.3f}" for j in range(1, k + 1))
        print(f"  K = {k}: {', '.join(fmt(t) for t in kn):<28} (p = {probs}){tie}")

    few = distinct[key] < 10
    ties = any(len(np.unique(kn)) < len(kn) for kn in knots.values())
    deg = degeneracy(clean[key], clean["rating"], knots) if (few or ties) else None

    log = {"source": meta, "filter": params | {"rows": filt}, "dropped_in_features": dropped,
           "clean_rows": len(clean), "phase_none": phase_none, "categorical": cats,
           "numeric_summary": desc.round(4).to_dict(orient="index"),
           "correlation_with_rating": corr, "is_mate_correlation": r_mate,
           "distinct_values": distinct, "quartiles": quart,
           "key_input": key, "knots": {k: v.tolist() for k, v in knots.items()},
           "fewer_than_10_distinct": few, "knot_ties": ties, "degeneracy": deg,
           "mate_pattern_without_mate_tag": no_mate_tag,
           "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    LOG_OUT.write_text(json.dumps(log, indent=2, default=str) + "\n")
    print(f"\nLog saved to {rel(LOG_OUT)}")

    if deg is not None:
        print(explain(key, clean[key], knots, deg))


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="stage", required=True)
    sub.add_parser("explore", help="download/stream the file and print RD and NbPlays distributions")
    b = sub.add_parser("build", help="filter, sample and build data/clean/puzzles.csv")
    b.add_argument("--max-rd", type=float, required=True, help="keep RatingDeviation <= this")
    b.add_argument("--min-plays", type=int, required=True, help="keep NbPlays >= this")
    b.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"sampling seed (default {DEFAULT_SEED})")
    b.add_argument("--n", type=int, default=DEFAULT_N, help=f"sample size (default {DEFAULT_N})")
    a = ap.parse_args()
    if a.stage == "explore":
        explore()
    else:
        build(a.max_rd, a.min_plays, a.seed, a.n)


if __name__ == "__main__":
    main()
