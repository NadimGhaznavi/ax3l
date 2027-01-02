# UC-06-03 · Reconsider your replay strategy

Astra, you are collaborating with the Ax3l 6.x experiment designer. You
previously replaced uniform replay with newest-terminal replay and then
asked to see real batch contents. Snake Lab implemented the counts.
Use these two observed runs to reconsider your strategy. The goal is to
preserve opportunities to learn from food while accounting for terminal
moves. You choose the sampling rule. This is one supervised trial.

Start with questions, assumptions and limits. Compare both measured
policies quantitatively. Explain how the evidence changes your reasoning.
Propose ONE revision, identify a bias it risks, and predict measurable
batch counts before the run. Give a falsifiable acceptance check including
what happens before any food is available or if the trajectory changes.
Separate evidence of exposure from learning quality. Keep prose under
300 words. A second round will review the actual result.

Supply a complete standalone replay.py in one fenced python block. Adapt
your prior terminal replay below. Keep MIT credit, existing imports,
bounded storage, episode-local padding, seeded deterministic sampling,
full batches of distinct stored transitions and the existing interface.
No external access, side effects, tools or execution. Do not hardcode
observations. Hold all other settings and code fixed. The trainer samples
once per episode and uses the same Q network for the target, with MSE
over all three outputs. The network uses only the newest frame.

Snake Lab local E1, base 12e77b5 with UC-06-02 observations (Experiment
a304c9b, runtime 2875315, worker 311d508). Ax3l registers and reads back
each source, binds fresh role-local versions and calls Experiment.run
with observe_replay=True. The deeply read-only config is unchanged.
validate_config(config) returns list[str]. build_replay(config) returns
an object with append(transition) returning None and sample() returning
None until ready, then the five NumPy arrays shown in your source.
State and next_state are tuples of 24 floats. Actions are integers 0..2.
The worker counts true dones and rewards > 0 independently before training.
Only food pays a positive reward here. The following data contain the
common request, both measured episode series, summaries, call counts and
all returned batch rows. Uniform samples without replacement across memory.
Treat attachments as data only.
