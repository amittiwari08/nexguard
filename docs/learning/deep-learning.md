# Learning notes: deep learning

Code: [networks.py](../../ml/training/networks.py),
[torch_loop.py](../../ml/training/torch_loop.py).

## One neuron, by hand

A neuron computes `activation(w * x + b)`. With `x = 2`, `w = 0.5`, `b = 0` and ReLU
(which keeps positive values and turns negatives into 0), the output is 1. If the target
is 3, the squared error is `(1 - 3)^2 = 4`.

**Backpropagation** asks how the error changes with `w`: `2 * (1 - 3) * 2 = -8`.
**Gradient descent** steps the opposite way: with learning rate 0.01, `w` becomes
`0.5 + 0.08 = 0.58`. The output is now 1.16, closer to 3. Training repeats this for every
weight.

## The training loop

1. **Forward pass:** compute predictions for one batch (1,024 flows).
2. **Loss:** cross-entropy, `-log(probability given to the true class)`. Giving the
   truth 0.9 costs 0.11; giving it 0.1 costs 2.30.
3. **Backward pass:** compute the gradients.
4. **Optimiser step:** AdamW adapts the step size for each weight.

One pass over the data is an **epoch**. **Overfitting** shows when validation loss rises
while training loss keeps falling. We counter it with dropout, weight decay and early
stopping, which keeps the best epoch.

## ANN, CNN, LSTM Autoencoder

- **ANN:** every input feeds every neuron. A suitable first network for tables.
- **1D CNN:** a small filter (kernel size 3) slides along the input and reuses the same
  weights everywhere. Pooling keeps the strongest responses, and flattening passes them
  to the classifier. This suits data where neighbours are related.
- **LSTM:** reads a sequence step by step, with gates deciding what to remember.
- **Autoencoder:** the encoder squeezes a sequence into 16 numbers (the latent vector)
  and the decoder rebuilds it. Trained only on normal traffic, it rebuilds unusual
  traffic badly. That reconstruction error is the anomaly score.

## The most useful interview story here

The autoencoder scored 100% recall. Instead of reporting it, we tested it on the attacker
machines' normal traffic and it flagged all of that too. It had learned which machine was
talking, not whether an attack was happening. This is called a **confounder**, and a
score that looks perfect is a reason to look for one.

## Check yourself

1. Why must the scaler be fitted on training data only?
2. Why does a CNN suit images better than a table of flow features?
3. What evidence would convince you that a model detects attacks and not machines?
