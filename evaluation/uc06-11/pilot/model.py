from collections import deque

import numpy as np
import torch
from torch import nn


# Absolute directions E, S, W, N
STEP = ((1, 0), (0, 1), (-1, 0), (0, -1))


def validate_config(config):
    g = config["game"]
    dims = tuple(
        g[k] for k in (
            "board_width",
            "board_height",
            "initial_snake_length",
            "max_moves_multiplier",
        )
    )

    if dims != (20, 20, 3, 100):
        return ["Expected 20x20, initial length 3, multiplier 100"]

    if config["training"]["sequence_length"] < 2:
        return ["Expected at least two observation frames"]

    return []


def mlp(inputs, width, outputs):
    return nn.Sequential(
        nn.Linear(inputs, width),
        nn.Tanh(),
        nn.Linear(width, outputs),
    ).double()


class Policy(nn.Module):
    def __init__(self, c):
        super().__init__()

        self.nav = mlp(14, c["model"]["hidden_size"], 4)
        self.local = mlp(2, 8, 1)

        # Independent, reproducible weight initialization.
        rng = np.random.RandomState(c["seed"] % (2**32))

        with torch.no_grad():
            for net in (self.nav, self.local):
                for layer in (net[0], net[2]):
                    a = rng.random_sample(tuple(layer.weight.shape))
                    w = (2*a - 1) / np.sqrt(layer.in_features)
                    layer.weight.copy_(torch.from_numpy(w))
                    layer.bias.zero_()

        self.prev = None

    @staticmethod
    def encode(x, y, tx, ty, west, east, north, large):
        flags = (
            x == 0,
            x == 1,
            x == 19,
            y == 0,
            y == 19,
            y % 2,
            west,
            east,
            north,
            tx < x,
            tx > x,
            ty == y,
            ty == y + 1,
            large,
        )
        return [1. if a else -1. for a in flags]

    @staticmethod
    def directions(f):
        d = int(2*f[6] + f[9] + 3*f[8])
        return [(d-1) % 4, d, (d+1) % 4]

    def nearby(self, f):
        bearing = (f[11], f[13], f[10], f[12])

        return [
            [max(f[a], f[a+3]), bearing[d]]
            for a, d in enumerate(self.directions(f))
        ]

    def track(self, w):
        f = w[-1]

        if f[23] == 1.:
            self.t = 0
            self.body = deque([
                (8, 10),
                (9, 10),
                (10, 10),
            ])

        elif self.prev == w[-2]:
            self.t += 1

            n = round(self.t / (100 * (1 - f[23])))

            if n not in (len(self.body), len(self.body) + 1):
                self.prev = None
                return None

            x, y = self.body[-1]
            dx, dy = STEP[self.directions(f)[1]]

            self.body.append((x + dx, y + dy))

            if len(self.body) > n:
                self.body.popleft()

        else:
            self.prev = None
            return None

        self.prev = f

        x, y = self.body[-1]
        tx, ty = self.body[0]

        return self.encode(
            x, y, tx, ty,
            *f[10:13],
            len(self.body) >= 200,
        )

    def forward(self, states):
        ws = states.tolist()

        # During live single-game inference, integrate observations.
        if len(ws) == 1:
            row = self.track(ws[0])

            if row is not None:
                x = torch.tensor([row], dtype=torch.float64)
                z = self.nav(x)
                return z[:, self.directions(ws[0][-1])].float()

        # Independent action-value prediction after tracking loss.
        rows = [self.nearby(w[-1]) for w in ws]

        x = torch.tensor(
            rows, dtype=torch.float64
        ).reshape(-1, 3, 2)

        return self.local(x).squeeze(-1).float()


def build_model(config):
    return Policy(config)
