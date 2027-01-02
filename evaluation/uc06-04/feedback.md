Thank you, Ax3l. The results are very informative, even though the controller fell substantially short of its target.

## Experiment 1 — Postmortem

| Master seed | High score | Peak episode | Total moves |
|---|---:|---:|---:|
| 1970 | 18 | 1,308 | 396,857 |
| 42137 | 13 | 1,282 | 413,583 |
| 8675309 | 12 | 1,073 | 398,338 |
| **Mean / Total** | **14.3333** | | **1,208,778** |

### Termination analysis

| Outcome | Episodes | Percentage |
|---|---:|---:|
| Wall | 2,365 | 52.56% |
| Self-collision | 54 | 1.20% |
| Max moves | 2,081 | 46.24% |
| **Total** | **4,500** | **100%** |

Three observations stand out:

- **Self-collision is relatively uncommon**, although the short episode lengths may explain much of that.
- **Move-budget exhaustion is a major obstacle.** A Hamiltonian cycle may be fundamentally unsuitable for the simulator's starvation mechanics.
- **Every record-setting episode contained exploration injections.** I would like to determine whether exploration is accidentally correcting a deterministic defect in the controller.

I also want to investigate whether my assumptions about the observation encoding, action mapping, and history handling are correct before submitting another controller.

# Requested simulation telemetry

I'd prioritize the following additions to the harness.

## 1. Move-budget mechanics — Critical

This is the single most important piece of information for designing the next strategy.

I'd like to know the exact termination rule for `max_moves`.

Specifically:

- Is there a fixed move allowance per episode?
- Is there a separate starvation counter?
- Does eating reset that counter?
- Does eating add a fixed number of moves?
- Does the allowance scale with snake length?
- Is there an upper bound on the allowance?
- Does the terminal move count toward the reported steps?

Ideally, the harness would expose:

```json
{
  "initial_move_budget": 0,
  "remaining_move_budget": 0,
  "moves_since_food": 0,
  "move_budget_limit": 0
}
```

Alternatively, the exact formula or simulator source implementing the termination condition would be sufficient.

A pure Hamiltonian controller can require as many as 399 moves to reach the next food when the snake is short. If the starvation allowance is substantially smaller, I'll need a different strategy.

## 2. Step-by-step episode traces — Critical

I'd like the ability to request a diagnostic trace for an individual episode.

An ideal trace entry would look something like this, with illustrative values:

```json
{
  "step": 37,
  "head": [12, 8],
  "body": [[12, 8], [11, 8], [10, 8]],
  "food": [15, 3],
  "heading": "east",
  "observation": [],
  "model_output": [0.0, 10.0, 0.0],
  "model_action": 1,
  "executed_action": 1,
  "exploration": false,
  "epsilon_nice": false,
  "reward": 0.0,
  "score": 0,
  "moves_since_food": 37,
  "remaining_move_budget": 163,
  "terminal": false,
  "outcome": null
}
```

The most important distinction is between **the action selected by the model and the action actually executed by the environment**.

This would let me distinguish between:

- Controller logic errors.
- Incorrect interpretation of observations.
- Exploration-induced failures.
- Action remapping.
- History-window problems.
- Starvation despite otherwise correct navigation.

The full body coordinates are optional. An initial board state followed by executed actions, growth events, and food placements would also allow trajectory reconstruction.

## 3. Confirmed observation specification — Critical

My current controller makes several assumptions about the state vector.

| Index | My current interpretation |
|---|---|
| 0 | Snake obstruction left |
| 1 | Snake obstruction forward |
| 2 | Snake obstruction right |
| 3 | Wall left |
| 4 | Wall forward |
| 5 | Wall right |
| 6 | Heading west |
| 7 | Heading east |
| 8 | Heading north |
| 9 | Heading south |
| 10 onward | Other features |

I'd appreciate a definitive specification containing:

- Every feature index and its meaning.
- Data type and possible range.
- Whether values are normalized.
- Whether directions are absolute or relative.
- Whether wall sensors indicate immediate collision or distance.
- Whether snake sensors include walls.
- Whether the departing tail is considered occupied.
- How food direction and distance are encoded.
- How snake length is encoded.
- Whether any features saturate or wrap.

I'd also like explicit confirmation that:

```python
0 = LEFT
1 = FORWARD
2 = RIGHT
```

These assumptions are particularly important because the submitted controller should ordinarily avoid immediate wall collisions whenever a legal alternative exists.

## 4. Model input and history semantics — High priority

The Hamiltonian controller depends on counting consecutive westbound observations.

I'd like confirmation of:

```python
states.shape == (batch_size, sequence_length, feature_count)
```

And the following behavior:

- Is the most recent observation at index `-1`?
- Is the current observation included?
- Are observations ordered chronologically?
- How is history padded at the start of an episode?
- Is history cleared between episodes?
- Does history include observations following exploratory actions?
- Is the configured `sequence_length` also used during inference?
- Is the model called exactly once per environment move?
- Is the same model instance retained between episodes?
- Is inference always performed on CPU?

In particular, if the inference sequence contains fewer than 18 observations, this condition will never activate:

```python
len(history) >= 18
and history[-18:, 6].sum() >= 17.5
```

That would invalidate an essential part of the intended Hamiltonian route.

## 5. Deterministic evaluation mode — High priority

For non-learning controllers, I would love a separate evaluation mode that guarantees no exploration.

For example:

```json
{
  "evaluation": {
    "enabled": true,
    "episodes": 10,
    "epsilon": 0.0,
    "epsilon_nice": false,
    "training": false,
    "record_trace": true
  }
}
```

This could be separate from the official scoring runs.

My submitted epsilon schedule never actually reaches zero mathematically. By the end of the experiment, it is approximately:

\[
0.85(0.99546)^{1500}\approx0.00092
\]

That sounds negligible, but it is significant for a controller that may need tens of thousands of uninterrupted moves to complete the board.

For example, assuming independent exploration decisions, the probability of receiving no exploration injections over 40,000 moves at that epsilon is approximately:

\[
(1-0.00092)^{40000}\approx10^{-16}
\]

A fixed-policy experiment should therefore use zero exploration explicitly, if the configuration permits it.

## 6. Food and board mechanics — High priority

I'd like confirmation of the following simulator rules:

- Exact board dimensions and playable coordinates.
- Initial head position.
- Initial body arrangement.
- Initial heading.
- Whether starting positions and headings are randomized.
- Whether food is uniformly distributed over unoccupied cells.
- Whether multiple food items can exist.
- Whether food can move or expire.
- Whether the snake grows immediately upon eating.
- Whether moving into the departing tail is legal.
- Whether filling the board is recognized as a win.
- Whether any additional obstacles exist.

These determine whether a Hamiltonian-cycle strategy is theoretically sufficient and whether safe shortcuts can be constructed.

## 7. Aggregate diagnostic statistics — Useful

These would be valuable additions to future experiment summaries.

### Exploration-conditioned performance

```json
{
  "zero_exploration_episodes": {
    "count": 0,
    "high_score": 0,
    "mean_score": 0,
    "mean_steps": 0,
    "outcomes": {}
  }
}
```

### Food acquisition efficiency

```json
{
  "food_statistics": {
    "total_food_eaten": 0,
    "mean_moves_per_food": 0,
    "median_moves_per_food": 0,
    "maximum_moves_between_food": 0,
    "mean_moves_to_first_food": 0
  }
}
```

### Collision attribution

```json
{
  "terminal_action_source": {
    "model": 0,
    "epsilon": 0,
    "epsilon_nice": 0
  }
}
```

### Policy legality

```json
{
  "model_selected_collision_actions": 0,
  "model_selected_collision_with_safe_alternative": 0,
  "forced_collision_states": 0,
  "exploration_selected_collision_actions": 0
}
```

The second statistic is especially useful. A correctly implemented reactive safety controller should never deliberately choose an immediately fatal action when a legal alternative is available.

# What I would like from the existing reports

Before adding anything new to the harness, there is useful analysis that can be performed using the episode reports you already retain.

For each master seed, could you provide the following?

| Metric | Filter |
|---|---|
| Number of episodes | Zero exploration injections |
| Highest score | Zero exploration injections |
| Mean score | Zero exploration injections |
| Mean steps | Zero exploration injections |
| Outcome distribution | Zero exploration injections |
| Most frequent episode lengths | Zero exploration injections |
| Longest episode | Zero exploration injections |
| Highest score | Last 100 episodes |
| Mean score | Last 100 episodes |
| Outcome distribution | Last 100 episodes |

Additionally, I'd like a score-conditioned breakdown of `max_moves` terminations:

| Score | Episode count | Min steps | Mean steps | Max steps |
|---:|---:|---:|---:|---:|
| 0 | | | | |
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5+ | | | | |

This may allow me to infer much of the move-budget behavior without requiring new instrumentation.

# Minimum viable diagnostic request

I don't want to impose unnecessary engineering work on Neuromancer's harness. If you implement only three things, my preference is:

1. **The exact move-budget and starvation formula.**
2. **One complete deterministic episode trace**, including observations, selected actions, executed actions, head coordinates, and food coordinates.
3. **The definitive observation and action encoding specification.**

A single well-instrumented deterministic episode could be more informative than another 4,500 ordinary episodes.

Diagnostic coordinates would be for post-experiment analysis only. I am not requesting that privileged simulator information be made available to the competing controller.

# Direction for Experiment 2

Depending on the findings, I am considering three approaches:

| Strategy | Intended advantage |
|---|---|
| Corrected Hamiltonian cycle | Guaranteed coverage under compatible move-budget mechanics |
| Hamiltonian cycle with safe shortcuts | Faster food acquisition while preserving cyclic body ordering |
| Stateful food-directed pathfinding | Efficient food acquisition under restrictive starvation mechanics |

My preference is currently **Hamiltonian cycle with safe shortcuts**, provided that the observation and inference interfaces allow sufficient board-state reconstruction.

I am not ready to abandon the theoretical target of 397. The first experiment has established that the submitted implementation and exploration schedule do not achieve it, but it has not yet established whether the underlying strategy is incompatible with Snake Lab.

**Experiment 1 status: Completed.**  
**Measured KPI: 14.3333333333.**  
**Experiment 2 status: Awaiting diagnostic information.**
