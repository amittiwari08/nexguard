# Learning notes: forecasting

Code: [series.py](../../ml/forecasting/series.py),
[train.py](../../ml/forecasting/train.py).

- **Baseline first.** "The next 5 minutes will match the last 5" costs nothing. A model
  that cannot beat it is useless, whatever its error looks like alone.
- **Lag feature:** a past value, such as attacks one minute ago. **Moving average:** the
  mean of recent values, which smooths noise.
- **Leakage test:** we change all data after minute 400 and check that no input up to
  that minute changes.
- **MAE:** with errors of 10, 10 and 100, MAE is `120 / 3 = 40`. **RMSE** is
  `sqrt((100 + 100 + 10000) / 3) = 58.3`. RMSE punishes large misses more, so a big gap
  between them means a few very bad forecasts, here the sudden bursts.
- **Poisson loss** suits counts, which cannot be negative and vary more when larger.
- **Why several seeds?** A network starts from random weights. With little data, one good
  score may be luck.

## Check yourself

1. Why is a random train/test split wrong for forecasting?
2. Why does persistence do badly just before and just after a burst?
3. Why report seed 42 rather than the best of the five seeds?
