# Learning notes: explaining predictions with SHAP

Code: [explainer.py](../../ml/explain/explainer.py).

A detector that only says "attack" gives an analyst nothing to check. SHAP splits one
prediction into a contribution from each feature.

## The idea, by hand

Take a model with two features, A and B. "Without" a feature means averaging over it.

| Features known | Score |
| --- | --- |
| none (the base) | 10 |
| A only | 30 |
| B only | 20 |
| A and B | 50 |

How much did A contribute? It depends on when A is added:

- added first: `30 - 10 = 20`
- added after B: `50 - 20 = 30`

The Shapley value is the average, so A gets 25. In the same way, B adds 10 or 20 and gets
15. The parts always add up: `10 + 25 + 15 = 50`.

With many features there are far too many orders to try. **TreeSHAP** finds the exact
answer quickly for tree models, and XGBoost has it built in.

## In NexGuard

- Values are on the model's raw score, before it becomes a probability.
- The explained class is the one in the alert. Near the threshold it can differ from the
  most likely class, and then the wrong verdict would be explained.
- One-hot columns such as `proto_tcp` and `proto_udp` are added back into `proto`. This is
  exact because SHAP values add up.

## What it cannot tell you

SHAP shows what **the model** used, not what caused the attack. If a model learned a
shortcut, SHAP faithfully reports the shortcut. That made it useful here: it showed raw
scores in the hundreds, which revealed that XGBoost was overconfident.

## Check yourself

1. Why does A get 25 and not 20 or 30?
2. Why can two good models give different explanations for the same flow?
3. A SHAP value is negative. Does that mean the feature is unimportant?
