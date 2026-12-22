#!/usr/bin/env python3
"""Prepare the regression data: White's average centipawn loss (white_acpl) in Lichess
rated games with engine evaluations.

Question (fair-play review): predict a player's average centipawn loss from the ratings,
the time control and the game length, to flag games far more accurate than expected.
The prediction is made after the game ends, so n_moves is known.

    python3 scripts/prep/prep_acpl.py [--month 2025-06] [--part 0] [--seed 381] [--n 2000] [--min-moves 20]

Steps
1. Use data/raw/lichess_standard-chess-games_<month>_train-<part>-of-<N>.parquet, one file of
   the Hugging Face dataset Lichess/standard-chess-games (downloaded if missing), and
   stream it in batches.
2. Filter, in this order: rated (Event does not start "Casual "); [%eval] annotations in movetext;
   a clock (TimeControl is not "-"); at least --min-moves full moves; time class bullet,
   blitz, rapid or classical.
3. Draw a seeded simple random sample of --n eligible games. Save it untouched, without
   the usernames (White, Black), to data/raw/untouched/acpl_raw_sample.csv, which git ignores,
   and without the game and tournament links, titles and start times to
   data/raw/acpl_raw_sample.csv, which is committed.
4. Build data/clean/acpl.csv from the committed file alone.

"Rated" (the same test as prep_games.py): the dataset mirrors Lichess's database of rated
games. Arena and one-off games say "Rated ..." in Event (an unrated game would say
"Casual ..."); swiss games say "<Speed> swiss ..." with neither word. So a game is rated
unless Event starts "Casual ". (Before 2026-12-21 this script required Event to start
"Rated ", which wrongly dropped every swiss game.)

Scoring conventions for white_acpl
- Each eval is the [%eval] annotation after a move, in centipawns from White's side
  (Lichess writes evals from White's side), capped at +/-1000; mate scores count as +/-1000.
- The loss on a White move is max(0, eval before - eval after); "eval before" is the eval
  after the previous Black move.
- White's first move is not scored (the movetext has no eval for the starting position).
- A White move that delivers checkmate counts as a loss of 0.
- Any other White move without an eval before and after it makes the game unusable; such
  games are dropped and reported.
- white_acpl = mean loss over White's scored moves, i.e. over White's moves 2 to n_moves.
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
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pcsv
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
CHECK = ROOT / "data" / "check"

DATASET = "Lichess/standard-chess-games"
RAW_SAMPLE = RAW / "acpl_raw_sample.csv"                       # committed: see published()
UNTOUCHED = RAW / "untouched" / "acpl_raw_sample.csv"          # not committed: git ignores untouched/
SOURCE_META = RAW / "acpl_source.json"
CLEAN_OUT = CLEAN / "acpl.csv"
LOG_OUT = CHECK / "acpl_prep_log.json"
PLOT_OUT = CHECK / "acpl_vs_white_rating.png"

USERNAMES = ["White", "Black"]
IDENTIFYING = ["Site", "WhiteTitle", "BlackTitle", "UTCTime"]    # not in the committed sample
EVENT_LINK = r"\s*https?://\S+"                                  # the address after "Rated Blitz tournament"
CAP = 1000
CLASSES = ("bullet", "blitz", "rapid", "classical")   # Lichess speeds kept by the filter
# Decision of 2026-12-21: classical has too few games, so merge it with rapid.
RECODE = {"rapid": "rapid_classical", "classical": "rapid_classical"}
CLEAN_CLASSES = ("bullet", "blitz", "rapid_classical")
NUMERIC_INPUTS = ["white_rating", "black_rating", "n_moves", "base_seconds", "increment_seconds"]
CLEAN_COLUMNS = ["white_acpl"] + NUMERIC_INPUTS + ["time_class"]
MOVE_NO = re.compile(r"(?:^|\s)(\d+)\.(?:\.\.)?\s")      # "12. " or "12... ", not "0.18]"
EVAL_TXT = re.compile(r"\[%eval\s+([^\]\s]+)\s*\]")


def rel(path):
    path = Path(path)
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


# --------------------------------------------------------------------------- source file

def ensure_file(month, part):
    """Return the local parquet file for (month, part), downloading it if it is missing."""
    found = sorted(RAW.glob(f"lichess_standard-chess-games_{month}_train-{part:05d}-of-*.parquet"))
    if found:
        local = found[0]
        meta = {"obtained": "already in data/raw/",
                "file_modified_utc": datetime.fromtimestamp(local.stat().st_mtime, timezone.utc)
                .isoformat(timespec="seconds")}
        remote = f"data/year={month[:4]}/month={month[5:]}/{local.name.split(f'{month}_', 1)[1]}"
    else:
        year, mon = month.split("-")
        tree = f"https://huggingface.co/api/datasets/{DATASET}/tree/main/data/year={year}/month={mon}"
        req = urllib.request.Request(tree, headers={"User-Agent": "course-project-data-prep"})
        with urllib.request.urlopen(req, timeout=60) as r:
            remote = sorted(e["path"] for e in json.load(r) if e["path"].endswith(".parquet"))[part]
        local = RAW / f"lichess_standard-chess-games_{month}_{Path(remote).name}"
        url = f"https://huggingface.co/datasets/{DATASET}/resolve/main/{remote}"
        print(f"Downloading {url}")
        partial = local.with_name(local.name + ".part")
        req = urllib.request.Request(url, headers={"User-Agent": "course-project-data-prep"})
        with urllib.request.urlopen(req, timeout=60) as r, open(partial, "wb") as f:
            total, done, next_pct = int(r.headers.get("Content-Length") or 0), 0, 10
            while block := r.read(1 << 20):
                f.write(block)
                done += len(block)
                if total and done * 100 >= next_pct * total:
                    print(f"  {next_pct:3d}%  {done / 1e6:,.0f} MB", flush=True)
                    next_pct += 10
        if total and done != total:
            raise SystemExit(f"Download incomplete: {done} of {total} bytes. Delete {partial} and rerun.")
        partial.rename(local)
        meta = {"obtained": "downloaded by this script",
                "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    h = hashlib.sha256()
    with open(local, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    meta = {"dataset": f"https://huggingface.co/datasets/{DATASET}", "license": "CC0",
            "file": remote, "url": f"https://huggingface.co/datasets/{DATASET}/resolve/main/{remote}",
            "local_file": str(rel(local)), "bytes": local.stat().st_size, "sha256": h.hexdigest()} | meta
    return local, meta


# --------------------------------------------------------------------------- per-game quantities

def last_move_number(movetext):
    m = MOVE_NO.findall(movetext)
    return int(m[-1]) if m else 0


EVENT = re.compile(r"^(?:Rated |Casual )?(UltraBullet|Bullet|Blitz|Rapid|Classical|Correspondence) "
                   r"(?:game|tournament|swiss)\b")


def event_class(event):
    """Speed from Event: "Rated Blitz game", "Rated Blitz tournament ..." and "Blitz swiss ..."
    all give "blitz". Same rule as prep_games.py."""
    m = EVENT.match(event or "")
    return m.group(1).lower() if m else ""


def recode(speed):
    """Lichess speed -> time_class in the clean file."""
    return RECODE.get(speed, speed)


def class_from_clock(base, inc):
    """Lichess's rule on the estimated duration base + 40 x increment."""
    t = base + 40 * inc
    return ("ultrabullet" if t < 30 else "bullet" if t < 180 else "blitz" if t < 480
            else "rapid" if t < 1500 else "classical")


def capped(pov):
    """White-side centipawns, capped at +/-CAP; mate scores become +/-CAP."""
    return max(-CAP, min(CAP, pov.white().score(mate_score=100_000)))


def acpl_detail(movetext):
    """Per-White-move table and white_acpl for one game. Raises ValueError if unusable."""
    game = chess.pgn.read_game(io.StringIO(movetext))
    if game is None or game.errors:
        raise ValueError(f"PGN parse error: {game.errors if game else 'empty movetext'}")
    board = game.board()
    before = before_txt = None
    rows, plies = [], 0
    for node in game.mainline():
        mover, san, move_no = board.turn, board.san(node.move), board.fullmove_number
        board.push(node.move)
        plies += 1
        e = node.eval()
        txt = EVAL_TXT.search(" ".join(node.comments))
        after, after_txt = (None, None) if e is None else (capped(e), txt.group(1) if txt else "?")
        if mover == chess.WHITE:
            row = {"move": move_no, "san": san, "before_txt": before_txt, "before": before,
                   "after_txt": after_txt, "after": after}
            if plies == 1:
                row |= {"loss": None, "note": "first move: not scored"}
            elif board.is_checkmate():
                row |= {"loss": 0, "note": "checkmate: loss 0"}
            elif before is None or after is None:
                raise ValueError(f"no eval {'before' if before is None else 'after'} White's move {move_no}")
            else:
                row |= {"loss": max(0, before - after), "note": ""}
            rows.append(row)
        before, before_txt = after, after_txt
    losses = [r["loss"] for r in rows if r["loss"] is not None]
    if not losses:
        raise ValueError("no scored White move")
    return rows, float(np.mean(losses)), plies


def published(sample):
    """The raw sample as committed: without the link to each game, the players' titles, the start
    time and the tournament links inside Event. The full sample stays in data/raw/untouched/."""
    event = pc.replace_substring_regex(sample["Event"], EVENT_LINK, "")
    return sample.set_column(sample.schema.get_field_index("Event"), "Event", event).drop_columns(IDENTIFYING)


def clean_row(g):
    rows, acpl, plies = acpl_detail(g["movetext"])
    base, inc = (int(v) for v in g["TimeControl"].split("+"))
    return {"white_acpl": acpl, "white_rating": int(g["WhiteElo"]), "black_rating": int(g["BlackElo"]),
            "n_moves": math.ceil(plies / 2), "base_seconds": base, "increment_seconds": inc,
            "time_class": recode(event_class(g["Event"]))}, rows


# --------------------------------------------------------------------------- sampling

def sample_games(path, seed, n, min_moves):
    """Stream the file, apply the filters in order, and keep the n eligible games with the
    smallest uniform keys (one key per eligible game, drawn in file order): a simple random
    sample without replacement that does not depend on the batch size."""
    pf = pq.ParquetFile(path)
    rng = np.random.default_rng(seed)
    c = dict(total=0, rated=0, eval=0, clock=0, moves=0, eligible=0)
    span = {"file": [None, None], "eligible": [None, None]}
    unknown_events = set()
    keep = None

    def widen(key, tbl):
        if tbl.num_rows == 0:
            return
        ts = (pd.to_datetime(tbl["UTCDate"].to_pandas()) +
              pd.to_timedelta(pc.cast(tbl["UTCTime"], pa.int32()).to_numpy(zero_copy_only=False), unit="ms"))
        lo, hi = ts.min(), ts.max()
        span[key] = [lo if span[key][0] is None else min(span[key][0], lo),
                     hi if span[key][1] is None else max(span[key][1], hi)]

    for batch in pf.iter_batches(batch_size=20_000):
        tbl = pa.Table.from_batches([batch])
        c["total"] += tbl.num_rows
        widen("file", tbl)
        rated = pc.invert(pc.fill_null(pc.starts_with(tbl["Event"], "Casual "), True))
        has_eval = pc.and_(rated, pc.fill_null(pc.match_substring(tbl["movetext"], "[%eval "), False))
        clock = pc.and_(has_eval, pc.fill_null(pc.not_equal(tbl["TimeControl"], "-"), False))
        c["rated"] += pc.sum(rated).as_py() or 0
        c["eval"] += pc.sum(has_eval).as_py() or 0
        c["clock"] += pc.sum(clock).as_py() or 0
        sub = tbl.filter(clock)
        enough = [last_move_number(s) >= min_moves for s in sub["movetext"].to_pylist()]
        c["moves"] += sum(enough)
        events = sub["Event"].to_pylist()
        unknown_events |= {ev for ev in events if not event_class(ev)}
        ok = [e and event_class(ev) in CLASSES for e, ev in zip(enough, events)]
        elig = sub.filter(pa.array(ok, pa.bool_()))
        widen("eligible", elig)
        k = elig.num_rows
        elig = (elig.append_column("_key", pa.array(rng.random(k)))
                    .append_column("_row", pa.array(np.arange(c["eligible"], c["eligible"] + k))))
        c["eligible"] += k
        keep = elig if keep is None else pa.concat_tables([keep, elig])
        if keep.num_rows > n:
            keep = keep.take(pc.sort_indices(keep["_key"])[:n])
        print(f"  read {c['total']:,} rows", end="\r", file=sys.stderr)
    print(file=sys.stderr)
    if unknown_events:
        raise SystemExit(f"Event labels with no time class: {sorted(unknown_events)[:5]}")
    if c["eligible"] < n:
        raise SystemExit(f"Only {c['eligible']:,} eligible games; cannot sample {n:,}.")
    sample = keep.take(pc.sort_indices(keep["_row"])).drop_columns(["_key", "_row"] + USERNAMES)
    span = {k: [str(v[0]), str(v[1])] for k, v in span.items()}
    return sample, c, span, pf.schema_arrow


# --------------------------------------------------------------------------- checks

def knot_sets(x, max_k=5):
    """K interior knots at quantiles j/(K+1), linear interpolation (R's quantile type 7)."""
    return {k: np.quantile(x, [j / (k + 1) for j in range(1, k + 1)]) for k in range(1, max_k + 1)}


def spline_ranks(x, knots):
    """Columns and rank of the cubic truncated-power design 1, x, x^2, x^3, (x - k)+^3."""
    lo, hi = x.min(), x.max()
    z = (x - lo) / (hi - lo)                    # rescaled for numerical stability only
    out = {}
    for k, kn in knots.items():
        X = np.column_stack([z ** p for p in range(4)] +
                            [np.clip(z - (t - lo) / (hi - lo), 0, None) ** 3 for t in kn])
        out[k] = (X.shape[1], int(np.linalg.matrix_rank(X)))
    return out


def scatter(df, x, r, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, ink2, grid, mark = "#191919", "#666666", "#e6e6e6", "#6a4ce2"
    fig, ax = plt.subplots(figsize=(7, 4.6), dpi=150)
    ax.scatter(df[x], df["white_acpl"], s=16, c=mark, alpha=0.35, edgecolors="#ffffff", linewidths=0.9)
    ax.set_xlabel(f"{x} (Lichess rating points)", color=ink)
    ax.set_ylabel("white_acpl (centipawns)", color=ink)
    ax.set_title(f"White's average centipawn loss against {x}  (n = {len(df):,}, r = {r:+.3f})",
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


def working(site, header, rows):
    out = [f"Hand check: first game in the sample, {site}", "  " + header,
           "  Evals: White-side centipawns, capped at +/-1000; #n (mate) = +/-1000.",
           f"  {'move':>4}  {'White':<8} {'eval before':>18}  {'eval after':>18}  {'loss':>5}  note"]
    for r in rows:
        b = "(none)" if r["before"] is None else f"{r['before_txt']} -> {r['before']:+d}"
        a = "(none)" if r["after"] is None else f"{r['after_txt']} -> {r['after']:+d}"
        loss = "-" if r["loss"] is None else f"{r['loss']:d}"
        out.append(f"  {r['move']:>4}  {r['san']:<8} {b:>18}  {a:>18}  {loss:>5}  {r['note']}")
    losses = [r["loss"] for r in rows if r["loss"] is not None]
    out.append(f"  white_acpl = {sum(losses):,} / {len(losses)} scored moves = {sum(losses) / len(losses):.2f}")
    return "\n".join(out)


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--month", default="2025-06")
    ap.add_argument("--part", type=int, default=0, help="which parquet file of the month (0-based)")
    ap.add_argument("--seed", type=int, default=381, help="sampling seed (default 381)")
    ap.add_argument("--n", type=int, default=2000, help="sample size (default 2000)")
    ap.add_argument("--min-moves", type=int, default=20, help="minimum full moves (default 20)")
    a = ap.parse_args()

    path, meta = ensure_file(a.month, a.part)
    sample, c, span, schema = sample_games(path, a.seed, a.n, a.min_moves)

    # Save the sample untouched (minus usernames) on this machine and check it reads back identical;
    # then save the version that is committed.
    UNTOUCHED.parent.mkdir(parents=True, exist_ok=True)
    pcsv.write_csv(sample, UNTOUCHED)
    pcsv.write_csv(published(sample), RAW_SAMPLE)
    back = pcsv.read_csv(UNTOUCHED, convert_options=pcsv.ConvertOptions(
        column_types=sample.schema, strings_can_be_null=True, quoted_strings_can_be_null=False))
    identical = back.equals(sample)
    meta |= {"covers_utc": span["file"], "rows": c["total"]}
    SOURCE_META.write_text(json.dumps(meta, indent=2) + "\n")

    # Build the clean file from the committed raw sample alone.
    raw = pd.read_csv(RAW_SAMPLE, dtype=str, keep_default_na=False)
    out, dropped, first = [], [], None
    n_scored_ok = n_mates = 0
    for i, g in enumerate(raw.to_dict("records"), start=1):
        try:
            row, detail = clean_row(g)
        except ValueError as e:
            dropped.append({"row": i, "reason": str(e)})
            continue
        out.append(row)
        n_scored_ok += sum(r["loss"] is not None for r in detail) == row["n_moves"] - 1
        n_mates += any(r["note"].startswith("checkmate") for r in detail)
        if first is None:
            first = (g, detail)
    clean = pd.DataFrame(out, columns=CLEAN_COLUMNS)
    CLEAN.mkdir(parents=True, exist_ok=True)
    clean.to_csv(CLEAN_OUT, index=False, lineterminator="\n")

    # ------------------------------------------------------------------ report
    print(f"File: {meta['local_file']}  ({meta['bytes'] / 1e9:.2f} GB, sha256 {meta['sha256'][:12]}...)")
    print(f"  {meta['file']}; games started {span['file'][0]} to {span['file'][1]} UTC")
    print("\nFilters, applied in order (games left after each):")
    steps = [("all games", c["total"], ""), ("rated", c["rated"], "not rated (Event says Casual)"),
             ("with [%eval] annotations", c["eval"], "no engine evaluations"),
             ("with a clock", c["clock"], "no clock (correspondence)"),
             (f"at least {a.min_moves} full moves", c["moves"], f"fewer than {a.min_moves} full moves"),
             ("bullet, blitz, rapid or classical", c["eligible"], "other time class (ultrabullet)")]
    prev = None
    for label, k, why in steps:
        drop = "" if prev is None else f"   dropped {prev - k:>9,}  ({why})"
        print(f"  {label:<36} {k:>9,}{drop}")
        prev = k
    print(f"Share of rated games with evaluations: {c['eval']:,} / {c['rated']:,} = {c['eval'] / c['rated']:.2%}")
    print(f"Eligible games started {span['eligible'][0]} to {span['eligible'][1]} UTC")

    print(f"\nSample: {sample.num_rows:,} games, seed {a.seed} -> {rel(RAW_SAMPLE)} (no links, titles or start times) "
          f"and {rel(UNTOUCHED)} (usernames removed; reads back identical to the source rows: {identical})")
    print(f"Rows dropped while building: {len(dropped)}")
    for d in dropped:
        print(f"  row {d['row']}: {d['reason']}")
    print(f"White moves scored = n_moves - 1 in {n_scored_ok:,} of {len(clean):,} games; "
          f"games ending in White's checkmate (scored 0): {n_mates:,}")
    tc_ok = int(sum(recode(class_from_clock(b, i)) == t for b, i, t in
                    zip(clean.base_seconds, clean.increment_seconds, clean.time_class)))
    print(f"time_class agrees with Lichess's clock rule (base + 40 x increment) in {tc_ok:,} of {len(clean):,} games")
    print(f"\nRows in {rel(CLEAN_OUT)}: {len(clean):,}\n")

    num = clean[["white_acpl"] + NUMERIC_INPUTS]
    desc = num.describe().T
    desc["std"] = num.std(ddof=1)
    print("Summary statistics (std uses n - 1):")
    print(desc.to_string(float_format=lambda v: f"{v:,.2f}"))
    print(f"  white_acpl skew: {clean.white_acpl.skew():.2f}")
    vc = clean.time_class.value_counts().reindex(CLEAN_CLASSES, fill_value=0)
    speeds = raw["Event"].map(event_class).value_counts()
    recoded = {k: int(speeds.get(k, 0)) for k in RECODE}
    print("  recode: " + " + ".join(f"{k} {v:,}" for k, v in recoded.items()) +
          f" -> rapid_classical {sum(recoded.values()):,}")
    print("  time_class: " + ", ".join(f"{k} {v:,} ({v / len(clean):.1%})" for k, v in vc.items()))

    corr = {x: float(clean.white_acpl.corr(clean[x])) for x in NUMERIC_INPUTS}
    distinct = {x: int(clean[x].nunique()) for x in NUMERIC_INPUTS}
    quart = {x: [float(v) for v in clean[x].quantile([0.25, 0.5, 0.75])] for x in NUMERIC_INPUTS}
    print("\nNumeric inputs, by |correlation with white_acpl|  (quartiles: linear interpolation)")
    print(f"  {'input':<18} {'r':>7}  {'distinct':>8}  {'Q1':>7} {'median':>7} {'Q3':>7}")
    for x in sorted(NUMERIC_INPUTS, key=lambda x: -abs(corr[x])):
        q = quart[x]
        print(f"  {x:<18} {corr[x]:+.3f}  {distinct[x]:>8}  {q[0]:>7g} {q[1]:>7g} {q[2]:>7g}")
    r_wb = float(clean.white_rating.corr(clean.black_rating))
    print(f"  corr(white_rating, black_rating) = {r_wb:+.3f}")

    key = max(NUMERIC_INPUTS, key=lambda x: abs(corr[x]))
    xs = clean[key].to_numpy(float)
    knots = knot_sets(xs)
    ranks = spline_ranks(xs, knots)
    print(f"\nKey input: {key} (r = {corr[key]:+.3f}, {distinct[key]} distinct values)")
    print("Interior knots at quantiles j/(K+1) (linear interpolation, as R's quantile type 7);")
    print("columns and rank of the cubic truncated-power spline design:")
    ties = False
    for k, kn in knots.items():
        tie = len(np.unique(kn)) < len(kn)
        ties |= tie
        print(f"  K = {k}: {', '.join(f'{t:g}' for t in kn):<36} columns {ranks[k][0]}, rank {ranks[k][1]}"
              f"{'   <- TIES' if tie else ''}")
    print(f"  Ties in any knot set: {'yes' if ties else 'no'}")

    scatter(clean, "white_rating", corr["white_rating"], PLOT_OUT)
    print(f"Scatter saved to {rel(PLOT_OUT)}\n")

    g, detail = first
    print(working("row 1", f"{g['TimeControl']} ({event_class(g['Event'])}), White {g['WhiteElo']} vs "
                             f"Black {g['BlackElo']}, {len(detail)} full moves", detail))

    log = {"source": meta, "seed": a.seed, "n": a.n, "min_moves": a.min_moves, "filters": c,
           "eval_share_of_rated": c["eval"] / c["rated"], "covers_utc": span,
           "raw_sample_identical": identical, "dropped": dropped, "clean_rows": len(clean),
           "summary": desc.round(4).to_dict(orient="index"), "time_class": vc.to_dict(), "recoded_speeds": recoded,
           "correlation": corr, "distinct": distinct, "quartiles": quart,
           "corr_white_black_rating": r_wb, "key_input": key,
           "knots": {k: v.tolist() for k, v in knots.items()}, "spline_ranks": ranks, "ties": ties,
           "time_class_agrees_with_clock_rule": tc_ok, "scored_equals_n_moves_minus_1": n_scored_ok,
           "white_checkmates": n_mates,
           "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    LOG_OUT.write_text(json.dumps(log, indent=2, default=str) + "\n")
    print(f"\nLog saved to {rel(LOG_OUT)}")


if __name__ == "__main__":
    main()
