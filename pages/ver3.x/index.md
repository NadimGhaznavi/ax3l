---
title: "Did the snake get better?"
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-v3-home
permalink: /
---

On a machine called Neuromancer, we gave a small language model a
coaching job. Could it study past games and choose better training
settings for a Snake player?

Two different choices produced a high score of **58**. When we kept
the winning settings and trained fresh players, their best games
scored **42** and **43**.

[See the winning game](#winning-game){: .btn}
[Explore the data](#data){: .btn}

## How the experiment worked
{: #the-neuromancer-experiment}

SnakeLab trained the player. The coach,
[Qwen 3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B), ran locally
and saw the training settings and past scores as text. It never
steered the snake.

Ax3l 3.x ran **5,577 complete simulations** on Neuromancer between
October 17 and December 26, 2026. Each simulation gave a player 1,500
games on a 20 × 20 board. That added up to **8,365,500 games**.

1. **Choose a change.** Ax3l picked the next setting or pair of settings
   in a fixed order. Qwen proposed values. Ax3l checked the rules and
   asked again if the proposal was invalid or duplicated an earlier trial.
2. **Play 1,500 games.** SnakeLab trained a new player. If its best
   game beat the standing record for that seed, Ax3l kept the new
   settings as its *golden configuration*.
3. **Try a fresh start.** A seed sets the starting point for the random
   choices in training. After nine full rounds without a new record,
   Ax3l changed the seed and trained another player with the winning
   settings. Its best game set the score to beat for that seed.

The first player to reach 58 did so after Qwen changed how often the
snake tried a random move and how quickly that probability fell during
training. The second reached 58 after a change to the batch size.

[![Two runs reached 58 from previous highs of 49 and 47. With fresh seeds their best games scored 42 and 43.]({{ '/pages/images/neuromancer/two-paths.svg' | relative_url }})]({{ '/pages/images/neuromancer/two-paths.svg' | relative_url }})

*Read each row from left to right. The run numbers identify simulations
in the SnakeLab database. Between the middle and right columns, Ax3l tried
other changes without beating 58.*

## One game decided the winner
{: #winning-game}

On December 6, Qwen suggested reducing the batch size from 60 to 44.
That meant sampling fewer sequences of past moves for each training
update. On seed 2027 the record jumped by 11 points. Across all 1,500
games, the average rose by just **0.13 points**.

| SnakeLab run | Batch size | Average game | Best game |
| --- | ---: | ---: | ---: |
| 6035 | 60 | 8.91 | 47 |
| 6099 | 44 | 9.04 | 58 |
| 6167, fresh seed | 44 | 8.19 | 43 |

[![SnakeLab’s saved board for run 6099 shows the snake at the end of its 58-point game.]({{ '/pages/images/neuromancer/run-6099.png' | relative_url }})]({{ '/pages/images/neuromancer/run-6099.png' | relative_url }})

*The board SnakeLab saved for run 6099. Only one game reached 50 points.
The median score was 7.*

The choice of score mattered. One exceptional game was enough for
Ax3l to keep the smaller batch size. To find out how the player
usually performed, we had to look at the other 1,499 games too.

## What the winning scores leave out

On seed 2045, a small reduction in the learning rate raised the record
from 43 to 45. Next, Qwen suggested a hidden layer with 104 units.
SnakeLab required a multiple of 16. Ax3l caught the error and asked
again. Qwen came back with 112, and the next record was **55**.

[![The golden configuration log shows the baseline of 43, then the learning rate change at 45 and the hidden layer change at 55.]({{ '/pages/images/neuromancer/golden.png' | relative_url }})]({{ '/pages/images/neuromancer/golden.png' | relative_url }})

*Read the first three rows from the bottom up. The rejected value of
104 appears in Ax3l event 135769. This screen shows only the choices
that made it through.*

## Why did the score keep falling?

[![The high score climbs in steps and often drops at the purple marks where Ax3l changed seeds.]({{ '/pages/images/neuromancer/final-history.png' | relative_url }})]({{ '/pages/images/neuromancer/final-history.png' | relative_url }})

*The history screen covers the entire experiment. The 3.x records
begin near simulation 2,400. Purple dots mark fresh starts.*

We could trace **54 seed changes** with a 3.x record on both sides.
In 53 cases the fresh start scored lower. The old record had many
chances to win. The new player got one simulation. Even if the settings
worked equally well on both seeds, that selection rule gave the old
record an advantage.

Ax3l could run the search unattended, correct invalid proposals and
leave a record of how a suggestion became a training run. We still
don't know how much Qwen helped. We had no parallel run that kept the
settings fixed or picked changes at random.

A useful follow-up would give the original and proposed settings the
same game budget on the same set of previously unused seeds. Recording
both the median and the best game would let us distinguish a player that
usually scores higher from one that occasionally has a spectacular game.

## Explore the data
{: #data}

The complete archive runs from **September 15 to December 26, 2026**.
It includes the earlier trials that shaped the starting settings for
3.x. At shutdown Neuromancer ran
[Ax3l 3.1.1 (Yohkoh)](https://github.com/NadimGhaznavi/ax3l/releases/tag/v3.1.1)
and [SnakeLab 2.1.0 (Zond)](https://github.com/NadimGhaznavi/snake-lab/releases/tag/v2.1.0).

- [Ax3l database (16.3 MiB)](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/ax3l-2026-12-26.sql.gz) · Read the prompts, model replies and decisions, including rejected proposals.
- [SnakeLab database (308.5 MiB)](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/snakelab-2026-12-26.sql.gz) · Inspect the training settings, game scores and saved boards.
- [Illustrated report (offline HTML)](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/neuromancer.html) · Read the results and archive notes without installing MariaDB.

Check the [file hashes](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/SHA256SUMS)
and follow the [restore instructions](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/README.md)
on a **disposable MariaDB 11.8 instance**. The exports replace tables
in the `ax3l` and `snakelab` databases.

Start with the [example queries](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/neuromancer.sql).
To isolate 3.x, filter Ax3l's `simulation_submitted` events by
`ax3l_version LIKE '3.%'`. To check the batch size example above,
run this query against the restored SnakeLab database.

```sql
SELECT r.id, COUNT(*) AS games,
       ROUND(AVG(e.score), 2) AS average_game,
       MAX(e.score) AS best_game
FROM snakelab.simulation_runs AS r
JOIN snakelab.simulation_episodes AS e USING (run_id)
WHERE r.id IN (6035, 6099, 6167)
GROUP BY r.id
ORDER BY r.id;
```

<a id="project-documentation"></a>

## Original 3.x guides
{: #guides}

These guides describe the software as it worked during the experiment.

- **Follow a decision** · [Runtime behaviour]({{ '/pages/runtime-behaviour/' | relative_url }}) · [Prompts]({{ '/pages/snake-lab-prompts/' | relative_url }}) · [Screenshot gallery]({{ '/pages/gallery/' | relative_url }})
- **Explore the system** · [Architecture]({{ '/pages/architecture/' | relative_url }}) · [SnakeLab integration]({{ '/pages/snake-lab/developer/' | relative_url }}) · [LLM security]({{ '/pages/llm-security/' | relative_url }})
- **Recreate the environment** · [Setup]({{ '/pages/env-setup/' | relative_url }}) · [Project scripts]({{ '/pages/scripts/' | relative_url }}) · [Source at v3.1.1](https://github.com/NadimGhaznavi/ax3l/tree/v3.1.1)

[Current Ax3l documentation]({{ site.url }}/)
