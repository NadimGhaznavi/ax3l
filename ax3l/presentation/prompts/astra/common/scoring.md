{% set seeds = "three" if scoring.seed_count == 3 else scoring.seed_count -%}
We'll measure your performance by averaging the high scores from {{ seeds }} independent simulations. Each run uses the same implementation and configuration with a different master seed. We currently score runs of {{ "{:,}".format(scoring.epochs) }} epochs each.

One epoch is one complete game of Snake. A simulation's high score is the greatest number of food items eaten in any one game.

You're free to conduct shorter simulations whenever you wish. These won't count towards your measured performance.

If you think your network would benefit from more time to learn, feel free to suggest more epochs per scored run.
