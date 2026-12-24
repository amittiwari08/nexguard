"""One training loop shared by all PyTorch models, with early stopping."""

import copy
import time
from collections.abc import Callable

import numpy as np
import torch
from torch import nn

BatchLoss = Callable[[nn.Module, torch.Tensor], torch.Tensor]


def mean_loss(model: nn.Module, rows: int, loss: BatchLoss, batch: int = 8192) -> float:
    model.eval()
    total = 0.0
    with torch.inference_mode():
        for index in torch.arange(rows).split(batch):
            total += loss(model, index).item() * len(index)
    return total / rows


def fit(
    model: nn.Module,
    train_loss: BatchLoss,
    train_rows: int,
    validation_loss: BatchLoss,
    validation_rows: int,
    *,
    epochs: int,
    batch_size: int = 1024,
    learning_rate: float = 1e-3,
    weight_decay: float = 1e-4,
    patience: int = 3,
    seed: int = 42,
) -> dict:
    """Train in place, keep the best validation weights, and return the history."""
    shuffler = torch.Generator().manual_seed(seed)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=learning_rate, weight_decay=weight_decay
    )
    history = {"train_loss": [], "validation_loss": []}
    best_loss, best_state, best_epoch = np.inf, None, 0
    started = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        total = 0.0
        for index in torch.randperm(train_rows, generator=shuffler).split(batch_size):
            optimizer.zero_grad()
            loss = train_loss(model, index)  # forward pass
            loss.backward()  # backpropagation: gradient for every weight
            optimizer.step()  # move weights against their gradients
            total += loss.item() * len(index)

        history["train_loss"].append(round(total / train_rows, 5))
        current = mean_loss(model, validation_rows, validation_loss)
        history["validation_loss"].append(round(current, 5))
        if current < best_loss:
            best_loss, best_epoch = current, epoch
            best_state = copy.deepcopy(model.state_dict())
        elif epoch - best_epoch >= patience:
            break

    if best_state is None:
        raise RuntimeError("Training diverged: validation loss was never finite.")
    model.load_state_dict(best_state)
    model.eval()
    return history | {
        "best_epoch": best_epoch,
        "train_seconds": round(time.perf_counter() - started, 1),
    }
