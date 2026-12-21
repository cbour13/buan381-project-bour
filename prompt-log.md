# Prompt log

Every prompt, verbatim, with its date.

## 2026-12-21

````text
Context: I'm starting my BUAN/ECON 381 project in this empty folder (chess). I will build one interactive HTML page with two chess tasks using Lichess data: regression predicts a puzzle's rating, and classification predicts whether White wins a game.

Ask: Create this structure: index.html (empty), README.md, codebook.md, prompt-log.md, proposal.md, data/raw/, data/clean/, data/check/, scripts/prep/, scripts/replication.R, scripts/replication.py, and docs/ (move the instructions there). Python 3 and R are installed please install what we'll need most of these should be downloaded: Python pandas, numpy, pyarrow, zstandard, python-chess, scikit-learn, statsmodels, matplotlib; R readr, dplyr, jsonlite. Write CLAUDE.md with the standing rules below. Initialize a git repository here and make a first commit.

Constraints: CLAUDE.md must say:
- index.html is one self-contained file: its own CSS and JavaScript, no external libraries, no network requests, data embedded.
- Every random step uses a seed the reader can see and change. The default seed is [381].
- Training rows are blue dots; holdout rows are red triangles.
- Use course notation: C(β), β, λ, "expected in-sample error", "expected out-of-sample error".
- Select models on cross-validated error. The holdout partition only reports.
- Standardize with the training partition's mean and sample standard deviation (n − 1).
- Never rewrite text or numbers I wrote without asking.
- After each of my prompts, append it verbatim with the date to prompt-log.md.
Add a .gitignore that excludes the full Lichess downloads, which are too large for GitHub.

Verify: Show me the folder tree, the installed versions, and the full text of CLAUDE.md.
````
