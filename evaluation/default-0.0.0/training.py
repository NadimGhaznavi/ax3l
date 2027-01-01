"""Adapted from Patrick Loeber's QTrainer in model.py (MIT, see LICENSE)."""

import torch


def validate_config(config):
    return ["No training options in default 0.0.0"] if config["training_options"] else []


class QTrainer:
    def __init__(self, model, replay, settings):
        self.model = model
        self.replay = replay
        self.gamma = settings["gamma"]
        self.optimizer = torch.optim.Adam(model.parameters(), lr=settings["learning_rate"])
        self.criterion = torch.nn.MSELoss()

    def train(self):
        batch = self.replay.sample()
        if batch is None:
            return None
        self.model.train()
        prediction = self.model(torch.from_numpy(batch["states"]))
        target = prediction.clone()
        reward = torch.from_numpy(batch["rewards"])
        live = ~torch.from_numpy(batch["dones"])
        # Match Loeber's gradient through the same network on nonterminal moves.
        updated = reward.clone()
        if live.any():
            following = torch.from_numpy(batch["next_states"])[live]
            updated[live] += self.gamma * self.model(following).max(dim=1).values
        target[torch.arange(len(reward)), torch.from_numpy(batch["actions"])] = updated
        loss = self.criterion(target, prediction)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()
        return loss.item()


def build_trainer(config, model, replay):
    return QTrainer(model, replay, config["training"])
