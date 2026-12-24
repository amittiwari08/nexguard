# Experiment: explaining XGBoost with SHAP

Full numbers: [explainability.json](explainability.json). Reproduce with
`python -m ml.explain.report`. The model is XGBoost without TTL features. Values are exact
TreeSHAP, computed by XGBoost itself, and one-hot columns are summed back into `proto`,
`state` and `service`.

## Findings

- **Different attacks are recognised differently.** Generic relies on `sbytes`,
  `ct_dst_sport_ltm` and `sload`; Exploits and Fuzzers rely more on `proto` and the TCP
  handshake time `synack`.
- **Handshake timing and download rate mark the attacker machines.** On normal traffic,
  `dload` (-1.90), `ackdat` (-1.50) and `tcprtt` (-0.69) lower the "normal" score of
  attacker machines compared with others. Handshake timing plausibly reflects the network
  path, which would explain why removing TTL did not fix the
  [host effect](deep_learning.md).
- **The model is overconfident.** One Generic flow gets a raw score of 479, although a
  lead of 10 already means over 99.99% probability. Rankings can still be good, but its
  probabilities should not be shown to users as they are. This is the next fix.

## Reading a SHAP value

`base score + all SHAP values = raw score` for a class. A positive value raises that
class's score and a negative value lowers it. For the example Fuzzers flow, the base is
0.62 and the raw score 7.97: `synack` adds 4.09 and `state = fin` subtracts 2.44.

SHAP explains **what the model used**, not what caused the attack. If the model learned a
lab artefact, SHAP will faithfully report the artefact.
