"""PyTorch networks. The size comments use B for the batch size."""

import torch
from torch import nn


class FlowANN(nn.Module):
    """Fully connected classifier: every input feeds every hidden neuron."""

    def __init__(self, inputs: int, classes: int, dropout: float = 0.2):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(inputs, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(128, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(64, classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)  # (B, inputs) -> (B, classes)


class FlowCNN(nn.Module):
    """1D CNN that slides filters along the feature vector.

    Feature order is arbitrary, so neighbouring inputs have no natural meaning.
    This tests whether convolution helps anyway; it is not assumed to.
    """

    def __init__(self, inputs: int, classes: int, dropout: float = 0.2):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv1d(1, 16, kernel_size=3, padding=1),  # (B, 16, inputs)
            nn.ReLU(),
            nn.MaxPool1d(2),  # (B, 16, inputs // 2)
            nn.Conv1d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool1d(2),  # (B, 32, inputs // 4)
            nn.Flatten(),
        )
        self.classifier = nn.Sequential(
            nn.Linear(32 * (inputs // 4), 64),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(64, classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x.unsqueeze(1)))


class LSTMAutoencoder(nn.Module):
    """Squeeze a sequence into one small vector, then rebuild the sequence."""

    def __init__(self, inputs: int, hidden: int = 64, latent: int = 16):
        super().__init__()
        self.encoder = nn.LSTM(inputs, hidden, batch_first=True)
        self.to_latent = nn.Linear(hidden, latent)
        self.decoder = nn.LSTM(latent, hidden, batch_first=True)
        self.output = nn.Linear(hidden, inputs)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        _, (last_hidden, _) = self.encoder(x)  # x: (B, steps, inputs)
        latent = self.to_latent(last_hidden[-1])  # (B, latent)
        # The decoder sees only the latent vector, repeated at every step, so it
        # cannot copy the input.
        repeated = latent.unsqueeze(1).expand(-1, x.shape[1], -1)
        decoded, _ = self.decoder(repeated)
        return self.output(decoded)
