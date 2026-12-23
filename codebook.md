# Codebook

## Regression: White's average centipawn loss

Built by `scripts/prep/prep_acpl.py` on 2026-12-21. One row per game.

### Question

Fair-play review: predict a player's average centipawn loss from the ratings, the time control and the game length, in order to flag games far more accurate than expected. The prediction is made after the game ends, so n_moves is known.

### Source

| Item | Value |
|---|---|
| Dataset | Lichess/standard-chess-games on Hugging Face, https://huggingface.co/datasets/Lichess/standard-chess-games |
| License | CC0 |
| File | `data/year=2025/month=06/train-00000-of-00065.parquet`: part 0 of the 65 files for June 2025 |
| Local copy | `data/raw/lichess_standard-chess-games_2025-06_train-00000-of-00065.parquet`, 1,006,421,631 bytes, not committed (see `.gitignore`) |
| SHA-256 | `63b42b6d407ae40ddb78e19c92d0432ea62e8305021258e9b48669f1b19be8a7` |
| Downloaded | 2026-12-21 09:52:21 UTC, by `scripts/prep/explore_acpl.py` |
| Date and hours covered | Games started **2025-06-01, 00:00:00 to 13:31:25 UTC** (UTCDate + UTCTime): about 13.5 hours of one day |
| Rows | 1,402,911 games |
| Columns | Event, Site, White, Black, Result, WhiteTitle, BlackTitle, WhiteElo, BlackElo, WhiteRatingDiff, BlackRatingDiff, UTCDate, UTCTime, ECO, Opening, Termination, TimeControl, movetext |
| Record | `data/raw/acpl_source.json` |

### How the games and evaluations were recorded

This applies to both tasks, which use the same file. The quotes were read at the sources on 2026-12-21.

**Who recorded the games, and how.** Lichess did, on its own site. Its open database publishes "standard rated games, played on lichess.org, in PGN format", one file per month, and the Hugging Face dataset is "updated monthly from the database dumps". So each row is the site's own record of a game played there, not a survey or a transcription.

- **Clocks:** "Games contain clock information down to the second as PGN %clk comments since April 2017."
- **Ratings:** "The WhiteElo and BlackElo tags contain Glicko2 ratings."
- **Known issues:** the database page lists the recording errors it knows of. None is later than November 2023, so none is listed for June 2025.
- **Sources:** https://database.lichess.org/ (publication, clocks, ratings, known issues) and https://huggingface.co/datasets/Lichess/standard-chess-games (monthly updates).

**Which engine produced the evaluations.** Stockfish, a chess program that scores positions.

- **Engine and scale:** "About 6% of the games include Stockfish analysis evaluations: [%eval 2.35] (235 centipawn advantage), [%eval #-4] (getting mated in 4), always from White's point of view." Source: both pages above.
- **Who runs it:** fishnet, "distributed Stockfish analysis for lichess.org". Source: https://github.com/lichess-org/fishnet (README).
- **Share in this file:** 9.43% of its games have evaluations (see Scope), against the 6% the sources give for the whole database.
- **Not stated by these sources:** the Stockfish version, the search depth, and why some games are analysed and others not. The evaluations may therefore differ in quality between games, and analysed games may differ from the rest.

### Steps

All steps are in `scripts/prep/prep_acpl.py`. The script reads the file in batches of 20,000 rows.

**Correction (2026-12-21).** The first build counted a game as rated only if Event started with "Rated ". That wrongly dropped all 13,973 swiss games: their Event reads "<Speed> swiss …", but they are rated. 3,300 of them pass every other filter. The rated test now matches `prep_games.py`: a game is rated unless Event starts with "Casual ". The time class is now read from swiss Event labels too. Both files were rebuilt with seed 381. Because the eligible pool changed, the sample changed, and every number below comes from the rebuild.

1. **Filters**, applied in this order:

   | Filter | Games left | Dropped | Why dropped |
   |---|---|---|---|
   | All games | 1,402,911 | | |
   | Rated (Event does not start "Casual ") | 1,402,911 | 0 | None: every game in the file is rated (see the classification section) |
   | `[%eval` in movetext | 132,282 | 1,270,629 | No engine evaluations |
   | A clock (TimeControl is not "-") | 132,095 | 187 | No clock (correspondence) |
   | At least 20 full moves | 115,572 | 16,523 | Fewer than 20 full moves |
   | Time class bullet, blitz, rapid or classical | 114,667 | 905 | Ultrabullet: excluded (confirmed 2026-12-21) |

2. **Sample**.
   - **Seed: 381.**
   - Method: a simple random sample of 2,000 of the 114,667 eligible games, drawn without replacement. Each eligible game, in file order, gets a uniform key from `numpy.random.default_rng(381)`, and the 2,000 smallest keys are kept.
   - Saved in file order to `data/raw/untouched/acpl_raw_sample.csv`, untouched except that the usernames (White, Black) are removed. The CSV is written by pyarrow, so dates look like 2025-06-01, times like 00:00:27.000, and missing values are empty. This copy is not published; `data/raw/acpl_raw_sample.csv` is the published version (see "Links and identifying columns removed" below).
   - On every run, the script reads the file back and checks it is identical to the source rows.
   - Rerunning gives byte-identical output files.
   - The sample includes 54 swiss games.
3. **Build** `data/clean/acpl.csv` from `data/raw/acpl_raw_sample.csv` alone.
   - **Rows dropped: 0 of 2,000.** A game would have been dropped if its movetext failed to parse, or if a White move other than the first or a mating move had no eval before or after it.
   - **Columns left out:**

   | Columns | Why |
   |---|---|
   | Result, WhiteRatingDiff, BlackRatingDiff, Termination | Left out as instructed: the result, the rating changes and the termination |
   | WhiteTitle, BlackTitle, ECO, Opening, UTCDate, UTCTime, Site | Not used |
   | Event, TimeControl, movetext | Used to compute time_class, the clock, white_acpl and n_moves, then not kept |
   | Black's accuracy | Not computed |

   - **Recode of time_class (2026-12-21):** classical has few games, so it is merged with rapid into one class, rapid_classical. Counts: rapid 616 + classical 58 = rapid_classical 674. The filter still keeps Lichess's four speeds, so the raw sample is unchanged.
   - Row *i* of `data/clean/acpl.csv` is row *i* of `data/raw/acpl_raw_sample.csv`.
4. **Checks**:
   - In all 2,000 games, White's scored moves number exactly n_moves − 1.
   - 326 games end in White's checkmate, and those mating moves are scored as 0.
   - time_class (read from Event) agrees with Lichess's clock rule in all 2,000 games.
   - **Missing values: none.** Every cell of `data/clean/acpl.csv` (2,000 rows × 7 columns) is filled, so no value was imputed and no row was dropped for one. In the untouched raw sample, only columns that are not used have empty cells: WhiteTitle (1,968) and BlackTitle (1,965), empty when a player has no title, and the two rating changes (21 games).
   - Outputs: `data/check/acpl_prep_log.json` and `data/check/acpl_vs_white_rating.png`.

### Links and identifying columns removed (cleaning step, 2026-12-21)

This applies to the raw samples of both tasks and to the archived puzzle sample.

**The published raw samples are not untouched.** These parts were removed from them:

| File | Removed |
|---|---|
| `data/raw/acpl_raw_sample.csv` | Site (the link to each game), WhiteTitle, BlackTitle, UTCTime (the start time), and the tournament or swiss link inside Event (239 games) |
| `data/raw/games_raw_sample.csv` | The same columns, and the link inside Event (208 games) |
| `archive/puzzles/data/raw/puzzles_raw_sample.csv` | GameUrl (the link to the game a puzzle comes from) |
| `data/check/acpl_raw_sample_2025-06_part00000.csv` and `data/check/acpl_sample_2025-06_part00000.csv` | Both files deleted: they were exploration output with a link to every game |

- **Why:** a link opens a public game page that names both players. Row *i* of `acpl.csv` is row *i* of the raw sample, so each link tied a named player to an accuracy figure, in a project about fair play. Titles and start times make a player easier to identify. No analysis uses any of these columns.
- **What did not change:** every other column, every row and the row order. `data/clean/acpl.csv`, `data/clean/games.csv` and `puzzles.csv` are byte-identical before and after.
- **Where the untouched copies are:** in `data/raw/untouched/` and `archive/puzzles/data/raw/untouched/`, on the author's machine only. `.gitignore` excludes both folders, so they are not in the repository, and the earlier versions were also removed from its history. The prep scripts recreate them from the public download.
- **What remains possible:** this is not full anonymity. The published samples keep the moves, the ratings, the result and the date, because `white_acpl` and the inputs are computed from them. Someone could still match a game to the public Lichess dataset, which includes the usernames. In the same way, the puzzle sample keeps PuzzleId and the moves, which Lichess's public puzzle database links to a game.
- **Do the prep scripts need the untouched copies?** No. `prep_acpl.py` and `prep_games.py` start from the public download, write both versions, and build the clean files from the published one.

### Scoring conventions for white_acpl

- **Eval:** the `[%eval]` annotation after a move, in centipawns from White's side. Lichess writes evals from White's side, so no sign flip is needed.
- **Cap:** evals are capped at ±1000 centipawns. A mate score (`#n` or `#-n`) counts as +1000 for White or −1000 for Black.
- **Loss on a White move:** max(0, eval before − eval after). The eval before is the eval after Black's previous move.
- **First move:** White's first move isn't scored, because the movetext has no eval for the starting position.
- **Checkmate:** a White move that delivers checkmate counts as a loss of 0.
- **Average:** white_acpl is the mean loss over White's scored moves, which are moves 2 to n_moves.
- **Worked example:** Figure 1.4 on the page works through row 1 of `data/raw/acpl_raw_sample.csv`. The game has 30 moves, so 29 of White's are scored; their losses add up to 1,754 centipawns, and 1,754 / 29 = 60.48, the white_acpl of row 1 in `data/clean/acpl.csv`.

### Variables (`data/clean/acpl.csv`, 2,000 rows)

| Variable | Role | Type | Units | Definition |
|---|---|---|---|---|
| white_acpl | output | real ≥ 0 | centipawns (1/100 pawn) | White's average centipawn loss, as defined above. |
| white_rating | numeric input | integer | Lichess rating points (Glicko-2) | `WhiteElo`: White's rating at the start of the game, in the rating pool of the game's time class (a bullet rating for a bullet game, and so on). |
| black_rating | numeric input | integer | Lichess rating points (Glicko-2) | `BlackElo`, defined the same way. |
| n_moves | numeric input | integer | full moves | Full moves played: ceil(plies / 2), which is also the number of White moves. |
| base_seconds | numeric input | integer | seconds | Starting time on each clock: the number before "+" in `TimeControl`. It can be 0 (e.g. 0+1). |
| increment_seconds | numeric input | integer | seconds per move | Time added after each move: the number after "+" in `TimeControl`. |
| time_class | categorical input | bullet, blitz, rapid_classical | none | Lichess's speed category, read from Event: "Rated Blitz game", "Rated Blitz tournament" and "Blitz swiss" all give blitz. Lichess assigns it from base + 40 × increment: bullet under 180 s, blitz under 480 s, rapid under 1,500 s, classical otherwise. **Rapid and classical are merged into one class, rapid_classical** (see the recode in Steps). **time_class is determined by the two clock numbers, base_seconds and increment_seconds;** it is kept alongside them by decision. |

### Scope

- **Only about 9% of rated games have evaluations (9.43%: 132,282 of 1,402,911), so the model describes analysed games.**
- **white_rating and black_rating correlate at about 0.93 (+0.931 in the sample).** Both are kept as inputs (decision of 2026-12-21).
- The file covers about 13.5 hours of 1 June 2025, not the whole month.

### Sample summary

SD uses n − 1. r is the correlation with white_acpl. Quartiles use linear interpolation (R's quantile type 7).

| Variable | Mean | SD | Min | Q1 | Median | Q3 | Max | r | Distinct values |
|---|---|---|---|---|---|---|---|---|---|
| white_acpl | 62.03 | 33.52 | 5.92 | 38.35 | 55.87 | 79.28 | 308.56 | | |
| white_rating | 1,599.44 | 425.11 | 435 | 1,280 | 1,605.5 | 1,899 | 3,148 | −0.328 | 1,153 |
| black_rating | 1,603.17 | 431.60 | 416 | 1,286 | 1,610 | 1,906 | 3,071 | −0.315 | 1,161 |
| n_moves | 35.46 | 13.18 | 20 | 26 | 32 | 41 | 133 | −0.146 | 71 |
| base_seconds | 366.12 | 359.80 | 0 | 180 | 300 | 600 | 5,400 | −0.037 | 23 |
| increment_seconds | 1.53 | 3.12 | 0 | 0 | 0 | 2 | 45 | −0.017 | 15 |

white_acpl is skewed to the right (skew 1.34).

| Variable | Counts |
|---|---|
| time_class | bullet 433 (21.6%), blitz 893 (44.6%), rapid_classical 674 (33.7%) |

### Key input

The key input is **white_rating**: it has the highest absolute correlation with white_acpl, r = −0.328, and 1,153 distinct values. Step 1's "visibly related" check, in `scripts/prep/check_requirements.py`, requires |r| ≥ 0.3 (decision of 2026-12-21). white_rating passes with |r| = 0.328.

Interior knots at evenly spaced quantiles j/(K + 1), computed on all 2,000 rows:

| K | Knots | Ties | Spline design columns / rank |
|---|---|---|---|
| 1 | 1605.5 | no | 5 / 5 |
| 2 | 1401.33, 1797.33 | no | 6 / 6 |
| 3 | 1280, 1605.5, 1899 | no | 7 / 7 |
| 4 | 1213, 1491.6, 1724.4, 1970 | no | 8 / 8 |
| 5 | 1156, 1401.33, 1605.5, 1797.33, 2011 | no | 9 / 9 |

## Exploration checks

- 2026-12-21: ran `scripts/prep/explore_acpl.py` to test White's average centipawn loss (white_acpl) as a replacement regression output. It used one file of Lichess/standard-chess-games (2025-06, file 0 of 65) and a sample of 2,000 games drawn with seed 381. Outputs are in `data/check/acpl_*_2025-06_part00000.*`, except the two files with a link to each game, which are no longer published (see "Links and identifying columns removed"); nothing was written to `data/clean/`. Exploration only. It used the earlier rated test (Event starts with "Rated "), which dropped swiss games.

## Archived: puzzle rating (dropped 2026-12-21)

This section is kept as a record. Nothing on the page or in the replication scripts uses these data.

**Why it was dropped:** the key input, solution_moves, has only 8 distinct values. Its interior knots at evenly spaced quantiles tie for K = 3, 4 and 5; for example, the K = 3 knots are 2, 2 and 3. So the spline design has rank 6 for every K from 2 to 5, and those fits are identical. The puzzle data can't support the spline, so the regression task moved to White's average centipawn loss (above).

**Files:** the script and its files are in `archive/puzzles/`, in the same layout. The paths below are relative to that folder, and `archive/puzzles/scripts/prep/prep_puzzles.py` still runs there. Since 2026-12-21 it writes the published sample without GameUrl.


Source: Lichess puzzle database. One row per puzzle.

### Source

| Item | Value |
|---|---|
| URL | https://database.lichess.org/lichess_db_puzzle.csv.zst (page: https://database.lichess.org/#puzzles) |
| License | CC0 |
| File | `data/raw/lichess_db_puzzle.csv.zst`, 311,006,374 bytes, not committed (see `.gitignore`) |
| SHA-256 | `5ca83388981ff2f480ebc2e18f532bef820ec89312ec0583cd5c19a9d52ef12a` |
| Server's Last-Modified | Tue, 01 Dec 2026 20:55:29 GMT |
| Downloaded | 2026-12-21 09:25:43 UTC, by `scripts/prep/prep_puzzles.py` (record: `data/raw/puzzles_download.json`) |
| Rows | 6,217,718 puzzles |
| Columns | PuzzleId, FEN, Moves, Rating, RatingDeviation, Popularity, NbPlays, Themes, GameUrl, OpeningTags, DailyDate |

FEN is the position before the opponent's move. Moves is in UCI format; the solution starts at the second move.

Lichess updates the file monthly. A newer file has a different SHA-256 and gives a different sample with the same seed.

### Steps

All steps are in `scripts/prep/prep_puzzles.py`. The script reads the file in chunks of 250,000 rows and never holds all of it in memory.

1. **Explore** (`prep_puzzles.py explore`). Print the distributions of RatingDeviation and NbPlays. Output: `data/check/puzzles_explore.json`.
   - RatingDeviation: 1st percentile 74, median 79, 90th percentile 104, maximum 500. Values pile up between 74 and 80, so about 75 is the practical floor of Lichess's Glicko-2 ratings.
   - NbPlays: 10th percentile 48, median 414, 90th percentile 4,160, maximum 312,673.
2. **Filter**: keep puzzles with **RatingDeviation ≤ 80 and NbPlays ≥ 100**.
   - **RatingDeviation and NbPlays are used only to select puzzles with settled ratings, never as inputs, so the model describes puzzles played at least 100 times.**
   - RatingDeviation ≤ 80 keeps ratings within 5 points of the floor: each rating is within ±160 points (2 × RD) of its estimate. NbPlays ≥ 100 makes each rating rest on many results.
   - Kept: 3,256,291 of 6,217,718 puzzles (52.4%).

   | Rows dropped | Count | Why |
   |---|---|---|
   | RatingDeviation > 80 only | 1,678,794 | Rating not settled |
   | NbPlays < 100 only | 335,597 | Too few plays |
   | Both | 947,036 | Both reasons |
   | **Total** | **2,961,427** | |

   - Effect on the output: the mean rating moves from 1,466.7 (SD 549.1) for all puzzles to 1,506.9 (SD 399.5) for the kept puzzles. SD uses n − 1.
3. **Sample** (`prep_puzzles.py build --max-rd 80 --min-plays 100 --seed 381 --n 2000`).
   - **Sampling seed: 381.**
   - Method: a simple random sample of 2,000 filtered puzzles, drawn without replacement. Each filtered puzzle, in file order, gets a uniform key from `numpy.random.default_rng(381)`, and the 2,000 smallest keys are kept.
   - Saved untouched, in file order, with all 11 columns, to `data/raw/untouched/puzzles_raw_sample.csv`, which is not published. All 2,000 lines and the header were checked byte-identical to the source file. The published `data/raw/puzzles_raw_sample.csv` is the same without GameUrl.
   - Rerunning the command gives byte-identical output files.
4. **Build** `data/clean/puzzles.csv` from `data/raw/puzzles_raw_sample.csv`.
   - **Rows dropped: 0 of 2,000.** A row would have been dropped if its FEN failed to parse, the opponent's first move were illegal in the FEN, any solution move were illegal, or Themes had more than one phase tag.
   - **Columns dropped:**

   | Columns | Why |
   |---|---|
   | PuzzleId, GameUrl, OpeningTags, DailyDate | Not used |
   | RatingDeviation, Popularity, NbPlays | Leakage: they exist only after people play the puzzle. RatingDeviation and NbPlays are used only in the filter (step 2). |
   | FEN, Moves, Themes | Used to compute the inputs, then not kept |

   - Row *i* of `data/clean/puzzles.csv` is row *i* of `data/raw/puzzles_raw_sample.csv`. The clean file has no ID column.
5. **Checks**:
   - `data/check/puzzles_prep_log.json`: every number in this section.
   - `data/check/puzzles_rating_vs_solution_moves.png`: rating against the key input.

### Variables (`data/clean/puzzles.csv`, 2,000 rows)

The **solver** is the side not to move in the raw FEN. The opponent moves first (Moves[0]), then the solver.

**Every input except material_balance is measured on the position after the opponent's first move, the position the solver faces. material_balance is the only input measured before the opponent's first move, on the FEN as given.**

| Variable | Role | Type | Units | Definition |
|---|---|---|---|---|
| rating | output | integer | Lichess puzzle rating points (Glicko-2) | `Rating`. |
| solution_moves | numeric input | integer | solver moves | Moves the solver must find: ceil((number of moves in `Moves` − 1) / 2). |
| n_pieces | numeric input | integer | pieces | Every piece on the board after the opponent's first move, **counting pawns and both kings**. |
| material_balance | numeric input | integer | pawns | Solver's material minus the opponent's, **on the FEN as given (before the opponent's first move)**. P = 1, N = 3, B = 3, R = 5, Q = 9, K = 0. |
| move_number | numeric input | integer | full moves | Full-move number of the position **after the opponent's first move**. It equals the raw FEN's number when the opponent is White and is one more when the opponent is Black. |
| n_legal_moves | numeric input | integer | moves | Number of legal moves the solver has after the opponent's first move. **Added because more options make the right move harder to find.** |
| is_mate | 0/1 indicator | 0 or 1 | none | 1 if `Themes` contains `mate`, a `mateInN` theme, or a named mating pattern ending in `Mate` (e.g. `smotheredMate`, `backRankMate`); else 0. In the sample, every puzzle with a named pattern also has the `mate` tag. **A 0/1 indicator, not a numeric input: left out of the key-input choice.** |
| phase | categorical input | opening, middlegame, endgame | none | The phase tag in `Themes`. No puzzle lacks one or has two, in the sample or in the full file. |
| solver_color | categorical input | white, black | none | The side the solver plays. |

### Sample summary

SD uses n − 1. r is the correlation with rating. Quartiles use linear interpolation (R's quantile type 7).

| Variable | Mean | SD | Min | Q1 | Median | Q3 | Max | r | Distinct values |
|---|---|---|---|---|---|---|---|---|---|
| rating | 1,511.60 | 392.60 | 562 | 1,193.75 | 1,510 | 1,791.25 | 2,606 | | |
| solution_moves | 2.39 | 0.80 | 1 | 2 | 2 | 3 | 8 | +0.418 | 8 |
| move_number | 30.64 | 12.53 | 5 | 21 | 29 | 39 | 93 | +0.035 | 72 |
| n_legal_moves | 30.83 | 12.06 | 2 | 23 | 33 | 40 | 58 | −0.031 | 57 |
| material_balance | −1.16 | 2.04 | −14 | −2 | −1 | 0 | 8 | +0.013 | 21 |
| n_pieces | 18.26 | 5.75 | 4 | 14 | 18 | 23 | 32 | −0.004 | 29 |
| is_mate | 0.24 | 0.43 | 0 | 0 | 0 | 0 | 1 | −0.373 | 2 |

| Variable | Counts |
|---|---|
| phase | endgame 986 (49.3%), middlegame 935 (46.8%), opening 79 (4.0%) |
| solver_color | white 1,033 (51.6%), black 967 (48.4%) |
| is_mate | 1: 486 (24.3%), 0: 1,514 |

### Key input: why the spline failed

The key input is **solution_moves**: it has the highest absolute correlation with rating of the numeric inputs, r = +0.418.

It has **8 distinct values**: 1 (n = 166), 2 (1,083), 3 (603), 4 (117), 5 (25), 6 (4), 7 (1), 8 (1).

Interior knots at evenly spaced quantiles j/(K + 1), computed on all 2,000 rows:

| K | Knots | Tied? |
|---|---|---|
| 1 | 2 | no |
| 2 | 2, 3 | no |
| 3 | 2, 2, 3 | **yes** |
| 4 | 2, 2, 2, 3 | **yes** |
| 5 | 2, 2, 2, 3, 3 | **yes** |

With a cubic spline in the truncated-power basis, tied knots duplicate columns: the design matrix has rank 6 for every K from 2 to 5. So K = 3, 4 and 5 give fitted values identical to K = 2. The degree-4 polynomial has rank 5. It is not saturated, but the 6 puzzles with 6 to 8 solution moves set its shape at the top of the range, and the two single-puzzle values (7 and 8) are always extrapolated in cross-validation.

**Outcome (2026-12-21).** No model was fitted to these data. The task was dropped because of these ties, and the regression task became White's average centipawn loss (the first section of this codebook). That task's key input, white_rating, has 1,153 distinct values, and none of its interior knots tie for K = 1 to 5.

## Classification: White wins

Built by `scripts/prep/prep_games.py` on 2026-12-21. One row per game.

### Question

Predict white_win (1 if White wins, else 0) from information known before the game starts.

### Source

The source is the same file as the regression task (see its Source table above). It is part 0 of the 65 files for June 2025 in the Hugging Face dataset Lichess/standard-chess-games, which mirrors database.lichess.org. How Lichess records the games, and the engine behind the evaluations, are described in the regression section ("How the games and evaluations were recorded").

| Item | Value |
|---|---|
| License | CC0 |
| SHA-256 | `63b42b6d407ae40ddb78e19c92d0432ea62e8305021258e9b48669f1b19be8a7` |
| Coverage | Games started 2025-06-01, 00:00:00 to 13:31:25 UTC |
| Rows | 1,402,911 games |
| Download | Not downloaded again: the script only reads the copy in `data/raw/` |

### Steps

1. **Filters**, applied in this order. Games with and without engine evaluations are both kept: 207 of the 2,000 sampled games (10.3%) have evals.

   | Filter | Games left | Dropped | Why dropped |
   |---|---|---|---|
   | All games | 1,402,911 | | |
   | Rated | 1,402,911 | 0 | None: every game in the file is rated (see below) |
   | A clock (TimeControl is not "-") | 1,401,681 | 1,230 | No clock (correspondence) |
   | Ended normally or on time (Termination is "Normal" or "Time forfeit") | 1,397,985 | 3,696 | Abandoned, unterminated or rules infraction |
   | Time class bullet, blitz, rapid or classical | 1,382,596 | 15,389 | Ultrabullet: excluded (confirmed 2026-12-21) |

   **What "rated" means here.** The dataset mirrors Lichess's database of rated games.
   - Arena and one-off games say "Rated …" in Event. An unrated game would say "Casual …"; none does.
   - Swiss games say "<Speed> swiss …", with neither word, and they carry rating changes like other rated games.
   - So a game counts as rated unless Event starts with "Casual ", and all 1,402,911 games pass.

   **Termination is used only to select games that ended normally or on time, never as an input.**
2. **Sample**.
   - **Seed: 381.**
   - Method: a simple random sample of 2,000 of the 1,382,596 eligible games, drawn without replacement. Each eligible game, in file order, gets a uniform key from `numpy.random.default_rng(381)`, and the 2,000 smallest keys are kept.
   - Saved in file order to `data/raw/untouched/games_raw_sample.csv`, untouched except that the usernames (White, Black) are removed. The CSV is written by pyarrow, as for the regression sample. This copy is not published; `data/raw/games_raw_sample.csv` is the published version (see "Links and identifying columns removed" in the regression section).
   - On every run, the script reads the file back and checks it is identical to the source rows.
   - Rerunning gives byte-identical output files.
   - The sample includes 26 swiss games.
3. **Build** `data/clean/games.csv` from `data/raw/games_raw_sample.csv` alone.
   - **Rows dropped: 0 of 2,000.** A game would have been dropped if Result were not 1-0, 0-1 or 1/2-1/2.
   - 8 sampled games have no rating changes (6 ended normally, 2 on time). They are kept, because rating changes are not used.
   - **Columns left out:**

   | Columns | Why |
   |---|---|
   | WhiteRatingDiff, BlackRatingDiff, Termination, movetext (and so the number of moves) | Known only after the game starts |
   | ECO, Opening | Decided during the game |
   | WhiteElo, BlackElo | Replaced by rating_diff and avg_rating. Keeping all four would be perfectly collinear: WhiteElo = avg_rating + rating_diff / 2 and BlackElo = avg_rating − rating_diff / 2. |
   | Result | Used only to compute the output |
   | Event, TimeControl | Used to compute time_class, base_seconds and increment_seconds, then not kept |
   | WhiteTitle, BlackTitle, UTCDate, UTCTime, Site | Not used |

   - **Recode of time_class (2026-12-21):** classical has few games, so it is merged with rapid into one class, rapid_classical. Counts: rapid 334 + classical 17 = rapid_classical 351. The filter still keeps Lichess's four speeds, so the raw sample is unchanged.
   - Row *i* of `data/clean/games.csv` is row *i* of `data/raw/games_raw_sample.csv`.
4. **Checks**:
   - time_class (read from Event) agrees with Lichess's clock rule in all 2,000 games.
   - **Missing values: none.** Every cell of `data/clean/games.csv` (2,000 rows × 6 columns) is filled, so no value was imputed and no row was dropped for one. In the untouched raw sample, only columns that are not used have empty cells: WhiteTitle (1,985) and BlackTitle (1,977), the two rating changes (8 games) and ECO (1 game).
   - Every other number in this section is in `data/check/games_prep_log.json`.

### Variables (`data/clean/games.csv`, 2,000 rows)

| Variable | Role | Type | Units | Definition |
|---|---|---|---|---|
| white_win | output | 0 or 1 | none | 1 if Result is 1-0, else 0. **Draws count as 0.** |
| rating_diff | numeric input | integer | Lichess rating points (Glicko-2) | White's rating minus Black's rating (WhiteElo − BlackElo), at the start of the game, in the rating pool of the game's time class. |
| avg_rating | numeric input | real (a multiple of 0.5) | Lichess rating points (Glicko-2) | The mean of the two ratings, (WhiteElo + BlackElo) / 2. |
| base_seconds | numeric input | integer | seconds | Starting time on each clock: the number before "+" in `TimeControl`. It can be 0 (e.g. 0+1). |
| increment_seconds | numeric input | integer | seconds per move | Time added after each move: the number after "+" in `TimeControl`. |
| time_class | categorical input | bullet, blitz, rapid_classical | none | Lichess's speed category, read from Event: "Rated Blitz game", "Rated Blitz tournament" and "Blitz swiss" all give blitz. Lichess assigns it from base + 40 × increment: bullet under 180 s, blitz under 480 s, rapid under 1,500 s, classical otherwise. **Rapid and classical are merged into one class, rapid_classical** (see the recode in Steps). **time_class is determined by the two clock numbers, base_seconds and increment_seconds;** it is kept alongside them by decision. |

### Class balance

| Class | Games | Share |
|---|---|---|
| white_win = 1 (Result 1-0) | 971 | 48.55% |
| white_win = 0 | 1,029 | 51.45% |
| … Black won (0-1) | 946 | 47.30% |
| … draw (1/2-1/2) | 83 | 4.15% |

- The smaller class is 48.55%, which meets the 20% minimum.
- **Majority-class accuracy: 51.45%** (always predict white_win = 0).

### Sample summary

SD uses n − 1. r is the correlation with white_win (point-biserial). Quartiles use linear interpolation (R's quantile type 7).

| Variable | Mean | SD | Min | Q1 | Median | Q3 | Max | r | Distinct values |
|---|---|---|---|---|---|---|---|---|---|
| white_win | 0.4855 | 0.50 | 0 | 0 | 0 | 1 | 1 | | 2 |
| rating_diff | 2.69 | 109.61 | −767 | −31 | 0 | 33 | 890 | +0.176 | 419 |
| avg_rating | 1,676.33 | 397.83 | 447.5 | 1,406.5 | 1,690 | 1,950 | 3,057 | −0.033 | 1,444 |
| base_seconds | 246.99 | 246.68 | 0 | 60 | 180 | 300 | 3,600 | +0.051 | 17 |
| increment_seconds | 0.75 | 1.94 | 0 | 0 | 0 | 1 | 40 | +0.017 | 13 |

| time_class | Games | Share | white_win share |
|---|---|---|---|
| bullet | 742 | 37.1% | 43.9% |
| blitz | 907 | 45.4% | 50.7% |
| rapid_classical | 351 | 17.5% | 52.7% |

rapid_classical combines 334 rapid and 17 classical games.
