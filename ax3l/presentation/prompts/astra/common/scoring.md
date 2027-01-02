{% set seeds = "three" if scoring.seed_count == 3 else scoring.seed_count -%}
Your performance will be measured by the average high score achieved across {{ seeds }} independent simulations of the same implementation and configuration, each running for {{ "{:,}".format(scoring.epochs) }} epochs with a different master seed.

One epoch is one complete game of Snake. A simulation's high score is the greatest number of food items eaten in any one game.

You're free to conduct shorter simulations whenever you wish. These won't count towards your measured performance.
