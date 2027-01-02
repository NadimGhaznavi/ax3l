I found **four completed Snake Lab simulations on Neuromancer**, covering 4,501 games and 1,208,839 attempted moves. Three are substantial experiments using the same recurrent neural network with different random seeds. The fourth looks like a short Transformer test.

The most interesting finding is that the snakes appear considerably better at **staying alive than finding food**.

## 1. Simulation leaderboard

| Simulation | Model | Games | High score | Average score | Last 100 average | Total reward |
|---|---|---:|---:|---:|---:|---:|
| `archive-1970` | RNN | 1,500 | **18** | 0.851 | 1.96 | 6,595 |
| `archive-42137` | RNN | 1,500 | 13 | **0.957** | **2.00** | **9,710** |
| `archive-8675309` | RNN | 1,500 | 12 | 0.859 | 1.84 | 5,860 |
| `a8d3d275…` | Transformer | 1 | 0 | 0 | — | −22 |

**Seed 1970 holds the record**, scoring 18 in episode 1,308 over 1,807 moves before hitting a wall. Seed 42137 delivered the strongest average performance.

## 2. How the experiments were configured

The three archived simulations belong to the same `uc06-04` experiment. Their configurations and source-code hashes match, apart from their random seeds.

| Setting | Archived RNNs | Transformer |
|---|---:|---:|
| Board | 20 × 20 | 20 × 20 |
| Initial snake length | 3 | 3 |
| Hidden size | 32 | 64 |
| Layers | 1 | 1 |
| Observation history | 24 | 4 |
| Batch size | 8 | 64 |
| Learning rate | 0.0021 | 0.001 |
| Initial epsilon | 85% | 96% |
| Epsilon decay | 0.99546 | 0.97 |
| Replay capacity | 100,000 | 100,000 |

All four use the same reward system, including +10 for food, +1 for approaching food, −1 for moving away and −10 for a terminal failure.

## 3. Performance improved substantially over time

Combining the three RNN experiments gives a remarkably consistent progression.

| Episodes | Average score | Best score | Average moves | Reached move limit |
|---|---:|---:|---:|---:|
| 1–250 | 0.105 | 3 | 48 | 0.0% |
| 251–500 | 0.185 | 3 | 87 | 1.9% |
| 501–750 | 0.569 | 4 | 222 | 29.7% |
| 751–1,000 | 1.087 | 9 | 345 | 64.7% |
| 1,001–1,250 | 1.569 | 12 | 436 | 86.4% |
| 1,251–1,500 | 1.816 | 18 | 475 | 94.8% |

Comparing the first and last 100 episodes of each run, average scores increased **17-fold**, while survival increased approximately tenfold. Food collected per 1,000 moves also improved from 2.36 to 3.96.

## 4. The most revealing finding

I isolated every archived game in which the model played without a single random exploration move.

| Result | Value |
|---|---:|
| Games | 480 |
| Wall collisions | **0** |
| Self-collisions | **0** |
| Reached move limit | **480** |
| Games scoring zero | 193 |
| Average score | 1.273 |
| Highest score | 11 |

Every single one survived until its move allowance expired.

Snake Lab gives the snake a cumulative allowance of 100 moves per segment. A snake that never eats therefore times out on its 301st attempted move.

This suggests a strong ability to avoid immediate danger, alongside a weakness in consistently navigating towards food. Repetitive movement or circling is a plausible explanation, although the archived runs lack the individual movement histories needed to confirm it.

## 5. A potential training issue

This is what I would investigate most closely.

- Every recorded episode has a null training loss.
- The archived RNN reports contain 1,208,778 replay-memory append calls combined, but no recorded sampling calls.
- There are no recorded replay batches.
- Exploration steadily declines from 85% to zero by episode 1,484.

Consequently, **the improving scores alone cannot establish that the neural networks were learning**. Declining randomness could explain a substantial part of the improvement. The available telemetry doesn't establish whether model weights were being updated through another mechanism.

The Transformer run is also too short to evaluate. Of its 61 moves, 59 were random, including the fatal turn into the wall. The model itself made only two decisions.

## My assessment

The existing simulations provide a useful baseline, particularly because the three independent seeds produce similar behaviour. I'd prioritise three follow-up experiments.

1. **Verify that training actually occurs.** Record optimizer updates, loss, replay sampling and changes in model weights.
2. **Evaluate with exploration disabled.** Run a larger, controlled evaluation against fixed seeds, recording complete movement histories.
3. **Investigate navigation and looping.** Measure repeated positions, food acquisition efficiency and time spent without eating before changing the reward function or architecture.

I'd establish those results before committing significant compute to larger Transformers.

I verified all 4,501 episode records against their original JSON reports and checked all four report checksums. The investigation was read-only, and no simulations or configurations were changed.