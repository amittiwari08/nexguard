# Learning notes: traditional ML

Code: [train_classical.py](../../ml/training/train_classical.py),
[metrics.py](../../ml/evaluation/metrics.py).

## Decision tree

A tree asks yes/no questions such as "is `sbytes` below 200?" and picks the
question that makes the resulting groups purest. Gini impurity measures the mix:
`1 - sum(p^2)`. A group of 5 attacks and 5 normal flows scores
`1 - (0.25 + 0.25) = 0.5`; a group of 10 attacks scores 0. A single deep tree
memorises its training data.

## Random Forest

- **Bagging:** each tree trains on a random sample of rows, drawn with replacement.
- **Random features:** each split considers only some columns, so trees differ.
- **Combining:** the forest averages the class probabilities of all its trees. Their
  individual mistakes partly cancel out.
- **`max_depth`, `min_samples_leaf`:** limit memorising. **`n_estimators`:** more
  trees give steadier results but slower predictions.
- **Feature importance:** the total impurity removed by splits on that feature. It
  can mislead when features are correlated, which is one reason to add SHAP later.

## XGBoost

Trees are built one after another, each correcting the errors left so far. With a
true value of 1, a current prediction of 0.6 and a learning rate of 0.15, a tree
that predicts the 0.4 error moves the prediction to `0.6 + 0.15 * 0.4 = 0.66`.
Small steps learn slowly but overfit less.

**Overconfidence.** Scores become probabilities through softmax, so a lead of 10 over one
rival means about 99.995%. Raising the lead to 400 changes nothing useful, yet boosting can
keep pushing: when the model is nearly certain, the step is a tiny error divided by an even
tinier curvature, which can be huge. `max_delta_step = 0.5` caps each tree's raw step at
0.5, so with a learning rate of 0.15 one tree moves a score by at most 0.075.

**Log loss** is `-ln(probability given to the true class)`. Giving the truth 60% costs
0.51; giving it 1% costs 4.6. Confident mistakes are therefore punished hardest.

**Calibration error** compares claimed and actual certainty. If a model says 90% but is
right only 75% of the time, the error is 15 points.

## Isolation Forest

It sees no labels. Random splits isolate unusual points quickly, so a short average
path means a high anomaly score. "Contamination" is the share of data assumed to be
anomalous, which only moves the alert threshold. We set that threshold from a
false-alarm budget on validation data instead.

## Metrics

- **Precision:** of the alerts raised, how many were attacks?
- **Recall:** of the attacks, how many raised an alert?
- **False positive:** wastes analysts' time. **False negative:** a missed attack.
- **Macro F1:** averages every class equally, so rare attacks count.

With 98 real alerts and 1% false alarms on 10,000 normal flows, there are 100 false
alerts, so precision is only `98 / 198 = 49%`. Small rates matter at high volume.

## Check yourself

1. Why does the "always normal" model reach 92% accuracy?
2. Why is the threshold chosen on validation data and not on test data?
3. Why drop IP addresses even though they would raise the score?
