#!/usr/bin/env python3
"""Prepare the classification data: does White win? (white_win), from information known
before the game starts, in Lichess rated standard games.

    python3 scripts/prep/prep_games.py [--month 2025-06] [--part 0] [--seed 381] [--n 2000]

Steps
1. Use the parquet file already in data/raw/ (one file of the Hugging Face dataset
   Lichess/standard-chess-games); this script never downloads. Stream it in batches.
2. Filter, in this order: rated; a clock (TimeControl is not "-"); ended normally or on
   time (Termination is "Normal" or "Time forfeit"); time class bullet, blitz, rapid or
   classical. Games with and without engine evaluations are both kept.
3. Draw a seeded simple random sample of --n eligible games. Save it untouched, without
   the usernames (White, Black), to data/raw/untouched/games_raw_sample.csv, which git ignores,
   and without the game and tournament links, titles and start times to
   data/raw/games_raw_sample.csv, which is committed.
4. Build data/clean/games.csv from the committed file alone.

"Rated": the dataset mirrors Lichess's database of rated games. Arena and one-off games say
"Rated ..." in Event (an unrated game would say "Casual ..."); swiss games say
"<Speed> swiss ..." with neither word. So a game is rated unless Event starts "Casual ".

Left out of the clean file: everything known only after the game starts (Result except as
the output, WhiteRatingDiff, BlackRatingDiff, Termination, the moves, the number of
moves), the opening (ECO, Opening: decided during the game), and the two ratings
themselves (with rating_diff and avg_rating they would be perfectly collinear).
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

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

RAW_SAMPLE = RAW / "games_raw_sample.csv"                       # committed: see published()
UNTOUCHED = RAW / "untouched" / "games_raw_sample.csv"          # not committed: git ignores untouched/
CLEAN_OUT = CLEAN / "games.csv"
LOG_OUT = CHECK / "games_prep_log.json"

USERNAMES = ["White", "Black"]
IDENTIFYING = ["Site", "WhiteTitle", "BlackTitle", "UTCTime"]    # not in the committed sample
EVENT_LINK = r"\s*https?://\S+"                                  # the address after "Rated Blitz tournament"
TERMINATIONS = ["Normal", "Time forfeit"]
CLASSES = ("bullet", "blitz", "rapid", "classical")   # Lichess speeds kept by the filter
# Decision of 2026-12-21: classical has too few games, so merge it with rapid.
RECODE = {"rapid": "rapid_classical", "classical": "rapid_classical"}
CLEAN_CLASSES = ("bullet", "blitz", "rapid_classical")
RESULTS = {"1-0": 1, "0-1": 0, "1/2-1/2": 0}          # draws count as 0
NUMERIC_INPUTS = ["rating_diff", "avg_rating", "base_seconds", "increment_seconds"]
CLEAN_COLUMNS = ["white_win"] + NUMERIC_INPUTS + ["time_class"]
EVENT = re.compile(r"^(?:Rated |Casual )?(UltraBullet|Bullet|Blitz|Rapid|Classical|Correspondence) "
                   r"(?:game|tournament|swiss)\b")


def rel(path):
    path = Path(path)
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


def event_class(event):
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


def find_file(month, part):
    found = sorted(RAW.glob(f"lichess_standard-chess-games_{month}_train-{part:05d}-of-*.parquet"))
    if not found:
        raise SystemExit(f"No parquet file for {month}, part {part} in {rel(RAW)}/. This script does not "
                         "download; run scripts/prep/prep_acpl.py to fetch it.")
    return found[0]


def sample_games(path, seed, n):
    """Stream the file, apply the filters in order, and keep the n eligible games with the
    smallest uniform keys (one key per eligible game, drawn in file order): a simple random
    sample without replacement that does not depend on the batch size."""
    pf = pq.ParquetFile(path)
    rng = np.random.default_rng(seed)
    c = dict(total=0, rated=0, clock=0, ended=0, eligible=0)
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

    for batch in pf.iter_batches(batch_size=50_000):
        tbl = pa.Table.from_batches([batch])
        c["total"] += tbl.num_rows
        widen("file", tbl)
        rated = pc.invert(pc.fill_null(pc.starts_with(tbl["Event"], "Casual "), True))
        clock = pc.and_(rated, pc.fill_null(pc.not_equal(tbl["TimeControl"], "-"), False))
        ended = pc.and_(clock, pc.fill_null(pc.is_in(tbl["Termination"], pa.array(TERMINATIONS)), False))
        c["rated"] += pc.sum(rated).as_py() or 0
        c["clock"] += pc.sum(clock).as_py() or 0
        c["ended"] += pc.sum(ended).as_py() or 0
        sub = tbl.filter(ended)
        classes = [event_class(e) for e in sub["Event"].to_pylist()]
        unknown_events |= {e for e, k in zip(sub["Event"].to_pylist(), classes) if not k}
        elig = sub.filter(pa.array([k in CLASSES for k in classes], pa.bool_()))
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
    return sample, c, {k: [str(v[0]), str(v[1])] for k, v in span.items()}


def published(sample):
    """The raw sample as committed: without the link to each game, the players' titles, the start
    time and the tournament links inside Event. The full sample stays in data/raw/untouched/."""
    event = pc.replace_substring_regex(sample["Event"], EVENT_LINK, "")
    return sample.set_column(sample.schema.get_field_index("Event"), "Event", event).drop_columns(IDENTIFYING)


def clean_row(g):
    if g["Result"] not in RESULTS:
        raise ValueError(f"Result {g['Result']!r} is not 1-0, 0-1 or 1/2-1/2")
    w, b = int(g["WhiteElo"]), int(g["BlackElo"])
    base, inc = (int(v) for v in g["TimeControl"].split("+"))
    return {"white_win": RESULTS[g["Result"]], "rating_diff": w - b, "avg_rating": (w + b) / 2,
            "base_seconds": base, "increment_seconds": inc, "time_class": recode(event_class(g["Event"]))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--month", default="2025-06")
    ap.add_argument("--part", type=int, default=0, help="which parquet file of the month (0-based)")
    ap.add_argument("--seed", type=int, default=381, help="sampling seed (default 381)")
    ap.add_argument("--n", type=int, default=2000, help="sample size (default 2000)")
    a = ap.parse_args()

    path = find_file(a.month, a.part)
    sample, c, span = sample_games(path, a.seed, a.n)

    # Save the sample untouched (minus usernames) on this machine and check it reads back identical;
    # then save the version that is committed.
    UNTOUCHED.parent.mkdir(parents=True, exist_ok=True)
    pcsv.write_csv(sample, UNTOUCHED)
    pcsv.write_csv(published(sample), RAW_SAMPLE)
    back = pcsv.read_csv(UNTOUCHED, convert_options=pcsv.ConvertOptions(
        column_types=sample.schema, strings_can_be_null=True, quoted_strings_can_be_null=False))
    identical = back.equals(sample)

    # Build the clean file from the committed raw sample alone.
    raw = pd.read_csv(RAW_SAMPLE, dtype=str, keep_default_na=False)
    out, dropped = [], []
    for i, g in enumerate(raw.to_dict("records"), start=1):
        try:
            out.append(clean_row(g))
        except ValueError as e:
            dropped.append({"row": i, "reason": str(e)})
    clean = pd.DataFrame(out, columns=CLEAN_COLUMNS)
    CLEAN.mkdir(parents=True, exist_ok=True)
    clean.to_csv(CLEAN_OUT, index=False, lineterminator="\n")

    # ------------------------------------------------------------------ report
    print(f"File: {rel(path)}; games started {span['file'][0]} to {span['file'][1]} UTC")
    print("\nFilters, applied in order (games left after each):")
    steps = [("all games", c["total"], ""), ("rated", c["rated"], "not rated (Event says Casual)"),
             ("with a clock", c["clock"], "no clock (correspondence)"),
             ("ended normally or on time", c["ended"], "abandoned, unterminated or rules infraction"),
             ("bullet, blitz, rapid or classical", c["eligible"], "other time class (ultrabullet)")]
    prev = None
    for label, k, why in steps:
        print(f"  {label:<36} {k:>9,}" + ("" if prev is None else f"   dropped {prev - k:>7,}  ({why})"))
        prev = k
    print(f"Eligible games started {span['eligible'][0]} to {span['eligible'][1]} UTC")
    print(f"\nSample: {sample.num_rows:,} games, seed {a.seed} -> {rel(RAW_SAMPLE)} (no links, titles or start times) "
          f"and {rel(UNTOUCHED)} (usernames removed; reads back identical to the source rows: {identical})")
    has_eval = int(raw["movetext"].str.contains("[%eval ", regex=False).sum())
    print(f"  of which with engine evaluations: {has_eval:,} ({has_eval / len(raw):.1%})")
    res = raw["Result"].value_counts()
    print("  Result: " + ", ".join(f"{k} {v:,} ({v / len(raw):.1%})" for k, v in res.items()))
    print(f"Rows dropped while building: {len(dropped)}")
    for d in dropped:
        print(f"  row {d['row']}: {d['reason']}")
    tc_ok = int(sum(recode(class_from_clock(b, i)) == t for b, i, t in
                    zip(clean.base_seconds, clean.increment_seconds, clean.time_class)))
    print(f"time_class agrees with Lichess's clock rule (base + 40 x increment) in {tc_ok:,} of {len(clean):,}")

    print(f"\nRows in {rel(CLEAN_OUT)}: {len(clean):,}")
    share = clean["white_win"].value_counts(normalize=True).reindex([1, 0], fill_value=0)
    counts = clean["white_win"].value_counts().reindex([1, 0], fill_value=0)
    print("Class shares: " + ", ".join(f"white_win = {k}: {counts[k]:,} ({share[k]:.1%})" for k in (1, 0)))
    smaller = float(share.min())
    print(f"  smaller class: {smaller:.1%} -> {'OK (at least 20%)' if smaller >= 0.20 else 'BELOW 20%'}")
    majority = int(share.idxmax())
    print(f"Majority-class accuracy (always predict white_win = {majority}): {share.max():.1%}")

    num = clean[["white_win"] + NUMERIC_INPUTS]
    desc = num.describe().T
    desc["std"] = num.std(ddof=1)
    print("\nSummary statistics (std uses n - 1):")
    print(desc.to_string(float_format=lambda v: f"{v:,.2f}"))
    vc = clean.time_class.value_counts().reindex(CLEAN_CLASSES, fill_value=0)
    speeds = raw["Event"].map(event_class).value_counts()
    recoded = {k: int(speeds.get(k, 0)) for k in RECODE}
    print("  recode: " + " + ".join(f"{k} {v:,}" for k, v in recoded.items()) +
          f" -> rapid_classical {sum(recoded.values()):,}")
    print("  time_class: " + ", ".join(f"{k} {v:,} ({v / len(clean):.1%})" for k, v in vc.items()))
    win_by_class = clean.groupby("time_class")["white_win"].mean().reindex(CLEAN_CLASSES)
    print("  white_win share by time_class: " +
          ", ".join(f"{k} {v:.1%}" for k, v in win_by_class.items() if not np.isnan(v)))

    corr = {x: float(clean.white_win.corr(clean[x])) for x in NUMERIC_INPUTS}
    distinct = {x: int(clean[x].nunique()) for x in NUMERIC_INPUTS}
    print("\nNumeric inputs: correlation with white_win (point-biserial), distinct values")
    for x in sorted(NUMERIC_INPUTS, key=lambda x: -abs(corr[x])):
        print(f"  {x:<18} r = {corr[x]:+.3f}   distinct = {distinct[x]:>5}")

    log = {"source": str(rel(path)), "seed": a.seed, "n": a.n, "filters": c, "covers_utc": span,
           "raw_sample_identical": identical, "sample_with_evals": has_eval,
           "sample_results": res.to_dict(), "dropped": dropped, "clean_rows": len(clean),
           "class_counts": {str(k): int(v) for k, v in counts.items()},
           "smaller_class_share": smaller, "majority_class_accuracy": float(share.max()),
           "summary": desc.round(4).to_dict(orient="index"), "time_class": vc.to_dict(), "recoded_speeds": recoded,
           "white_win_by_time_class": win_by_class.round(4).to_dict(),
           "correlation": corr, "distinct": distinct, "time_class_agrees_with_clock_rule": tc_ok,
           "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    CHECK.mkdir(parents=True, exist_ok=True)
    LOG_OUT.write_text(json.dumps(log, indent=2, default=str) + "\n")
    print(f"\nLog saved to {rel(LOG_OUT)}")


if __name__ == "__main__":
    main()
