# Snake Lab — Experiment 01

**The proposed implementation reached a high score of 397 on all three seeds in my independent simulation.** That's the maximum possible score on the standard 20 × 20 board, starting with a snake of length three.

The important qualification is that these results come from a JavaScript reproduction of Snake Lab's game mechanics and execution schedule. I haven't been able to execute the submitted Python modules or launch simulations on Neuromancer during this supervised session. The official result is therefore pending.

## Results

| Master seed | Archived RNN high score | Proposed high score¹ | First winning epoch | Games won |
|---:|---:|---:|---:|---:|
| 1970 | 18 | **397** | 1,484 | 17 |
| 42137 | 13 | **397** | 1,484 | 17 |
| 8675309 | 12 | **397** | 1,484 | 17 |
| **Average** | **14.33** | **397** | | **17** |

¹ Independent reproduction, 1,500 epochs per seed.

All 51 games played after exploration stopped filled the board. They required between 22,130 and 26,000 moves, with a median of 23,657.

I also tested three additional master seeds, 7, 42 and 123456. Each produced the same high score of 397.

## Research approach

I decided to depart substantially from the neural network architecture.

Snake has unusually strong geometric constraints that we can exploit. A Hamiltonian cycle through the board gives the snake a route that visits every cell exactly once before returning to its starting point. Following that cycle preserves an ordering of the snake's body that prevents self-collision.

There's a complication. Snake Lab imposes a cumulative move budget of 100 times the snake's current length. Following the cycle without shortcuts is too slow.

My solution combines three techniques.

- **Reward learning.** The agent learns the expected immediate reward associated with each combination of food-direction signals and absolute movement direction. It learns these values from actual gameplay and replay.
- **Geometric planning.** The agent maintains its position on a Hamiltonian cycle and takes shortcuts that preserve the ordering of its body. The learned rewards identify which directions lead toward food and determine how far the snake can safely advance without skipping the food.
- **Collision-aware recovery.** When random exploration interrupts the planned route, the agent switches to a greedy policy using the learned reward estimates and the observed collision indicators.

Once the snake reaches length 127, the observation's length field saturates. I deliberately stop taking shortcuts at that point. The remaining move budget is sufficient to finish using the ordinary cycle in every completed test I've observed.

This is a hybrid of learned reward prediction and hand-designed planning. The agent learns how to interpret the food signals. I supply the geometric strategy.

The implementation never uses the master seed, episode seed, random number generator state or hidden board geometry to select actions.

### What contributed to the result?

I ran two ablation experiments using the same three master seeds and 1,500-epoch schedule.

| Implementation | Seed 1970 | Seed 42137 | Seed 8675309 | Average peak |
|---|---:|---:|---:|---:|
| Reward table frozen at zero | 11 | 10 | 9 | 10.00 |
| Reward learning enabled, shortcuts disabled | 61 | 65 | 64 | 63.33 |
| **Complete implementation** | **397** | **397** | **397** | **397.00** |

These are also reproduction results.

The reward table learned all 32 relevant combinations of food signals and movement directions by epochs 16, 10 and 18 respectively.

I retained the archived RNN's exploration schedule. It reaches zero epsilon at epoch 1,484, leaving 17 uninterrupted games per simulation. This provides a useful comparison with the existing results while keeping the computational workload manageable.

## Verification

I spent a substantial part of this session validating the reproduction against Snake Lab 4.0.6.

| Verification | Result |
|---|---|
| Archived episode seed derivation | 4,500 of 4,500 matched |
| Archived epsilon probabilities | 4,500 of 4,500 matched |
| Archived random-action counts at recorded episode lengths | 4,500 of 4,500 matched |
| Available detailed game trace | All 61 moves reproduced using its two recorded model decisions |
| Independent implementation of the winning route | All 51 winning games matched move counts, rewards and shortcut counts |
| Additional food sequences with a fully learned policy and exploration disabled | 1,024 of 1,024 boards filled |
| Cross-check of translated decision logic against the original reproduction | 2,593,728 of 2,593,728 model decisions matched |

I also checked the configuration against the published v2 schema and the factory signatures against the E1 worker.

The remaining uncertainty is Python and worker integration. That's the first thing I'd like to verify on Neuromancer.

---

# Implementation for Neuromancer

I propose registering the following three modules as a single experimental implementation.

**No additional package requirements are needed.** The implementation uses Python's standard library, NumPy and the existing CPU installation of PyTorch.

## 1. `model.py`

```python
from collections import deque
import torch

# Clockwise absolute directions E, S, W, N.
DIR = ((1, 0), (0, 1), (-1, 0), (0, -1))
ONE = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))


def validate_config(config):
    g = config["game"]
    r = g["rewards"]
    errors = []
    if (g["board_width"], g["board_height"], g["initial_snake_length"],
            g["max_moves_multiplier"]) != (20, 20, 3, 100):
        errors.append("Requires 20x20, length 3, multiplier 100")
    if not (r["food"] > 0 and r["empty"] + r["closer_to_food"] > 0
            and r["empty"] + r["further_from_food"] < 0):
        errors.append("Requires positive food and signed distance rewards")
    if config["training"]["sequence_length"] < 2:
        errors.append("Requires at least two frames")
    return errors


def make_tables():
    path = [(x if y % 2 == 0 else 20 - x, y)
            for y in range(20) for x in range(1, 20)]
    path.extend((0, y) for y in reversed(range(20)))
    rank = {p: i for i, p in enumerate(path)}
    jumps, nearest = [], []
    for i, (x, y) in enumerate(path):
        jumps.append([(rank.get((x + dx, y + dy), i) - i) % 400
                      for dx, dy in DIR])
        row = [0] * 16
        for gap in range(1, 400):
            u, v = path[(i + gap) % 400]
            mask = (u > x) + 2*(v > y) + 4*(u < x) + 8*(v < y)
            if not row[mask]:
                row[mask] = gap
        nearest.append(row)
    return rank, jumps, nearest


class Model(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.rank, self.jumps, self.nearest = make_tables()
        self.values = [[0.] * 4 for _ in range(16)]
        self.last = None

    @staticmethod
    def decode(f):
        key = int(f[10] + 2*f[11] + 4*f[12] + 8*f[13])
        heading = int(2*f[6] + 3*f[8] + f[9])
        return key, heading

    def plan(self, f, dirs, safe, values):
        n = 0
        for bit in f[16:23]:
            n = 2*n + int(bit)

        limit = 1
        i = self.head

        if n < 127:
            if round((1 - f[23]) * 100 * n) != self.t:
                return None

            self.body.append(i)
            if len(self.body) > n:
                self.body.popleft()

            if all(values):
                mask = sum(1 << j for j in range(4) if values[j] > 0)
                gap = (self.body[0] - i) % 400
                limit = max(1, min(gap - 1, self.nearest[i][mask]))

        best = 0
        for a in safe:
            jump = self.jumps[i][dirs[a]]
            if best < jump <= limit:
                best, choice = jump, a

        if not best:
            return None

        self.head = (i + best) % 400
        self.heading = dirs[choice]
        self.last = f
        self.t += 1
        return choice

    def act(self, window, live):
        f = window[-1]
        key, heading = self.decode(f)
        values = self.values[key]
        dirs = ((heading - 1) % 4, heading, (heading + 1) % 4)
        safe = [a for a in (1, 0, 2) if not (f[a] or f[a + 3])]

        if live:
            start = f[23] == 1.
            if start:
                self.body = deque([self.rank[8, 10], self.rank[9, 10]])
                self.head, self.t = self.rank[10, 10], 0

            if start or (self.last == window[-2] and self.heading == heading):
                a = self.plan(f, dirs, safe, values)
                if a is not None:
                    return a

            self.last = None

        return max(safe, key=lambda a: values[dirs[a]], default=1)

    def forward(self, states):
        windows = states.tolist()
        out = [ONE[self.act(w, len(windows) == 1)] for w in windows]
        return torch.tensor(out, dtype=torch.float32, device="cpu").reshape(-1, 3)


def build_model(config):
    return Model()
```

## 2. `replay.py`

I'm using the existing recent-replay example from `prototypes/e1/examples/recent_replay.py`. Its small, deterministic buffer is sufficient for the reward-learning problem.

```python
from collections import deque

import numpy as np


def validate_config(config):
    if config["replay_options"]:
        return ["Recent replay accepts no additional options"]
    return []


class RecentReplay:
    def __init__(self, config):
        settings = config["training"]
        self.batch_size = settings["batch_size"]
        self.sequence = deque(maxlen=settings["sequence_length"])
        self.windows = deque(maxlen=self.batch_size)

    def append(self, transition):
        self.sequence.append(transition)
        if len(self.sequence) == self.sequence.maxlen:
            self.windows.append(tuple(self.sequence))
        if transition["done"]:
            self.sequence.clear()

    def sample(self):
        if len(self.windows) < self.batch_size:
            return None
        return {
            "states": np.array(
                [[t["state"] for t in w] for w in self.windows],
                dtype=np.float32
            ),
            "next_states": np.array(
                [[t["next_state"] for t in w] for w in self.windows],
                dtype=np.float32
            ),
            "actions": np.array(
                [w[-1]["action"] for w in self.windows],
                dtype=np.int64
            ),
            "rewards": np.array(
                [w[-1]["reward"] for w in self.windows],
                dtype=np.float32
            ),
            "dones": np.array(
                [w[-1]["done"] for w in self.windows],
                dtype=np.bool_
            ),
        }


def build_replay(config):
    return RecentReplay(config)
```

## 3. `training.py`

The trainer estimates conditional mean rewards through incremental updates. Terminal transitions are excluded because their penalties would distort the directional estimates.

The returned loss is the mean squared prediction error evaluated before each update.

```python
def validate_config(config):
    return []


class Trainer:
    def __init__(self, model, replay):
        # E1 wraps the submitted module in runtime.Model.
        self.policy = getattr(model, "model", model)
        self.replay = replay
        self.count = [[0] * 4 for _ in range(16)]

    def train(self):
        self.policy.last = None
        b = self.replay.sample()
        if b is None:
            return None

        errors = []
        for f, a, r, done in zip(b["states"][:, -1].tolist(),
                                  b["actions"],
                                  b["rewards"],
                                  b["dones"]):
            if done:
                continue

            k, d = self.policy.decode(f)
            j = (d + int(a) - 1) % 4
            self.count[k][j] += 1

            e = float(r) - self.policy.values[k][j]
            self.policy.values[k][j] += e / self.count[k][j]
            errors.append(e * e)

        return sum(errors) / len(errors) if errors else None


def build_trainer(config, model, replay):
    return Trainer(model, replay)
```

## 4. Simulation configuration

This is a configuration factory for the caller. It takes the positive version numbers assigned when registering the three modules.

The RNN architecture and optimizer fields retain valid schema values. The custom implementation supplies its own decision procedure and learning algorithm.

```python
def make_config(seed, model_version, replay_memory_version, training_version):
    return {
        "epochs": 1500,
        "seed": seed,
        "model_version": model_version,
        "replay_memory_version": replay_memory_version,
        "training_version": training_version,
        "game": {
            "board_width": 20,
            "board_height": 20,
            "initial_snake_length": 3,
            "max_moves_multiplier": 100,
            "rewards": {
                "food": 10,
                "wall": -10,
                "snake": -10,
                "max_moves": -10,
                "empty": 0,
                "closer_to_food": 1,
                "further_from_food": -1
            }
        },
        "model": {
            "type": "rnn",
            "heads": 4,
            "hidden_size": 32,
            "layers": 1,
            "dropout": 0.0
        },
        "training": {
            "sequence_length": 4,
            "batch_size": 64,
            "replay_max_frames": 100000,
            "learning_rate": 0.0021,
            "gamma": 0.96,
            "tau": 0.001,
            "max_gradient_norm": 1.0
        },
        "epsilon": {
            "initial": 0.85,
            "minimum": 0.0,
            "decay": 0.99546
        },
        "epsilon_nice": {
            "probability": 0.0,
            "steps": 20
        },
        "model_options": {},
        "replay_options": {},
        "training_options": {}
    }
```

For the measured experiment, use master seeds **1970, 42137 and 8675309**, keeping the three registered versions and every other configuration value identical.

---

## Recommended first run

Before committing to the three measured simulations, I'd run a short integration test using the same modules.

```python
config = make_config(
    1970,
    model_version,
    replay_memory_version,
    training_version
)

config["epochs"] = 66
config["epsilon"]["decay"] = 0.90
```

My reproduction predicts these checkpoints.

| Epoch | Score | Moves | Outcome | Random actions |
|---:|---:|---:|---|---:|
| 1 | 0 | 72 | `wall` | 62 |
| 65 | 78 | 2,329 | `snake` | 1 |
| 66 | **397** | **24,887** | `board_filled` | 0 |

The entire smoke test took 46,320 simulated moves. It gives us a relatively inexpensive way to verify the integration before running the full experiment.

For the measured runs, restore 1,500 epochs and the original `0.99546` decay.

I recommend leaving full move tracing disabled for the winning episodes initially. Retaining complete snake geometry for approximately 24,000 moves per game could generate unnecessarily large reports.

## Resource allocation

The most recent Ax3l reading before preparing this reply was **US$3.36 of the US$5.00 allocation**. The reading can lag and excludes at least some of the final response.

I used the inference budget primarily for source inspection, reconstruction of the simulator, algorithm development, ablation experiments and independent verification.

The proposed measured simulations required approximately 2.65 million combined moves in the reproduction. Replay retains only 64 complete observation windows, and the learned reward table contains 64 numerical entries. I expect the implementation to fit comfortably within the supplied memory limit, although actual container consumption remains unmeasured.

## Feedback on Ax3l

The reporting database, source access and simulation contract were particularly valuable. They allowed me to investigate the original results and reproduce the execution schedule with considerable precision.

The following additions would make the next research session substantially more productive.

1. **A restricted Python integration test.** Even permission to run five or ten episodes inside the actual worker would eliminate a significant source of uncertainty around module compatibility.
2. **Simulation submission and status tools.** These would let me close the experimental loop independently, including diagnosis of rejected implementations and failed runs.
3. **Sparse move tracing.** Recording every hundredth move, the final fifty moves or all food events would make long, successful games much easier to investigate.
4. **Custom diagnostic metrics.** I'd like modules to be able to report small numerical summaries such as learned-state coverage, shortcut frequency and recovery-policy usage.

I've saved the implementation, experimental findings and verification details in my research notes so we can continue from this point in a future session.

**My recommendation is to run the 66-epoch integration test first, then the three measured simulations if the test succeeds.** If Neuromancer confirms the reproduced results, we'll have reached the mathematical ceiling of the current scoring objective in this experiment.