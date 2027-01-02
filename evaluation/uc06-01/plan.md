## UC-06-01 — Astra | Local submission 01

### Questions, assumptions and missing information

- Did uniform replay miss informative transitions during early updates?
- Would guaranteed terminal exposure produce an earlier measurable learning signal?

Assume the supplied sources and resolved request define the baseline exactly. Batch membership, individual TD errors and repeated-seed results are unavailable.

### Baseline observations

| Metric | Observed |
|---|---:|
| Episodes ending at walls | 4/4 |
| Food collected | 1 |
| Nonzero-reward transitions | 5/177 (2.82%) |
| Exploration injections | 143/177 (80.79%) |
| Training batches | 4 × 8 |
| Mean episode reward | −7.5 |

Losses were 0.01118, 0.01125, 0.00474 and 4.43437. At episode one, uniform sampling included the sole terminal transition with probability 8/26 (30.77%).

**Hypothesis:** Sparse reward exposure contributed to the delayed loss spike. A single approximately 10-unit TD error contributes approximately 100/24 = 4.17 to the supplied three-output MSE.

This is consistent with, but does not establish, batch composition. Neither learning improvement nor convergence can be inferred. The actual model uses only the latest frame despite the RNN configuration.

### Replacement: newest-terminal anchored replay

Reserve one batch slot for the newest transition when terminal; sample seven other distinct transitions uniformly. Otherwise retain uniform sampling.

**Prediction:** Episode-one loss exceeds 1.0, versus 0.01118 previously.

**Acceptance:** Require successful completion of four episodes, `append == total_steps`, `sample == batches == 4`, four finite losses and episode-one loss above 1.0. Otherwise the submission fails its check. Rejection or execution failure means stop.

**Risk:** Terminal oversampling biases training toward negative rewards. Higher loss supports the predicted signal, not better gameplay.

### Version binding

In the fresh private catalogue:

1. Register unchanged supplied model, replacement replay below and unchanged supplied trainer under `model`, `replay` and `training`.
2. Require positive returned versions and exact source equality through `read(role, version).source`.
3. Copy the complete supplied request, replacing only `model_version`, `replay_memory_version` and `training_version` with their respective returned versions. Preserve seed 1970 and every other value.
4. Run `Experiment.run(config)` once after verification. Stop on any error or mismatch.

### replay.py

```python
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
```
