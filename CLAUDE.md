# CLAUDE.md

BUAN/ECON 381 project: one interactive HTML page with two chess tasks built on Lichess data.

- **Regression:** predict White's average centipawn loss (`white_acpl`) in Lichess rated games with engine evaluations, from the ratings, the time control and the game length. The question is fair-play review: flag games far more accurate than expected. The prediction is made after the game ends, so `n_moves` is known.
- **Classification:** predict whether White wins a game.

The regression data, its filters and the white_acpl scoring conventions are in `codebook.md`. The earlier puzzle-rating task was dropped because its key input's spline knots tie; it is kept in `archive/puzzles/`.

## Standing rules

1. `index.html` is one self-contained file: its own CSS and JavaScript, no external libraries, no network requests, data embedded.
2. Every random step uses a seed the reader can see and change. The default seed is 381.
3. Training rows are blue dots; holdout rows are red triangles.
4. Use course notation: C(β), β, λ, "expected in-sample error", "expected out-of-sample error".
5. Select models on cross-validated error. The holdout partition only reports.
6. Standardize with the mean and sample standard deviation (n − 1) of the rows a model is estimated on, and place spline knots at those rows' quantiles: in cross-validation, each fold's estimation rows; for the final fit, the whole training partition. The left-out fold and the holdout rows use those same values.
7. Never rewrite text or numbers I wrote without asking.
8. After each of my prompts, append it verbatim with the date to `prompt-log.md`.
9. A Part's introduction, and each model's justification, stays labeled DRAFT until I supply mine: on the page it carries the label "DRAFT placeholder".

## Task facts

- Regression predicts `white_acpl` from `white_rating`, `black_rating`, `n_moves`, `base_seconds`, `increment_seconds` and `time_class`. The key input is `white_rating`.
- The regression metric is RMSE, in centipawns, because it is in the output's units, and chess players already read accuracy in centipawns.
- Classification predicts `white_win` from `rating_diff`, `avg_rating`, `base_seconds`, `increment_seconds` and `time_class`.
- Segment 4 and M4 are k-nearest neighbors: Segment 4 uses k = 15 and M4 uses k = 25.
- The page has Parts 0–9: 0 is the introduction; 1–4 are the regression data, models, benchmark and tuning; 5–8 repeat those for classification; 9 is the closing. The full R and Python replication scripts follow Part 9 in collapsed sections (the instructions require them at the end of the page).

## Design decisions

1. Parts 3–4 share one seed, partition and set of folds, and Parts 7–8 share another.
2. K runs from 3 to 10 plus K = n, and when K = n the tuning panels use K = 10 and say so.
3. `time_class` enters as indicator variables with blitz as the baseline.
4. k-nearest neighbors measures distance on inputs standardized with training statistics, indicators included.
5. Every chart is SVG.
6. Panels recompute when a control changes and show a busy message for anything slow.
7. Part 2 fits its models on Part 3's training partition. Part 6 does the same with Part 7's.
8. Cross-validated error: RMSE is the square root of the mean of the fold MSEs, AUC is pooled over out-of-fold predictions, accuracy is the mean over folds. State each definition in one line beside the benchmark tables.
9. Decision-boundary maps use `rating_diff` × `avg_rating` only, with the clock held at the most common blitz control in the training partition. The caption says so.
10. Probit gets hand-coded ridge and lasso with the same optimizer as logit. If the page and the scripts can't agree to three significant digits, mark it "not applicable" and tell the user why.
11. Both replication scripts hand-code ridge and lasso on the page's λ scale. The Python script also checks the linear and logit results against scikit-learn at the tuned λ, with the λ conversion commented.
12. Error colors: expected in-sample error is blue and holdout error red. In Parts 4 and 8 cross-validated error is red, as the instructions ask (holdout error is not plotted there); in Parts 3 and 7, where all three errors appear together, it is ink. Add a legend wherever the three errors appear together.
13. The Part 1 correlation matrix uses all 2,000 rows.
14. k-nearest-neighbor ties are broken by original row order.
15. The linear probability model's count of fitted values outside [0, 1] is reported as it is.
16. The two classes of `white_win` have their own pair of colors, different from the partition blue and red and colorblind-safe: White wins green (#008a17), any other result amber (#f2a600). Hollow (White wins) and filled (any other result) is a second cue. The same two colors, lightly, shade the regions of predicted class.

## Page conventions (set with the skeleton)

- Colors are CSS variables at the top of `index.html`. Blue `--train` (#257de0) and red `--holdout` (#ec4647) are used for data only; text, links, buttons and focus rings are ink. Model lines use `--model-1`…`--model-4` (orange, aqua, violet, magenta) in fixed order; the spline curve is ink. Classes use `--class-win` and `--class-nowin`, and their light tints `--region-win` and `--region-nowin`. The class scatter (Part 5) colors points by class; partition plots (Parts 7–8) keep blue dots and red triangles and show the class by hollow or filled.
- The data sit between the `BEGIN`/`END EMBEDDED DATA` markers as `ACPL` and `GAMES` (`{file, columns, rows}`). Never edit them by hand: run `python3 scripts/embed_data.py` after a clean file changes; `--check` reports whether the page is current.
- The page logs each dataset's row and column counts to the console on load.
- Panel markup follows the comments in the CSS: `.panel` > `.panel-head` (title, "Restore defaults" button) > `.panel-body.has-controls` (`.controls`, `.panel-output`) > `.status` (busy message, `aria-busy` on the panel). Panel scripts go after the data script.
- Chart helpers draw at the container's pixel width, so chart text stays 12 px on a phone; a fixed viewBox scaled down shrinks it.
- Shared tools live in `<script id="shared-tools">`, sections 1–7: `mulberry32`, `partitionRows`, `dealFolds`, `makePartition`, `foldSplit`, `inputMatrix` (time_class → bullet, rapid_classical), `fitStandardizer`, `leastSquares` (Householder QR, optional weights), `runBusy`, `reportResults`, and the charts `scatterPlot`, `histogram` (with `binEdges`; `overlay: true` draws series over each other on the same bins, hollow ones on a surface ring, with one `binTip(b, counts, edges)` per bin; a series' `scale` turns counts into percents), `barChart` (a series' `cls` may be one per category), `linePlot`, `heatmap`, `levelMap` (level curves with a search path; optional `region` circle or diamond, `emphasis` level, `trace` and `point`), `legendHTML`. The xy chart's axis spec takes `breakAt` (an axis-break mark), and a line layer takes `startLabel` (its name on a surface box at its first point). Page wiring is in `<script id="page">`.
- Partition: mulberry32(seed) shuffles rows 0…n − 1 (Fisher–Yates); the first round(n × share) are training. The same stream then shuffles the training rows, which are dealt into folds round-robin (fold = i mod K). With K = n each training row is its own fold, in row order. Re-partition data moves to seed + 1; Lock seed disables the seed field and that button. Both tasks use this same procedure, so at the same seed they get the same training row numbers (confirmed: keep it).
- Parts 3 and 7 open with the partition panel (seed, lock seed, training share 50–90%, K, Re-partition, Restore defaults). Other panels read `PARTITIONS[task]` and subscribe with `onPartitionChange(task, fn)`.
- Every coefficient and error a panel shows is passed to `reportResults(key, value)`, so `results.json` holds them. The CSV download, `partition.csv`, has columns `task,seed,train_share,k,row,fold`: training rows only, 1-based, in the row order of `data/clean/`.
- Points colored by time_class use `--tc-bullet`, `--tc-blitz`, `--tc-rapid_classical`: model slots 1–3, since every other hue already has a meaning. They pass all-pairs colorblind separation but are below 3:1 on white, so a legend and tooltips always name them.
- Discrete inputs are jittered in scatter plots (sideways on the horizontal axis, up or down on the vertical), in data units: n_moves ±0.4 moves, increment_seconds ±0.4 s, base_seconds ±24 s (0.4 of the one-minute clock step). A panel with jitter has a jitter seed (default 381), Lock seed, New jitter (seed + 1) and Restore defaults. Its caption says how much, and tooltips give the true value. The ratings are not jittered.
- Part 1 also reports its summaries and correlations to `results.json` (`part1.summary`, `part1.correlation`) so the replication scripts can check them. Definition tables use `.stack-table`, which stacks one block per row on a phone.
- Part 1 is confirmed as built: the seeded jitter and its amounts, the time_class colors, band averages on by default with equal-width bands, time_class as a color option only (not an x-axis choice), and the Part 1 summaries in `results.json`.
- Parts 1 and 5 share the descriptive panels in `<script id="page">`: `describeData(ds, vars, output)` (summaries, correlations and `top`, the input most correlated with the output), `logSummary`, `fillDataTables`, `fillSelect`, `distributionExplorer({ prefix, D, fig, mark, defaultVar, rangeOption })`, `correlationHeatmap`, `JITTER`, `bindJitterSeed`, `centralEdges` and `beyondEdges`. A variable list gives each column's role, type, units, axis and definition, and `kind` ("numeric", "binary" or "categorical"; left out, it follows type). Any change to these must leave Part 1's output identical: compare its panels in every control state before and after.
- Part 5 is in `<script id="page">` after Part 4: `GAMES_VARS`, `WIN_CLASSES`, `P5`, `P5_BALANCE` and `P5_BY_CLASS`. It reports `part5.class_balance`, `part5.summary`, `part5.correlation` and `part5.by_class` to `results.json`, and prints the class shares, the majority-class accuracy and every numeric variable's mean, median and SD. white_win is a binary variable: summarized and correlated as a number (point-biserial), drawn as two bars.
- Part 5 is confirmed as built (2026-12-21):
  1. Part 1's panels are reused through the shared builders above, and Part 1's output is unchanged.
  2. The class balance is its own panel: a table of the two classes and the majority-class accuracy (51.45%, always predicting white_win = 0). A note splits any other result into 946 Black wins and 83 draws, counted in the raw sample, since the clean data keeps only white_win.
  3. The distribution explorer opens on rating_diff; white_win shows two bars in the class colors. A numeric variable's bins cover its 1st to 99th percentiles, with a "Show the full range" checkbox, and the caption counts the games left out. The statistics beside it always use all games. Part 1's explorer has no range option.
  4. The by-class histograms draw White wins as hollow green bars over the filled amber bars of any other result, on the same bins.
  5. Each bar is a percent of its own class's games.
  6. The by-class histograms take the same range option, by default the 1st to 99th percentiles (rating_diff: −350 to 450, bins 50 wide, 37 games left out), and the caption counts the games left out by class. A table beside them gives each class's mean, median and SD.
  7. There is no "key input" in classification: the correlation matrix outlines white_win with rating_diff, "the input most correlated with white_win" (r = 0.176), and the variable table has no tag.
  8. The scatter shows the full range on both axes, defaulting to rating_diff (horizontal) against avg_rating (vertical). base_seconds and increment_seconds are jittered on whichever axis they are on (jitter seed 381, drawn n values for the horizontal axis then n for the vertical). Each axis must show a different input: each select disables the other's choice.
- A draft introduction (rule 9) is `<div class="prose intro is-draft">` with `<p class="draft-label">DRAFT placeholder</p>` as its first child. When the user supplies the introduction, replace the text and drop the class and the label. Other text the user asks to have marked DRAFT (such as Part 2's note on the inputs) uses the same `is-draft` block and label. Each model justification in a "Why" cell starts with `<span class="draft-label">DRAFT placeholder</span>`; drop it when the user's wording replaces the sentence.
- Regression estimation (Parts 2–4) is in `<script id="page">`: `fitPolynomial(rows, degree)`, `fitSpline(rows, interior)` (with `splineKnots`, `naturalSplineRow`), `fitLinear(rows)`, `fitKNN(rows, k)` and `fitRegressionModels(rows, { knots, k })`. Each takes 0-based ACPL row indices, takes its standardization and knots from those rows only, and returns `predict(rows)`. The same functions serve the final fit and every fold.
- The polynomials and the spline use z, white_rating standardized with the estimation rows' mean and SD. Spline knots are placed on raw white_rating (boundary at the min and max, interior at type-7 quantiles j/(m + 1)), and tied knots are dropped with a note to the reader. The knots are then standardized like z. The basis is ESL eq. 5.4–5.5 (N1 = 1, N2 = z, N(k+2) = dk − d(K−1)), and its coefficients are numbered β1…βK to match. Its fitted values equal R's `lm(y ~ ns(x, knots, Boundary.knots))`.
- Segments 3 and 4 use the seven inputs (five numeric, plus the bullet and rapid_classical indicators), all standardized, indicators included. The linear model is reported both standardized and in original units (`part2.models` in `results.json`). k-nearest neighbors uses squared Euclidean distance, breaks ties by original row order, and counts a training row as its own neighbor in in-sample predictions. Its effective number of parameters is N/k.
- Part 2 is confirmed as built (2026-12-21). The spline is on z, with knots placed on raw ratings and then standardized. The linear model is standardized, indicators included, and also reported in original units. In-sample k-nearest neighbors counts a game as its own neighbor. The DRAFT introduction keeps a bracketed slot for the user's own explanation of splines. Estimated coefficients appear only in the console and `results.json`; fitted curves, the knot control and the benchmark belong to Part 3.
- Part 3's benchmark is in `<script id="page">`: `REG_CANDIDATES`, `benchmarkRegression(part, settings)` and `SELECTION_TOLERANCE` (0.01). Cross-validation refits every candidate on each fold's estimation rows, and the holdout rows are predicted only after selection. The page reports `part3.benchmark` to `results.json` (fold MSEs when K ≤ 10) and prints the 21 errors to the console. Control changes that arrive while a run waits join that run, which reads the latest settings.
- Part 3 is confirmed as built (2026-12-21). The knots control (1–5) sets `REG_SETTINGS.knots`, and Part 2's spline follows it. The optimal degree is the lowest cross-validated error among degrees 1–4, with no tolerance. The selection rule is the user's wording, shown under the benchmark table: "Lowest cross-validated error, preferring the candidate with fewer parameters when it is within 1%." The 1% was fixed before the results and stays. k-nearest neighbors counts N/k parameters. All curves start on, and knot lines show while the spline is ticked. Both predicted-versus-actual plots use the same range on both axes. The grouped bars start at 0, and the caption says so. Leave-one-out takes about 5 s behind a busy message. The definitions sit under the table, in one row on a laptop, because beside it they cut off the Holdout column.
- Part 3's parameter-space search is in `<script id="page">`: `GD_DEFAULTS` (η 0.1, tolerance 0.001, both starts (0, 0)), `GD_MAX_STEPS` (10,000), `polynomialCost(rows, degree, free)` and `gradientDescent(problem, start, eta, tol, maxSteps)`, drawn with `levelMap`. C(β) is the mean squared error on the training rows, computed from the moments XᵀX/N, Xᵀy/N and yᵀy/N. The page reports `part3.gradient_descent` and prints, for each map, where the search stops and its distance from the least-squares solution.
- The parameter-space search is confirmed as built (2026-12-21). The search stops when ‖∇C(β)‖ falls below the tolerance or after 10,000 steps, and stops as diverged as soon as C(β) rises above its value at the start. Both captions state this rule with the tolerance in use. η (0.01–1.20) and the tolerance apply to both maps; each map has its own start, and clicking a map sets it. Map 1 is degree 1 over (β0, β1). Map 2 is the optimal polynomial over (β1, β2): gradient descent moves only those two, the others are held at their estimates, and the title gives the held values. When degree 1 is optimal, a note replaces map 2. Both axes share one scale. A zigzagging path is drawn for its first 60 steps, and the result line says so. Each caption gives its map's η limit, 1/λmax of the 2×2 block of XᵀX/N. The maps are Figures 3.4 and 3.5, so predicted-versus-actual is 3.6 and 3.7.
- Part 4's tuning is in `<script id="page">`: `LAMBDA_GRID`, `KNOT_GRID`, `K_GRID`, `TUNE_LOO_K`, `LASSO_TOL` (1e-12), `LASSO_MAX_SWEEPS` (100,000), `ZERO_CHECK_TOL` (1e-8), `fmtLambda`, `penalizedDesign(model, rows, degree)`, `ridgeSolve`, `lassoSolve`, `penalizedPath(D, penalty)`, `predictPenalized`, `knnGridPredictions` and `tuneRegression(part, degree)`. The page reports `part4.tuning` to `results.json` and prints the summary rows, the λ = 0 check, the grid-edge check and both rankings to the console.
- Cλ(β) = (1/n)Σ(y − ŷ)² + λΣβj² (ridge) or + λΣ|βj| (lasso). The intercept is not penalized: the columns and the output are centered on the estimation rows, and β0 = ȳ − Σβj x̄j. Ridge is least squares on the rows plus √(nλ)·I, with the same QR solver. Lasso is coordinate descent, βj = soft(sj − Σk≠j Sjk βk, λ/2)/Sjj on S = XcᵀXc/n, s = Xcᵀyc/n, warm-started from the largest λ down. At λ = 0 both must return the least-squares coefficients within 1e-8; the page reports the largest gap. scikit-learn's λ: Ridge α = nλ, Lasso α = λ/2.
- Part 4 is confirmed as built (2026-12-21):
  1. The polynomial penalty acts on β1…βd of z, z², …, with z standardized on the estimation rows. The powers are not standardized again, so the coefficients stay on the scale of Parts 2–3 and the Part 3 map. Figure 4.2's caption says so.
  2. The map is redrawn in Part 4 as Figure 4.3, beside the λ slider. It shows the optimal polynomial over (β1, β2) with the ridge circle or lasso diamond for the slider's λ, the regularized solution and its path over the grid. A note replaces it when degree 1 is optimal, and it is hidden for the other models.
  3. On that map β0 takes its best value at each point, so a level curve is tangent to the region; the caption says why the curves differ from Figure 3.5. At degree 3 or 4 the higher coefficients are held at their regularized values.
  4. The tuned value is the lowest cross-validated error (first in the grid on ties), with no 1% tolerance.
  5. The summary table has six rows: both penalties for both penalized models, the spline and k-nearest neighbors.
  6. The λ grid is 0, then 0.001 to 100 with ten values per decade (52 values). The chart's λ axis breaks between 0 and 0.001.
  7. "Before" is Part 3's setting: least squares, and Part 3's knots and k (3 and 15 by default). A tuned value equal to it is marked "Unchanged: same setting".
  8. The ranking enters each penalized model with its penalty of lower cross-validated error. Both rankings use the tuning folds.
  9. The k-nearest-neighbors chart's y scale covers the settings within 10% of the lowest cross-validated error. The caption gives the values of the settings that run off the chart.
- Part 4's grids were widened where a tuned value sat at an edge. The knots run 0–5, because 1 sat at the bottom of 1–5; the 0-knot setting is a straight line in z (the degree-1 fit), and the page labels it "(a straight line)". The Part 3 knots slider stays at 1–5. k runs over the odd numbers 1–201, widened from 1–51. The polynomial lasso often tunes to λ = 0; the grid can't extend below 0, and the edge note says so.
- Part 4 tunes on Part 3's folds. When Part 3 uses leave-one-out, Part 4 deals `TUNE_LOO_K` = 10 folds from the same seed, and the "before" errors and the first ranking use those folds too. Tuning reruns only when the partition or the optimal degree changes (cached by partition fingerprint, K and degree); a knots or k change in Part 3 updates only the "before" values. While Part 3 recomputes, Part 4 shows "Waiting for the Part 3 benchmark…".

## Layout

- `index.html`: the deliverable page.
- `data/raw/`: Lichess downloads, untouched. The full downloads (`*.parquet`, `*.zst`, `*.pgn`) are gitignored (too large for GitHub).
- `scripts/prep/`: scripts that turn `data/raw/` into `data/clean/`. `prep_acpl.py` builds `data/clean/acpl.csv`; `explore_acpl.py` was the exploration that preceded it.
- `data/clean/`: the cleaned samples the page embeds.
- `scripts/embed_data.py`: copies `data/clean/*.csv` into `index.html` as JavaScript arrays.
- `data/check/`: outputs used to verify the page's numbers.
- `scripts/replication.py`, `scripts/replication.R`: reproduce the page's results outside the browser.
- `codebook.md`: variable definitions. `prompt-log.md`: every prompt, verbatim, dated.
- `docs/`: course instructions and reference material.
- `archive/puzzles/`: the dropped puzzle-rating task, in the same layout; its script still runs there.

## Environment

- Python 3.14: pandas, numpy, pyarrow, zstandard, chess (python-chess), scikit-learn, statsmodels, matplotlib.
- R 4.6: readr, dplyr, jsonlite.
