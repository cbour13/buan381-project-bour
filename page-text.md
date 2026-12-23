<!--
Formatting key for placing this text on the page:
- A blockquote (lines starting with ">") is a callout box.
- A table stays a table. The two "Why each model is a candidate" tables fill the
  "Why it is a candidate" column of the model tables in Parts 2 and 6.
- A "Look for" list stays a list.
- A horizontal rule separates one Part from the next and is not printed.
- A line reading [DRAFT placeholder] marks the paragraph below it as a draft for me to
  rewrite, and the page prints that label. To finish one, reword it and delete the line.
- The text between [Show what I found] and [End of what I found] is printed in a collapsed
  block with the title "Show what I found".
The wording is unchanged from my draft. Only the layout was changed.
-->

# Text for the Lichess prediction page

## Part 0. Introduction

This page asks two prediction questions about rated chess games played on Lichess.

### Two prediction problems

> **Regression.** Predict White's average centipawn loss from the two players' ratings, the clock and the length of the game, in order to decide which games deserve a closer look in a fair-play review.

Average centipawn loss measures how much White's moves gave away, so a lower value means more accurate play. Very accurate play is suspicious only when compared with what is normal for a player of that strength, and the model supplies that expected value. Mistakes are costly both ways: a missed cheat harms honest opponents, and a wrong accusation harms an honest player.

> **Classification.** Predict whether White wins from the rating difference, the average rating and the clock, in order to decide which players to pair.

All of these are known before the first move, so a site could use the expected result to offer balanced games.

### How to use this page

Parts 1 to 4 cover the regression and Parts 5 to 8 the classification, in the same four steps: the data, the models, the benchmark and the tuning. Part 9 compares the two and gives a recommendation for each.

- Move any control and its panel recomputes. Restore defaults undoes your changes.
- The seed in Part 3 decides which games train the regression models and which are held out, and it also drives Parts 2 and 4. The seed in Part 7 does the same for Parts 6 and 8.
- Training games are blue and holdout games are red wherever the two are shown together.
- Results quoted in the text hold at the default settings. The tables and captions update when you change the seed; the text does not.

---

## Part 1. Regression: the data

This part shows the 2,000 analysed games from 1 June 2025 behind the regression. The output is White's average centipawn loss, where lower means more accurate.

An engine evaluation is a chess program's estimate of how far ahead White is, measured in centipawns. More specifically, it judges how good the position is for each side and gives the difference as a single number. On this scale, 100 is worth about one pawn, the least valuable piece, and a negative number means Black is ahead.

Choose a variable in the distribution explorer to see its spread, then change the input on the scatter's horizontal axis and keep the band averages on.

Look for three things:

- **Which input matters.**
- **Whether the relationship is a straight line.**
- **Unusual games.**

[Show what I found]

- White's rating has the strongest correlation with centipawn loss (r = −0.328), so it is the key input. Black's rating is close behind, but the two ratings correlate at 0.93 and carry nearly the same information.
- The band averages fall quickly at low ratings and more slowly through the middle. They rise in the top two bands, but those hold only 14 games.
- A few very inaccurate games sit far above the rest, and squared errors give them the most weight.

[End of what I found]

---

## Part 2. Regression: the models

This part lists the seven candidate models in four segments: polynomials of degree 1 to 4 in White's rating, a natural cubic spline in White's rating, a linear regression on all six inputs, and k-nearest neighbors on the same six inputs. The first two segments ask how much curvature the relationship needs, the third what the other inputs add, and the fourth whether a method with no equation does better.

There are no controls here: the seed and training share in Part 3 set the training games, and the knot slider there sets the spline. Compare the parameters column, because it shows how flexible each model is.

### How k-nearest neighbors predicts

It estimates no coefficients. For each game it finds the k most similar training games and averages their centipawn loss. Similar means the smallest distance across all the inputs, which are standardized first so that no input counts more because of its units.

> A small k follows individual games closely (low bias, high variance); a large k averages more of them (higher bias, lower variance).

### The spline

A spline is a curve built from polynomial pieces that meet at points called knots. Here the pieces are cubics whose height, slope and curvature match at every knot, so the curve looks smooth. A natural spline also continues as a straight line beyond the two boundary knots, placed at the lowest and highest training ratings.

The number of knots sets the flexibility: each one adds a parameter and another place where the bend can change. With no interior knots the spline is a straight line; with too many it follows noise. The interior knots sit at evenly spaced quantiles of the ratings, so there are more of them where there are more games.

A polynomial fits one equation to the whole range, so a few games at one end can bend it everywhere. A spline responds mainly to nearby games.

### Why each model is a candidate

| Model | Why it is a candidate |
| --- | --- |
| **Degree 1** | White's rating has the strongest correlation with centipawn loss of any numeric input (r = −0.33, Figure 1.2) and the band averages in Figure 1.3 fall over most of the range, so a straight line is the natural baseline. |
| **Degree 2** | The band averages in Figure 1.3 drop quickly at low ratings and more slowly after that, a single bend that a quadratic can follow. |
| **Degree 3** | The band averages in Figure 1.3 level off, drop again in the eighth band and rise in the top two, so the direction of the bend may change, which takes a cubic; the top two bands hold only 14 games, though, so this may be noise. |
| **Degree 4** | White's rating has few games at either end (Figure 1.1, with White's rating chosen), where a flexible polynomial can swing freely, so degree 4 tests whether more flexibility still pays or only fits those few games. |
| **Natural cubic spline, 3 interior knots** | The band averages in Figure 1.3 fall at different rates in different stretches of the ratings, and a spline can bend in one stretch while leaving the rest largely alone. |
| **Linear regression** | Black's rating (r = −0.32) and game length (r = −0.15) also move with centipawn loss (Figure 1.2), so the other inputs may add something, although the two ratings correlate at 0.93 and share most of their information. |
| **k-nearest neighbors** | The band averages in Figure 1.3 are not a straight line for White's rating or for game length, and k-nearest neighbors assumes no equation, so it can follow bends and combinations of inputs that the linear model cannot. |

### Note on the inputs

**The inputs.** Two variables are left out on purpose.

- The result of the game is partly caused by how accurately White played, so using it would explain accuracy with its own effect.
- Black's accuracy comes from the same game and depends partly on the problems White's play created.

Game length stays in because the prediction is made after the game, which is when a fair-play review happens and the length is known.

> Leaving inputs out has a cost: it gives up some predictive accuracy, and because the missing variables are related to the ones kept, the coefficients describe associations, not causes.

**Coded variables.** The time class is the only input that enters as categories. Bullet, blitz and rapid/classical are labels, and numbering them 1, 2 and 3 would assume that the steps between them are equal. It enters instead as two 0/1 indicators, one for bullet and one for rapid/classical.

---

## Part 3. Regression: the benchmark

This part compares the seven models on one partition of the data.

I measure error with root mean squared error (RMSE), which shows roughly how far off a model's predictions typically are. RMSE is in centipawns, the same unit as the output, so it is easy to interpret. It also fits how the models with coefficients are trained: they choose β to minimize C(β), the mean squared error on the training rows, and RMSE is the square root of mean squared error.

To judge whether an RMSE is good, I compare it to a simple baseline. Predicting the average centipawn loss for every game would give an RMSE of about 33.52 across all 2,000 games, the standard deviation of centipawn loss. A model is only useful if its cross-validated or holdout RMSE is below what predicting the average would give on the same games, and the lower the better.

RMSE has one drawback. Because errors are squared, large misses count the most, and those mostly come from very inaccurate games. A fair-play review looks for the opposite: unusually accurate games. A model could therefore improve its RMSE without getting better at the games that matter most here.

Each partition has one job:

| Partition | Its job |
| --- | --- |
| **Training rows** | estimate the models, by minimizing C(β) for the polynomials, the spline and the linear regression. The error on these same rows is the expected in-sample error. |
| **Folds** | split the training rows into K groups. Each group is predicted by a model that never saw it, which estimates the expected out-of-sample error. Only this cross-validated error selects the model. |
| **Holdout rows** | stay out of every choice and give a final check on new games. |

Set the seed, the training share and K in the first panel, and the spline's knots beside the scatter. Watch the expected in-sample error fall as the degree rises while the cross-validated error stops improving. Then press Re-partition data a few times to see which results last, and raise the learning rate η to see when gradient descent stops converging.

### What the benchmark shows

At the default settings, all seven cross-validated errors lie within one centipawn of each other. Bias and variance explain the order.

- **Best polynomial against the spline.** Degree 2 has the lowest cross-validated error of the four polynomials (32.22) and also beats the spline (32.27). One bend corrects the bias of a straight line. The spline's two extra parameters lower the expected in-sample error slightly, but they add more variance than they remove bias.
- **Multivariate linear against the best polynomial.** The linear model has the lowest cross-validated error of all seven (32.10). Game length and the clock carry some information that White's rating does not, so bias falls a little. The gain is small because Black's rating mostly repeats White's.
- **k-nearest neighbors against multivariate linear.** With 15 neighbors it has the lowest expected in-sample error (30.60) and the highest cross-validated error (32.67). That gap is the mark of high variance: it fits noise in the training games that does not repeat in new ones.

> **The model I would use is degree 1.** Its cross-validated error (32.34) is within 1% of the lowest, and it needs only two parameters. The holdout error (30.14) estimates its expected out-of-sample error. It is below the expected in-sample error (32.30), but that is luck in which games were held out, not a sign that the model does better on new games.

The seed matters for the details. Over the 20 seeds from 381 to 400, k-nearest neighbors was always last and degree 1 was selected 18 times, while the order in the middle kept changing.

---

## Part 4. Regression: tuning

This part tunes each model on the folds of Part 3. The optimal polynomial and the multivariate linear model get a penalty, which adds λ times the size of the coefficients to C(β). Ridge measures size with squares and shrinks the coefficients' overall size smoothly; lasso uses absolute values and can set coefficients to exactly zero. The spline's number of interior knots and the number of neighbors k are tuned the same way.

Choose a model and a penalty, then drag λ. Look for the setting with the lowest cross-validated error, for the coefficients shrinking as λ grows, and, on the polynomial's map, for the point where the constraint region touches a level curve of C(β).

### Did tuning help?

At the default settings, only k-nearest neighbors gained much.

- **Penalties barely help.** They lower the cross-validated error by less than 0.1 centipawns, and lasso on the polynomial chooses λ = 0, which is no penalty at all. With 1,400 training games and at most eight parameters, there is little variance to remove. On the linear model, lasso drops the increment and the rapid class, the two inputs with the smallest coefficients.
- **The spline** goes from 3 interior knots to 1, with no gain on the holdout. This agrees with Part 3: one bend is enough.
- **k-nearest neighbors gains the most.** Going from 15 to 95 neighbors averages away noise, so variance falls and the cross-validated error drops from 32.67 to 32.01.

> **The ranking changed.** By cross-validated error, k-nearest neighbors moves from last to first, and the other three keep their order. I would not switch to it. Its lead over the tuned linear model is only about 0.02 centipawns, and its error is the lowest of 101 settings tried on the same folds and so leans optimistic.

---

## Part 5. Classification: the data

This part shows a separate sample of 2,000 games for the second problem: does White win? Every input is known before the first move.

Start with the class balance: White won 48.55% of the games and did not win the other 51.45%.

> Always predicting that White does not win is therefore right 51.45% of the time, and any model must beat that baseline.

Next, choose an input in the histograms by class and a pair of inputs in the scatter. Look for the input that best separates the classes.

[Show what I found]

It is the rating difference, which averages +22.6 points when White wins and −16.1 otherwise.

Notice how much the two histograms still overlap, and how many games sit near a difference of zero: matchmaking pairs players of similar strength, which removes most of the signal.

[End of what I found]

---

## Part 6. Classification: the models

This part sets out four classifiers. The linear probability model, the logit and the probit combine the same inputs into one linear signal s and differ only in how they turn it into a probability; k-nearest neighbors uses the share of White wins among the most similar training games.

Switch the estimates table between standardized inputs and original units, and change the seed or training share in Part 7 to re-estimate everything here.

At the default settings, look for three things:

- Look at the lowest and highest predictions of the linear probability model. Does every one work as a probability?
- Compare the two sets of coefficients, then the two curves on the same plot. What do you notice in each?
- Look at the Elo formula drawn alongside the fitted curves. How does the steepness compare?

[Show what I found]

- The linear probability model gives 6 training games a value below 0 or above 1, which cannot be a probability.
- The logit coefficient on the rating difference is 1.64 times the probit one, and the other ratios are similar, yet the two curves almost coincide. The coefficients differ in scale, not in what they predict.
- Both curves are flatter than the Elo formula: the same rating advantage is associated with a smaller increase in White's chance of winning than in Elo's expected score.

[End of what I found]

The Elo expected score is the average number of points a player should earn per game against a given opponent, where a win counts as 1, a draw as 0.5 and a loss as 0. The standard chess rating formula calculates it from the difference between the two players' ratings. Two equally rated players each expect 0.5, and the bigger a player's rating advantage, the closer their expected score gets to 1.

### Why each model is a candidate

| Model | Why it is a candidate |
| --- | --- |
| **M1 · Linear probability model** | The rating difference is the input most correlated with a White win (r = 0.176, Figure 5.2) and averages 22.59 for White wins against −16.09 for other results (Figure 5.3), so a straight line in the inputs is the simplest baseline, although nothing keeps its predictions between 0 and 1. |
| **M2 · Logit** | The output is only ever 0 or 1, with 48.55% White wins (Part 5's class balance), so the prediction should be a probability, and the logistic curve keeps it between 0 and 1 even for the lopsided pairings in the tails of Figure 5.3. |
| **M3 · Probit** | Most rating differences sit near zero, with long tails (Figure 5.1), and the normal and logistic curves differ mainly in the tails, so the probit tests whether the choice of curve matters. |
| **M4 · k-nearest neighbors** | White wins and other results overlap across the middle of Figure 5.4, where most games are, with no clear line between them, so k-nearest neighbors, which assumes no shape for the boundary, tests whether there is a pattern that one linear signal would miss. |

### Note on coded variables

**Coded variables.** The time class is the only input that enters as categories. Bullet, blitz and rapid/classical are labels, and numbering them 1, 2 and 3 would assume that the steps between them are equal.

- **Time class.** It enters instead as two 0/1 indicators, one for bullet and one for rapid/classical. Blitz, the most common class (907 of 2,000 games), is the baseline; a third indicator would be redundant, because the three always add up to 1.
- **The clock.** The starting time and the increment are amounts of time, so they stay numeric; as categories, the 53 different clock settings would need 52 indicators, 42 of them resting on fewer than 10 games each.
- **The output.** The output is coded 1 for a White win and 0 for any other result, so a draw counts as 0.

---

## Part 7. Classification: the benchmark

This part compares the four classifiers on one partition, with the same three jobs as in Part 3: training rows estimate, folds select, and holdout rows check. Two metrics are shown:

- **Accuracy** is the share of games classified correctly at one threshold, 0.5. It selects the model, because the classes are nearly equal in size and both kinds of mistake cost about the same.
- **AUC** is the chance that a White win gets a higher predicted probability than a game White did not win. It judges the ranking of the games over all thresholds, and 0.5 is no better than chance.

The model gives each game a probability that White wins, and a threshold decides how high that probability must be to predict a White win. An ROC curve shows what happens as the threshold moves from 1 to 0. It plots two shares against each other:

- Sensitivity (vertical axis): of the games White won, the share the model correctly predicts as White wins.
- 1 − specificity (horizontal axis): of the games White did not win, the share the model wrongly predicts as White wins.

Set the seed, the training share and K in the first panel, and move the threshold beside the confusion matrix. Look at how the threshold trades sensitivity against specificity, whether AUC ranks the models as accuracy does, and how the straight boundaries of the first three models compare with the irregular one of k-nearest neighbors.

### What the benchmark shows

> **The logit is selected** at the default settings, with the highest cross-validated accuracy (55.57%). Cross-validated AUC agrees and gives the same order: logit, probit, linear probability model, k-nearest neighbors. The first three are nearly tied, within 1% of each other and with the same number of parameters.

k-nearest neighbors repeats its pattern from Part 3: the highest expected in-sample accuracy (59.50%) and the lowest cross-validated accuracy (52.00%), a sign of high variance.

The signal is weak. The logit is right on 56.83% of the holdout games, only a few points better than the 51.45% baseline. Its expected out-of-sample error is about 43% of games misclassified. The choice of model also depends on the seed: over seeds 381 to 400, each of the four was selected at least once. The safer conclusion is that the three linear-signal models are equally good, not that the logit is best.

---

## Part 8. Classification: tuning

This part tunes each classifier on the folds of Part 7. The linear probability model, the logit and the probit get a ridge or lasso penalty with weight λ, and k-nearest neighbors gets its number of neighbors k.

Choose a model and a penalty, then drag λ or k. The accuracy curves move in steps because accuracy counts whole games. Look for the coefficients that lasso sets to zero, and check in the last table whether a gain in cross-validation survives on the holdout.

### Did tuning help?

Not reliably. At the default settings:

- **Lasso looks best in cross-validation and does worse on the holdout.** It lifts the logit from 55.57% to 56.36% in cross-validation, then gets 7 fewer of the 600 holdout games right. It keeps only the rating difference and the bullet indicator, so the other inputs add little.
- **Ridge changes almost nothing.** The logit and the probit each gain 2 holdout games, and the linear probability model gains none.
- **k-nearest neighbors** goes from 25 to 69 neighbors. Its cross-validated accuracy rises from 52.00% to 55.00%, but its holdout accuracy stays the same.

> **The ranking did not change.** The best of many settings tried on the same folds is partly the luckiest one, so tuned cross-validated accuracy leans optimistic. The holdout games played no part in tuning, and they show no dependable gain.

---

## Part 9. Closing comparison and recommendations

### What the two tasks had in common

Both followed the same procedure: estimate on training rows, select by cross-validation, and check once on a holdout. Both gave the same lesson.

Simple models did as well as flexible ones, because the relationships are close to linear and the noise is large, so extra flexibility added more variance than it removed bias. k-nearest neighbors showed this most clearly, with the best expected in-sample results and the worst cross-validated results before tuning. Tuning added little that lasted on the holdout.

### What differed

- **The error measure.** The regression measures how far each prediction misses, in centipawns. The classification counts how often the predicted class is wrong.
- **Thresholds.** Accuracy depends on one threshold, while AUC covers all of them. The regression's error measure has no threshold, though flagging games would need a cutoff.
- **Timing.** The regression predicts after the game, so it can use the game's length. The classification predicts before the first move, so it has less to work with.

### Recommendations

> **Fair-play review: use the straight line in White's rating.** It is within 1% of the lowest cross-validated error in Part 3, before tuning, with only two parameters, and it is easy to explain to a player who questions a decision. Use it to choose which games a person looks at, never as proof. Its cross-validated error is about 32 centipawns, close to the 33.52 standard deviation of centipawn loss itself, so one accurate game means little. A pattern over many games means more.

The best tuned model beats the straight line by only about 1% (32.01 against 32.34). Because it was the best of many settings tried on the same folds, its real edge is probably smaller, so I would keep the simpler model.

> **Pairing: use the logit without a penalty.** It was selected in Part 7, its predictions always lie between 0 and 1, and although the lasso logit scores higher in cross-validation, tuned cross-validated accuracy leans optimistic. Use the probability rather than the yes-or-no prediction: a value near 0.48 (below 0.5 because a draw counts as no win) marks a balanced game, which is what pairing needs.

The lasso logit is ahead by just 0.79 percentage points (56.36% against 55.57%). That score is flattered by tuning too, so I would stay with the plain logit.

### Limits

- The regression describes analysed games only, about 9% of rated games. They may differ from games nobody chose to analyse.
- Matchmaking already pairs similar ratings, so little signal is left for predicting a winner. The model could do better on uneven pairings, but this sample has few of them.
- Both samples come from part of one day on one site.
- The fitted curves in Part 6 are flatter than the Elo formula, but the two are not the same quantity: Elo counts a draw as half a point, this model counts it as no win, and Lichess ratings are not Elo ratings.
