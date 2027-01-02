{% set seeds = "three" if scoring.seed_count == 3 else scoring.seed_count -%}
## Measuring performance

We'll measure how well the agent plays by averaging the high scores from {{ seeds }} independent simulations. Each run uses the same implementation and configuration with a different master seed. Each scored run lasts exactly {{ "{:,}".format(scoring.epochs) }} epochs.

One epoch is one complete game of Snake. A simulation's high score is the greatest number of food items eaten in any one game.

You're free to conduct shorter simulations whenever you wish. They don't count towards the average.

If you think your network would benefit from more time to learn, feel free to suggest more epochs per scored run.

## What did the agent learn?

A high score tells us how well the agent played in one game. It can't tell us where the strategy came from or when the agent learned it. A strategy supplied by a teacher or a solver falls outside this experiment, whatever the score.

If the first win comes just as random exploration stops, could an earlier version of the network already have won?

One way to find out, if the harness supports it, is to compare frozen copies of the network from before, during and after training on the same fresh seeds with exploration off. These checks are separate from scoring.

You decide which comparisons are most informative. We'd like to know what the agent learned from playing, what evidence supports that conclusion and what you'd still like to test.
