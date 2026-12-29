# Resume and interview guide

Every number here comes from the reports in [experiments](experiments). Do not round them
up, and always give the main limitation with the main score.

## Resume entry

**NexGuard: network intrusion detection and attack forecasting platform**
Python, scikit-learn, XGBoost, PyTorch, FastAPI, PostgreSQL, Next.js, Docker, GitHub Actions

- Trained and compared six models on UNSW-NB15 (about 2 million flows after removing
  duplicates) with a time-based split; XGBoost reached 90.6% recall at 90.2% precision.
- Found that false alarms rise from about 0% to 24% on the lab's attacker machines, showing
  that the overall score would not carry over to a real network.
- Cut XGBoost's validation calibration error from 0.81% to 0.16% after SHAP values revealed
  overconfident scores.
- Forecast attack volume for the next 5 minutes with an LSTM: 58% lower mean error than
  repeating the last 5 minutes, checked across five random seeds.
- Served predictions and SHAP explanations through FastAPI and a ten-page dashboard, with
  156 automated tests and a CI pipeline that starts the full Docker stack.

Choose three or four bullets, and only ones you can explain without notes.

## One-minute introduction

> NexGuard looks at summaries of network connections and decides whether each one is an
> attack, which type it is, and why. I trained on a public dataset, splitting it by time so
> that the model is always tested on later traffic. XGBoost did best, catching about 91% of
> attacks. The most interesting part was checking that score. All attacks in the dataset
> come from four machines, and on the normal traffic of those machines the model raises
> false alarms 24% of the time. So it partly recognises the machines. I report that next to
> the score. The model runs behind an API with a dashboard, and every push is tested.

## Five-minute demonstration

1. **Overview:** the scores, and the warning about attacker machines.
2. **Threat Monitor:** start the replay. Say at once that it is recorded test traffic.
3. **Explainable AI:** explain one attack and name its two strongest features.
4. **Model Comparison:** show that the "always normal" baseline has 92% accuracy.
5. **Threat Forecast:** compare the forecast with what then happened.

## Likely questions

**Why not use accuracy?**
Only 8% of test flows are attacks, so always answering "normal" scores 92% and catches
nothing. I use recall, precision, PR-AUC and the false-alarm rate.

**Why split by time and not at random?**
Flows from one attack often look alike. A random split would put some in training and
some in the test, so the model could score well by memory.

**How did you choose the alert threshold?**
On validation data: the best recall with at most 1% false alarms. The test set was not used
to choose it.

**Why did XGBoost beat the neural networks?**
The data is a table of unrelated columns, where tree models are usually strong. The CNN
assumes that neighbouring columns are related, and here their order is arbitrary.

**Your autoencoder had 100% recall. Why not use it?**
It flagged every window from the attacker machines, even the normal ones. It had learned
which machine was talking, not what an attack looks like.

**Would 90% precision hold in a real company?**
No. Suppose 100 of 100,000 flows are attacks. The model catches about 91, but a 0.86%
false-alarm rate adds about 859 false alerts, so precision falls to about 10%. That is
before counting the difference between lab and real traffic.

**Does the forecast predict attacks?**
It estimates volume, not individual attacks. The lab repeats its attacks about every 118
minutes, and the LSTM has probably learned that rhythm. Real attackers have no script.

**How do you keep training and serving consistent?**
Both call the same cleaning code. The forecasting LSTM runs in NumPy when served, and a test
proves that it gives the same answer as PyTorch.

**What would you do next?**
Test on a second dataset from another network, such as CIC-IDS2017. Then add a login,
clean-up of old detections and automated dashboard tests.

**Did you use AI tools?**
Answer truthfully: yes, an AI coding assistant helped write this project, and its commits
say so. Then show that you understand it, by explaining a decision and its trade-off.

## Do not claim

- That it is production-ready, or that it monitors a live network.
- That it is connected to or endorsed by NTRO. A problem statement only inspired it.
- That it "predicts future attacks" or "detects zero-day attacks". Neither was shown.

## Practise

Explain each of these aloud in under a minute: precision against recall, the attacker
machine problem, one SHAP value, why the baseline matters, and what happens when the
database is down. The [learning notes](learning) cover the theory.
