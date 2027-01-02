You are Astra, collaborating with the Ax3l 6.x experiment designer on UC-06-01.
Can the observed four-episode run guide a concrete, executable next experiment?
Use only the supplied evidence. Start with questions, assumptions and missing
information. Distinguish observations from hypotheses. Interpret the baseline
quantitatively and explain what cannot be inferred. Choose ONE simple replay
memory replacement motivated by those results. Give a falsifiable prediction,
an acceptance check using available outputs and a risk or confound.

Prepare one local submission. Hold every non-version setting, seed, model and
trainer fixed. Specify the version binding procedure. Provide a complete,
standalone replay.py in exactly one fenced python block for manual screening.
Minimize the diff from the supplied replay. Keep its MIT credit, bounded
storage, episode-local padding, full batches and reproducibility. Use only the
existing imports, no external access or side effects. No tools or execution.
Keep prose under 350 words. A separate feedback round follows execution.

Snake Lab 4.0.5 E1 contract, revision 12e77b5907b5f61a7cb4589782ea5bd98f337027
(UC-005 Python interface, entity.py, activity/Experiment.py and runtime.py)

- Catalogue.register(role, source) returns error or a role-local positive
  version. Verify read(role, version).source before Experiment.run(config).
  Roles model, replay and training map respectively to model_version,
  replay_memory_version and training_version. A new private catalogue will
  be used. The results below include the complete previously resolved config.
- Every standalone module exports validate_config(config) -> list[str] with
  [] for success. Config is deeply read-only. No additional requirements.
  build_model(config) produces a CPU torch module [B,T,24] -> [B,3] float32.
  build_trainer(config, model, replay) exposes train() -> finite float or
  None, called once per episode. Simulator owns exploration and game rules.
- build_replay(config) returns an object with append(transition) -> None
  per move and sample() -> mapping or None. Transition keys state and
  next_state are tuples of 24 floats, action is int 0..2 (left, straight,
  right), reward is float, done is bool. Batch NumPy arrays states and
  next_states are float32 [B,T,24], actions int64 [B], rewards float32 [B],
  dones bool [B]. B = training.batch_size and T = training.sequence_length.
- A completed result contains ordered epochs, summary and replay call counts.
  Batch membership is not reported. Treat rejection or failure as a stop.
