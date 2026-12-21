#!/usr/bin/env python3
"""EXPLORATION ONLY: could White's average centipawn loss (ACPL) replace the puzzle
rating as the regression task? Writes to data/check/, never to data/clean/.

    python3 scripts/prep/explore_acpl.py [--month 2025-06] [--part 0] [--seed 381]
                                         [--n 2000] [--min-moves 20]

1. Download one parquet file of the Hugging Face dataset Lichess/standard-chess-games
   to data/raw/ (or use the copy there) and print its schema.
2. Report the share of rated games whose movetext has [%eval] annotations.
3. From rated games with evals and at least --min-moves moves, draw a seeded random
   sample and compute white_acpl, white_rating, black_rating, base_seconds,
   increment_seconds, time_class and n_moves.
4. Check the numeric input most correlated with white_acpl for spline knots.

Definitions
- rated: Event starts with "Rated ".
- n_moves: full moves, i.e. the number of the last move = ceil(plies / 2).
- eval: the [%eval] annotation after a move, in centipawns from White's side (Lichess
  writes evals from White's side already), capped at +/-1000; mate scores count as
  +/-1000 (mate for White = +1000).
- loss on a White move = max(0, eval before - eval after), where "eval before" is the
  eval after the previous Black move. White's first move has no eval before it (the
  movetext has none for the starting position), so it is not scored; neither is any
  White move missing an eval before or after it.
- white_acpl = mean loss over White's scored moves, in centipawns.
- time_class: from Event ("Rated Blitz game" -> blitz), checked against Lichess's rule
  on base + 40 x increment.
"""

import argparse
import hashlib
import io
import json
import math
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import chess
import chess.pgn
import numpy as np
import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CHECK = ROOT / "data" / "check"

DATASET = "Lichess/standard-chess-games"
COLS = ["Event", "Site", "Result", "Termination", "TimeControl", "WhiteElo", "BlackElo", "movetext"]
CAP = 1000
NUMERIC_INPUTS = ["white_rating", "black_rating", "base_seconds", "increment_seconds", "n_moves"]
MOVE_NO = re.compile(r"(?:^|\s)(\d+)\.(?:\.\.)?\s")      # "12. " or "12... ", not "0.18]"
EVAL_TXT = re.compile(r"\[%eval\s+([^\]\s]+)\s*\]")


def rel(path):
    path = Path(path)
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


# --------------------------------------------------------------------------- download

def ensure_file(month, part):
    year, mon = month.split("-")
    tree = f"https://huggingface.co/api/datasets/{DATASET}/tree/main/data/year={year}/month={mon}"
    with urllib.request.urlopen(urllib.request.Request(tree, headers={"User-Agent": "course-project-data-prep"}),
                                timeout=60) as r:
        files = sorted(e["path"] for e in json.load(r) if e["path"].endswith(".parquet"))
    remote = files[part]
    url = f"https://huggingface.co/datasets/{DATASET}/resolve/main/{remote}"
    local = RAW / f"lichess_standard-chess-games_{month}_{Path(remote).name}"
    meta_path = CHECK / f"acpl_download_{month}_part{part:05d}.json"
    if local.exists() and meta_path.exists():
        return local, json.loads(meta_path.read_text())

    meta = {"dataset": f"https://huggingface.co/datasets/{DATASET}", "file": remote, "url": url,
            "files_in_month": len(files), "license": "CC0 (Lichess database)"}
    if local.exists():
        meta["obtained"] = "local copy already in data/raw/"
    else:
        print(f"Downloading {url}")
        partial = local.with_name(local.name + ".part")
        req = urllib.request.Request(url, headers={"User-Agent": "course-project-data-prep"})
        with urllib.request.urlopen(req, timeout=60) as r, open(partial, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done, next_pct = 0, 10
            while block := r.read(1 << 20):
                f.write(block)
                done += len(block)
                if total and done * 100 >= next_pct * total:
                    print(f"  {next_pct:3d}%  {done / 1e6:,.0f} MB", flush=True)
                    next_pct += 10
        if total and done != total:
            raise SystemExit(f"Download incomplete: {done} of {total} bytes. Delete {partial} and rerun.")
        partial.rename(local)
        meta |= {"obtained": "downloaded by this script",
                 "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    h = hashlib.sha256()
    with open(local, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    meta |= {"local_file": str(rel(local)), "bytes": local.stat().st_size, "sha256": h.hexdigest()}
    CHECK.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    return local, meta


# --------------------------------------------------------------------------- per-game quantities

def last_move_number(movetext):
    m = MOVE_NO.findall(movetext)
    return int(m[-1]) if m else 0


def capped(pov):
    """White-side centipawns, capped at +/-CAP; mate scores become +/-CAP."""
    return max(-CAP, min(CAP, pov.white().score(mate_score=100_000)))


def acpl_detail(movetext):
    """Per-White-move table for one game and its white_acpl. Raises ValueError if unparsable."""
    game = chess.pgn.read_game(io.StringIO(movetext))
    if game is None or game.errors:
        raise ValueError(f"PGN parse error: {game.errors if game else 'empty'}")
    board = game.board()
    before = before_txt = None
    rows, plies = [], 0
    for node in game.mainline():
        mover = board.turn
        san = board.san(node.move)
        move_no = board.fullmove_number
        board.push(node.move)
        plies += 1
        e = node.eval()
        txt = EVAL_TXT.search(" ".join(node.comments))
        after, after_txt = (None, None) if e is None else (capped(e), txt.group(1) if txt else "?")
        if mover == chess.WHITE:
            scored = before is not None and after is not None
            rows.append({"move": move_no, "san": san, "before_txt": before_txt, "before": before,
                         "after_txt": after_txt, "after": after,
                         "loss": max(0, before - after) if scored else None})
        before, before_txt = after, after_txt
    losses = [r["loss"] for r in rows if r["loss"] is not None]
    if not losses:
        raise ValueError("no scored White move")
    return rows, float(np.mean(losses)), plies


def time_control(tc):
    if tc in ("-", "", None):
        return np.nan, np.nan
    base, inc = tc.split("+")
    return int(base), int(inc)


def class_from_clock(base, inc):
    """Lichess's rule: estimated duration = base + 40 x increment."""
    if np.isnan(base):
        return "correspondence"
    t = base + 40 * inc
    return ("ultrabullet" if t < 30 else "bullet" if t < 180 else "blitz" if t < 480
            else "rapid" if t < 1500 else "classical")


# --------------------------------------------------------------------------- checks

def knot_sets(x, max_k=5):
    """K interior knots at quantiles j/(K+1), linear interpolation (R's quantile type 7)."""
    return {k: np.quantile(x, [j / (k + 1) for j in range(1, k + 1)]) for k in range(1, max_k + 1)}


def spline_ranks(x, knots):
    """Rank of the cubic truncated-power design 1, x, x^2, x^3, (x - k)+^3 for each K."""
    lo, hi = x.min(), x.max()
    z = (x - lo) / (hi - lo)                    # rescaled for numerical stability only
    out = {}
    for k, kn in knots.items():
        X = np.column_stack([z ** p for p in range(4)] + [np.clip(z - (t - lo) / (hi - lo), 0, None) ** 3
                                                          for t in kn])
        out[k] = (X.shape[1], int(np.linalg.matrix_rank(X)))
    return out


def scatter(df, x, r, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, ink2, grid, mark = "#191919", "#666666", "#e6e6e6", "#6a4ce2"
    fig, ax = plt.subplots(figsize=(7, 4.6), dpi=150)
    ax.scatter(df[x], df["white_acpl"], s=16, c=mark, alpha=0.35, edgecolors="#ffffff", linewidths=0.9)
    ax.set_xlabel(x, color=ink)
    ax.set_ylabel("white_acpl (centipawns)", color=ink)
    ax.set_title(f"White's ACPL against {x}  (n = {df[x].notna().sum():,}, r = {r:+.3f})",
                 color=ink, fontsize=11, loc="left")
    ax.grid(True, color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(grid)
    ax.tick_params(colors=ink2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--month", default="2025-06")
    ap.add_argument("--part", type=int, default=0, help="which parquet file of the month (0-based)")
    ap.add_argument("--seed", type=int, default=381)
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--min-moves", type=int, default=20)
    a = ap.parse_args()
    tag = f"{a.month}_part{a.part:05d}"

    path, meta = ensure_file(a.month, a.part)
    pf = pq.ParquetFile(path)
    print(f"\nFile: {rel(path)}  ({meta['bytes'] / 1e9:.2f} GB; {meta['file']}, 1 of {meta['files_in_month']})")
    print(f"Rows: {pf.metadata.num_rows:,} in {pf.num_row_groups} row groups\n\nSchema:")
    for f in pf.schema_arrow:
        print(f"  {f.name:<16} {f.type}")

    # Stream the file: count, filter, and keep the n eligible games with the smallest keys.
    rng = np.random.default_rng(a.seed)
    total = rated = rated_eval = eligible = 0
    keep = None
    for batch in pf.iter_batches(batch_size=50_000, columns=COLS):
        total += batch.num_rows
        is_rated = pc.starts_with(batch.column("Event"), "Rated ")
        has_eval = pc.match_substring(batch.column("movetext"), "[%eval ")
        rated += pc.sum(is_rated).as_py() or 0
        sel = pc.and_(is_rated, has_eval)
        rated_eval += pc.sum(sel).as_py() or 0
        df = batch.filter(sel).to_pandas()
        if df.empty:
            continue
        df["n_moves"] = df["movetext"].map(last_move_number)
        df = df[df["n_moves"] >= a.min_moves].copy()
        eligible += len(df)
        df["_key"] = rng.random(len(df))       # one key per eligible game, in file order
        df["_row"] = np.arange(eligible - len(df), eligible)
        keep = df if keep is None else pd.concat([keep, df])
        keep = keep.nsmallest(a.n, "_key")
        print(f"  read {total:,} rows", end="\r", file=sys.stderr)
    print(file=sys.stderr)

    print(f"\nGames: {total:,}; rated: {rated:,} ({rated / total:.1%})")
    print(f"Rated games with [%eval] annotations: {rated_eval:,} = {rated_eval / rated:.2%} of rated games")
    print(f"... and at least {a.min_moves} moves: {eligible:,}")
    if eligible < a.n:
        raise SystemExit(f"Only {eligible:,} eligible games; cannot sample {a.n:,}.")

    sample = keep.sort_values("_row").reset_index(drop=True)
    out, dropped, details = [], [], {}
    for g in sample.itertuples(index=False):
        try:
            rows, acpl, plies = acpl_detail(g.movetext)
        except ValueError as e:
            dropped.append({"Site": g.Site, "reason": str(e)})
            continue
        base, inc = time_control(g.TimeControl)
        details[g.Site] = rows
        out.append({"Site": g.Site, "white_acpl": acpl, "white_rating": int(g.WhiteElo),
                    "black_rating": int(g.BlackElo), "base_seconds": base, "increment_seconds": inc,
                    "time_class": re.match(r"Rated (\S+)", g.Event).group(1).lower(),
                    "n_moves": math.ceil(plies / 2), "n_moves_regex": g.n_moves,
                    "white_moves_scored": sum(r["loss"] is not None for r in rows),
                    "Result": g.Result, "Termination": g.Termination, "TimeControl": g.TimeControl})
    res = pd.DataFrame(out)

    CHECK.mkdir(parents=True, exist_ok=True)
    sample[["Site", "Event", "Result", "Termination", "TimeControl", "WhiteElo", "BlackElo", "movetext"]].to_csv(
        CHECK / f"acpl_raw_sample_{tag}.csv", index=False, lineterminator="\n")
    res.drop(columns=["n_moves_regex"]).to_csv(CHECK / f"acpl_sample_{tag}.csv", index=False, lineterminator="\n")

    print(f"\nSample: {len(sample):,} games, seed {a.seed}; dropped while parsing: {len(dropped)}")
    for d in dropped:
        print(f"  {d['Site']}: {d['reason']}")
    print(f"n_moves check: python-chess and movetext move numbers agree for "
          f"{int((res.n_moves == res.n_moves_regex).sum()):,} of {len(res):,} games")
    unscored = res["n_moves"] - 1 - res["white_moves_scored"]
    print(f"White moves not scored beyond the first: 0 in {int((unscored <= 0).sum()):,} games, "
          f"1 in {int((unscored == 1).sum()):,}, 2+ in {int((unscored >= 2).sum()):,}")
    mism = res[res.apply(lambda r: class_from_clock(r.base_seconds, r.increment_seconds) != r.time_class, axis=1)]
    print(f"time_class from Event disagrees with Lichess's clock rule in {len(mism)} games")

    print("\nwhite_acpl (centipawns), SD with n - 1:")
    d = res["white_acpl"].describe()
    print("  " + "  ".join(f"{k} {v:,.2f}" for k, v in d.items()) + f"  skew {res.white_acpl.skew():.2f}")
    print("  time_class: " + ", ".join(f"{k} {v:,}" for k, v in res.time_class.value_counts().items()))
    n_corr = int(res["base_seconds"].isna().sum())
    if n_corr:
        print(f"  ({n_corr} correspondence games have no clock: base/increment missing, left out of their r)")

    corr = {c: float(res["white_acpl"].corr(res[c])) for c in NUMERIC_INPUTS}
    distinct = {c: int(res[c].nunique()) for c in NUMERIC_INPUTS}
    quart = {c: [float(v) for v in res[c].quantile([0.25, 0.5, 0.75])] for c in NUMERIC_INPUTS}
    print("\nNumeric inputs, by |correlation with white_acpl|  (quartiles: linear interpolation)")
    print(f"  {'input':<18} {'r':>7}  {'distinct':>8}  {'Q1':>7} {'median':>7} {'Q3':>7}")
    for c in sorted(NUMERIC_INPUTS, key=lambda c: -abs(corr[c])):
        q = quart[c]
        print(f"  {c:<18} {corr[c]:+.3f}  {distinct[c]:>8}  {q[0]:>7g} {q[1]:>7g} {q[2]:>7g}")

    key = max(NUMERIC_INPUTS, key=lambda c: abs(corr[c]))
    x = res[key].dropna().to_numpy(float)
    knots = knot_sets(x)
    ranks = spline_ranks(x, knots)
    print(f"\nMost correlated input: {key} (r = {corr[key]:+.3f}, {distinct[key]} distinct values)")
    print("Interior knots at quantiles j/(K+1), and the rank of the cubic truncated-power spline design:")
    ties = False
    for k, kn in knots.items():
        tie = len(np.unique(kn)) < len(kn)
        ties |= tie
        print(f"  K = {k}: {', '.join(f'{t:g}' for t in kn):<36} columns {ranks[k][0]}, rank {ranks[k][1]}"
              f"{'   <- TIES' if tie else ''}")
    plot = CHECK / f"acpl_vs_{key}_{tag}.png"
    scatter(res, key, corr[key], plot)
    print(f"Scatter saved to {rel(plot)}")

    first = res.iloc[0]
    rows = details[first.Site]
    print(f"\nHand check: first game in the sample, {first.Site}")
    print(f"  {first.TimeControl}, White {first.white_rating} vs Black {first.black_rating}, "
          f"{first.Result} ({first.Termination}), {first.n_moves} moves")
    print("  Evals are White-side centipawns, capped at +/-1000; #n (mate) = +/-1000.")
    print(f"  {'move':>4}  {'White':<8} {'eval before':>18}  {'eval after':>18}  {'loss':>5}")
    for r in rows:
        b = "(none)" if r["before"] is None else f"{r['before_txt']} -> {r['before']:+d}"
        f_ = "(none)" if r["after"] is None else f"{r['after_txt']} -> {r['after']:+d}"
        loss = "-" if r["loss"] is None else f"{r['loss']:d}"
        print(f"  {r['move']:>4}  {r['san']:<8} {b:>18}  {f_:>18}  {loss:>5}")
    losses = [r["loss"] for r in rows if r["loss"] is not None]
    print(f"  white_acpl = {sum(losses):,} / {len(losses)} scored moves = {sum(losses) / len(losses):.2f}")

    passes = distinct[key] >= 10 and not ties and all(c == rk for c, rk in ranks.values())
    print(f"\nVERDICT: {'PASSES' if passes else 'FAILS'} the test the puzzle data failed "
          f"(key input has >= 10 distinct values, no tied knots for K = 1..5, full-rank spline designs).")

    log = {"source": meta, "seed": a.seed, "n": a.n, "min_moves": a.min_moves, "games": total,
           "rated": rated, "rated_with_eval": rated_eval, "eligible": eligible, "dropped": dropped,
           "white_acpl": d.to_dict(), "correlation": corr, "distinct": distinct, "quartiles": quart,
           "key_input": key, "knots": {k: v.tolist() for k, v in knots.items()},
           "spline_ranks": ranks, "ties": ties, "passes": passes,
           "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (CHECK / f"acpl_log_{tag}.json").write_text(json.dumps(log, indent=2, default=str) + "\n")
    print(f"Log saved to {rel(CHECK / f'acpl_log_{tag}.json')}")


if __name__ == "__main__":
    main()
