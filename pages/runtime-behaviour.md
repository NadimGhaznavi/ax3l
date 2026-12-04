---
title: Runtime Behaviour
author_profile: true
classes: wide
layout: single
---

![Ax3l Logo](/pages/images/ax3l.png)

Ax3l operates continuously, conducting a series of experiments aimed at improving the performance of the Snake Lab AI. Each simulation consists of 1,500 training episodes.

---

## The Experimental Cycle

When a new experiment is initialized, Ax3l runs a simulation using the default Snake Lab configuration. The resulting configuration and high score establish the initial **golden configuration**.

Ax3l then begins its experimental cycle:

1. Select the next simulation view.
2. Present the LLM with the configuration and simulation data.
3. Ask the LLM to formulate a hypothesis and select new parameter values.
4. Validate the proposed configuration.
5. Run the simulation.
6. Compare the results against the golden configuration.
7. Ask the LLM to evaluate the results against its hypothesis.
8. Repeat.

Each experiment begins with the current golden configuration. The LLM may modify multiple parameters within the active view.

---

## Simulation Views

The four simulation views provide different perspectives of the Snake Lab AI and its training environment.

Each round consists of four experiments, one for each view, presented in a randomized order.

| View | Tunable Parameters |
| :--- | :--- |
| Reward Signals | Food, wall collision, snake collision, empty space, closer-to-food and farther-from-food rewards, gamma |
| Architecture | Hidden size, encoder layers, dropout, sequence length |
| Training | Learning rate, batch size, sequence length, gamma |
| Exploration | Initial epsilon, epsilon decay, EpsilonNice probability and steps |

Some parameters are shared between views. Each experiment is conducted independently, allowing the LLM to explore these parameters from different perspectives.

### Reward Signals

Examines the relationship between reward signals and the behaviour of the Snake Lab AI.

![Reward Signals](/pages/images/reward-signals.png)

### Architecture

Examines the relationship between the neural network architecture and learning performance.

![Architecture](/pages/images/architecture-parms.png)

### Training

Examines learning performance and training loss.

![Training](/pages/images/training.png)

### Exploration

Examines the relationship between the exploration strategy and learning performance.

![Exploration](/pages/images/exploration.png)

Simulation comparison images use orange to represent the reference simulation and blue to represent the candidate simulation. Score percentiles and aggregated metrics are calculated over consecutive windows of 150 episodes.

---

## Selection and Evaluation

Each experiment consists of two LLM conversations.

| Conversation | Purpose | LLM Submission |
| :--- | :--- | :--- |
| Selection | Formulate a hypothesis and select parameter values | Hypothesis and configuration |
| Evaluation | Determine whether the simulation results support the hypothesis | Observations |

During selection, the LLM receives the current configuration, simulation data and historical results from the 20 most recent scored simulations for the current seed.

If the active view produced the current golden configuration, its winning hypothesis, observations and comparison image are also provided.

Duplicate configurations are rejected before a simulation is submitted.

---

## Golden Configuration

The high score achieved during a simulation determines whether the candidate configuration replaces the golden configuration.

| Candidate High Score | Outcome |
| :--- | :--- |
| Higher than golden | Promote candidate and reset the seed rotation counter |
| Equal to golden | Retain golden and increment the counter |
| Lower than golden | Retain golden and increment the counter |

The golden configuration provides the starting point for subsequent experiments.

---

## Seed Rotation

To reduce the risk of optimizing exclusively for a particular random seed, Ax3l periodically rotates the seed.

After 16 consecutive simulations without an improvement in the high score:

1. Increment the random seed.
2. Run the current golden configuration using the new seed.
3. Establish a new golden baseline.
4. Reset the seed rotation counter and clear the view-specific comparison history.
5. Resume the experimental cycle.

Seed rotation does not modify any other configuration parameters. The new baseline becomes the golden configuration regardless of its high score.

---

## Experiment Persistence

The experimental state is saved to the database, allowing Ax3l to resume an experiment following a service restart or system interruption.

Simulation results, hypotheses, observations, LLM conversations, configuration changes and performance metrics are retained for analysis.

---

[Back](/)
