# buan381-project-bour

A project for BUAN/ECON 381: one interactive web page that asks two prediction questions about rated chess games played on Lichess.

- **Regression:** predict White's average centipawn loss in a game from the ratings, the time control and the game length. The aim is fair-play review: flagging games far more accurate than expected.
- **Classification:** predict whether White wins a game.

For each question, the page shows the data, compares the models on one partition, and tunes them:

- **Regression models:** polynomials of degree 1 to 4, a natural cubic spline, a multivariate linear regression and k-nearest neighbors.
- **Classification models:** the linear probability model, logit, probit and k-nearest neighbors.

Cross-validation selects the models, and the holdout games only report. Readers can change the seed, the training share, the number of folds and the tuning settings, and the page recomputes the results. The address keeps every setting that is changed, so copying it shares the view.

To open the page, download the repository and open `index.html` in a browser. It is one self-contained file and needs no network connection. The replication scripts reproduce its results in R and Python.

## Data

Both tasks use the same file, one parquet file of the Hugging Face dataset [Lichess/standard-chess-games](https://huggingface.co/datasets/Lichess/standard-chess-games) (CC0): June 2025, part 0 of 65. It is about 1 GB and holds 1,402,911 rated games started on 1 June 2025 between 00:00 and 13:31 UTC. Each task draws its own random sample from it.

- **Regression.** `python3 scripts/prep/prep_acpl.py` downloads the file to `data/raw/` if it is missing, draws a random sample of 2,000 games (seed 381), and builds `data/clean/acpl.csv`.
  - The sample is drawn from the 114,667 games with engine evaluations, a clock and at least 20 full moves, ultrabullet excluded.
  - Only about 9% of rated games have engine evaluations, so the model describes analysed games.
- **Classification.** `python3 scripts/prep/prep_games.py` reads the same file, draws a random sample of 2,000 games (seed 381), and builds `data/clean/games.csv`. It never downloads, so run `prep_acpl.py` first if the file is missing.
  - The sample is drawn from the 1,382,596 games that had a clock and ended normally or on time, ultrabullet excluded. Games with and without engine evaluations are both kept.

The full download goes in `data/raw/`. It is too large for GitHub, so `.gitignore` excludes it. The two raw samples of 2,000 games are committed there without the usernames, the links to each game, the players' titles and the start times, so they are not untouched. The untouched copies stay on the author's machine in `data/raw/untouched/`, which `.gitignore` excludes; the prep scripts recreate them from the download. The moves and ratings could still be matched to the public dataset. `codebook.md` gives the details.

`codebook.md` documents every step, variable and scoring convention.

The project first tried to predict puzzle ratings. That task was dropped because the knots of its key input's spline tie, which the data can't support. Its script and files are kept in `archive/puzzles/`.

## Replicating the results

### What you need

- **Python 3** with `pip install numpy pandas scipy scikit-learn`
- **R** with `install.packages("jsonlite")`

The scripts were last run with Python 3.14 and R 4.6. Everything else they need is in this repository:

```
git clone https://github.com/cbour13/buan381-project-bour.git
cd buan381-project-bour
```

Run the commands below from that folder. Both scripts refit every model outside the browser. They read the data in `data/clean/`, the game results in `data/raw/games_raw_sample.csv` (only to count draws), the first game of `data/raw/acpl_raw_sample.csv` (worked through in Figure 1.4) and two files exported from the page at its default settings, after opening the two "Stability across partitions" panels and pressing Run in each:

- `data/check/partition.csv`: the training rows and folds of both tasks.
- `data/check/results.json`: every value the page reports.

### Python against the page

```
python3 scripts/replication.py data/check/results.json
```

### R against the page

```
Rscript scripts/replication.R data/check/results.json
```

### R against Python

```
Rscript scripts/replication.R --save r.json
python3 scripts/replication.py r.json
```

The first command writes R's results to `r.json` and ends with `Saved to r.json`; the second compares Python's results with them. `r.json` can be deleted afterwards.

### What a passing run prints

Each script prints its results for Parts 1 to 8. Before the models of each task, it confirms the exported partition:

```
Partition, regression: 1400 training rows in 5 folds loaded from partition.csv; they match the partition rebuilt from seed 381
Partition, classification: 1400 training rows in 5 folds loaded from partition.csv; they match the partition rebuilt from seed 381
```

Parts 4 and 8 each end with a line that starts `lambda = 0 check` and ends `(passes)`.

Then it repeats the whole benchmark for seeds 381 to 400, as the "Stability across partitions" panels do, and compares the counts with the ones quoted in the page's text. That part ends in `agrees with the text`, followed by a line on the two seeds that the page's "Try this" buttons use, which ends in `another model is selected`. One more line checks the clock settings that Part 6's text counts, and ends the same way.

The Python script then compares the penalized linear and logit fits with scikit-learn. All six lines end in `agrees`.

Last comes the comparison: 40 lines, one per group of results, with the number of values, the largest relative difference and `agrees`. R against Python has two more, for the 20 seeds and the clock settings. For example, from the Python script:

```
  part4.tuning              3727 values  8.3e-12  agrees
```

Two lines then say what is not compared: settings, tuning grids, solver diagnostics and repeats of what is on screen, and the values that `results.json` does not hold (the tooltips of single games and curve points, the axis limits in captions, and the counts from the full download in the data cards).

The final line gives the number of values compared. Against the page:

```
All 14,939 values compared agree with the page to three significant digits.
```

R against Python:

```
All 14,949 values compared agree with scripts/replication.R to three significant digits.
```

The differences can vary slightly between computers. A comparison fails if any relative difference reaches 5e-4: the line then says `DIFFERS at` and names the value, and the final line says `Some values DIFFER`. If the partition doesn't match, the script stops with an error. A failed run ends with exit status 1.

### Other settings

To check the page at other settings, change them on the page, press Run in the two Stability panels if you want them checked too, download both files with the buttons at the end of the page, and give both to the script:

```
python3 scripts/replication.py partition.csv results.json
Rscript scripts/replication.R partition.csv results.json
```

## Folders

| Path | Contents |
|---|---|
| `index.html` | The interactive page |
| `data/raw/` | The Lichess download (not committed) and the two raw samples drawn from it |
| `data/clean/` | Cleaned samples the page embeds |
| `scripts/embed_data.py` | Copies `data/clean/*.csv`, the counts of each game result, the example game of Figure 1.4 and the replication scripts into `index.html` |
| `data/check/` | Outputs used to verify the page's numbers, with the page's exported `partition.csv` and `results.json` |
| `scripts/prep/` | Scripts that build `data/clean/` from `data/raw/` |
| `scripts/replication.py`, `scripts/replication.R` | Reproduce the page's results |
| `archive/puzzles/` | The dropped puzzle-rating task (script and data, same layout) |
| `codebook.md` | Sources, preparation steps and variable definitions |
| `page-text.md` | The explanatory text placed on the page |
| `prompt-log.md` | Every prompt given to the AI assistant, verbatim and dated |
| `CLAUDE.md` | The rules and design decisions the AI assistant follows |

## Rebuilding the data

The cleaned data are included, so this is not needed to replicate the results. The scripts in `scripts/prep/` also need `pip install pyarrow zstandard chess matplotlib`.

The default random seed is 381. Every random step uses it, and the page lets the reader change it.
