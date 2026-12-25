# Experiment: deep learning on UNSW-NB15

Full numbers: [deep_learning.json](deep_learning.json) and
[host_check.json](host_check.json). Reproduce with
`python -m ml.training.train_deep ann cnn lstm_autoencoder`, then
`python -m ml.evaluation.host_check`. Data splits and the 1% false-alarm budget match
the [traditional ML experiment](classical_ml.md).

## Main finding: the scores are flattered by the lab setup

All attacks come from four machines, which also send some normal traffic. A model can
score well by recognising those machines instead of attacks. This table compares
false-alarm rates on normal test traffic:

| Model | Recall | False alarms, attacker machines | False alarms, other machines |
| --- | --- | --- | --- |
| Random Forest | 90.5% | 23.7% | 0.0% |
| XGBoost | 90.5% | 23.1% | 0.0% |
| ANN | 88.9% | 23.2% | 0.0% |
| 1D CNN | 85.9% | 21.3% | 0.0% |
| LSTM Autoencoder (windows) | 100.0% | 100.0% | 0.6% |
| LSTM Autoencoder, no TTL (windows) | 87.5% | 52.9% | 0.8% |

- The autoencoder's 100% recall is **not** a real result. It flags every window from
  the attacker machines, including windows of purely normal traffic.
- The classifiers do learn attack behaviour, since they clear over 75% of the attacker
  machines' normal flows. Even so, their overall false-alarm rate of under 1% would not
  carry over to a real network.
- Removing TTL features does not fix the classifiers, so other features also reveal the
  machine's network position.

## Classifiers, test set

| Model | Precision | Recall | PR-AUC | Macro F1 | Parameters | Training |
| --- | --- | --- | --- | --- | --- | --- |
| ANN | 90.3% | 88.9% | 0.974 | 0.421 | 16,586 | 30 s |
| 1D CNN | 90.7% | 85.9% | 0.969 | 0.390 | 31,018 | 82 s |
| XGBoost, for comparison | 90.5% | 90.5% | 0.979 | 0.594 | - | 86 s |

- Trees beat both networks here, most clearly on rare attack types. Neither network
  ever identifies Worms correctly.
- The CNN does not beat the simpler ANN. Convolution assumes neighbouring inputs are
  related, and the order of these columns is arbitrary. The CNN was still improving at
  its 8-epoch limit, so this is not its best possible score.
- Training and validation losses are not directly comparable: attacks are about 4% of
  training data and 8% of validation data.

## LSTM Autoencoder

Input: 10 consecutive flows from one source machine within 60 seconds. The address is
used only for grouping. It trains on 20,000 attack-free windows; a window counts as an
attack if any of its flows is one.

On the same windows without TTL, it reaches 87.5% recall against 5.0% for Isolation
Forest. The host effect above limits how much that means.

Limitations: timestamps have one-second resolution, so order within a second follows
the file. Whole-network time windows were rejected because nearly every February window
contains an attack.
