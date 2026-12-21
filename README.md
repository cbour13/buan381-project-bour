# Chess: BUAN/ECON 381 project

One interactive HTML page with two tasks on Lichess data:

- **Regression:** predict White's average centipawn loss in a game from the ratings, the time control and the game length. The aim is fair-play review: flagging games far more accurate than expected.
- **Classification:** predict whether White wins a game.

Open `index.html` in a browser. It is one self-contained file and needs no network connection.

## Data

- **Regression.** The data is one parquet file of the Hugging Face dataset [Lichess/standard-chess-games](https://huggingface.co/datasets/Lichess/standard-chess-games) (CC0): June 2025, part 0 of 65.
  - The file is about 1 GB and holds games started on 1 June 2025 between 00:00 and 13:31 UTC.
  - `python3 scripts/prep/prep_acpl.py` downloads the file to `data/raw/` if it is missing, draws a random sample of 2,000 games (seed 381), and builds `data/clean/acpl.csv`.
  - Only about 9% of rated games have engine evaluations, so the model describes analysed games.
- **Classification.** The planned source is a monthly file of standard rated games from the Lichess open database, <https://database.lichess.org/> (`lichess_db_standard_rated_YYYY-MM.pgn.zst`).

Downloads go in `data/raw/`. They are too large for GitHub, so `.gitignore` excludes them.

`codebook.md` documents every step, variable and scoring convention.

The project first tried to predict puzzle ratings. That task was dropped because the knots of its key input's spline tie, which the data can't support. Its script and files are kept in `archive/puzzles/`.

## Folders

| Path | Contents |
|---|---|
| `index.html` | The interactive page |
| `data/raw/` | Lichess downloads (not committed) |
| `data/clean/` | Cleaned samples the page embeds |
| `scripts/embed_data.py` | Copies `data/clean/*.csv` into `index.html` |
| `data/check/` | Outputs used to verify the page's numbers |
| `scripts/prep/` | Scripts that build `data/clean/` from `data/raw/` |
| `scripts/replication.py`, `scripts/replication.R` | Reproduce the page's results |
| `docs/` | Course instructions and reference material |
| `archive/puzzles/` | The dropped puzzle-rating task (script and data, same layout) |
| `codebook.md` | Variable definitions |
| `prompt-log.md` | Every prompt given to the AI assistant, verbatim and dated |

## Setup

Python 3: `pip install pandas numpy pyarrow zstandard chess scikit-learn statsmodels matplotlib`

R: `install.packages(c("readr", "dplyr", "jsonlite"))`

The default random seed is 381. Every random step uses it, and the page lets the reader change it.
