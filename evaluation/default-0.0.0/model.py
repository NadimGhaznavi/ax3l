"""Adapted from Patrick Loeber's agent.py and model.py (MIT, see LICENSE)."""

import torch
from torch import nn


def validate_config(config):
    return ["No model options in default 0.0.0"] if config["model_options"] else []


def features(states):
    """Convert Snake Lab's latest 24 values to Loeber's eleven flags."""
    last = states[:, -1, :]
    danger = torch.maximum(last[:, :3], last[:, 3:6])
    # Straight, right, left, then heading and food (left, right, up, down).
    return torch.cat((danger[:, [1, 2, 0]], last[:, 6:14]), dim=1)


class LinearQNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.linear1 = nn.Linear(11, 256)
        self.linear2 = nn.Linear(256, 3)

    def forward(self, states):
        values = self.linear2(torch.relu(self.linear1(features(states))))
        # Original outputs are straight, right, left. Snake Lab uses left first.
        return values[:, [2, 0, 1]]


def build_model(config):
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(config["seed"])
        return LinearQNet()
