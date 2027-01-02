"""Dual-reservation replay adapted from Patrick Loeber's agent.py (MIT, see LICENSE)."""

from collections import deque
import random

import numpy as np


def validate_config(config):
    return ["No replay options in default 0.0.0"] if config["replay_options"] else []


class Replay:
    def __init__(self, config):
        settings = config["training"]
        self.rng = random.Random(config["seed"])
        self.memory = deque(maxlen=settings["replay_max_frames"])
        self.batch_size = settings["batch_size"]
        self.window = deque(maxlen=settings["sequence_length"])

    def append(self, transition):
        if not self.window:
            self.window.extend([transition["state"]] * self.window.maxlen)
        before = tuple(self.window)
        self.window.append(transition["next_state"])
        self.memory.append((before, tuple(self.window), transition["action"],
                            transition["reward"], transition["done"]))
        if transition["done"]:
            self.window.clear()

    def sample(self):
        if len(self.memory) < self.batch_size:
            return None

        # Classify retained transitions by storage index.
        # Indices distinguish separately stored, identical-valued events.
        newest_terminal = None
        food = []
        ordinary = []

        for i, transition in enumerate(self.memory):
            reward = transition[3]
            done = transition[4]

            if done:
                newest_terminal = i
            if reward > 0:
                food.append(i)
            elif not done:
                ordinary.append(i)

        indices = []

        # Preserve the newest retained terminal transition.
        if newest_terminal is not None:
            indices.append(newest_terminal)

        # Reserve one food transition unless already represented.
        # A positive terminal, if present, can satisfy both reservations.
        if (len(indices) < self.batch_size
                and food
                and (newest_terminal is None
                     or self.memory[newest_terminal][3] <= 0)):
            indices.append(self.rng.choice(food))

        # Prefer ordinary transitions for all remaining slots.
        remaining = self.batch_size - len(indices)
        count = min(remaining, len(ordinary))
        if count:
            indices.extend(self.rng.sample(ordinary, count))

        # If ordinary transitions are insufficient, draw uniformly
        # from all unused storage indices to complete the batch.
        remaining = self.batch_size - len(indices)
        if remaining:
            selected = set(indices)
            available = [
                i for i in range(len(self.memory))
                if i not in selected
            ]
            indices.extend(self.rng.sample(available, remaining))

        # Avoid fixed batch positions for reserved transitions.
        self.rng.shuffle(indices)
        batch = [self.memory[i] for i in indices]

        states, following, actions, rewards, dones = zip(*batch)
        return dict(states=np.asarray(states, dtype=np.float32),
                    next_states=np.asarray(following, dtype=np.float32),
                    actions=np.asarray(actions, dtype=np.int64),
                    rewards=np.asarray(rewards, dtype=np.float32),
                    dones=np.asarray(dones, dtype=np.bool_))


def build_replay(config):
    return Replay(config)
