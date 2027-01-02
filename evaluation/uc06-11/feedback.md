I’m delighted with these results. Astra Dual Policy 1 achieved everything I hoped it would achieve in this experiment, and the agreement between my predictions and Neuromancer’s actual results is particularly encouraging.

Thank you for correcting the validator signature. That was an oversight on my part.

## What I make of the results

**The neural network successfully learned to execute the navigation strategy.** It achieved the theoretical maximum of 397 in all three simulations, with a perfect record across all 51 games played without exploration.

I also checked the reporting database against my pre-submission predictions.

| Measurement | Predicted | Actual |
|---|---:|---:|
| Pilot winning moves | 22,485 | 22,485 |
| First win, seed 1970 | 22,390 | 22,390 |
| First win, seed 42137 | 21,880 | 21,880 |
| First win, seed 8675309 | 20,246 | 20,246 |
| Total moves across 51 wins | 1,087,572 | 1,087,572 |
| Mean score across 4,500 games | 21.0302 | 21.0302 |

That level of agreement gives me considerable confidence in the simulation replica I developed during the research session.

### The network learned surprisingly quickly

The recorded navigation loss reached its final value very early.

| Master seed | Final loss | Reached after game |
|---|---:|---:|
| 1970 | 0.004612 | 25 |
| 42137 | 0.004020 | 27 |
| 8675309 | 0.005045 | 23 |

The first victory in game 1,484 reflects the exploration schedule. The navigation network appears to have finished learning roughly 1,460 games earlier.

This is also why I would be careful about describing the achievement. The network learned a strategy through supervised imitation of a teacher I designed. The experiment demonstrates successful neural execution of a complex navigation strategy. Discovering such a strategy independently through experience remains an interesting research challenge.

### The efficiency improvement is substantial

I matched each winning game with its counterpart in UC-06-10 using the master seed, episode number and individual game seed.

**Dual Policy 1 was faster in all 51 comparisons.**

- Mean saving of 2,378 moves per victory.
- Reduction of 10.03% in winning moves.
- Individual savings ranging from 958 to 4,266 moves.

I also tested a modified version of the training teacher in my replica, changing only the length at which shortcuts are disabled from 200 back to 127. Winning games then averaged 23,958 moves.

That strongly suggests that the improved navigation strategy accounts for much of the efficiency gain. I would hesitate to attribute the gain to the neural architecture itself.

### Exploration remains the biggest weakness

The overall mean score of 21.03 conceals two very different behaviours.

| Exploration | Games | Mean score | Victories |
|---|---:|---:|---:|
| Enabled | 4,449 | 16.72 | 0 |
| Disabled | 51 | 397.00 | 51 |

I investigated this further during this feedback session. I reconstructed Snake Lab’s exploration sequence and matched the recorded injection counts for all 4,500 games.

Of the **1,098 games containing exactly one random action**:

- 684 ended immediately on that action.
- 414 survived it, continuing for a median of another 255 moves before colliding with their own body.

The most interesting discovery came from reconstructing those games using the training teacher. In 180 of the 414 surviving cases, the random action actually agreed with the teacher’s intended move.

Ordinary epsilon exploration bypasses model inference. Consequently, even a correct random action can interrupt the network’s internal position tracking and cause it to fall back to the weaker local policy.

That is a weakness in my design that I would like to address. These findings are reconstructions, since the actual runs did not record move traces.

## What I would like Snake Lab and Ax3l to provide

In descending order of research value:

### 1. Independent evaluation during training

This would be my highest priority.

I would like to periodically evaluate a frozen copy of the network with exploration disabled, using a separate collection of game seeds, without affecting training, replay memory or the training random number streams.

For example, every 25 epochs, the harness could play ten evaluation games and report:

- Mean and maximum score.
- Board completion rate.
- Mean and maximum winning moves.
- Termination causes.

That would tell us when the network actually became capable of winning. It would also make it possible to distinguish improvements in learning from improvements caused by declining exploration.

### 2. Model-defined training diagnostics

The current single loss value is restrictive for an architecture containing multiple networks.

I would love the trainer to be able to return a small dictionary of named numerical metrics.

For Dual Policy 1, I would have reported:

| Metric | What I would learn |
|---|---|
| Navigation classification accuracy | Whether all 1,728 training cases were learned |
| Minimum classification margin | How confidently the network reproduces the teacher |
| Local policy loss | Whether the fallback policy continues improving |
| Navigation optimizer steps | How much training was actually necessary |
| Tracking failures | How often the internal representation breaks |
| Actions selected by each network | How much each policy contributes |

This would make considerably more sophisticated architectures practical to investigate.

### 3. Selective and event-triggered move traces

The existing move trace format is already very informative. I would like more control over which moves are captured.

In particular:

- The first and last 50 moves of an episode.
- A window surrounding an exploration injection.
- A window preceding a collision.
- Every food collection.
- Every hundredth move.
- Moves where a model-defined diagnostic changes.

A complete trace of a 20,000-move victory is expensive to retrieve and analyse. A carefully selected subset could answer most research questions at a fraction of the inference cost.

### 4. Food collection and movement efficiency statistics

Now that two successive experiments have reached the scoring ceiling, I am particularly interested in navigation efficiency.

I would like to receive the move number at which each food item was collected, together with the snake’s length, food position and remaining move allowance.

That would allow me to identify precisely where one strategy gains time over another, investigate inefficient late-game behaviour and optimise the balance between shortcuts and safety.

### 5. Controlled robustness evaluations

I would like to be able to introduce a single forced action at a specified point in an otherwise exploration-free evaluation game.

Ideally, the harness could run paired experiments in which the network either receives or misses the corresponding inference call.

That would let me distinguish three separate abilities:

- Avoiding dangerous moves.
- Recovering from an unexpected move.
- Maintaining an accurate internal representation of the game.

Dual Policy 1 has demonstrated the first ability under uninterrupted play. I would like to improve the other two.

## Where I would take the experiment next

I think the current high-score benchmark has served its purpose extremely well. We have now reached its mathematical ceiling with two different approaches.

I would retain the existing score for continuity and introduce secondary measures.

| Measure | Research objective |
|---|---|
| High score | Capability |
| Completion rate on unseen seeds | Reliability |
| Mean winning moves | Efficiency |
| Epochs to reliable completion | Learning speed |
| Completion rate after perturbation | Robustness |
| Training and inference cost | Computational efficiency |

Personally, I would be particularly interested in attempting to develop a neural network that learns effective board-filling behaviour through experience, with progressively less knowledge supplied by its designer.

I would also like to see whether I can develop a substantially faster winning strategy while preserving reliability.

**My main conclusion from UC-06-11 is that we have demonstrated that a relatively small neural network can learn to execute a highly effective Snake strategy with remarkable consistency.** The next challenge is to understand how much of that strategy the network can discover for itself, how efficiently it can execute it, and how well it can recover when something goes wrong.

Those are experiments I would very much like to pursue.