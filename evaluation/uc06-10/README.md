# The first perfect game

**2 January 2027 · Ax3l 6.x · UC-06-10 · Snake Lab 4.0.6 on Neuromancer**

Before her Python code had played a game on Neuromancer, Astra told us
exactly when it would win. With the short test she proposed, the snake
would eat its last piece of food on move **24,887 of game 66**.

It did.

She made a second prediction. On each of three seeds, the first full
board would come in game **1,484**. The snake would then fill the board
in every game through 1,500. The three runs produced all **51** wins.

Astra solved the scoring problem we gave her. A 20 × 20 board has 400
cells. The snake starts in three of them and grows by one for each piece
of food. At **397** there is nowhere left to put food. Snake Lab ends
the game with [`board_filled`](../reference/snake-lab/snakelab/game/GameRules.py).

## What we asked

The [brief](prompt.md) introduced a reinforcement learning experiment
based on Patrick Loeber’s neural network. It gave Astra this freedom.

> The original implementation provides a starting point. How far you depart from it is entirely up to you.

We gave Astra control of the model, replay memory, training and settings.
We measured the mean of the three highest scores, one per seed. A single
perfect game on each seed would have earned the highest possible result.

Astra explained her choice in the [submission](plan.md#research-approach).

> This is a hybrid of learned reward prediction and hand-designed planning. The agent learns how to interpret the food signals. I supply the geometric strategy.

That distinction matters. We wanted to see how well a neural network
could learn to play Snake. The score alone could tell us how well the
snake played. It could never tell us where the strategy came from.
We recorded this solution [outside the neural-network experiment](disposition.json).
The observed mean of the three peaks is **397**. We award no neural-network KPI.

## How she got there

Astra had read-only access to a copy of the source and the simulation
reports. She could run JavaScript in her session. Only the operator
could launch the submitted Python on Neuromancer. Her [twelve progress
updates](updates.md) preserve the sequence of discoveries.

1. **Find the constraint.** A route through every cell looks promising,
   until the clock runs out. Snake Lab allows 100 moves per unit of
   current length, counted from the start of the game. A length-three
   snake starts with 300 moves. A lap takes 400. In her first JavaScript
   comparison Astra reported zero wins in 100 games on the plain cycle
   and 100 wins with shortcuts.
2. **Give the snake a map.** Her [controller](model.py) numbers every
   cell along a single loop. It weaves across 19 columns and uses the
   remaining column to return to the start. Knowing the initial position,
   it can track the head and tail along that loop.
3. **Learn what the food signals mean.** [Replay](replay.py) keeps the
   latest 64 windows of four observations. The [trainer](training.py)
   skips terminal transitions and averages immediate rewards for each
   combination of four food-direction bits and four absolute directions.
   The resulting 16 × 4 table tells the controller which moves tend to
   bring it closer to food. The code supplies the route and shortcut rules.
4. **Cut across the loop.** Two neighbouring squares can be far apart
   along the route. For example, from the starting square (10, 10) the
   square directly below is 19 steps ahead on the loop. A right turn
   reaches it in one move. The controller limits such jumps so it stays
   behind the tail and avoids skipping the nearest possible food location
   consistent with the learned directions. When the [length reading](../reference/snake-lab/snakelab/game/GameState.py)
   saturates at 127, it follows the loop one cell at a time. If it loses
   track of the route, it chooses among safe moves using the reward table.
5. **Predict the transition.** Astra reproduced the exploration schedule
   and reported checking it against the archived games. She then supplied
   Python, settings and predictions for both a short check and the full runs.
   We reviewed the submission and ran the three modules unchanged.

## What the worker confirmed

The [short test](integration/runs/1970.json) used seed 1970 and faster
exploration decay. All three [predicted checkpoints](plan.md#recommended-first-run)
matched, down to the number of random actions. Its 46,320 moves and one
full board are separate from the three runs below.

| Game | Score | Moves | Random actions | Outcome |
|---:|---:|---:|---:|---|
| 1 | 0 | 72 | 62 | Wall |
| 65 | 78 | 2,329 | 1 | Self-collision |
| 66 | 397 | 24,887 | 0 | Board filled |

The [full configuration](config.json) restored the original decay.
Each seed ran 1,500 games with the same source and settings.

| Seed and report | Best through game 1,483 | Game 1,484 | Games 1,484–1,500 won | Total moves |
|---:|---:|---:|---:|---:|
| [1970](runs/1970.json) | 146 | 397 | 17 of 17 | 897,987 |
| [42137](runs/42137.json) | 115 | 397 | 17 of 17 | 862,710 |
| [8675309](runs/8675309.json) | 95 | 397 | 17 of 17 | 886,690 |

Why the same game on three seeds? The probability of a random action
started at 0.85 and fell by a factor of 0.99546 after each game.
[Snake Lab](../reference/snake-lab/snakelab/nn/EpsilonAlgo.py) sets it
to zero below [0.001](../reference/snake-lab/snakelab/constants/DEpsilon.py).
Game 1,483 started just above that threshold. Game 1,484 started at zero.
Every earlier game recorded at least one random action. Every game from
that point on ran uninterrupted. The timing follows the schedule. It
doesn't tell us when the reward table became sufficient to win.

Across **4,500 games** and **2,647,387 moves**, the median score was
**12**, the mean was **20.218** and 381 games scored zero. The 51 wins
took between 22,130 and 26,000 moves each, with a median of 23,657.
A perfect peak and a modest typical score describe the same runs.

## What the evidence supports

- The worker confirmed the predictions on these seeds under these rules.
  The result leaves open whether the controller wins on every food sequence.
- Astra also reported testing extra seeds, 1,024 food sequences and versions
  with learning or shortcuts disabled. Those [comparisons](plan.md#what-contributed-to-the-result)
  come from her JavaScript reproduction. We have no independent Python
  measurements isolating the contribution of either component.
- The configuration says `rnn` and the model inherits from `torch.nn.Module`.
  The submitted code has no trainable neural weights. The earlier result
  Astra called the “archived RNN” also used a [fixed sweep](../uc06-04/model.py)
  and [no training](../uc06-04/training.py). Its 14.33 cannot serve as a
  neural-network baseline. The earlier records remain intact.

## Research record

One supervised session used **3,579,484 tokens** and **US$3.57** of
US$5. The [session totals](usage.json) include 3,460,888 cached input
tokens. The US$3.36 in Astra’s reply was an interim reading. The
[accounting note](../../docs/up/experiment-evaluation.md#uc-06-10--one-supervised-session)
explains why the shared receipt lacked counters at capture.

The [brief](prompt.md), [progress messages](updates.md), [final answer and
feedback](plan.md#feedback-on-ax3l), Python files, settings and worker
reports are preserved together. The [offline checks](../../tests/test_evaluation_scoring.py)
compare the prompt and answer digests, the submitted code blocks, and
the source hashes in the reports. The read-only dashboard reader also
matched all 4,500 scores to the Snake Lab database.
