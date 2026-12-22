# Audit of index.html: every item

Verdicts after a second reviewer challenged each one. Points at risk are the reviewers' estimates. Several items describe the same problem, so do not add them up.

## Datasets and provenance (10)

**FAIL** (1 at risk; instructions line 736 (60, 88, 118); checklist)
- Requirement: Approved dataset proposal / Submit the dataset proposal. Wait for approval before starting Step 2.
- Evidence: Resolves data-18 (not_checkable) against check-1-proposal (fail). The checklist item is a document in the submitted folder, and there is none. The prompt log shows proposal.md was created in the first prompt and later removed: 'Delete proposal.md and remove any mention of it from README.md and CLAUDE.md. Build on the white_acpl and white_win pair.' The regression dataset also changed from puzzle ratings to centipawn loss, and no approval is recorded. codebook.md still says, in the archived section, 'Modelling is paused until this is raised with the instructor.' Whether the instructor approved the final pair elsewhere cannot be checked.

**PARTIAL** (0.5 at risk; instructions line 102, 108; required in steps)
- Requirement: a stated collection method ... Whatever you use, you must be able to say who collected it, when, and how.
- Evidence: Who (Lichess) and when ('Games played on 1 June 2025, from 00:00 to 13:31 UTC') are stated, and the student's own sampling method is stated in full. How the source data were collected is not: no text says that Lichess's server records each game as it is played, and no text names the engine behind the evaluations or says how a game comes to be analysed. A search of codebook.md, README.md, page-text.md and index.html for 'Stockfish', 'fishnet' and 'collected' finds no statement of this. The regression output is built entirely from those evaluations, and the page only says 'the engine evaluation'.

**PARTIAL** (0.5 at risk; instructions line 726; required in steps)
- Requirement: remove any personal information before you push
- Evidence: The username columns were removed (USERNAMES = ['White', 'Black'] in prep_acpl.py and prep_games.py), and the clean files and the page hold no identifiers. But the committed raw files keep the Site column with every game's public link, for example 'https://lichess.org/[game ID removed]', plus titles, ratings and start times; each link opens a public game page that names both players. data/check/acpl_sample_2025-06_part00000.csv puts that link beside each player's white_acpl, in a project about fair-play review. README.md says the samples are committed 'without the usernames' and does not mention the links. The archived puzzle sample has GameUrl links too. No student name, email or local path was found in the files searched.

**PARTIAL** (0.25 at risk; instructions line 114, 740; required in steps)
- Requirement: Download the raw data and save an untouched copy.
- Evidence: The repository holds two raw samples of 2,000 games (data/raw/acpl_raw_sample.csv, games_raw_sample.csv). They are not strictly untouched: codebook.md says 'untouched except that the usernames (White, Black) are removed'. The untouched 1 GB parquet file is documented by path, size and SHA-256 but is 'not committed (see .gitignore)' and is not in the audited snapshot, so its existence was not confirmed.

**PARTIAL** (0.25 at risk; instructions line 757; rubric)
- Requirement: the codebook is complete
- Evidence: The section on the dropped puzzle task (codebook.md 'Archived: puzzle rating') still ends with the heading 'Key input: open question for the instructor' and the bold line '**Modelling is paused until this is raised with the instructor.**' (codebook.md:237 and :255). The section's introduction says the task was dropped, but nothing records whether the question was raised or answered. .gitignore also still says to re-download from https://database.lichess.org/, while the codebook and README give Hugging Face.

**PARTIAL** (0.25 at risk; instructions line 726; required in steps)
- Requirement: Confirm that your data's license allows you to redistribute it, and remove any personal information before you push.
- Evidence: Resolves data-19 (partial) against repro-new-1 (pass). The license is stated (CC0) and the White and Black username columns are gone. The Site column is still there with each game's address, e.g. 'https://lichess.org/[game ID removed]', which should lead to a public game page naming both players. It is present for all 2,000 games in data/raw/games_raw_sample.csv, data/raw/acpl_raw_sample.csv and two exploration files in data/check/. The page and data/clean/ hold no addresses or names, and no file contains the student's name or a local path.

**PARTIAL** (0.25 at risk; instructions line 116 (757); required in steps)
- Requirement: Record every cleaning step in your codebook as you go: rows dropped and why, variables renamed, missing values handled, categories recoded.
- Evidence: Resolves data-14 (pass) against data-16 (partial). Rows dropped, columns left out and the rapid_classical recode are all recorded. Missing values are not: the only mention is about file format ('missing values are empty'), and nothing says that the clean files have no missing values or how any would be treated. The files do have none.

**PASS** (0 at risk; instructions line 94; required in steps)
- Requirement: Output variable | Numeric and continuous, such as a price, a quantity, or a duration (regression)
- Evidence: white_acpl in data/clean/acpl.csv: 2,000 values, 1,949 distinct, min 5.92, max 308.56, mean 62.03. Page variable table: 'white_acpl Output Numeric centipawns (hundredths of a pawn)'.

**PASS** (0 at risk; instructions line 94; required in steps)
- Requirement: Binary categorical, coded 0/1, such as default / no default (classification)
- Evidence: white_win in data/clean/games.csv takes only 0 (1,029 rows) and 1 (971 rows); it equals (Result == '1-0') in data/raw/games_raw_sample.csv for all 2,000 rows (971 '1-0', 946 '0-1', 83 '1/2-1/2').

**PASS** (0 at risk; instructions line 96; required in steps)
- Requirement: Sample size | At least 300 usable rows | At least 300 usable rows
- Evidence: acpl.csv: 2,000 rows x 7 columns, 0 missing, 0 duplicate rows. games.csv: 2,000 rows x 6 columns, 0 missing, 0 duplicate rows. Browser console: 'data/clean/acpl.csv: 2000 rows, 7 columns', 'data/clean/games.csv: 2000 rows, 6 columns'.

**PASS** (0 at risk; instructions line 98; required in steps)
- Requirement: Inputs | At least 3 candidate inputs, at least 2 of them numeric (both tasks)
- Evidence: Regression: 6 inputs, 5 numeric (white_rating, black_rating, n_moves, base_seconds, increment_seconds) plus time_class. Classification: 5 inputs, 4 numeric (rating_diff, avg_rating, base_seconds, increment_seconds) plus time_class. Caveat: time_class is a deterministic function of base_seconds and increment_seconds (reproduced in 2,000/2,000 rows of each file), which codebook.md and the page's variable table both disclose.

**PASS** (0 at risk; instructions line 100; required in steps)
- Requirement: Signal | At least one input visibly related to the output in a scatter plot (regression)
- Evidence: Figure 1.3 shows a downward cloud of white_acpl against white_rating (r = -0.328). The overlaid band averages fall from 106.58 (lowest band, 18 games) to 41.03 (eighth band, 70 games). The relationship is modest and noisy, and is easiest to see with the band-average line that is on by default.

**PASS** (0 at risk; instructions line 100; required in steps)
- Requirement: The less common class is at least 20% of the rows (classification)
- Evidence: White wins: 971 of 2,000 = 48.55%.

**PASS** (0 at risk; instructions line 102; required in steps)
- Requirement: Provenance | Public source with a URL ... | Same
- Evidence: codebook.md Source table: 'Lichess/standard-chess-games on Hugging Face, https://huggingface.co/datasets/Lichess/standard-chess-games', file 'data/year=2025/month=06/train-00000-of-00065.parquet', SHA-256, download time and licence CC0. Both data cards on the page link the same URL and name 'file 0 of the 65 files for June 2025'.

**PASS** (0 at risk; instructions line 102; required in steps)
- Requirement: a variable dictionary
- Evidence: codebook.md has a Variables table for each clean file giving role, type, units and definition, with the source field for each (for example white_rating = `WhiteElo`, base_seconds = 'the number before "+" in TimeControl'), plus the scoring conventions for white_acpl. It covers all 7 + 6 columns.

**PASS** (0 at risk; instructions line 104; required in steps)
- Requirement: You may take both tasks from one source only if the two outputs are different variables.
- Evidence: Regression output white_acpl comes from the [%eval] annotations; classification output white_win comes from the Result field. The two samples are separate draws from one file and share 4 games, which the Part 5 data card states ('4 games are in both').

**PASS** (0 at risk; instructions line 104; required in steps)
- Requirement: Do not create the binary output by cutting your regression output at a threshold.
- Evidence: white_win = 1 exactly when Result is 1-0. On the 2,000 regression games, the best single cut of white_acpl reproduces the win indicator for only 68.6% of games (r = -0.292).

**PASS** (0 at risk; instructions line 112; required in steps)
- Requirement: Write one sentence per task stating the prediction problem: "Predict output from inputs in order to decision it informs."
- Evidence: Part 0: 'Predict White's average centipawn loss from the two players' ratings, the clock and the length of the game, in order to decide which games deserve a closer look in a fair-play review.' and 'Predict whether White wins from the rating difference, the average rating and the clock, in order to decide which players to pair.' (The codebook's classification question leaves out the decision; the page has it.)

**PASS** (0 at risk; instructions line 116; required in steps)
- Requirement: Record every cleaning step in your codebook as you go: rows dropped and why, variables renamed, missing values handled, categories recoded.
- Evidence: For both tasks codebook.md gives a filter table with games left, dropped and why; the sampling method and seed 381; 'Rows dropped: 0 of 2,000' with the rule that would have dropped a row; columns left out with reasons; renames through each definition; the recode 'rapid 616 + classical 58 = rapid_classical 674' (334 + 17 = 351 for games); how missing values appear in the raw file; and a dated correction for swiss games. The clean files have 0 missing cells.

**PASS** (0 at risk; instructions line 757; rubric)
- Requirement: the codebook is complete (its figures agree with the data)
- Evidence: Every mean, SD, min, quartile, max, r and distinct count in both Sample summary tables reproduces from the CSVs (for example white_acpl 62.03 / 33.52 / 5.92 / 38.35 / 55.87 / 79.28 / 308.56, skew 1.34; rating_diff r = +0.176, 419 distinct; avg_rating 1,444 distinct). Also reproduced: ratings correlation 0.931, all knot positions for K = 1 to 5, 326 checkmates, scored moves = n_moves - 1 in 2,000 games, 54 and 26 swiss games, 207 games with evals, 8 games without rating changes, class shares by time_class 43.9 / 50.7 / 52.7%. Only trivia: 433/2,000 = 21.65% is printed 21.6% while 907/2,000 = 45.35% is printed 45.4%.

**PASS** (0 at risk; instructions line 122, 757; rubric)
- Requirement: no leakage variables remain ("An input that would not be known at the moment of prediction is leakage ... Remove any such variable now and say so in the codebook.")
- Evidence: games.csv has only pre-game inputs (ratings at the start of the game, clock, time class). codebook.md lists WhiteRatingDiff, BlackRatingDiff, Termination, movetext/number of moves, ECO and Opening as left out because 'Known only after the game starts' or 'Decided during the game'. acpl.csv excludes Result, rating changes, Termination and Black's accuracy. n_moves is an outcome of the game, but the regression prediction is explicitly made after the game ('The prediction is made after the game ends, so n_moves is known'), and Part 2 tells the reader so.

**PASS** (0 at risk; instructions line 726; required in steps)
- Requirement: Confirm that your data's license allows you to redistribute it
- Evidence: CC0 is stated in codebook.md for both tasks, in README.md ('Lichess/standard-chess-games (CC0)') and on both data cards ('The Lichess open database of rated games (CC0)').

**PASS** (0 at risk; instructions line 108; required in steps)
- Requirement: Competition and community sites are acceptable when the original source is documented.
- Evidence: The data come through Hugging Face, a community host. Both data cards name the original source ('The Lichess open database of rated games (CC0), through the Hugging Face dataset ...'), and codebook.md:267 says the dataset 'mirrors database.lichess.org'. The page and README do not link database.lichess.org itself.

**PASS** (0 at risk; instructions line 740, 114; checklist)
- Requirement: Raw data, cleaned data, and codebook with every cleaning step (and line 114: Download the raw data and save an untouched copy.)
- Evidence: Resolves data-13 (partial) against data-23 and check-2 (pass). The folder has data/raw/acpl_raw_sample.csv, data/raw/games_raw_sample.csv, both clean files and the codebook. The raw files are 2,000-row samples 'untouched except that the usernames (White, Black) are removed', a change line 726 asks for. The codebook records the full 1,006,421,631-byte download with its SHA-256 and says it is kept locally and not committed; that file is not in the snapshot, so line 114's untouched copy could not be seen.

## Descriptive exploration (15)

**PARTIAL** (0.5 at risk; instructions line 152; required in steps)
- Requirement: Distributions by class. For a selected numeric input, overlaid histograms or side-by-side box plots split by the output class.
- Evidence: The overlaid histograms work for all four numeric inputs, and their bars match the CSV. But the table of class statistics beside them is cut off at every desktop width tested: its box is 270 px wide and its content 318 px, so the 'Any other result' column shows only '-' for the mean -16.09 and '1' for the SD 102.33 at the default settings, with no visible sign that it scrolls sideways. M1's justification in Part 6 sends the reader to Figure 5.3 for 'averages 22.59 for White wins against -16.09 for other results'. On a 390 px phone the table fits.

**PARTIAL** (0.5 at risk; instructions line 126, 758; rubric)
- Requirement: the displays lead the reader toward the model candidates (classification)
- Evidence: The displays do point to rating_diff (r = 0.176, class means 22.59 and -16.09) and to heavy overlap, and the four Part 6 justifications cite Figures 5.1 to 5.4 and the class balance. But no Part 5 display shows how the share of White wins changes with an input, so the reader cannot see whether that relationship is a line or an S-curve, which is what separates the linear probability model from the logit and probit. Part 1 has band averages; Part 5 has no equivalent. Nor does any display show white_win by time_class, although time_class enters all four models (White's win share is 43.9% in bullet, 50.7% in blitz and 52.7% in rapid_classical; those figures are only in codebook.md).

**PASS** (0 at risk; instructions line 130; required in steps)
- Requirement: Data card. Source, date collected, number of rows and columns, and what one row represents.
- Evidence: Part 1 card: Source; Date collected 'Games played on 1 June 2025, from 00:00 to 13:31 UTC. The file was downloaded on 21 December 2026.'; '2,000 rows and 7 columns: the output, white_acpl, and 6 inputs.'; 'One rated game, seen from White's side, that has engine evaluations, at least 20 full moves...'. The Part 5 card has the same rows with '2,000 rows and 6 columns: the output, white_win, and 5 inputs.' Both add Sample and Scope.

**PASS** (0 at risk; instructions line 132; required in steps)
- Requirement: Variable table. Each variable's name, type (numeric or categorical), units, and a one-line definition.
- Evidence: Part 1 lists 7 variables and Part 5 lists 6, each with Role, Type, Units and Definition, for example 'n_moves | Input | Numeric | full moves | Full moves played...', 'time_class | Input | Categorical: bullet, blitz, rapid_classical | none | ...'. white_win is typed 'Binary: 0 or 1'.

**PASS** (0 at risk; instructions line 134; required in steps)
- Requirement: Distribution explorer. A control that selects a variable and draws its distribution: a histogram for numeric variables
- Evidence: The Part 1 dropdown has all 7 variables and the Part 5 dropdown all 6; every numeric option draws a histogram (white_acpl: 16 bins of 20 centipawns). Bar heights match counts from the CSV within pixel rounding (112, 431, 556, 414, 253, 120, 62, 25, 11, 8, 4, 2, 1, 0, 0, 1). In Part 5 the default view leaves out games beyond the 1st to 99th percentiles, but the caption counts them ('The 37 games beyond them are not drawn') and 'Show the full range' brings them back.

**PASS** (0 at risk; instructions line 134; required in steps)
- Requirement: a bar chart for categorical variables
- Evidence: time_class draws separated bars: bullet 433, blitz 893, rapid_classical 674 (Part 1); 742, 907, 351 (Part 5). white_win draws two bars, 971 and 1,029.

**PASS** (0 at risk; instructions line 134; required in steps)
- Requirement: Show the mean, median, standard deviation, minimum, and maximum beside it.
- Evidence: Shown to the left of the chart, for example white_acpl 'Mean 62.03 Median 55.87 Standard deviation 33.52 Minimum 5.92 Maximum 308.56' and rating_diff 'Mean 2.69 Median 0.00 Standard deviation 109.61 Minimum -767 Maximum 890'. For time_class the panel gives counts and shares and says why. For white_win it gives counts, shares and the mean (0.4855) but not the other four statistics, which is sensible for a 0/1 variable.

**PASS** (0 at risk; instructions line 136; required in steps)
- Requirement: Correlation matrix. All numeric variables, including the output, shown as a color-coded grid with the values printed in the cells.
- Evidence: Part 1: 6 x 6 grid including white_acpl, 36 colored cells with 36 printed values (first row 1.00, -0.33, -0.32, -0.15, -0.04, -0.02). Part 5: 5 x 5 grid including white_win (1.00, 0.18, -0.03, 0.05, 0.02). A color key from -1 to +1 is shown, and values stay readable on a phone.

**PASS** (0 at risk; instructions line 142; required in steps)
- Requirement: Input-versus-output scatter. A control that selects the input on the horizontal axis, with the output on the vertical axis.
- Evidence: The dropdown offers all five numeric inputs; each draws 2,000 points with white_acpl (centipawns) on the vertical axis. Discrete inputs are jittered by a visible seed, and the caption states the amount. The band averages have a table underneath.

**PASS** (0 at risk; instructions line 144; required in steps)
- Requirement: An option to color the points by a categorical variable.
- Evidence: Checkbox 'Color points by time_class' gives bullet 433, blitz 893 and rapid_classical 674 points in three colors, with a legend that shows the counts, for every input. time_class is the only categorical variable in the data.

**PASS** (0 at risk; instructions line 146; required in steps)
- Requirement: Key input. State which numeric input has the highest correlation with the output in absolute value, and mark it in the correlation matrix.
- Evidence: 'Key input: white_rating. Of the 5 numeric inputs, it has the largest correlation with white_acpl in absolute value: r = -0.328, against -0.315 for black_rating, the next largest.' The two matching cells are outlined, the name is bold, a legend entry explains the outline, and the variable table carries a KEY INPUT tag. Segments 1 and 2 use this input.

**PASS** (0 at risk; instructions line 150; required in steps)
- Requirement: Class balance. The count and share of each class.
- Evidence: Table: 'White wins 1 971 48.55%', 'Any other result 0 1,029 51.45%', followed by 'Majority-class accuracy: 51.45%.' and the note that a classifier has to beat it.

**PASS** (0 at risk; instructions line 154; required in steps)
- Requirement: Two-input scatter. Two selected numeric inputs on the axes, with points colored by class, so the reader can see whether a boundary could separate them.
- Evidence: Two dropdowns (default rating_diff against avg_rating); each disables the other's current choice. All 12 ordered pairs draw 971 hollow green circles (White wins) and 1,029 filled amber circles (any other result), with a legend.

**PASS** (0 at risk; instructions line 126, 758; rubric)
- Requirement: the displays lead the reader toward the model candidates (regression): "the reader should finish it already suspecting which inputs matter and whether the relationship is linear"
- Evidence: The matrix singles out white_rating and shows 0.93 between the two ratings. The band-average line in Figure 1.3 falls quickly and then slowly (106.6, 89.1, 73.6, 65.1, 58.3, 53.5, 50.2, 41.0, 45.4, 55.5), which motivates curvature, and the introduction points out that the top two bands hold only 14 games. All seven justifications in Part 2 cite Figure 1.1, 1.2 or 1.3.

**PASS** (0 at risk; instructions line 126; required in steps)
- Requirement: Each task opens with a descriptive section that lets the reader see the data before any model appears.
- Evidence: Part 1 'The data and its descriptive features' comes before Part 2 'The models in four segments'; Part 5 has the same title and comes before Part 6 'The four models'. No fitted model is drawn in Part 1 or Part 5 (the ink line in Figure 1.3 joins band averages).

**PASS** (0 at risk; instructions line 158-166; required in steps)
- Requirement: check that your descriptive section lets a reader answer these questions (strongest input and straight line; highly correlated inputs; outliers; majority-class accuracy)
- Evidence: Strongest input: the key-input statement and matrix. Straight line: the band averages. Near-duplicate inputs: 'the two ratings correlate at 0.93 and carry nearly the same information'. Outliers: visible in Figure 1.3 (maximum 308.56), and 'A few very inaccurate games sit far above the rest, and squared errors give them the most weight.' Majority class: 'Always predicting that White does not win is therefore right 51.45% of the time'.

**PASS** (0 at risk; instructions line 138; required in steps)
- Requirement: One control panel on the left, one histogram on the right, and a table of summary statistics underneath that updates with the picture. Your distribution explorer follows the same layout, with a dropdown of your variables in place of the list of distributions.
- Evidence: Part 1's explorer has the Variable dropdown on the left, five statistic tiles under it (Mean 62.03, Median 55.87, Standard deviation 33.52, Minimum 5.92, Maximum 308.56), the histogram on the right and a Restore defaults link. The statistics sit beside the chart, which is what line 134 asks for ('beside it').

## Model candidates (10)

**PARTIAL** (0.25 at risk; instructions line 176; required in steps)
- Requirement: Each candidate is written out in the activity with the output variable named: as an equation where it has one (classification task)
- Evidence: The equations are "p̂ = η", "p̂ = 1 / (1 + e^−η)" and "p̂ = Φ(η)", with η written out below. white_win appears only in the line above the table and later as "where y is white_win". The page never states that p̂ is the predicted probability that white_win = 1; only M4's row defines it ("the share of White wins").

**PARTIAL** (0.25 at risk; instructions line 178; required in steps)
- Requirement: Each candidate needs a one-sentence justification that refers to something the reader saw in Step 2.
- Evidence: M4's justification in Part 6 says 'White wins and other results overlap across the whole of Figure 5.4 with no clear line between them'. Figure 5.4 does not show that at its edges: only 2 of the 24 games with rating_diff below −300 are White wins (8.3%), against 32 of the 39 games above 300 (82.1%). The overlap holds in the middle, where 1,692 of the 2,000 games lie between −100 and 100 (47.6% White wins). All other Part 2 and Part 6 justifications I read match their figures.

**NOT CHECKABLE** (0 at risk; instructions line 236; required in steps)
- Requirement: Your activity must explain, in your own words, what a spline is
- Evidence: prompt-log.md:449-452 shows the student supplying this text and asking to delete the "[DRAFT: put this in your own words]" line. No draft label or placeholder is left in the rendered page.

**PASS** (0 at risk; instructions line 174; required in steps)
- Requirement: All candidates for a task predict the same output from the same cleaned data.
- Evidence: Part 2: "The output, white_acpl, is in centipawns"; Part 6: "The output is white_win: 1 for a White win, 0 for any other result." All seven regression fits use ACPL rows and all four classification fits use GAMES rows of the same partition (index.html:9128-9172, 11002-11103).

**PASS** (0 at risk; instructions line 186, 194-204; required in steps)
- Requirement: Segment 1: "Polynomials of degree 1 to 4, estimated by linear regression | Key input only"; parameters 2, 3, 4, 5
- Evidence: Part 2 table: "Degree 1 white_acpl = β0 + β1z  2" through "Degree 4 white_acpl = β0 + β1z + β2z² + β3z³ + β4z⁴  5". z is defined as standardized white_rating, z = (white_rating − 1593.19) / 422.38. white_rating is the key input (r = −0.328, the largest in absolute value).

**PASS** (0 at risk; instructions line 188, 206, 226-234; required in steps)
- Requirement: Segment 2: natural cubic regression spline: straight line beyond the training extremes, interior knots at evenly spaced quantiles, default 3, least squares, 5 parameters with 3 interior knots
- Evidence: "Natural cubic spline, 3 interior knots  white_acpl = β1 + β2z + β3N3(z) + β4N4(z) + β5N5(z)  5: one per knot, 3 interior and 2 boundary". Basis equations are shown; knots are 435, 1280, 1605.50, 1878.25, 3148.

**PASS** (0 at risk; instructions line 236, 760; rubric)
- Requirement: "with the spline explained correctly"; the activity must explain "what a spline is, what a knot is, and what controls the spline's flexibility"
- Evidence: Part 2, "The spline". What it is: "a curve built from polynomial pieces that meet at points called knots ... cubics whose height, slope and curvature match at every knot". Natural: "continues as a straight line beyond the two boundary knots". Flexibility: "The number of knots sets the flexibility: each one adds a parameter ... With no interior knots the spline is a straight line; with too many it follows noise."

**PASS** (0 at risk; instructions line 190, 208; required in steps)
- Requirement: Segment 3: "one linear regression ... at least three, with no nonlinear transformations ... A categorical input enters as a set of indicator variables ... Write out the equation and state the number of estimated parameters."
- Evidence: "white_acpl = β0 + β1 white_rating + β2 black_rating + β3 n_moves + β4 base_seconds + β5 increment_seconds + β6 bullet + β7 rapid_classical, every input standardized"; "8: the intercept and 7 slopes".

**PASS** (0 at risk; instructions line 192, 210-220; required in steps)
- Requirement: Segment 4: one listed technique on the same inputs as segment 3; "Explain to the reader how your technique turns its inputs into a numeric prediction ... State its tuning setting and fix a default value"
- Evidence: k-nearest neighbors. "For each game it finds the k most similar training games and averages their centipawn loss. Similar means the smallest distance across all the inputs, which are standardized first". "Tuning setting k = 15 ... N/k = 1,400/15 ≈ 93".

**PASS** (0 at risk; instructions line 178; required in steps)
- Requirement: Each candidate needs a one-sentence justification that refers to something the reader saw in Step 2. (regression task)
- Evidence: All seven rows have one sentence citing Figure 1.1, 1.2 or 1.3. The facts hold. Band averages are 106.6, 89.1, 73.6, 65.1, 58.3, 53.5, 50.3, 41.0, 45.5, 55.5, so they drop fast, level off, drop in the eighth band and rise in the top two. The top two bands hold 9 + 5 = 14 games. r = −0.33, −0.32, −0.15 and 0.93 are all correct.

**PASS** (0 at risk; instructions line 178; required in steps)
- Requirement: Each candidate needs a one-sentence justification that refers to something the reader saw in Step 2. (classification task)
- Evidence: All four rows cite Part 5 and the numbers are right (r = 0.176, 22.59, −16.09, 48.55%). Two descriptions do not quite fit the figures. (1) M4: "White wins and other results overlap across the whole of Figure 5.4"; at the extremes they do not: above +400 White won 19 of 22 games (86%), and below −400 White won 0 of 12. (2) M2 and M3 rely on the "tails" of Figures 5.3 and 5.1, but both open on the 1st to 99th percentiles (−350 to 450, 37 games left out), so the long tails show only after ticking "Show the full range".

**PASS** (0 at risk; instructions line 176; required in steps)
- Requirement: Each candidate is written out in the activity with the output variable named: as an equation where it has one, as a decision rule where it does not. (regression task)
- Evidence: All six equations start "white_acpl = ..."; k-NN's rule is "The prediction is the average white_acpl of the k closest training games."

**PASS** (0 at risk; instructions line 249-261, 760; rubric)
- Requirement: "Classification: LPM, logit, probit, and one multi-class technique on the same inputs"; "M1, M2, and M3 share one signal"
- Evidence: "η = β0 + β1 rating_diff + β2 avg_rating + β3 base_seconds + β4 increment_seconds + β5 bullet + β6 rapid_classical ... is the signal that M1, M2 and M3 share"; M4 uses "the six standardized inputs of η". One M4 technique only.

**PASS** (0 at risk; instructions line 261-263; required in steps)
- Requirement: Convert each predicted probability to a predicted class with the 50% threshold by default. ... State its tuning setting ... and fix a default value for Step 4.
- Evidence: Every row: "Predict a White win when p̂ ≥ 0.5, any other result below it." M4: "Tuning setting k = 25 ... N/k = 1,400/25 = 56."

**PASS** (0 at risk; instructions line 267; required in steps)
- Requirement: Show the reader how many of its predictions fall outside that range before applying the threshold.
- Evidence: Part 6, "M1 over the 0/1 data": "Fitted values below 0: 2 of 1,400 training games", "Fitted values above 1: 4", lowest −0.050, highest 1.229, with the outside regions shaded and the six games drawn as diamonds.

**PASS** (0 at risk; instructions line 274; required in steps)
- Requirement: Decide deliberately whether each coded variable enters as numeric or as a set of categories, and tell the reader which you chose and why.
- Evidence: Part 6 "Note on coded variables": time class enters "as two 0/1 indicators" because "numbering them 1, 2 and 3 would assume that the steps between them are equal"; the clock "stay[s] numeric"; "53 different clock settings would need 52 indicators, 42 of them resting on fewer than 10 games". Part 2 gives the indicators and baseline but not the reason.

**PASS** (0 at risk; instructions line 278; checklist)
- Requirement: the activity should display a table for each task listing the candidates, their equations or decision rules, and their parameter counts or tuning settings
- Evidence: Tables in Parts 2 and 6 have columns "Model | Equation or decision rule | Parameters or tuning setting | Why it is a candidate", with 7 and 4 rows.

**PASS** (0 at risk; instructions line 206; required in steps)
- Requirement: This comparison is bivariate only; do not use a spline in the multivariate segments.
- Evidence: The Part 2 spline row is white_acpl = β1 + β2z + β3N3(z) + β4N4(z) + β5N5(z), with z = standardized white_rating only. Segment 3's equation is linear in seven inputs and segment 4 is k-nearest neighbors on those same inputs; neither has a spline term.

**PASS** (0 at risk; instructions line 220, 265; required in steps)
- Requirement: Your choice of M4 must be estimated live in the browser and matched by your replication scripts. ... any technique that uses random numbers must run from the page's seed. (Line 220 asks the same of segment 4.)
- Evidence: Changing the Part 7 seed to 392 recomputed M4: cross-validated accuracy went from 52.00% to 54.79%. k-nearest neighbors uses no random numbers beyond the partition and folds; ties go 'to the game that comes first in the data'. The scripts match both k-nearest-neighbor models: part3.benchmark, part7.benchmark, part4.tuning and part8.tuning all end in 'agrees'.

**PASS** (0 at risk; instructions line 178; required in steps)
- Requirement: Each candidate needs a one-sentence justification that refers to something the reader saw in Step 2.
- Evidence: Resolves explore-17 (partial) against cand-8 and cand-9 (pass). All 11 'Why it is a candidate' cells are one sentence and cite a Part 1 or Part 5 display. The facts hold: the ten band averages of white_acpl are 106.6, 89.1, 73.6, 65.1, 58.3, 53.5, 50.2, 41.0, 45.4, 55.5, so they do 'level off, drop again in the eighth band and rise in the top two', and the top two bands hold 9 + 5 = 14 games. One weak spot: M2 and M3 point to the tails of Figures 5.3 and 5.1, which by default leave out the 37 games beyond −350 to 450.

## Partitioning, cross-validation, and benchmarking (25)

**PARTIAL** (1 at risk; instructions line 390, 762; rubric)
- Requirement: selection made on cross-validated error, holdout used only to report
- Evidence: Part 4 callout (index.html:1505) gives holdout error as a reason for choosing between models: 'I would not switch to it. Its lead over the tuned linear model is only about 0.02 centipawns, its error is the lowest of 101 settings tried on the same folds and so leans optimistic, and it still has the highest holdout error of the four (30.61).' This contradicts Part 3: 'Only this cross-validated error selects the model' and 'Holdout rows stay out of every choice'. The automated selection in Parts 3, 4, 7 and 8 does use cross-validated values only.

**PARTIAL** (1 at risk; instructions line 380; required in steps)
- Requirement: Checkboxes to overlay ... each model's decision boundary on two chosen inputs (classification)
- Evidence: There is no checkbox for any model's boundary. The only checkboxes in "Predicted regions" are "Training rows" and "Holdout rows". Figure 7.3 shows the four boundaries in four separate maps that are always on, so they are never overlaid, and the axes are fixed at rating_diff and avg_rating.

**PARTIAL** (1 at risk; instructions line 390, 762; rubric)
- Requirement: "holdout used only to report"; "The holdout partition is only an honest estimate if it played no part in choosing the model." (in the written reasoning)
- Evidence: Parts 3 and 7 reason from cross-validation only, but later text uses the holdout to choose. Part 4 (index.html:1505), rejecting tuned k-NN, which has the lowest cross-validated error: "I would not switch to it ... and it still has the highest holdout error of the four (30.61)." Part 9 (2120): "use the logit without a penalty ... no tuned version was dependably better", where the tuned lasso logit has the higher cross-validated accuracy (56.36% against 55.57%) and Part 8 (2017, 2021) holds against it that it "does worse on the holdout" and that the holdout games "show no dependable gain". This contradicts Part 3's own table: holdout rows "stay out of every choice".

**PARTIAL** (0.5 at risk; instructions line 292, 298; required in steps)
- Requirement: In segment 1 the candidates are the four polynomial degrees, and cross-validation selects the optimal degree.
- Evidence: The table carries two labels: "Degree 2 OPTIMAL DEGREE" (32.22) and "Degree 1 SELECTED" (32.34). Degree 1 is within 1% of degree 2, so the page's own near-tie rule would also make degree 1 the optimal polynomial. The page uses the strict minimum for the degree and the 1% rule for the overall choice, and never says why the two rules differ. Figure 3.2 therefore leaves out the selected model.

**PARTIAL** (0.25 at risk; instructions line 288; required in steps)
- Requirement: computing the error on that fold. Average the K errors to get the candidate's cross-validated error.
- Evidence: The regression table uses "The square root of the mean of the K fold MSEs", not the average of the K fold RMSEs, although RMSE is the stated metric. The literal average gives 32.263, 32.144, 32.178, 32.172, 32.200, 32.020, 32.612, about 0.07 lower. The ranking of the seven models is the same. Classification accuracy is the plain mean of the K fold accuracies.

**PARTIAL** (0 at risk; instructions line 579; recommended prompt)
- Requirement: On a scatter of two inputs I choose, shade each model's predicted regions blue and red.
- Evidence: Figure 7.3 shades each model's regions green (White win) and amber (any other result), not blue and red, over the fixed inputs rating_diff and avg_rating. Blue and red are kept for training and holdout rows on the same maps.

**PASS** (0 at risk; instructions line 286; required in steps)
- Requirement: Set a seed and split the rows at random into a training partition (70%) and a holdout partition (30%). Confirm the two row counts sum to the total.
- Evidence: Both partition panels: "Training: 1,400 rows (70%) + holdout: 600 rows = 2,000 · K = 5 folds of 280 rows", seed 381.

**PASS** (0 at risk; instructions line 288; required in steps)
- Requirement: Split the training partition into K folds, with K = 5 as the default. For each candidate, estimate the model K times, each time leaving one fold out
- Evidence: Recomputed from the page's own folds. Regression CV RMSE: degree 1 32.342341, degree 2 32.216786, degree 3 32.250451, degree 4 32.243345, spline 32.270248, linear 32.096720, k-NN 32.673492. Classification CV accuracy: 0.550714, 0.555714, 0.554286, 0.520000. CV AUC: 0.576472, 0.579089, 0.578718, 0.537446. All equal the page's values.

**PASS** (0 at risk; instructions line 290; required in steps)
- Requirement: Estimate each candidate on the full training partition and compute its expected in-sample error.
- Evidence: In-sample column: 32.30, 32.09, 32.08, 32.05, 32.07, 31.84, 30.60 (regression); 57.36%, 57.43%, 57.43%, 59.50% (classification).

**PASS** (0 at risk; instructions line 292; required in steps)
- Requirement: Choose the candidate with the lowest cross-validated error. If two candidates are nearly tied, prefer the simpler one and say so.
- Evidence: Rule shown under the table: "Lowest cross-validated error, preferring the candidate with fewer parameters when it is within 1%." Result: "Selected: Degree 1, because its cross-validated RMSE, 32.34, is within 1% of the lowest, 32.10 for Multivariate linear, and it has fewer parameters (2 against 8)." Classification: "Selected: M2 · Logit, because it has the highest cross-validated accuracy of the four, 55.57%."

**PASS** (0 at risk; instructions line 294; required in steps)
- Requirement: Compute each candidate's error on the holdout partition. Report the selected candidate's holdout error as your estimate of expected out-of-sample error.
- Evidence: "Its holdout RMSE, 30.14 centipawns, estimates its expected out-of-sample error." and "Its holdout accuracy, 56.83%, estimates its expected out-of-sample accuracy: an expected out-of-sample error of 43.17% of games misclassified."

**PASS** (0 at risk; instructions line 296; required in steps)
- Requirement: Stress-test. Change the seed several times. Note whether the ranking of the candidates changes.
- Evidence: Part 3: "Over the 20 seeds from 381 to 400, k-nearest neighbors was always last and degree 1 was selected 18 times, while the order in the middle kept changing." Part 7: "over seeds 381 to 400, each of the four was selected at least once."

**PASS** (0 at risk; instructions line 298; required in steps)
- Requirement: apply the procedure to all four segments on one partition and one set of folds
- Evidence: "One seed, one partition and one set of folds for Parts 3 and 4." One foldSplit call serves all seven candidates (index.html:9150-9153).

**PASS** (0 at risk; instructions line 298; required in steps)
- Requirement: compare across segments: the optimal polynomial against the spline, the linear multivariate model against the optimal polynomial, and your segment 4 model against the linear multivariate model. State which model you would use and why.
- Evidence: Part 3 has a bullet for each: 32.22 against 32.27; 32.10 against the best polynomial; 32.67 against linear, with bias and variance reasons. "The model I would use is degree 1. Its cross-validated error (32.34) is within 1% of the lowest, and it needs only two parameters."

**PASS** (0 at risk; instructions line 304, 308, 762; rubric)
- Requirement: "regression error metric chosen and justified"; "Before showing any results, state which metric benchmarks your regression models and why."
- Evidence: First paragraph of Part 3, above every result: "The error metric is root mean squared error (RMSE): it is in centipawns, the same unit as the output, and squaring penalizes large misses most, which suits a review that looks for unusual games."

**PASS** (0 at risk; instructions line 306, 316, 352; required in steps)
- Requirement: Report both measures for all four models as cross-validated values and on the holdout partition; "The classification table reports both accuracy and AUC in-sample, cross-validated, and on the holdout partition."
- Evidence: Part 7 table: M2 57.43% / 55.57% / 56.83% accuracy and 0.597 / 0.579 / 0.587 AUC, with the same six values for M1, M3 and M4.

**PASS** (0 at risk; instructions line 316; required in steps)
- Requirement: state whether AUC ranks the models the same way. If the two disagree, explain why: accuracy judges one threshold and AUC judges all of them.
- Evidence: Default: "AUC ranks the models the same way ... M2 > M3 > M1 > M4." Seed 384: "AUC ranks the models differently. By cross-validated accuracy: M1 > M3 > M2 > M4. By cross-validated AUC: M2 > M3 > M1 > M4 ... Accuracy counts only which side of 0.5 each p̂ falls on; AUC scores the whole ranking of the games."

**PASS** (0 at risk; instructions line 334-350; required in steps)
- Requirement: Each task must display this table, updating live as the reader changes the seed, the split, or K
- Evidence: Columns: Candidate, Parameters, Expected in-sample error, Cross-validated error, Holdout error, with all seven rows. At seed 7 degree 1 becomes 32.75 / 32.82 / 29.02 and M1 becomes 55.79% / 54.57% / 58.33%. Tables also changed at share 50% and 90% and at K = 10 and K = n.

**PASS** (0 at risk; instructions line 352; required in steps)
- Requirement: Highlight the selected candidate. ... In the Parameters column, list M4's tuning setting.
- Evidence: The selected row is shaded, bold, marked by a left bar and tagged "SELECTED" in both tables; M4's Parameters cell is "k = 25 (N/k = 56)".

**PASS** (0 at risk; instructions line 352, 762; rubric)
- Requirement: "error-versus-complexity plot"; "plot the three error columns against polynomial degree"
- Evidence: Figure 3.1 plots in-sample, cross-validated and holdout RMSE against degrees 1-4 with a dashed line at degree 2. In-sample falls 32.30, 32.09, 32.08, 32.05; cross-validated turns up after degree 2 (32.34, 32.22, 32.25, 32.24).

**PASS** (0 at risk; instructions line 352; required in steps)
- Requirement: show the optimal polynomial, the spline, and the two multivariate models side by side as grouped bars ... show their three errors as grouped bars by model
- Evidence: Figure 3.2 has three bars each for Degree 2 (optimal polynomial), Spline, Multivariate linear and Multivariate k-nearest neighbors. Figure 7.1 has three accuracy bars for each of M1-M4.

**PASS** (0 at risk; instructions line 322; required in steps)
- Requirement: Confusion matrix ... with the true negatives, false positives, false negatives, and true positives labeled and the row and column totals shown. Print accuracy, sensitivity, and specificity beside it, and let the reader switch among the four models.
- Evidence: M2 at 0.50: TN 190, FP 117, FN 142, TP 151; totals 307, 293, 332, 268, 600; accuracy 56.83%, sensitivity 51.54%, specificity 61.89%, each with its arithmetic. The M1-M4 selector changes the matrix (M4: 195, 112, 150, 143).

**PASS** (0 at risk; instructions line 316, 324; required in steps)
- Requirement: One plot with the holdout ROC curves of all four models overlaid, the diagonal line of a random ranking for reference, each model's AUC in the legend, and a marker on each curve at the 50% threshold.
- Evidence: Figure 7.2: four curves, dashed diagonal "Random ranking, AUC 0.5", legend "M1 ... AUC 0.587" to "M4 ... AUC 0.580", and four markers. At the default threshold M3's marker lies exactly under M2's larger one because their matrices are identical.

**PASS** (0 at risk; instructions line 326; required in steps)
- Requirement: Threshold slider. Moving it updates the confusion matrix and moves the markers along the curves
- Evidence: At 0.60 the M2 matrix becomes TN 298, FP 9, FN 260, TP 33 (accuracy 55.17%), all four markers move, and Figure 7.3's caption changes to "at the threshold 0.60". The benchmark table stays at 0.5, as the hint says.

**PASS** (0 at risk; instructions line 360, 762; rubric)
- Requirement: Scatter plots. The output against the key input, with training rows as blue dots and holdout rows as red triangles, each polynomial's fitted curve, and the spline's fitted curve with its knots marked.
- Evidence: Figure 3.3 shows 1,400 blue dots, 600 red triangles, four polynomial curves, the spline and five dashed knot lines at 435, 1280, 1605.50, 1878.25 and 3148.

**PASS** (0 at risk; instructions line 362, 762; rubric)
- Requirement: For the degree-1 model ... draw the level curves of the cost, mark the least-squares solution, and draw the path a gradient descent search takes from a starting guess the reader can set, with a control for the learning rate η.
- Evidence: Figure 3.4, default: "Converged after 53 steps at (β0, β1) = (62.2631, −10.4010) ... from the least-squares solution (62.2636, −10.4011)". Start (120, 30) converges after 54 steps; η = 1.1 reports "Diverged: after 1 step". Clicking the map also sets the start, according to the panel's hint.

**PASS** (0 at risk; instructions line 362; required in steps)
- Requirement: For the optimal polynomial ... draw the same map over two coefficients you choose, hold the others at their estimates, and tell the reader which two you chose.
- Evidence: "The optimal polynomial, degree 2: β1 and β2, with β0 = 59.5079 held fixed"; converged after 45 steps. At η = 0.40 it diverges and explains the 0.36 limit. When degree 1 is optimal (seed 57), a note says there is no second map.

**PASS** (0 at risk; instructions line 364; required in steps)
- Requirement: On the same map, draw the region the penalty confines the coefficients to at the current λ: a circle for ridge and a diamond for lasso. Mark the regularized solution ... As the reader raises λ, the region shrinks
- Evidence: Part 4 Figure 4.3. Ridge circle at λ = 0.0316 with solution (−10.3235, 2.6919), at λ = 7.94 (−1.1665, 0.4106); lasso diamond at λ = 0.794 with (−10.2359, 2.5104). The touching level curve and the path to the origin are drawn. The region is drawn only for the optimal polynomial, not on the degree-1 map; with degree 1 optimal (seed 57) a note replaces it.

**PASS** (0 at risk; instructions line 366; required in steps)
- Requirement: Standardize the input before drawing the map.
- Evidence: Figure 3.4 caption: "the slope β1 on the standardized input z ... the level curves are nearly circles".

**PASS** (0 at risk; instructions line 372; required in steps)
- Requirement: A seed field and a re-partition button. The lock-seed checkbox starts unchecked.
- Evidence: In both tasks: Lock seed is unchecked on load, seed 7 changes the table, "Re-partition data" moves 7 to 8, and Lock seed disables the seed field and the button.

**PASS** (0 at risk; instructions line 374; required in steps)
- Requirement: A control for the training share, from 50% to 90%.
- Evidence: Slider min 50, max 90, step 5. At 50%: "Training: 1,000 rows (50%) + holdout: 1,000 rows = 2,000"; at 90%: "1,800 rows (90%) + holdout: 200 rows".

**PASS** (0 at risk; instructions line 376; required in steps)
- Requirement: A control for K, including K = n for leave-one-out when the data are small enough to compute it quickly.
- Evidence: K options: 3-10 and "n (leave one out)". K = n: "1,400 folds of one row (leave one out)", with degree 1 CV 32.35 and M2 CV accuracy 56.29%.

**PASS** (0 at risk; instructions line 378; required in steps)
- Requirement: A plot of the partition: blue dots for training rows, red triangles for holdout rows.
- Evidence: Regression: Figure 3.3. Classification: each map in Figure 7.3 draws "Training rows are blue dots and holdout rows red triangles; hollow marks a White win" over rating_diff and avg_rating. In Part 7 this plot is the last panel, far below the seed control.

**PASS** (0 at risk; instructions line 380; required in steps)
- Requirement: Checkboxes to overlay each polynomial's fitted curve and the spline's fitted curve (regression)
- Evidence: Checkboxes Degree 1, Degree 2, Degree 3, Degree 4 and Spline, all ticked by default. Unticking each removes exactly its curve; unticking Spline also removes the knot lines.

**PASS** (0 at risk; instructions line 382; required in steps)
- Requirement: For the two multivariate regression models, a plot of predicted against actual values with training and holdout rows marked.
- Evidence: Figures 3.6 and 3.7: blue training dots, red holdout triangles and a dashed "Predicted = actual" line, for the linear model and k-NN.

**PASS** (0 at risk; instructions line 384; required in steps)
- Requirement: a control for the spline's number of interior knots, from 1 to 5, with the knot positions marked on the scatter plot
- Evidence: Slider min 1, max 5. Knot lines drawn: 3, 4, 5, 6, 7 (interior plus 2 boundary). Positions are in the caption, for example 5 knots at 1155.17, 1402.33, 1605.50, 1788.33 and 1997. The Spline row and Part 2's equation update too.

**PASS** (0 at risk; instructions line 386; required in steps)
- Requirement: A “Restore defaults” link on every panel.
- Evidence: All 15 panels that have controls have "Restore defaults". The 15 panels without it (for example the benchmark tables, predicted against actual, and the candidate tables) have no controls to restore.

**PASS** (0 at risk; instructions line 390, 762; rubric)
- Requirement: "selection made on cross-validated error, holdout used only to report" (in the code)
- Evidence: index.html:9164-9170 and 11091-11101: best, near and selected are computed from cv / cvAcc only, followed by "Selection is fixed; only now are the holdout rows predicted." Over seeds 381-400 the selected regression model was never the one with the lowest holdout error.

**PASS** (0 at risk; instructions line 298; required in steps)
- Requirement: State which model you would use and why.
- Evidence: The final recommendation keeps degree 1 because "It is within 1% of the lowest cross-validated error in Part 3". Against the tuned models the same rule no longer picks it: the lowest cross-validated RMSE becomes 32.013 (k-NN, k = 95), 1% above that is 32.334, and degree 1 is 32.342. Degree 2 (32.217) would be inside the limit. For classification, 55.57% is 0.986 of the tuned lasso logit's 56.36%, also outside 1%. The page does not tell the reader.

**PASS** (0 at risk; instructions line 308; required in steps)
- Requirement: Use that one metric for every regression model in all four segments, in-sample and out-of-sample, so the numbers are comparable.
- Evidence: Part 3 table subtitle 'RMSE in centipawns. Seed 381, training share 70% (1,400 games), K = 5' covers all seven rows and all three error columns. Figures 3.1, 3.2, 3.6 and 3.7 use RMSE, and so do Part 4's charts and 'Holdout RMSE in centipawns, before tuning ... and after'. Mean squared error appears only as the cost C(β) in the search maps and the penalized cost, and is labeled as such.

**PASS** (0 at risk; instructions line 316; required in steps)
- Requirement: Select the model with the highest cross-validated accuracy, then state whether AUC ranks the models the same way.
- Evidence: Default settings: 'Selected: M2 · Logit, because it has the highest cross-validated accuracy of the four, 55.57%.' At other seeds the page's 1% tie rule can override this: at seed 392 it shows 'Selected: M2 · Logit, because its cross-validated accuracy, 54.64%, is within 1% of the highest, 54.79% for M4, and it has fewer parameters (7 against 56).' Line 292 allows that ('If two candidates are nearly tied, prefer the simpler one and say so') and the page says so.

**PASS** (0 at risk; instructions line 312, 314; required in steps)
- Requirement: The share of rows classified correctly when a predicted probability of 50% or more is called a 1. Read it from each model's confusion matrix. ... For M4, trace the curve from its predicted probability or score.
- Evidence: Every model row says 'Predict a White win when p̂ ≥ 0.5, any other result below it.' The confusion panel prints '(TN + TP) / 600 = (190 + 151) / 600', which is 56.83%, the logit's holdout accuracy in the benchmark table. Figure 7.2: 'M4's p̂ takes only 26 values, the shares 0/25 to 25/25, so its curve moves in fewer, longer steps.'

## Tuning and regularization (15)

**FAIL** (0.75 at risk; instructions line 474 (with 414, 450); required in steps)
- Requirement: Regression | Multivariate k-nearest neighbors slider: "A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live."
- Evidence: In Part 4, selecting 'Multivariate k-nearest neighbors' leaves no slider at all: the list of visible range inputs in #p4-tune is []. The controls are only the four model radio buttons (screenshot work/tune_p4_knn.png). The HTML has a p8-k slider (index.html:2054) but no p4 equivalent. No control for the regression k exists anywhere on the page: the only range inputs are training share, p3-knots, p3-eta, p4-lambda, p7-threshold, p8-lambda and p8-k. The reader sees a static error curve for k = 1..201 with hover values, and the text 'Tuned: k = 95'. Nothing moves.

**PARTIAL** (1 at risk; instructions line 474; required in steps)
- Requirement: A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live.
- Evidence: In Part 4, choosing Spline or Multivariate k-nearest neighbors leaves only the four model buttons: no slider for the knots or for k. No control anywhere on the page sets the regression k. With the λ slider at 7.94, Part 4 adds a gray line to Figure 4.1 and updates the coefficient table and the map, but it prints no error for that λ and draws no fitted curve. Part 8 does both parts of this: it has a k slider and a table of in-sample, cross-validated and holdout values at the slider's setting. The Part 4 opening tells the reader to 'Choose a model and a penalty, then drag λ', which is impossible for two of its four models.

**PARTIAL** (0.5 at risk; instructions line 474; required in steps)
- Requirement: Classification | M1, M2, M3 slider: "A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live."
- Evidence: The λ slider exists and the errors do update live. For the logit with lasso the table reads 'At λ = 0.0126, the tuned value: Accuracy 57.07% / 56.36% / 55.67%, AUC 0.5965 / 0.5809 / 0.5859'; at λ = 7.94 it reads 51.57% / 48.43% / 51.17%. No fitted curve, prediction or decision boundary moves. Moving the slider changed only p8-err-chart (the gray marker line), p8-coef-chart (the marker line), p8-at-table and p8-coef-table. The boundary maps p7-map-lpm/logit/probit and the curves in p6-lpm-chart and p6-curves-chart did not change.

**PARTIAL** (0.5 at risk; instructions line 474; required in steps)
- Requirement: Regression | Linear multivariate slider: "A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live."
- Evidence: The λ slider exists. Moving it changes only the coefficient table (for example white_rating from -5.0874 at λ = 0.794 to -3.7091 at λ = 7.94) and the gray marker line on Figures 4.1 and 4.2. No error value for the slider's λ is printed: Part 4 has no equivalent of Part 8's 'At λ = ...' table, so errors are read only by hovering over the curve. The predicted-versus-actual plot (p3-pva-linear) does not change.

**PARTIAL** (0.5 at risk; instructions line 764, 390 (also 292, 497); rubric)
- Requirement: "results reported honestly whether or not they helped"; also "Select on cross-validated error; use the holdout to report."
- Evidence: The results themselves are reported honestly (see tuning-26), but the page's text uses the holdout as a reason when choosing. Part 4 callout: 'I would not switch to it. ... and it still has the highest holdout error of the four (30.61).' Part 9: 'use the logit without a penalty. It was selected in Part 7 ... and no tuned version was dependably better.' On cross-validation the lasso logit is better: 56.36% against 55.57%, a ratio of 0.986, outside the page's own 1% tolerance, so the evidence against it is the holdout ('gets 7 fewer of the 600 holdout games right', Part 8). Similarly, the recommended straight line has cross-validated RMSE 32.342 against the tuned lowest 32.013, a ratio of 1.0103. It is within 1% only of Part 3's untuned lowest (32.097), and Part 9 does not say so beyond 'in Part 3'. Part 4 also gives non-holdout reasons: a lead of about 0.02 centipawns, and the lowest of 101 settings.

**PARTIAL** (0.5 at risk; instructions line 470, 80; required in steps)
- Requirement: Coefficient paths. For each penalized model, each coefficient plotted against λ, so the reader sees ridge shrink coefficients toward zero and lasso set some exactly to zero.
- Evidence: The paths are drawn correctly, but the Figure 4.2 caption says 'Ridge shrinks every coefficient smoothly toward 0 and sets none of them exactly to 0' for the multivariate linear model (string at index.html:9982). The table below it shows rapid_classical at 0.0556 for λ = 0 and −0.1616 at the tuned λ = 0.2. On the grid it crosses zero near λ = 0.03 and reaches −0.2655 at λ = 0.794 before shrinking. increment_seconds changes sign near λ = 1. Part 8 has the same caption (index.html:11813), where base_seconds changes sign for M1, M2 and M3. The Part 4 opening also says ridge 'shrinks every coefficient smoothly'.

**PARTIAL** (0.5 at risk; instructions line 470; required in steps)
- Requirement: Coefficient paths. For each penalized model, each coefficient plotted against λ, so the reader sees ridge shrink coefficients toward zero and lasso set some exactly to zero.
- Evidence: Resolves tuning-24 (pass) against teach-new-1 (partial). The display is present and correct; the sentence describing it is not. The caption of Figure 4.2 says 'Ridge shrinks every coefficient smoothly toward 0', and Part 4's introduction says the same. In the multivariate linear model the rapid_classical coefficient starts at 0.056 and grows in size to −0.266 at λ = 0.79 before shrinking, and increment_seconds changes sign. In Part 8, base_seconds changes sign under ridge in M1, M2 and M3. Ridge shrinks the coefficients as a group, not each one steadily.

**PARTIAL** (0.25 at risk; instructions line 474 (with 410); required in steps)
- Requirement: Regression | Spline slider: "A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live."
- Evidence: In Part 4, selecting 'Spline' shows no slider (visible range inputs: []) and no fitted curve, only the static error-against-knots chart (screenshot work/tune_p4_spline.png). Mitigation: Part 3 has an 'Interior knots' slider (p3-knots, 1 to 5) that sets the benchmark's spline. Moving it to 1 changed the Part 3 spline row from 32.07 / 32.27 / 30.22 to 32.10 / 32.23 / 30.23. It is not in the tuning panel, Part 4 does not point the reader to it, and it cannot reach the grid's 0-knot setting.

**PARTIAL** (0.25 at risk; instructions line 474; required in steps)
- Requirement: Regression | Optimal polynomial slider: "A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live."
- Evidence: The λ slider moves the constraint region, the regularized solution on the map, the coefficient table and the marker lines. It does not move the fitted curve: Part 3's scatter (p3-fits-chart) did not change and Part 4 has no scatter. The only error that updates is the training MSE in the map's result line ('C(β) = 1125.45, against 1029.86 at least squares' at λ = 7.94). The in-sample RMSE and cross-validated error at the slider's λ are not printed.

**PARTIAL** (0.25 at risk; instructions line 474; required in steps)
- Requirement: Classification | M4 slider: "A slider for λ or the tuning setting that moves the fitted curve, the predictions, or the decision boundary and updates the errors live."
- Evidence: A 'Neighbors k' slider (1 to 75, odd) exists and the errors update live: at k = 69, 'Accuracy 57.57% / 55.00% / 56.33%, AUC 0.6046 / 0.5435 / 0.5864'; at k = 7, 67.36% / 51.43% / 54.83%, AUC 0.7281 / 0.5195 / 0.5740. No decision boundary or prediction moves: only p8-err-chart and p8-at-table changed, and the Part 7 map p7-map-knn did not.

**PARTIAL** (0.25 at risk; instructions line 402 (with 408, 492); required in steps)
- Requirement: "For every model you benchmarked in Step 4, in both tasks, try to lower its expected out-of-sample error by model tuning or regularization, wherever the model allows it. Not every model has something to adjust. When one does not, say so in the activity and explain why."
- Evidence: Degree 1 is the model Part 3 marks 'SELECTED' and Part 9 recommends ('use the straight line in White's rating'), but at the default settings it does not appear in Part 4. The summary table and the before/after ranking list only 'Optimal polynomial (degree 2)', the spline, the linear model and k-nearest neighbors. Part 4's text never mentions degree 1 or says why it is left out. The page can regularize it: at seed 57, where degree 1 is optimal, Part 4 shows 'Optimal polynomial (degree 1)' with tuned ridge λ = 0.00501 and holdout 33.10 to 33.10.

**PARTIAL** (0.1 at risk; instructions line 552, 470; recommended prompt)
- Requirement: "Readable on a laptop and a phone." applied to the display "each coefficient plotted against λ, so the reader sees ridge shrink coefficients toward zero and lasso set some exactly to zero"
- Evidence: At 390 px wide, Figure 8.2 (M1, lasso) shows only two readable paths, rating_diff and the end of bullet. The boxes naming rapid_classical, increment_seconds, avg_rating and base_seconds stack over the left half of the plot and hide where those four paths reach 0. The coefficient table below still gives the values.

**PASS** (0 at risk; instructions line 472, 364; required in steps)
- Requirement: Constraint region, degree-1 model: "The constraint region on the parameter space map for the bivariate regression models, as described in Step 4" / "On the same map, draw the region the penalty confines the coefficients to at the current λ"
- Evidence: The region is drawn for one bivariate model only, the optimal polynomial over (β1, β2). The degree-1 map over (β0, β1) (Figure 3.4) never gets a region, and Part 4 does not regularize degree 1 or say why. The spline has no map or region either; that is reasonable, because it is tuned by knots and not by a penalty. The Part 4 map is also a separate drawing from Step 4's map: its caption says 'these curves differ from Figure 3.5' because β0 is re-optimized at each point. In code, when degree 1 is the optimal degree the map is replaced by a note (index.html, renderMap), so no region would appear at all; I did not meet such a seed (tried 381, 1, 2, 3, 4, 5, 382).

**PASS** (0 at risk; instructions line 408; required in steps)
- Requirement: "Regression | Optimal polynomial | The degree was already tuned in Step 4. Apply a ridge and a lasso penalty to its coefficients."
- Evidence: Part 4 offers 'Optimal polynomial (degree 2)' with Ridge and Lasso. Tuned: ridge λ = 0.0316 (holdout 30.22 to 30.24), lasso λ = 0 (30.22, unchanged). Disclosed detail: z is standardized but its powers are not ('The penalty acts on the powers of z without standardizing each power again').

**PASS** (0 at risk; instructions line 410, 446; required in steps)
- Requirement: "Regression | Spline | Tune the number of interior knots."
- Evidence: Grid 0 to 5 knots; 'Tuned: 1 interior knot, the lowest cross-validated error, 32.23 centipawns, against 32.27 with Part 3's 3 interior knots.' Holdout 30.22 to 30.23, 'No, 0.009 higher'.

**PASS** (0 at risk; instructions line 412; required in steps)
- Requirement: "Regression | Linear multivariate | Ridge and lasso penalties. Lasso can also remove inputs."
- Evidence: Ridge tuned λ = 0.2 (holdout 30.13 to 30.17); lasso tuned λ = 0.794 (30.13 to 30.10). At the lasso's tuned λ the table shows 'increment_seconds 0 (dropped)' and 'rapid_classical 0 (dropped)', as the intro says.

**PASS** (0 at risk; instructions line 414, 450; required in steps)
- Requirement: "Regression | Model of your choice (segment 4) | Its own complexity control" ; k-nearest neighbors: "Number of neighbors | More neighbors"
- Evidence: k tuned over the odd numbers 1 to 201: 'Tuned: k = 95, the lowest cross-validated error, 32.01 centipawns, against 32.67 with Part 3's k = 15.' Holdout 30.86 to 30.61. The caption says a larger k gives a smoother fit.

**PASS** (0 at risk; instructions line 416; required in steps)
- Requirement: "Classification | Linear probability model | Ridge and lasso penalties."
- Evidence: Ridge tuned λ = 0.0398 (holdout accuracy 56.67% to 56.67%, AUC 0.5870 to 0.5878); lasso tuned λ = 0.0316 (56.67% to 55.50%, AUC 0.5870 to 0.5852).

**PASS** (0 at risk; instructions line 418; required in steps)
- Requirement: "Classification | Logit model | Ridge and lasso penalties added to the cross-entropy error."
- Evidence: The hint states Cλ(β) = C(β) + λΣβj² with C(β) = −(1/n) Σ [y log p̂ + (1 − y) log(1 − p̂)], 'the cross-entropy error of Part 6'. Ridge tuned λ = 0.00316 (56.83% to 57.17%); lasso tuned λ = 0.0126 (56.83% to 55.67%).

**PASS** (0 at risk; instructions line 420; required in steps)
- Requirement: "Classification | Probit model | Ridge and lasso penalties if your tools support them. If they do not, say so."
- Evidence: Both are implemented: ridge tuned λ = 0.00794 (56.83% to 57.17%), lasso tuned λ = 0.02 (56.83% to 55.67%). The page says 'M3 uses the same optimizer as M2. Newton–Raphson converged in all 1,248 penalized fits of M2 and M3'.

**PASS** (0 at risk; instructions line 422, 450; required in steps)
- Requirement: "Classification | M4 | Its own complexity control"
- Evidence: k tuned over the odd numbers 1 to 75: 'Tuned: k = 69, the highest cross-validated accuracy, 55.00%, against 52.00% with Part 7's k = 25. 3 settings on the grid share this accuracy (k = 43, 53 and 69); the tie goes to the largest k.' Holdout accuracy 56.33% before and after, AUC 0.5801 to 0.5864.

**PASS** (0 at risk; instructions line 426-432; required in steps)
- Requirement: "Cλ(β) = C(β) + λ Σ βj² ... The lasso (L1) penalty replaces the squared coefficients with their absolute values. ... The intercept is not penalized."
- Evidence: Both hints state this cost and 'The intercept is not penalized'. At λ = 100 with lasso every slope is 0 while the linear model's intercept stays at 62.2636, the training mean of the output. The table labels the row 'Intercept, not penalized'.

**PASS** (0 at risk; instructions line 434; required in steps)
- Requirement: "Standardize the inputs using the mean and standard deviation of the training partition only. Apply those same values to the holdout partition."
- Evidence: The final fits use the training mean and SD (n − 1), and the holdout errors match a recomputation that applies the training values to the holdout rows (for example linear lasso 30.101362 in both). In cross-validation each fold is standardized on its own estimation rows, which is stricter than the literal wording. The polynomial's z is standardized but z² is not re-standardized; the caption discloses this.

**PASS** (0 at risk; instructions line 436, 623; required in steps)
- Requirement: "Set a grid of λ values starting at λ = 0, which reproduces the unregularized model from Step 4." / acceptance test "At λ = 0, each regularized model reproduces its unregularized coefficients from Step 4."
- Evidence: Grid: 0, then 0.001 to 100, 52 values. At λ = 0 the polynomial gives 59.507935, -10.656277, 2.757633 for both penalties, equal to Part 2. Linear ridge and lasso give 62.263598, -5.241312, -5.207517, ..., equal to Part 2. LPM, logit and probit equal Part 6 (for example logit rating_diff 0.43234628). Largest gaps: 5.8e-12 in Part 4 and 1.6e-12 in Part 8. The page prints 'λ = 0 check: passes' in both Parts.

**PASS** (0 at risk; instructions line 438; required in steps)
- Requirement: "Tune λ by cross-validation on the training partition, using the same folds as Step 4. Do this once for ridge and once for lasso."
- Evidence: Panel subtitles: 'K = 5: the partition and folds of Part 3' and '... of Part 7'. The console reports that the errors at the Step 4 settings equal the Step 4 tables (largest relative gap 2.21e-16 in Part 4, gap 0 in Part 8). Ridge and lasso are tuned separately. Exception, stated on the page: when the reader picks K = n, tuning uses 10 new folds from the same seed.

**PASS** (0 at risk; instructions line 440, 442; required in steps)
- Requirement: "Re-estimate the model on the full training partition at each tuned λ. Compare on the holdout partition: unregularized, ridge at its tuned λ, and lasso at its tuned λ."
- Evidence: The summary tables show all three for each penalized model, for example linear: before 30.13, ridge 30.17, lasso 30.10; logit: before 56.83%, ridge 57.17%, lasso 55.67%.

**PASS** (0 at risk; instructions line 446; required in steps)
- Requirement: "try a grid of values on the training folds, pick the value with the lowest cross-validated error, re-estimate on the full training partition, and compare with the default setting on the holdout partition."
- Evidence: Spline 1 knot (default 3): holdout 30.22 to 30.23. Regression k = 95 (default 15): 30.86 to 30.61. M4 k = 69 (default 25): accuracy 56.33% to 56.33%, AUC 0.5801 to 0.5864. In the code the holdout rows are predicted only after the tuned value is set.

**PASS** (0 at risk; instructions line 468; required in steps)
- Requirement: "Error against the tuning value. For each model you tune or regularize, expected in-sample error in blue and cross-validated error in red, plotted against λ or the tuning setting, with a vertical line at the tuned value."
- Evidence: Every selectable model and penalty in both Parts draws a blue line rgb(37,125,224), a red line rgb(236,70,71) and a dashed vertical line at the tuned value. Part 8 plots accuracy, not error ('In-sample accuracy', 'Cross-validated accuracy'), which is the task's primary measure under Step 4. The kNN charts cut off the smallest k values and say so in the caption.

**PASS** (0 at risk; instructions line 470; required in steps)
- Requirement: "Coefficient paths. For each penalized model, each coefficient plotted against λ, so the reader sees ridge shrink coefficients toward zero and lasso set some exactly to zero."
- Evidence: Figures 4.2 and 8.2 draw one labeled path per coefficient (2, 7, 6, 6 and 6 paths). With lasso the linear model's inputs reach exactly 0 one after another: rapid_classical at λ = 0.0316, increment_seconds at 0.398, base_seconds at 3.16, up to white_rating at 25.1. The table marks them '0 (dropped)'. Readability weakness: all paths are the same gray, and in Part 8 the name labels cover the left ends of the small coefficients.

**PASS** (0 at risk; instructions line 472, 364, 366; required in steps)
- Requirement: Constraint region, optimal polynomial: "a circle for ridge and a diamond for lasso. Mark the regularized solution where the cost's level curves first touch that region. As the reader raises λ, the region shrinks and the solution travels ... toward zero." "Standardize the input before drawing the map."
- Evidence: Figure 4.3 shows level curves of C(β) over (β1, β2) on standardized z, a shaded circle (ridge) or diamond (lasso), the solution dot, and a darker level curve touching the region's edge. At lasso λ = 3.16 the dot is at (-8.9829, 1.7733) on the diamond's edge. Moving λ redraws the region, and a line traces the solution to the origin.

**PASS** (0 at risk; instructions line 497, 764; rubric)
- Requirement: "Tuning and regularization are not guaranteed to help. ... Report it and explain it; do not search for a seed that makes the tuned model look better."
- Evidence: Part 4: 'Penalties barely help. They lower the cross-validated error by less than 0.1 centipawns, and lasso on the polynomial chooses λ = 0'. Part 8: 'Not reliably.' and 'Lasso looks best in cross-validation and does worse on the holdout.' The tables show 'No, 0.017 higher' and 'No: accuracy down 1.17 points'. The quoted figures match the page: 32.67, 32.01, 30.61, 101 settings, 55.57%, 56.36%, 7 games, 2 games, 52.00%, 55.00%. The seed is the fixed default 381.

**PASS** (0 at risk; instructions line 476; required in steps)
- Requirement: "A ridge / lasso toggle for the penalized models."
- Evidence: A Ridge | Lasso toggle appears for the polynomial and linear models in Part 4 and for M1, M2 and M3 in Part 8. It is hidden for the spline and k-nearest neighbors. Switching it changes the curves, the tuned λ and the coefficients.

**PASS** (0 at risk; instructions line 478; required in steps)
- Requirement: "A model selector so one panel per task serves all of that task's models."
- Evidence: Part 4 has one 'Tuning one model' panel with radio buttons for Optimal polynomial (degree 2), Spline, Multivariate linear and Multivariate k-nearest neighbors. Part 8 has one with M1 to M4.

**PASS** (0 at risk; instructions line 480-490; required in steps)
- Requirement: "A summary table per task, with one row for every model from Step 4: Model | What was tuned or regularized | Tuned value | Holdout error before | Holdout error after | Improved?"
- Evidence: Part 4 columns: Model, What was tuned, Tuned value, Holdout error before, Holdout error after, Improved?. Part 8 has the same with accuracy and AUC pairs. All four models of each task appear. Penalized models take two rows each (ridge and lasso), giving 6 rows and 7 rows, not strictly one per model; this is what shows the three-way comparison asked for at line 442.

**PASS** (0 at risk; instructions line 492; required in steps)
- Requirement: "For the classification task, report both accuracy and AUC before and after."
- Evidence: Part 8's table has 'Holdout accuracy Before / After' and 'Holdout AUC Before / After', for example M4: 56.33%, 56.33%, 0.5801, 0.5864.

**PASS** (0 at risk; instructions line 492; required in steps)
- Requirement: "After tuning, state whether the ranking of the models from Step 4 changed."
- Evidence: Part 4: 'The ranking changed. ... Multivariate k-nearest neighbors moved from fourth to first; the other three kept their order.' Part 8: 'The ranking did not change.' Both give the before and after orders by cross-validated value and are recomputed live: at seed 1 Part 4 says 'did not change', at seed 2 Part 8 says 'changed'.

**PASS** (0 at risk; instructions line 492, 764 (also 402); rubric)
- Requirement: "Where a model could not be tuned or regularized, write 'not applicable' in its row with a one-line reason." / "models where it does not apply are identified with a reason"
- Evidence: No row needs it: all eight models are tuned or regularized, including the probit. The phrase 'not applicable' does not occur in index.html. Where tuning chose the original setting, the row says 'Unchanged: same setting', and the panel explains that λ = 0 is at the bottom of the grid.

**PASS** (0 at risk; instructions line 764, 402; rubric)
- Requirement: "Tuning or regularization attempted on every model where it applies and tuned by cross-validation"
- Evidence: 13 tuning runs: polynomial and linear (ridge, lasso), spline knots, regression k; LPM, logit and probit (ridge, lasso), M4 k. Each reports a tuned value chosen on 5-fold cross-validation at the default settings.

**PASS** (0 at risk; instructions line 588; recommended prompt)
- Requirement: "Print the tuned value and the holdout error before and after for each row of the table."
- Evidence: The console prints 'Part 4 tuning (seed 381, 70%, K = 5, optimal degree 2 ...)' with six rows and 'Part 8 tuning (...)' with seven rows, each with tuned value, holdout before and after.

**PASS** (0 at risk; instructions line 764 (497); rubric)
- Requirement: results reported honestly whether or not they helped
- Evidence: Resolves tuning-5 (partial) against tuning-26 (pass). Part 4's table reports 'No, 0.017 higher', 'Unchanged: same setting', 'No, 0.009 higher' and 'No, 0.040 higher' beside its two gains. Part 8's text says 'Not reliably' and 'gets 7 fewer of the 600 holdout games right'. The default seed was fixed at 381 in the first logged prompt, before any result. The separate problem, using the holdout as a reason ('it still has the highest holdout error of the four (30.61)'), is about selection (line 390) and is already counted in sel-2 and bench-text-1.

**PASS** (0 at risk; instructions line 402 (408-422, 480); required in steps)
- Requirement: For every model you benchmarked in Step 4, in both tasks, try to lower its expected out-of-sample error by model tuning or regularization, wherever the model allows it.
- Evidence: Resolves tuning-35 (partial) against tuning-33 and tuning-29 (pass). Line 408 limits segment 1 to the optimal polynomial. The page tunes the optimal polynomial, spline, linear model and k-nearest neighbors in Part 4, and M1 to M4 in Part 8, which is every row of the table at lines 406-422. Degrees 1, 3 and 4 have no row. That is allowed, but it means degree 1, the model the page selects and recommends, never appears in Part 4 and the page does not say why.

## Interactivity and teaching design (15)

**PARTIAL** (0.75 at risk; instructions line 52, 535; required in steps)
- Requirement: Communicate all of the above through interaction, so the reader discovers the result instead of being told it. / Open each Part from 1 to 8 with a short explanation
- Evidence: Parts 3, 4 and 7 print the full findings above the panels. Part 3 has 'What the benchmark shows' (index.html:1334) and the callout 'The model I would use is degree 1 ...' before the first control; Part 7 has 'The logit is selected at the default settings' (index.html:1900) before its table; Parts 4 and 8 have 'Did tuning help?' before the tuning panel. Opening lengths: Part 3 about 452 words, Part 2 319, Part 7 306, Part 4 305, Part 8 224. These numbers do not update with the controls (Part 0 says so).

**PARTIAL** (0.5 at risk; instructions line 36, 766; rubric)
- Requirement: a classmate can complete the activity without help
- Evidence: Defined: centipawn ('hundredths of a pawn', but only in the Part 1 variable table, after Part 0 has used 'average centipawn loss'), bullet/blitz/rapid (by seconds), increment, jitter, AUC, sensitivity, specificity, RMSE. Not defined: 'Elo' first appears in Part 6 as 'Both curves are flatter than the Elo formula'; the formula is in the Figure 6.2 caption, but the page never says Elo is a chess rating system. 'Glicko-2' is never explained. 'Engine evaluation' is the basis of the regression output, yet the page never says an engine is a chess program that scores positions. 'ROC' is never spelled out.

**PARTIAL** (0.5 at risk; instructions line 364, 474; required in steps)
- Requirement: As the reader raises λ, the region shrinks and the solution travels from the unregularized solution toward zero.
- Evidence: The feature works, but the λ slider sits 449 px from the top of the Part 4 panel and the constraint map (Figure 4.3) starts at 1,675 px. The control column is not sticky (computed position: static). On a 1366 × 768 laptop the reader cannot drag λ and see the circle or diamond shrink on the same screen; on a phone the gap is larger. The Part 7 threshold slider also drives Figure 7.3, a separate panel that starts about 1,130 px below it.

**PARTIAL** (0.5 at risk; instructions line 292, 766; rubric)
- Requirement: the closing Part states a recommendation for each problem using course terminology correctly / Select. Choose the candidate with the lowest cross-validated error. If two candidates are nearly tied, prefer the simpler one and say so.
- Evidence: Part 9 recommends two untuned models that the page's own rule no longer supports once Parts 4 and 8 are counted. Pairing: 'use the logit without a penalty ... no tuned version was dependably better' (index.html:2120). The tuned lasso logit has cross-validated accuracy 56.36% against 55.57%, and only two slopes left (rating_diff and bullet). 55.57 is below 0.99 × 56.36 = 55.80, so the untuned logit is not within 1%. The reason given against tuning is the holdout result. Fair play: degree 1 is 'within 1% of the lowest cross-validated error in Part 3', but Part 4's lowest is 32.0134, and 32.3423 / 32.0134 = 1.0103, just outside 1%. The page does not say so.

**PARTIAL** (0.25 at risk; instructions line 529, 766; rubric)
- Requirement: Closing: what the two tasks had in common, what differed, and your recommendation for each problem / the closing Part states a recommendation for each problem using course terminology correctly
- Evidence: Has 'What the two tasks had in common', 'What differed', 'Recommendations' and 'Limits'. Recommendations: 'Fair-play review: use the straight line in White's rating' and 'Pairing: use the logit without a penalty.' Bias, variance, cross-validated error and holdout are used correctly. But Part 9 never uses 'expected in-sample error' or 'expected out-of-sample error' (it says 'the best in-sample results', index.html:2111), and the pairing recommendation gives no error or accuracy figure.

**PARTIAL** (0.25 at risk; instructions line 766; rubric)
- Requirement: using course terminology correctly
- Evidence: Part 6 (index.html:1780): 'the same rating advantage raises White's chance of winning by less than Elo's expected score' reads a fitted curve as an effect, and compares a win probability with a score that counts draws as half (Figure 6.2's note and Part 9 do say the two differ). Part 2 (index.html:9073): 'each slope is then the change in white_acpl for one standard deviation of its input', repeated in a Part 4 caption (index.html:9990); it should be the change in predicted white_acpl with the other inputs held fixed. Both sit beside the page's own correct note, 'the coefficients describe associations, not causes'.

**PARTIAL** (0.25 at risk; instructions line 80; rubric)
- Requirement: You are responsible for every number and every sentence.
- Evidence: Apart from the items above, no conceptual error found. Checked as correct: the spline section (cubic pieces, matching height, slope and curvature, linear beyond the boundary knots, straight line with no interior knots, flexibility set by the number of knots); small k means low bias and high variance; the logit/probit ratio of about 1.6 as a scale difference; in-sample k-nearest neighbors as overfitting; a holdout error below the in-sample error called luck. Also correct: 'Over the 20 seeds from 381 to 400, k-nearest neighbors was always last and degree 1 was selected 18 times', and for classification 'each of the four was selected at least once'.

**PARTIAL** (0.25 at risk; instructions line 766; rubric)
- Requirement: Controls are responsive and clearly labeled
- Evidence: Resolves teach-9 (pass) against teach-10 (partial). At the default settings, pressing 'New jitter' in the Part 1 and Part 5 scatters moves the seed from 381 to 382 but no point moves, because the default axes are ratings, which are never jittered. The captions do say the ratings are drawn without jitter. Labels are clear, and the other controls I moved responded.

**PARTIAL** (0.25 at risk; instructions line 552; recommended prompt)
- Requirement: Readable on a laptop and a phone.
- Evidence: Resolves teach-12 (pass) against tuning-37 (partial). At 390 px the page does not scroll sideways (scrollWidth 390) and its text is readable. In the coefficient-path charts the name labels cover the left of the plot: in Figure 8.2 for the logit, five stacked labels hide the starts of five of the six paths from λ = 0 to roughly 0.01 to 0.1, including where they cross the tuned λ of 0.00316.

**PARTIAL** (0.1 at risk; instructions line 766; rubric)
- Requirement: a classmate can complete the activity without help
- Evidence: With K = 'n (leave one out)' the Part 4 and Part 8 subtitles show readers an internal reference: 'K = 10: Part 3 uses leave-one-out, so tuning deals 10 folds from the same seed and training rows (design decision 2).' 'Design decision 2' exists only in CLAUDE.md. Strings at index.html:9895 and index.html:11727.

**PARTIAL** (0.1 at risk; instructions line 766; rubric)
- Requirement: Controls are responsive and clearly labeled
- Evidence: At the defaults, the Part 1 scatter's 'Jitter seed' and the Part 5 scatter's 'Jitter seed' change nothing: neither text nor chart changed when the seed changed. The default axes (white_rating; rating_diff and avg_rating) are not jittered. The captions say so ('drawn where they are, without jitter'), but the controls stay enabled.

**PARTIAL** (0.1 at risk; instructions line 766; rubric)
- Requirement: using course terminology correctly
- Evidence: Part 7 (index.html:1903): 'The logit is right on 56.83% of the holdout games, so its expected out-of-sample error is about 43% of games misclassified, only a few points better than the 51.45% baseline.' The sentence sets an error rate (43%) beside an accuracy (51.45%). The like-for-like comparisons are 56.83% against 51.45% accuracy, or 43.17% against 48.55% error.

**PARTIAL** (0.1 at risk; instructions line 766; rubric)
- Requirement: a classmate can complete the activity without help
- Evidence: Three letters change meaning. K is the number of folds in Parts 3, 4, 7 and 8, but Part 2 says 'At this partition K = 5. The boundary knots are ...', where K is the number of spline knots; both equal 5 at the defaults. η is the learning rate in Part 3 and the linear signal in Part 6 ('one linear signal η'). N is the number of games in 'N/k' and the spline basis functions 'N3(z)' in Part 2. Each use is defined where it appears.

**PARTIAL** (0.1 at risk; instructions line 766; rubric)
- Requirement: "a classmate can complete the activity without help"
- Evidence: With K set to 'n (leave one out)', the visible subtitles of both tuning panels end with an internal reference the reader cannot look up. Part 4: 'K = 10: Part 3 uses leave-one-out, so tuning deals 10 folds from the same seed and training rows (design decision 2).' Part 8 says the same about Part 7. Source: index.html lines 9895 and 11727. It does not appear at the default settings.

**NOT CHECKABLE** (1 at risk; instructions line 611; required in steps)
- Requirement: Write the explanatory text and the Part 9 closing yourself, then use Prompt 9 to place and check them.
- Evidence: For: page-text.md says 'The wording is unchanged from my draft. Only the layout was changed.', and prompt-log.md records 'My explanatory text for Parts 0–8 and my closing for Part 9 are in page-text.md'. Raises a question: the logged spline prompt says 'delete the "[DRAFT: put this in your own words]" line', so the supplied page-text.md held a bracketed instruction to reword that section, and no logged prompt explains where that draft came from. No 'draft' label is left in index.html.

**PASS** (0 at risk; instructions line 511-529; required in steps)
- Requirement: The finished page has ten numbered Parts, 0 through 9: an introduction, four Parts per task, and a closing comparison.
- Evidence: Rendered headings: 'PART 0 Introduction'; 'PART 1 · REGRESSION The data and its descriptive features'; 'PART 2 The models in four segments'; 'PART 3 Partitioning, cross-validation and the benchmark table'; 'PART 4 Tuning and regularizing each model'; Parts 5-8 repeat the four for CLASSIFICATION; 'PART 9 Closing comparison and recommendations'. A sticky navigation bar links to all ten. No 'Do this', 'Checkpoint' or 'Think about it' blocks appear.

**PASS** (0 at risk; instructions line 517; required in steps)
- Requirement: Introduction: the two prediction problems, why they matter, and how to use the page
- Evidence: Part 0 has 'Two prediction problems' (each written 'Predict ... in order to decide ...'), why they matter ('a missed cheat harms honest opponents, and a wrong accusation harms an honest player'; 'a site could use the expected result to offer balanced games') and 'How to use this page' with four bullets.

**PASS** (0 at risk; instructions line 535; required in steps)
- Requirement: Open each Part from 1 to 8 with a short explanation: what the panel shows, which controls to move, and what to look for.
- Evidence: All eight open with 'This part ...'. Controls and what to look for: P1 'Choose a variable in the distribution explorer ... Look for three things'; P2 'There are no controls here: the seed and training share in Part 3 set the training games ... Compare the parameters column'; P3 'Set the seed, the training share and K ... Watch the expected in-sample error fall'; P4 'Choose a model and a penalty, then drag λ. Look for ...'; P5 'choose an input in the histograms by class ... Look for the input that best separates the classes'; P6 'Switch the estimates table ... look for three things'; P7 'Set the seed ... Look at how the threshold trades sensitivity against specificity'; P8 'Choose a model and a penalty, then drag λ or k ... Look for the coefficients that lasso sets to zero'.

**PASS** (0 at risk; instructions line 535; required in steps)
- Requirement: Keep the prose code-agnostic. Explain concepts in words and equations; code appears only in the replication scripts at the end.
- Evidence: No code, function names or package names in Parts 0-9; concepts use words and equations, e.g. 'Cλ(β) = (1/n) Σ (y − ŷ)² + λ Σ βj²'. Only dataset column names (white_acpl, rating_diff) appear, and the variable tables define them. Developer-style notes do appear in the results text, e.g. 'Newton–Raphson converged in all 1,248 penalized fits of M2 and M3, in at most 4 steps each, with no step halved', but they are not code.

**PASS** (0 at risk; instructions line 386, 766; rubric)
- Requirement: A “Restore defaults” link on every panel. / defaults can be restored
- Evidence: All 15 panels that have settings have a 'Restore defaults' button. After changing each visible control one at a time and pressing it, the control values, all page text and all chart markup returned exactly to the default state (55 control tests, all 'restored=true,true,true'). The other 15 panels are read-only (data cards, tables, correlation matrices, benchmark tables, predicted against actual, Figure 6.2) and have no button; read literally, 'every panel' would include them, but they have nothing to restore.

**PASS** (0 at risk; instructions line 766; rubric)
- Requirement: Controls are responsive and clearly labeled
- Evidence: Every input, select and button has a text label (none returned 'NO LABEL'); radio and checkbox groups have legends. Each control changed the page's text or charts, except the lock boxes and the two jitter seeds at the default axes (see teach-10). Delay at K = 5: Part 3 seed about 0.8 s, Part 7 seed about 1.7 s, most others about 0.1 s. A bad seed gives 'The seed must be a whole number from 0 to 4,294,967,295. It stays at 381.' A learning rate of 1.20 gives 'Diverged: after 1 step, C(β) rose above its starting value, 5028.07, so the search stopped.' All five Lock seed boxes start unchecked; locking disables the seed field and Re-partition data.

**PASS** (0 at risk; instructions line 552; recommended prompt)
- Requirement: Readable on a laptop and a phone.
- Evidence: At 390 × 844 the document is 390 px wide with no sideways page scroll. The benchmark, model and summary tables stack into one block per row; other wide tables and three equations scroll inside their own boxes. Chart text is 12 px, with some 9 and 11 px sub-labels. Minor: the tuned column of the Part 8 coefficient table is cut off until scrolled, and 11 captions or notes say 'Hover' although a phone reader taps (tapping does open tooltips).

**PASS** (0 at risk; instructions line 552; recommended prompt)
- Requirement: Controls are labeled and usable by keyboard.
- Evidence: 110 Tab presses went through a skip link, the ten Part links, every control in page order, the scrollable tables, the downloads and both script sections. Focus styles are defined (:focus-visible, index.html:106). Clicking a map to set the start has a keyboard equivalent in the four number fields. All 27 charts have a role and a text label. Chart tooltips are pointer only.

**PASS** (0 at risk; instructions line 376; required in steps)
- Requirement: A control for K, including K = n for leave-one-out when the data are small enough to compute it quickly.
- Evidence: K = n runs in both tasks. Messages: 'Estimating the seven models 1,401 times for leave-one-out cross-validation…', 'Waiting for the Part 3 benchmark…', 'Tuning the four models on 10 folds and the full training partition…'. Part 3 took about 4.3 s and Part 7 about 9 s, during which the page does not respond. Results: Degree 1 still selected (cross-validated error 32.35) and M2 still selected (56.29%).

**PASS** (0 at risk; instructions line 766; rubric)
- Requirement: Controls are responsive and clearly labeled, defaults can be restored, a classmate can complete the activity without help
- Evidence: Axes, units, legends and numbered captions are present on every chart viewed. Training rows are blue dots and holdout rows red triangles in Figures 3.3 and 7.3, with checkboxes to hide either set in Figure 7.3. Weak spots: about 2,000 points overlap in the middle of Figures 3.3 and 7.3, and in Figure 7.2 the M3 curve and its dot are hidden under M2 (the caption explains 'their curves nearly coincide').

**PASS** (0 at risk; instructions line 42, 44, 46; required in steps)
- Requirement: Partition data and explain what each partition is used for. / Rank model candidates of different complexity and explain the ranking in terms of bias and variance. / Distinguish a model that fits the training data from a model that generalizes.
- Evidence: Part 3 has the table 'Each partition has one job' (Training rows, Folds, Holdout rows). It then says 'Bias and variance explain the order' and explains each comparison, e.g. 'One bend corrects the bias of a straight line. The spline's two extra parameters lower the expected in-sample error slightly, but they add more variance than they remove bias.' On generalizing: 'it fits noise in the training games that does not repeat in new ones.' Bias and variance are used but never defined; the nearest gloss is Part 2's 'A small k follows individual games closely (low bias, high variance)'.

## Reproducibility (10)

**FAIL** (3 at risk; instructions line 66, 635, 746, 768; rubric)
- Requirement: repository and live page are public and current / Links to the GitHub repository and the live GitHub Pages address, with the activity named index.html
- Evidence: The repository has no GitHub remote ('git remote -v' prints nothing), so nothing has been pushed from it. No repository or github.io address appears in README.md or on the page. Step 7 (public repository buan381-project, Pages turned on, live address) is not done, and the line 722 check of tests 1 and 2 on the live page cannot be made. The folder is otherwise ready: index.html at the top level, plus README.md, codebook.md, prompt-log.md, data/ and scripts/.

**PARTIAL** (0.5 at risk; instructions line 64; required in steps)
- Requirement: Replication scripts | Code that reproduces every number shown in the activity | One R script and one Python script
- Evidence: Every coefficient and error is reproduced: all 14 comparison groups end in 'agrees' and the run ends 'Every value agrees with the page to three significant digits.' Several numbers the page shows are in neither script. (1) Part 3 text: 'Over the 20 seeds from 381 to 400, k-nearest neighbors was always last and degree 1 was selected 18 times'. (2) Part 7 text: 'over seeds 381 to 400, each of the four was selected at least once'. (3) Figure 1.3's ten band averages, which four of the seven Part 2 justifications rest on. (4) Figures 6.1-6.2: typical game 'avg_rating at its training mean, 1666.84', '268 of its 623 blitz games', 'never more than 0.013 apart', 'rise by 0.099 (logit) and 0.096 (probit) for each 100 rating points, the Elo curve by 0.144'.

**PARTIAL** (0.25 at risk; instructions line 594-595; recommended prompt)
- Requirement: Comment every step. ... Have each script print a table comparing its value, the page's value, and the difference, and flag any difference beyond three significant digits.
- Evidence: Each script prints one line per group, not per value, e.g. 'part3.benchmark               31 values  7.1e-16  agrees'. The script's value and the page's value are never shown side by side, although a mismatch is flagged with 'DIFFERS at' and the value's name. Functions carry docstrings or comments, but long stretches of steps have none, such as the body of gradient_descent in replication.py.

**NOT CHECKABLE** (0 at risk; instructions line 649, 722; required in steps)
- Requirement: Name it buan381-project. ... Open your live address in a private browser window ... acceptance tests 1 and 2 should pass on the live page exactly as they do on the file.
- Evidence: No remote address or live URL is recorded in README.md, codebook.md, prompt-log.md or index.html. The local folder is named 'chess', and no logged prompt asks for a push or for GitHub Pages.

**PASS** (0 at risk; instructions line 531; required in steps)
- Requirement: End the page with the full R and Python replication scripts in collapsed sections.
- Evidence: After Part 9, 'Replication scripts' has two closed sections, 'R replication script' (31,973 characters) and 'Python replication script' (34,780 characters). The lengths equal the files in scripts/, and scripts/embed_data.py --check prints 'embedded data is current' and 'embedded scripts are current'. Only a one-line data credit follows.

**PASS** (0 at risk; instructions line 621, 768; rubric)
- Requirement: Every coefficient and error shown matches your replication scripts to at least three significant digits.
- Evidence: 'python3 scripts/replication.py data/check/results.json' exits 0. All 14 groups agree, including part2.models 46 values (7.1e-14), part3.benchmark 31 (7.1e-16), part4.tuning 1822 (8.3e-12), part6.models 52 (4.5e-14), part7.benchmark 29 (0.0) and part8.tuning 3997 (5.6e-11). Last line: 'Every value agrees with the page to three significant digits.' The six scikit-learn checks also print 'agrees'. The page's current export equals the committed results.json and partition.csv.

**PASS** (0 at risk; instructions line 625, 768; rubric)
- Requirement: Page, R script, and Python script agree
- Evidence: 'Rscript scripts/replication.R data/check/results.json' exits 0 with all 14 groups 'agrees' (largest 4.8e-10). R against Python: '--save r.json' then 'python3 scripts/replication.py r.json' exits 0 and prints 'Every value agrees with scripts/replication.R to three significant digits.' (largest 5.5e-10).

**PASS** (0 at risk; instructions line 621; required in steps)
- Requirement: Export the partition's row indices from the page and load them in your scripts so both use identical rows.
- Evidence: Both scripts print 'Partition, regression: 1400 training rows in 5 folds loaded from partition.csv; they match the partition rebuilt from seed 381', and the same for classification. With one row number altered, both stop with 'the regression rows or folds differ from the partition rebuilt from seed 381' and exit status 1.

**PASS** (0 at risk; instructions line 76, 619, 768; rubric)
- Requirement: seeds reproduce results
- Evidence: Two reloads gave byte-identical page text, charts, partition.csv and results.json (same SHA-1, 3f2bb797...). At other settings (regression seed 400, 80%, K = 10, 2 knots; classification seed 1234, 60%, K = 8) the page's exports pass both scripts: 'Every value agrees with the page to three significant digits.' Every random step has a visible seed field (two partition seeds, three jitter seeds).

**PASS** (0 at risk; instructions line 659; required in steps)
- Requirement: README.md what the project is and how to run the scripts
- Evidence: README.md describes both tasks and the data source, gives the commands for Python, R and R against Python, quotes the passing output (which matches what I got) and lists the packages. Small slip: its folder table says docs/ holds 'Course instructions and reference material', but docs/ contains only .gitkeep.

**PASS** (0 at risk; instructions line 80, 744, 768; rubric)
- Requirement: prompt log included / Keep a log of the prompts that produced your final page and submit it with the codebook.
- Evidence: prompt-log.md (477 lines) runs from the setup prompt to this audit request and covers data preparation, every Part, the scripts, the text, the README and one interrupted prompt. No gap in the build sequence is visible. Several entries between lines 210 and 345 have no date heading of their own.

**PASS** (0 at risk; instructions line 726; required in steps)
- Requirement: Confirm that your data's license allows you to redistribute it, and remove any personal information before you push.
- Evidence: The license is stated as CC0 in the README, codebook, data cards and footer. The raw samples have no White or Black username column. They keep the Site column, for example https://lichess.org/[game ID removed], and the address of a game can lead back to its public page and players. The codebook lists Site as 'Not used'.

## Checklist / ground rules

**FAIL** (1 at risk; instructions line 60, 118, 736; checklist)
- Requirement: Approved dataset proposal
- Evidence: No proposal file exists in the project. prompt-log.md:189 records the instruction 'Delete proposal.md and remove any mention of it from README.md and CLAUDE.md.' No record of the instructor's approval was found, and the regression dataset was changed from puzzle ratings to centipawn loss during the project.

**PARTIAL** (0.4 at risk; instructions line 84; ground rule)
- Requirement: Always write “expected in-sample error” and “expected out-of-sample error.”
- Evidence: The regression table, legends and Figure 4.1 use 'Expected in-sample error'. Departures: Figures 3.6 and 3.7 'in-sample RMSE 31.84, holdout RMSE 30.13'; the legend 'Training (in-sample prediction)'; Part 7 table columns 'In-sample / Cross-validated / Holdout' under Accuracy and AUC; Figures 7.1 and 8.1 'In-sample accuracy'; Part 7 prose 'the highest in-sample accuracy (59.50%)'; 'expected out-of-sample accuracy' in the Part 7 selection note; Part 9 'the best in-sample results'. 'Expected out-of-sample error' appears only in Parts 3 and 7, never in Parts 4, 8 or 9, although tuning is about lowering it.

**PARTIAL** (0.25 at risk; instructions line 84; ground rule)
- Requirement: Always write “expected in-sample error” and “expected out-of-sample error.”
- Evidence: Parts 3 and 7 drop 'expected' in places. Figure 3.6: 'Multivariate linear: in-sample RMSE 31.84'; Figure 3.7: 'in-sample RMSE 30.60'; the Part 7 table heads its columns 'In-sample', and the Figure 7.1 legend says 'In-sample accuracy'. The regression table and prose use the full term, and 'out-of-sample' is never written without 'expected' anywhere on the page.

**NOT CHECKABLE** (0.5 at risk; instructions line 60, 118, 736; checklist)
- Requirement: Approved dataset proposal / "Submit the dataset proposal. Wait for approval before starting Step 2."
- Evidence: There is no proposal and no record of approval in the project folder. prompt-log.md:189 reads 'Delete proposal.md and remove any mention of it from README.md and CLAUDE.md. Build on the white_acpl and white_win pair.' The regression dataset was also changed during the project, from puzzle ratings to white_acpl, so any earlier approval would need to cover the new one.

**NOT CHECKABLE** (0 at risk; instructions line 82; ground rule)
- Requirement: Original data. Do not use a dataset from the class repository or one used in a class lab. Do not use standard teaching datasets such as Titanic, iris, mtcars, or Boston housing.
- Evidence: The data are fresh random samples (seed 381) of Lichess games, which is not one of the named teaching datasets. Whether chess data appear in the class repository or a lab cannot be seen from these files.

**NOT CHECKABLE** (0 at risk; instructions line 732 (56); checklist)
- Requirement: Submit one zipped folder containing the items below, together with the links to your GitHub repository and your live page.
- Evidence: The snapshot holds the page, both scripts, raw and clean data, the codebook and the prompt log. It has no zip file, no dataset proposal and no repository or live-page link: the only github.com address in the .md files and index.html would be the student's, and none appears.

**PASS** (0 at risk; instructions line 72; ground rule)
- Requirement: Embed the data in the page.
- Evidence: scripts/embed_data.py --check prints 'embedded data is current'. The page loads with the network off, makes no request other than index.html itself, and logs 2,000 rows for each dataset.

**PASS** (0 at risk; instructions line 68, 740; checklist)
- Requirement: Raw data, cleaned data, and codebook with every cleaning step
- Evidence: Present: data/raw/acpl_raw_sample.csv and games_raw_sample.csv, data/clean/acpl.csv and games.csv, codebook.md. (See data-13 for the usernames and the uncommitted 1 GB file.)

**PASS** (0 at risk; instructions line 84; ground rule)
- Requirement: Course notation. Write the cost function as C(β), the coefficient vector as β, and the regularization parameter as λ.
- Evidence: 'C(β)' appears 28 times and 'Cλ(β)' twice in the rendered text, with β and λ throughout, including slider labels ('Penalty weight λ') and table headings. The word 'lambda' never appears outside the replication scripts. The log-likelihood is written ℓ(β) beside 'C(β) = −ℓ(β)/n', which is consistent.

**PASS** (0 at risk; instructions line 740; checklist)
- Requirement: Raw data, cleaned data, and codebook with every cleaning step
- Evidence: data/raw/acpl_raw_sample.csv and data/raw/games_raw_sample.csv, data/clean/acpl.csv and data/clean/games.csv, and codebook.md with filters and counts, seed, columns left out with reasons, the time_class recode and variable definitions. The full 1 GB download is not included; the codebook gives its address and SHA-256, and the committed raw files are the untouched 2,000-game samples without usernames.

**PASS** (0 at risk; instructions line 742, 657-663; checklist)
- Requirement: R replication script and Python replication script / scripts/ replication.R and replication.py
- Evidence: scripts/replication.R and scripts/replication.py exist and run; index.html, README.md, codebook.md and prompt-log.md are at the top level, with data/ and scripts/ as laid out in Step 7.2.

**PASS** (0 at risk; instructions line 72, 617, 738; ground rule)
- Requirement: One file, no server. The activity must open by double-clicking the file. Embed the data in the page.
- Evidence: Opened as a file:// address with the network off: no exceptions, no log errors, no failed requests, and the only request was the page itself. The console shows only the page's own value printouts. The two outside links in the data cards are not needed for the page to work.

**PASS** (0 at risk; instructions line 74; ground rule)
- Requirement: Live computation. Models are estimated in the browser when the reader moves a control.
- Evidence: Changing the seed, training share, K or knots changed the tables, coefficients and charts, and at the other settings tested the recomputed values match R and Python to about 1e-10 or better. Moving Part 3 to seed 382 also updated Part 2 ('seed 382, 1,400 games (70%)').

**PASS** (0 at risk; instructions line 617-627, 748; checklist)
- Requirement: All six acceptance tests pass at the default settings
- Evidence: 1: no console errors offline. 2: two reloads identical. 3: both scripts agree with the page, using the exported rows. 4: the page shows 'λ = 0 check: passes' in Parts 4 and 8 (largest differences 5.8e-12 and 1.6e-12) and both scripts repeat it. 5: R and Python agree. 6: every quoted number I compared matched (Parts 3, 4, 7 and 8 results, the 20-seed claims, clock counts, band counts); I did not list every number in the text.

**PASS** (0 at risk; instructions line 750; checklist)
- Requirement: Both tasks include Parts for description, candidates, benchmarking, and tuning or regularization
- Evidence: Parts 1-4 cover the regression and Parts 5-8 the classification, in the order data, models, benchmark, tuning.

**PASS** (0 at risk; instructions line 76; ground rule)
- Requirement: Reproducible. Every random step uses a seed the reader can see and change. (applied to the jitter in Parts 1 and 5)
- Evidence: The Part 1 scatter has a 'Jitter seed' field (381), Lock seed, New jitter and Restore defaults. Seed 381 gave the same point positions before and after a change to 382. Part 5's scatter has the same controls. The 2,000-game samples were drawn outside the page with seed 381, which both data cards state.

**PASS** (0 at risk; instructions line 551-553, 559-560, 567, 574, 581; recommended prompt)
- Requirement: a navigation bar linking to Parts 0 through 9 ... print the row and column counts ... / print the training row indices to the console, and add a button that downloads them as a CSV / Print the mean, median, and standard deviation / print every coefficient, the knot positions, and all twenty-one error values / Print each model's coefficients ..., its confusion matrix, its accuracy, and its AUC
- Evidence: The navigation has ten links, #part-0 to #part-9. The console prints 'data/clean/acpl.csv: 2000 rows, 7 columns' and 'data/clean/games.csv: 2000 rows, 6 columns', then the mean, median and SD of every numeric variable, all coefficients, 'Spline knots, white_rating: 435.00000, 1280.0000, 1605.5000, 1878.2500, 3148.0000', the 21 RMSEs and the four confusion matrices. It prints the first 20 training rows, not all 1,400; the button 'Download training rows and folds (CSV)' gives the rest. All five Lock seed boxes start unchecked.
