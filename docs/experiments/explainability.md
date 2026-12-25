# Experiment: explaining XGBoost with SHAP

Full numbers: [explainability.json](explainability.json). Reproduce with
`python -m ml.explain.report`. The model is XGBoost without TTL features. Values are exact
TreeSHAP, computed by XGBoost itself, and one-hot columns are summed back into `proto`,
`state` and `service`.

## Findings

- **Different attacks are recognised differently.** Generic relies on `sbytes`, `service`
  and `state`; Exploits on the TCP handshake times `tcprtt` and `synack`; Fuzzers on
  `dload`; Reconnaissance on the packet sizes `smeansz` and `dmeansz`.
- **Download rate and handshake timing mark the attacker machines.** On normal traffic,
  `dload` (-2.45), `ackdat` (-1.13), `synack` (-0.62) and `tcprtt` (-0.60) lower the
  "normal" score of attacker machines compared with others. Handshake timing plausibly
  reflects the network path, which would explain why removing TTL did not fix the
  [host effect](deep_learning.md).
- **SHAP exposed overconfidence, now fixed.** The first version of this model gave one
  Generic flow a raw score of 479, although a lead of 10 already means over 99.99%
  probability. After [limiting each tree's step](classical_ml.md#fixing-xgboosts-overconfidence),
  the same flow scores 8.23, a 99.98% probability.
- **Explanations belong to one model, not to the attack.** For the Fuzzers example below,
  the old model's main reason was `synack`; the new one's is `dmeansz`. Both predict
  Fuzzers.

## Reading a SHAP value

`base score + all SHAP values = raw score` for a class. A positive value raises that
class's score and a negative value lowers it. For the example Fuzzers flow, the base is
0.63 and the raw score 6.23: `dmeansz` adds 1.55 and `dload` adds 0.81, with smaller
contributions from the other features. That gives a 97.7% probability.

SHAP explains **what the model used**, not what caused the attack. If the model learned a
lab artefact, SHAP will faithfully report the artefact.
