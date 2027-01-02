"""Uniform transition replay adapted from Patrick Loeber's agent.py (MIT, see LICENSE)."""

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
        if self.memory[-1][4]:
            # Reserve one slot for the newest terminal transition.
            indices = self.rng.sample(range(len(self.memory) - 1),
                                      self.batch_size - 1)
            batch = [self.memory[i] for i in indices]
            batch.append(self.memory[-1])
        else:
            batch = self.rng.sample(self.memory, self.batch_size)
        states, following, actions, rewards, dones = zip(*batch)
        return dict(states=np.asarray(states, dtype=np.float32),
                    next_states=np.asarray(following, dtype=np.float32),
                    actions=np.asarray(actions, dtype=np.int64),
                    rewards=np.asarray(rewards, dtype=np.float32),
                    dones=np.asarray(dones, dtype=np.bool_))


def build_replay(config):
    return Replay(config)
