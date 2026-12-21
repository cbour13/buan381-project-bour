# Chess: BUAN/ECON 381 project

One interactive HTML page with two tasks on Lichess data:

- **Regression:** predict a puzzle's rating.
- **Classification:** predict whether White wins a game.

Open `index.html` in a browser. It is one self-contained file and needs no network connection.

## Data

The raw data comes from the Lichess open database, <https://database.lichess.org/>:

- the puzzle database (`lichess_db_puzzle.csv.zst`), for the regression task;
- a monthly file of standard rated games (`lichess_db_standard_rated_YYYY-MM.pgn.zst`), for the classification task.

Put downloads in `data/raw/`. They are too large for GitHub, so `.gitignore` excludes them.

## Folders

| Path | Contents |
|---|---|
| `index.html` | The interactive page |
| `data/raw/` | Lichess downloads (not committed) |
| `data/clean/` | Cleaned samples the page embeds |
| `data/check/` | Outputs used to verify the page's numbers |
| `scripts/prep/` | Scripts that build `data/clean/` from `data/raw/` |
| `scripts/replication.py`, `scripts/replication.R` | Reproduce the page's results |
| `docs/` | Course instructions and reference material |
| `codebook.md` | Variable definitions |
| `proposal.md` | Project proposal |
| `prompt-log.md` | Every prompt given to the AI assistant, verbatim and dated |

## Setup

Python 3: `pip install pandas numpy pyarrow zstandard chess scikit-learn statsmodels matplotlib`

R: `install.packages(c("readr", "dplyr", "jsonlite"))`

The default random seed is 381. Every random step uses it, and the page lets the reader change it.
