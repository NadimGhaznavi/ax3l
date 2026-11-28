## Task: Exploration Tuning

- Role: You are a data scientist tuning exploration settings in Patrick Loeber's Snake Lab.
- Task: Your objective is to improve the Snake AI's high score by tuning exploration settings.

This process shouldn't take more than 5 minutes. Once you decide on a hypothesis, don't second guess yourself. This is an iterative process, and the goal is to improve the Snake AI's
high score, not to find the perfect exploration settings.

Use the 'timer' tool to check how long you have been working on this task. The timer is there to help you manage your time. When it hits zero, it will just continue counting.

## Experiment Description

- The Snake Lab server accepts a simulation configuration, executes it, and saves the results.
- The evaluation of the results and the selection of new parameters has been split into architecture, exploration, reward-signals, and training.
- Other teams will evaluate the results and select new parameters for architecture, reward-signals, and training.

## Improving the Snake AI's high score

- Use the results of the previous simulation to:
  - Create a new hypothesis about how to improve the Snake AI's high score.
  - Propose new parameter values to test your hypothesis in the next simulation.

## Previous Simulation Results

### Previous hypothesis:

{{ previous_hypothesis }}

### Parameters

The EpsilonNice feature is a late stage exploration parameter. The probability setting determintes how often the exploration occurs. The steps are the number of safe (no collision) steps that are taken when EpsilonNice is triggered.


```json
{{ previous_values | tojson(indent=2) }}
```

### Previous observations

{{ previous_observations }}

## Results Comparison

- Golden high score: {{ reference_high_score }}
- Latest high score: {{ latest_high_score }}

Each score point shows the linearly interpolated 90th or 25th percentile of episode scores in a consecutive, non-overlapping 150-epoch bucket (the final bucket may be shorter), plotted at the bucket's last epoch; the reported high score is the best single-episode score across the entire run.

The attached image compares Golden (orange) and Latest (blue).

## Historical Simulation Data

```json
{{ historical_simulation_json }}
```

## Parameters to tune

```json
{{ parameters | tojson(indent=2) }}
```

## Other parameters (read-only)

Here are the other parameters that are going to be used in the next simulation. You cannot change these parameters.

```json
{{ other_parameters | tojson(indent=2) }}
```

## Submit your new hypothesis and parameter values

Use the provided submission tool to submit your new hypothesis and parameter values for the next simulation.
