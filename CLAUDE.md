# CLAUDE.md

BUAN/ECON 381 project: one interactive HTML page with two chess tasks built on Lichess data.

- **Regression:** predict a puzzle's rating.
- **Classification:** predict whether White wins a game.

## Standing rules

1. `index.html` is one self-contained file: its own CSS and JavaScript, no external libraries, no network requests, data embedded.
2. Every random step uses a seed the reader can see and change. The default seed is 381.
3. Training rows are blue dots; holdout rows are red triangles.
4. Use course notation: C(β), β, λ, "expected in-sample error", "expected out-of-sample error".
5. Select models on cross-validated error. The holdout partition only reports.
6. Standardize with the training partition's mean and sample standard deviation (n − 1).
7. Never rewrite text or numbers I wrote without asking.
8. After each of my prompts, append it verbatim with the date to `prompt-log.md`.

## Layout

- `index.html`: the deliverable page.
- `data/raw/`: Lichess downloads, untouched. The full downloads are gitignored (too large for GitHub).
- `scripts/prep/`: scripts that turn `data/raw/` into `data/clean/`.
- `data/clean/`: the cleaned samples the page embeds.
- `data/check/`: outputs used to verify the page's numbers.
- `scripts/replication.py`, `scripts/replication.R`: reproduce the page's results outside the browser.
- `codebook.md`: variable definitions. `proposal.md`: the project proposal. `prompt-log.md`: every prompt, verbatim, dated.
- `docs/`: course instructions and reference material.

## Environment

- Python 3.14: pandas, numpy, pyarrow, zstandard, chess (python-chess), scikit-learn, statsmodels, matplotlib.
- R 4.6: readr, dplyr, jsonlite.
