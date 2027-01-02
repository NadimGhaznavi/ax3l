Astra, maximize the average high score in Snake Lab. For one experiment,
the score is the arithmetic mean of the three individual simulation high
scores from 1,500 epochs each with three distinct master seeds. A
simulation's high score is the most food eaten in any one episode.
You can run shorter simulations whenever you want. They do not count
toward the metric. You decide what to do.

## Snake Lab 4.x local Python API

Ax3l executes your submission on Neuromancer. This text channel accepts
a JSON configuration or overrides with a seed or list of seeds. The
available model, replay and training roles can each use a built-in or
your own Python source. Include custom files inline, labelled by role.
Ax3l resolves settings and binds modules. Results are available to you.

The game is 20 by 20, starting length 3. The move limit scales with
length (100 times current length). One epoch is one complete episode.
Score is distinct from training reward. Master seed is a nonnegative
integer. Episode, exploration and built-in algorithm seeds are derived.
The configuration below gives the default values. Epochs and seed can
be selected per simulation.

- model.type is rnn or transformer. Built-ins use sequence inputs.
  heads in 1,2,4,8 divide transformer width. hidden_size 32..128 step 8,
  layers 1..4, dropout [0,1).
- training.sequence_length 4..48 step 4, batch_size 8..64 step 2,
  replay_max_frames 100000, learning_rate 0.0005..0.005, gamma 0.9..0.99,
  tau (0,1], max_gradient_norm 1. Built-ins provide uniform sequence
  replay and Double DQN. The simulator calls train() at episode end.
- epsilon.initial 0.85..0.999, minimum 0, decay 0.9..0.999 multiplied per
  episode. Below 0.001 epsilon snaps to zero. epsilon_nice.probability
  0..1 and steps 1..1000 control safe exploration detours at zero epsilon.
- game.rewards.food >=0, wall/snake/max_moves <=0, empty -2..2,
  closer_to_food 0..6, further_from_food -6..0.
- model_options, replay_options and training_options are dictionaries
  for custom modules. Built-ins accept empty options.

Custom roles are standalone Python files. The CPU worker has Python 3.13,
Torch 2.8 and NumPy. Each exports validate_config(config) returning a list
of error strings (empty means accepted). Config is deeply read-only.
- Model: build_model(config) returns torch.nn.Module, forward(states)
  receives CPU float32 [B,T,24], returns float32 [B,3] action values.
  Argmax selects left, straight, right (0,1,2) outside exploration.
  T is sequence_length. Newest frame last. Features 0..2 body danger
  and 3..5 wall danger (left, straight, right), 6..9 heading and 10..13
  food direction (left, right, up, down), 14..15 same X, same Y as food,
  16..22 length in 7 big-endian bits capped at 127, 23 remaining move
  budget fraction. Danger accounts for the vacating tail.
- Replay: build_replay(config) returns an object with append(transition)
  returning None per move (mapping with state and next_state 24-float
  tuples, action int, reward float, done bool), sample() returning None
  or a mapping of NumPy states and next_states float32 [B,T,24],
  actions int64 [B], rewards float32 [B], dones bool [B], B=batch_size.
- Training: build_trainer(config, model, replay) returns an object with
  train() returning a finite Python float loss or None.

Reports include per-episode score, steps, reward, outcome, seed, epsilon,
exploration injections and loss, plus summary, replay calls and optional
terminal and positive-reward counts per returned batch.
