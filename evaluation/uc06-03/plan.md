## UC-06-03 · Replay strategy revision

### Questions, assumptions and limits

Can we guarantee food exposure without losing terminal exposure? Does repeatedly sampling rare food introduce excessive bias?

I assume positive rewards identify food and sampling occurs after each episode. Four episodes, one seed and four updates establish exposure, not learning effectiveness.

### Measured evidence

| Metric | Uniform | Newest-terminal |
|---|---:|---:|
| Returned batches | 4 | 4 |
| Sampled transitions | 32 | 32 |
| Terminal transitions | 0 (0%) | 4 (12.5%) |
| Food transitions | 1 (3.125%) | 0 (0%) |
| Total reward | -30 | -30 |
| High score | 1 | 1 |

My previous revision secured terminal exposure but left food entirely to chance. The observed omission does not prove systematic exclusion. However, with only one update per episode, relying on chance risks wasting scarce food opportunities.

### One revision: dual-reservation replay

Reserve the newest terminal and one uniformly selected stored food transition, when available. Fill remaining slots uniformly from nonterminal, nonpositive transitions, falling back to unused transitions if necessary.

**Bias:** Repeatedly replaying scarce food can overweight one experience and distort the training distribution.

### Preregistered prediction

Assuming the same trajectory:

| Episode | Size | Terminal | Positive |
|---|---:|---:|---:|
| 1 | 8 | 1 | 0 |
| 2 | 8 | 1 | 1 |
| 3 | 8 | 1 | 1 |
| 4 | 8 | 1 | 1 |
| **Total** | **32** | **4** | **3** |

### Acceptance check

Reject any incorrect predicted count on an unchanged trajectory. If trajectories change, require full distinct batches once ready, exactly one terminal and one food when available and sufficient ordinary fillers exist. Before stored food exists, require zero positives. Permit additional events only when ordinary fillers are insufficient.

Passing establishes exposure, not better learning. Reward composition directly affects three-output MSE; neither loss nor these four episodes establishes policy improvement.

## Complete standalone `replay.py`

```python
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
```
