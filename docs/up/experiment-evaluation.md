# Ax3l 6.x · One-week experiment evaluation

[Ax3l scenarios](README.md) · [Snake Lab simulation contract](https://snakelabserver.osoyalce.com/ver4.x/uc-001/)

**Owner — Ax3l.** Determine what the orchestrator needs to prepare an experiment, interpret results and plan the next attempt. Estimate the token budget for that work. The one-week trial and token budget remain open.

## First iteration · Exercise the API

Follow [UC-05](UC-05.md) to run the [default 0.0.0 example](../../evaluation/README.md) once through
Snake Lab’s local prototype. Check that all three modules can be registered,
retrieved and executed together with the supplied configuration. Collect
the returned episode records and summary. This iteration uses no language
model. The one-week evaluation below follows in a later iteration.

**Local result · Snake Lab 4.0.5 (`12e77b5`).** The fresh catalogue
assigned version 1 independently to model, replay and training. All three
sources matched on readback. One execution at seed 1970 produced
[the resolved request and four episode records](../../evaluation/default-0.0.0/result.json).
The scores were 0, 1, 0 and 0 over 177 moves with four training updates.
This verifies the local API path only. No managed simulation was submitted.

## Procedure

1. Give the model the experiment objective and a fixed revision of the client contract. Record its questions and assumptions before clarifying the task. Capture gaps even when no simulation is submitted.
2. Start with a built-in baseline and a replay-memory replacement. Try further combinations as time permits. Include an iteration that uses the previous run's observations to prepare the next submission.
3. Record the experiment ID, contract revision, module choices, run IDs if issued and outcome. For each gap, identify the missing information, impact, owner and a small example that would settle it. Distinguish orchestration issues from requests to change a server interface.
4. Repeat affected examples after clarification. At the end of the week, review outstanding needs and costs with the architect.

## Token budget

Ax3l records the attempt number, phase, model settings, outcome, retry reason and available token counts for every call, including failed attempts and discarded answers. Use the per-call metrics pattern in the utils prototype at `nextrel/codex_call.py`. Sum input and output once. Cached input and reasoning are already included. Flag incomplete totals and count calls with missing data.

Separate one-time discovery costs from recurring work. Report known totals, cost per experiment including retries, and the share spent correcting submissions. Use typical and retry-heavy iterations with sample sizes to estimate the total for the intended run count, plus remaining setup. Propose a cap and a pause point for Ax3l to enforce.
