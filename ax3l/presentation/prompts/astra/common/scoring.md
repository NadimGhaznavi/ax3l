{% set seeds = "three" if scoring.seed_count == 3 else scoring.seed_count -%}
For one experiment,
the score is the arithmetic mean of the {{ seeds }} individual simulation high
scores from {{ "{:,}".format(scoring.epochs) }} epochs each with {{ seeds }} distinct master seeds. A
simulation's high score is the most food eaten in any one episode.
You can run shorter simulations whenever you want. They do not count
toward the metric. You decide what to do.
