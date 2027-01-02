from itertools import product

import torch
import torch.nn.functional as F


def validate_config(config):
    return []


def examples(p):
    rows = []
    labels = []

    # Generate representative examples for every encoded category.
    # Absolute action targets E, S, W, N = 0, 1, 2, 3.
    for x, y, a, b, u, v, large in product(
        (0, 1, 10, 19),
        (0, 2, 3, 19),
        (-1, 0, 1),
        (-1, 1),
        (-1, 0, 1),
        (-1, 0, 1),
        (False, True),
    ):
        rows.append(
            p.encode(
                x, y,
                x + u, y + v,
                a < 0, a > 0, b < 0,
                large,
            )
        )

        # Training-only teacher.
        east = y % 2 == 0

        if x == 0:
            d = 3 if y else 0

        elif y == 19:
            d = 2

        elif x == (19 if east else 1):
            d = 1

        else:
            tail_clear = (
                v not in (0, 1)
                or (u < 0 if east else u > 0)
            )

            food_clear = (
                b < 0
                or (a <= 0 if east else a >= 0)
            )

            if not large and tail_clear and food_clear:
                d = 1
            else:
                d = 0 if east else 2

        labels.append(d)

    return (
        torch.tensor(rows, dtype=torch.float64),
        torch.tensor(labels, dtype=torch.long),
    )


class Trainer:
    def __init__(self, c, model, replay):
        # Unwrap the E1 runtime.Model adapter.
        self.p = getattr(model, "model", model)
        self.replay = replay

        self.x, self.y = examples(self.p)

        self.opt = torch.optim.Adam(
            self.p.parameters(),
            lr=c["training"]["learning_rate"],
        )

        self.ready = False

    def update(self, loss):
        self.opt.zero_grad(set_to_none=True)
        loss.backward()
        self.opt.step()

    def train(self):
        p = self.p
        p.prev = None
        p.train()

        # Fit the navigation network until all examples have
        # the correct classification with a strong margin.
        if not self.ready:
            for _ in range(16):
                logits = p.nav(self.x)
                self.update(F.cross_entropy(logits, self.y))

            with torch.no_grad():
                z = p.nav(self.x)
                top = z.topk(2, dim=1)

                correct = (top.indices[:, 0] == self.y).all()

                confident = (
                    top.values[:, 0] - top.values[:, 1] >= 2
                ).all()

                self.ready = bool(correct and confident)

        # Update the local action-value network from actual games.
        batch = self.replay.sample()

        if batch is not None:
            rows = [
                p.nearby(f)[int(a)]
                for f, a in zip(
                    batch["states"][:, -1].tolist(),
                    batch["actions"],
                )
            ]

            x = torch.tensor(rows, dtype=torch.float64)

            target = (
                torch.from_numpy(batch["rewards"])
                .double()
                .clamp(-3, 1)
            )

            prediction = p.local(x).squeeze(-1)

            self.update(F.mse_loss(prediction, target))

        # Report navigation loss for convergence diagnostics.
        with torch.no_grad():
            return F.cross_entropy(p.nav(self.x), self.y).item()


def build_trainer(config, model, replay):
    return Trainer(config, model, replay)
