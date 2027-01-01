# Ax3l 6.x evaluation · Request the default baseline

[UC-05](../docs/up/UC-05.md) · [Observed result](default-0.0.0/result.json)

This first iteration checks the Snake Lab 4.x prototype API while the
harness and server contract are evolving. The [evaluation plan](../docs/up/experiment-evaluation.md)
covers later experiment design. This check needs no inference, account,
deployed server or existing experiment data.

## Run once

Use the local Snake Lab checkout at v4.0.5 with its Linux CPU test
environment, Bubblewrap and MariaDB tools. From the Ax3l checkout run

```sh
lab=/opt/dev/snake-lab
PYTHONPATH="$lab" "$lab/venv/bin/python" -B evaluation/run_baseline.py
```

[The driver](run_baseline.py) creates a private, temporary MariaDB instance
with TCP disabled and uses Snake Lab’s E1 catalogue fixture. It calls
`Catalogue.register` for each source, reads it back from a second connection
and fills in the three returned version IDs in [the request](default-0.0.0/config.json).
It calls `Experiment.run` once. Snake Lab inspects and executes the sources
in isolated workers. The temporary catalogue disappears on exit.

The JSON output contains the resolved request, environment, episode rows
and summary. Success requires four ordered episodes, matching move and reward
totals, high score, final loss and evidence of training. A zero score is valid.
This exercises the local Python API only. Managed submission, durable
simulation IDs and subsequent retrieval still need a separate trial.

## What default 0.0.0 means

The version identifies this set of client examples. Each Snake Lab
catalogue assigns its own positive integer IDs. The examples adapt
[Patrick Loeber’s MIT-licensed Python code](https://github.com/patrickloeber/snake-ai-pytorch/tree/7ea69e6b79c59db731d8befc9ec174b075efc808)
under the [original licence](default-0.0.0/LICENSE).

- [Model](default-0.0.0/model.py) combines wall and body danger in the
  newest frame and maps the 24 observations to the original 11 flags.
  It retains the 256-unit ReLU layer and reorders the three action values.
- [Replay](default-0.0.0/replay.py) draws uniformly from up to 100,000
  transitions. Each transition carries four frames padded within its own
  episode. The smoke test uses eight samples per batch.
- [Training](default-0.0.0/training.py) uses the same network for the
  next-state estimate, Adam at 0.001, mean squared error and a discount
  of 0.9. Snake Lab calls the trainer once per episode. Loeber also trains
  after each move and accepts partial batches.

Snake Lab owns the 20 × 20 board, collision rules and exponential exploration
schedule. Distance rewards are disabled. The current schema requires
sequence-model settings even for a custom model. The registered network
ignores the RNN settings, target update rate and gradient limit. Four
episodes at seed 1970 test execution only. They cannot establish learning
quality or equivalence to the standalone game.
