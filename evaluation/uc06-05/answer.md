I've had a look through Neuromancer's Snake Lab database. There are **four existing simulations**, three of which form a particularly interesting set of experiments.

The most significant finding is that the snakes appear to get substantially better at **staying alive**, but much less effective at **consistently finding food**.

## 1. Simulation inventory

| Simulation | Architecture | Episodes | High score | Avg. score | Total moves | Total reward |
|---|---|---:|---:|---:|---:|---:|
| `archive-1970` | RNN | 1,500 | **18** | 0.851 | 396,857 | +6,595 |
| `archive-42137` | RNN | 1,500 | 13 | **0.957** | 413,583 | **+9,710** |
| `archive-8675309` | RNN | 1,500 | 12 | 0.859 | 398,338 | +5,860 |
| `a8d3d275…` | Transformer | 1 | 0 | 0.000 | 61 | −22 |
| **Total** | | **4,501** | **18** | | **1,208,839** | **+22,143** |

All four simulations completed their configured episode counts.

- **Best individual performance:** `archive-1970`
- **Best overall average performance:** `archive-42137`
- **Most accumulated reward:** `archive-42137`
- **Only Transformer experiment:** `a8d3d275…`, which appears to be a single-episode test rather than a meaningful training run.

## 2. The three archived experiments

The archived simulations have identical configurations apart from their random seeds. This makes them useful for assessing reproducibility and sensitivity to initialization.

### Neural network

| Parameter | Value |
|---|---:|
| Architecture | RNN |
| Hidden size | 32 |
| Layers | 1 |
| Dropout | 0 |
| Sequence length | 24 |
| Input features per frame | 24 |
| Model version | 1 |

### Training configuration

| Parameter | Value |
|---|---:|
| Episodes | 1,500 |
| Learning rate | 0.0021 |
| Batch size | 8 |
| Discount factor (γ) | 0.96 |
| Target update parameter (τ) | 0.001 |
| Maximum gradient norm | 1.0 |
| Replay capacity | 100,000 frames |
| Initial epsilon | 0.85 |
| Epsilon decay | 0.99546 |
| Minimum epsilon | 0 |
| EpsilonNice | Disabled |

### Game configuration

- **Board:** 20 × 20
- **Starting length:** 3
- **Move allowance:** 100 × current snake length, cumulative
- **Available actions:** Turn left, continue straight, turn right

The reward system is identical across all four simulations:

| Event | Reward |
|---|---:|
| Eat food | +10 |
| Move closer to food | +1 |
| Move further from food | −1 |
| Empty/neutral move | 0 |
| Hit wall | −10 |
| Hit self | −10 |
| Exceed move allowance | −10 |

## 3. How performance evolved

I divided the three archived simulations into six blocks of 250 episodes each and aggregated their results. Each row below represents 750 games.

| Episodes | Avg. score | Avg. moves | High score | Timeouts | Zero-score games |
|---|---:|---:|---:|---:|---:|
| 1–250 | 0.105 | 47.8 | 3 | 0.0% | 90.5% |
| 251–500 | 0.185 | 86.9 | 3 | 1.9% | 83.5% |
| 501–750 | 0.569 | 221.7 | 4 | 29.7% | 59.7% |
| 751–1,000 | 1.087 | 344.7 | 9 | 64.7% | 46.4% |
| 1,001–1,250 | 1.569 | 435.5 | 12 | 86.4% | 32.9% |
| 1,251–1,500 | **1.816** | **475.1** | **18** | **94.8%** | **28.1%** |

### Average score progression

```text
   1–250    ██                            0.105
 251–500    ███                           0.185
 501–750    █████████                     0.569
 751–1000   █████████████████             1.087
1001–1250   █████████████████████████     1.569
1251–1500   █████████████████████████████ 1.816
```

### Average survival progression

```text
   1–250    ███                            47.8
 251–500    █████                          86.9
 501–750    ██████████████                221.7
 751–1000   █████████████████████         344.7
1001–1250   ███████████████████████████   435.5
1251–1500   █████████████████████████████ 475.1
```

From the first block to the last:

- Average score increased approximately **17.3×**.
- Average survival increased approximately **9.9×**.
- The proportion of games in which the snake found at least one food item increased from **9.5% to 71.9%**.

That's encouraging performance progression, although declining random exploration is also a contributing factor. The available records don't establish how much of the improvement comes specifically from weight updates.

## 4. The biggest problem: timeouts

This is where things get particularly interesting.

Across the 4,500 archived episodes, the recorded causes of termination were:

| Cause | Episodes | Percentage |
|---|---:|---:|
| Wall collision | 2,365 | 52.56% |
| Move limit exceeded | 2,081 | 46.24% |
| Self-collision | 54 | 1.20% |
| Victory | 0 | 0.00% |

However, the overall figures obscure a dramatic change in behaviour.

### Timeout rate over the course of the simulations

```text
   1–250                                   0.0%
 251–500    █                              1.9%
 501–750    █████████                      29.7%
 751–1000   ███████████████████            64.7%
1001–1250   ██████████████████████████     86.4%
1251–1500   ████████████████████████████   94.8%
```

**In the final 750 games, 711 ended because the snake exhausted its move allowance.**

The game starts with a move allowance of 300 moves, increasing by 100 for each food item eaten. The counter doesn't reset when food is collected.

That means a snake that eats two pieces of food has up to 500 cumulative moves before the next attempted move triggers a timeout.

Despite that relatively generous allowance, nearly every late-stage game times out.

My working hypothesis is that the models are developing effective collision avoidance but getting stuck in inefficient navigation patterns, potentially including repetitive loops.

I can't confirm the looping behaviour directly because the archived simulations don't contain individual move traces, but the episode statistics make it well worth investigating.

## 5. Comparing the three random seeds

The results are remarkably consistent in some respects.

| Metric | Seed 1970 | Seed 42137 | Seed 8675309 |
|---|---:|---:|---:|
| First 250 avg. score | 0.108 | 0.088 | 0.120 |
| Last 250 avg. score | 1.808 | **1.988** | 1.652 |
| Overall avg. score | 0.851 | **0.957** | 0.859 |
| High score | **18** | 13 | 12 |
| Zero-score games | 890 | **825** | 844 |
| Wall collisions | 787 | 787 | 791 |
| Self-collisions | 21 | 18 | 15 |
| Timeouts | 692 | 695 | 694 |
| Final 250 timeout rate | 94.4% | 94.4% | 95.6% |

The termination distributions are extraordinarily similar despite the different seeds.

That suggests the timeout problem is likely **systematic rather than an unlucky initialization**. I'd investigate the shared architecture, observation representation, reward function, exploration schedule and training implementation before spending much time searching for better seeds.

## 6. The Transformer experiment

There is also a separate simulation with the full ID:

`a8d3d27502984de4805bb824e1874d95`

Its configuration differs considerably from the archived runs.

| Parameter | Archived RNN | Transformer |
|---|---:|---:|
| Seed | Various | 90422001 |
| Episodes | 1,500 | 1 |
| Hidden size | 32 | 64 |
| Layers | 1 | 1 |
| Attention heads | — | 4 |
| Sequence length | 24 | 4 |
| Batch size | 8 | 64 |
| Learning rate | 0.0021 | 0.001 |
| Tau | 0.001 | 0.05 |
| Initial epsilon | 0.85 | 0.96 |
| Epsilon decay | 0.99546 | 0.97 |

Its result:

- **Score:** 0
- **Moves:** 61
- **Reward:** −22
- **Termination:** Wall collision
- **Random exploration actions:** 59 of 61
- **Recorded loss:** None

With 96.7% of its actions coming from random exploration, there's no meaningful basis for evaluating the Transformer's capabilities yet.

It is, however, the only simulation with a complete episode marked as move-traced.

## 7. What the models can actually see

Snake Lab provides each model with 24 numerical features per observation:

| Features | Information |
|---|---|
| 0–2 | Immediate body collision risks |
| 3–5 | Immediate wall collision risks |
| 6–9 | Current heading |
| 10–13 | Direction of food relative to the head |
| 14–15 | Whether food shares the same row or column |
| 16–22 | Binary representation of snake length |
| 23 | Remaining move-budget fraction |

The RNN receives a rolling history of 24 such observations.

What's notable is what the model **doesn't directly receive**:

- Exact food distance
- Absolute head coordinates
- Full snake geometry
- Distance to walls beyond immediate collision
- A spatial representation of the board
- An explicit indication that it has revisited a location

This may help explain why collision avoidance appears to become so much more reliable than navigation.

The model has excellent explicit information about immediate danger, but considerably less information about longer-term spatial planning.

## 8. A potential issue with the training telemetry

There is one other finding I'd flag for further investigation.

Across **all 4,501 recorded episodes**:

- No episode has a recorded training loss.
- All four simulation summaries report a null final loss.
- The replay-batch table contains no records, despite all four simulations having the replay-observed flag set.
- None of the 4,500 archived episodes is move-traced.

This does **not** establish that training failed to occur. It could reflect how the original simulations were archived or how telemetry was captured.

However, it means I cannot independently verify gradient updates, replay sampling, loss convergence or training stability from the available reporting tables.

That distinction matters because epsilon decays substantially throughout the archived experiments. We shouldn't automatically attribute all observed performance improvements to neural-network learning.

## 9. What I'd investigate next

Based on the existing evidence, I'd prioritize the following.

| Priority | Investigation | Purpose |
|---|---|---|
| 1 | Verify training and replay telemetry | Confirm that optimization is actually occurring as intended. |
| 2 | Record late-stage move traces | Identify loops, oscillations and navigation failures. |
| 3 | Run fixed-epsilon evaluation episodes | Separate learned performance from exploration decay. |
| 4 | Reproduce the `42137` baseline | Establish a reliable control experiment. |
| 5 | Experiment with food-distance features | Improve navigation and spatial awareness. |
| 6 | Test alternative reward shaping | Discourage unproductive movement and repeated states. |
| 7 | Run a comparable Transformer experiment | Establish whether attention improves navigation. |
| 8 | Extend training beyond 1,500 episodes | Determine whether performance is still improving or approaching a plateau. |

I'd avoid changing everything at once. The three archived runs already provide a useful baseline against which individual changes can be measured.

---

## My assessment

Neuromancer has a useful initial Snake Lab dataset: over **1.2 million attempted moves**, three comparable RNN experiments, and a preliminary Transformer test.

The results show a consistent and encouraging progression in game performance, but there's a clear bottleneck.

**The snakes are becoming very good at not dying, without becoming particularly good at eating.**

The most promising existing configuration is `archive-42137` for consistent performance, while `archive-1970` demonstrates the highest individual potential.

Before investing in a larger neural network or significantly longer training runs, I'd want to understand exactly what happens during those 94.8% of late-stage episodes that end in timeouts — and verify that the training pipeline is updating the models as expected. That's where I suspect we'll find the most valuable improvements.