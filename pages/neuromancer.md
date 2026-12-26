---
title: "The Neuromancer experiment with Ax3l 3.x"
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-neuromancer
---

On December 6, a small language model suggested reducing the training batch
size from 60 to 44. The Snake agent's best game improved from **47 to 58**.
When SnakeLab trained another agent with the same settings and a different
random seed, its best game scored **43**.

Can a language model use the results of past games to choose better
training settings? And when it finds a promising change, how much of the
improvement survives a fresh start?

[Explore the data](#the-data) · [Ax3l 3.x experiment and guides]({{ '/ver3.x/' | relative_url }})

[![SnakeLab's saved board for simulation 6099, with a high score of 58.]({{ '/pages/images/neuromancer/run-6099.png' | relative_url }})]({{ '/pages/images/neuromancer/run-6099.png' | relative_url }})

*The saved board from simulation 6,099. Only one of its 1,500 games
scored 50 or more. The median game scored 7.*

## How the experiment worked

SnakeLab trained the player on a 20 × 20 board. Each simulation gave it
1,500 games. Ax3l judged a configuration by the **highest score in any one
of those games**. A single exceptional game could decide which settings
carried forward.

The local language model, Qwen 3.5 4B, received a description of the current
settings and earlier results as text. Ax3l chose which setting to revisit
next. The model proposed a value, and Ax3l checked that it was legal and
hadn't already been tried in that configuration.

One round covered hidden layer size, sequence length, batch size, learning
rate, the discount factor and two pairs of related settings. The pairs
controlled how often the player explored and how it was rewarded
for moving toward or away from food.

Ax3l kept the candidate only when it beat the current high score. This
winner became the *golden configuration*. After nine complete rounds without
an improvement, Ax3l changed the random seed and trained again with the
winning settings. That score became the new baseline.

## What changed on the board

On seed 2045 the baseline was 43. Reducing the learning rate from 0.0033
to 0.003 brought the best game to 45. The model then proposed a hidden
layer size of 104. SnakeLab required a multiple of 16, so Ax3l rejected
the proposal and asked again. The model chose 112. That run scored 55.

The report below shows only the settings that won. The rejected proposal
is still in the Ax3l event log at event 135769. That distinction matters
when evaluating how much help the language model needed.

[![The golden configuration log shows the baseline of 43 and the two changes that raised it to 45 and 55.]({{ '/pages/images/neuromancer/golden.png' | relative_url }})]({{ '/pages/images/neuromancer/golden.png' | relative_url }})

*Read the top three rows from the bottom up. The report puts the most recent
decision first. The Change column shows the old value followed by the new one.*

## What happened when the seed changed?

Two different paths reached 58 during the 3.x phase. In each case SnakeLab
later repeated the winning settings with the next seed. The run numbers
below are the IDs in the SnakeLab database.

| Training change | Best game before | Winning run | Same settings on the next seed |
| --- | ---: | --- | --- |
| Adjust the initial exploration rate and its decay | 49 | 58 on seed 1996 (run 3,062) | 42 on seed 1997 (run 3,127) |
| Reduce batch size from 60 to 44 | 47 | 58 on seed 2027 (run 6,099) | 43 on seed 2028 (run 6,167) |

Across the 54 seed changes where Ax3l 3.x recorded both the previous
winner and the new baseline, the new baseline was lower 53 times.
The old score had an advantage.
It was the best result selected over many attempts, while the new baseline
had just one attempt. A drop alone can't tell us whether a setting helped.

[![The accepted high score repeatedly rises on a seed and falls at a seed change.]({{ '/pages/images/neuromancer/final-history.png' | relative_url }})]({{ '/pages/images/neuromancer/final-history.png' | relative_url }})

*The original report includes the full history. The 3.x phase starts near
simulation 2,400. Purple dots mark seed changes. The line follows the
winning configuration, so it can fall when the seed changes.*

## What we learned

Ax3l could run the whole loop unattended, reject duplicate proposals and
keep enough detail to reconstruct why a setting changed. It could find
high-scoring games repeatedly. Its choice of score also made it easy to
reward a lucky game.

There was no parallel run with fixed settings or random suggestions.
The software changed during the experiment, and each decision depended on
earlier results. The history can't tell us how much credit belongs to the
language model or whether the typical game improved.

For a stronger test, train the original and proposed settings on the same
set of fresh seeds. Keep the game budget equal and record the median game
score alongside the best one. That would let us ask whether the player
usually does better and whether it can still produce an exceptional game.

## The data

Neuromancer ran this experiment from **September 15 to December 26, 2026**.
The first submission marked 3.x was on October 17. The examples above use
only 3.x submissions. The archive retains the earlier records so readers
can trace how the starting configuration was chosen.

| Scope | Completed simulations | Games in completed simulations | Best game |
| --- | ---: | ---: | ---: |
| Ax3l 3.x | 5,577 | 8,365,500 | 58 |
| Full archive | 7,957 | 11,935,500 | 58 |

[![Final dashboard showing SnakeLab idle with 7,977 submissions, 11,935,500 games and a current high score of 55.]({{ '/pages/images/neuromancer/final-dashboard.png' | relative_url }})]({{ '/pages/images/neuromancer/final-dashboard.png' | relative_url }})

*The dashboard counts all 7,977 submissions. The table excludes 18
cancelled and two failed simulations. The last run scored 43, leaving
55 as the score to beat on the final seed.*

There is a gap at ID 414, so the last run has ID 7,978. One failed
simulation (7,848) reports 1,335 games but has 1,334 game records.
All completed runs have 1,500 game records and a matching high score.

The software installed at the end of the experiment was
[Ax3l 3.1.1 (Yohkoh)](https://github.com/NadimGhaznavi/ax3l/releases/tag/v3.1.1)
and [SnakeLab 2.1.0 (Zond)](https://github.com/NadimGhaznavi/snake-lab/releases/tag/v2.1.0).

### Using the archive

You can [read the illustrated report offline](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/neuromancer.html)
or download both databases to explore the results yourself.

| MariaDB export | What to look for |
| --- | --- |
| [Ax3l (16.3 MiB)](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/ax3l-2026-12-26.sql.gz) | Prompts, model replies, proposals, rejections, comparisons and the history of accepted configurations |
| [SnakeLab (308.5 MiB)](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/snakelab-2026-12-26.sql.gz) | Training settings, run status, individual game scores, moves, loss and saved high-score boards |

Verify the files against [SHA256SUMS](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/SHA256SUMS)
and follow the [restore instructions](https://github.com/NadimGhaznavi/ax3l/releases/download/v3.1.1/README.md)
on a disposable MariaDB 11.8 instance. The dumps recreate tables in the
databases named `ax3l` and `snakelab`, replacing any tables of the same name.

[Download the queries behind the examples]({{ '/pages/neuromancer.sql' | relative_url }})

To follow one decision across both databases, find a `simulation_submitted`
event in `ax3l.events`. Its `process_id` matches the `run_id` in
`snakelab.simulation_runs`, `configurations` and `simulation_episodes`.
Use `ax3l_version` on the submission to select the 3.x runs. The
`project_version` in SnakeLab identifies SnakeLab itself.

[Documentation index]({{ '/' | relative_url }})
