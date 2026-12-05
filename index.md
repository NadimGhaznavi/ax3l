---
title: The Ax3l Project
author_profile: true
layout: single
---

![Ax3l Logo](/pages/images/ax3l.png)

The **Ax3l Project** explores a fundamental question:

*"Can an AI autonomously improve another AI's performance by systematically tuning its model and training environment?"*

The project uses [Qwen 3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B), a relatively small, locally hosted large language model (LLM), to conduct an ongoing series of reinforcement learning experiments.

---

## The Experimental Environment

The [Snake Lab Server](https://snakelabserver.osoyalce.com) provides the experimental environment. It houses a reinforcement learning agent that learns to play the classic game of Snake.

The server accepts a configuration defining the neural network's hyperparameters, training settings, reward signals and exploration strategy. It runs a training simulation and stores the resulting performance metrics in a database.

The two AI systems serve distinct roles:

- **Snake Lab AI:** Learns to play Snake through reinforcement learning.
- **Ax3l LLM:** Conducts experiments to improve the Snake Lab AI's performance.

Rather than learning to play the game itself, the Ax3l LLM investigates which configurations enable the Snake Lab AI to learn more effectively.

---

## The Experimental Process

Ax3l presents the LLM with four complementary views (model, training, exploration, and rewards) of the experimental environment and simulation results. These views combine text and visual data and are presented in a randomized order.

The LLM evaluates the results of the previous simulation against its hypotheses. It then formulates new hypotheses and proposes changes to the configuration for the next simulation.

The experimental cycle consists of:

1. **Evaluate:** Examine the results of the previous simulation and determine whether they support the hypotheses.
2. **Hypothesize:** Formulate new hypotheses about how performance might be improved.
3. **Configure:** Select hyperparameter values to test those hypotheses.
4. **Validate:** Validate the proposed configuration.
5. **Simulate:** Submit the configuration to the Snake Lab Server and run a new training simulation.
6. **Compare:** Compare the simulation results against the current accepted configuration.
7. **Repeat:** Use the accumulated experimental observations to inform subsequent experiments.

The high score achieved during a simulation serves as the primary optimization metric. Random seed rotation provides opportunities to explore different training conditions and reduces the risk of optimizing exclusively for a particular seed.

The experimental cycle operates autonomously, allowing the LLM to systematically explore the configuration space without any human intervention; the LLM is cast in the role of a scientist conducting experiments and the human is cast in the role of an observer.

---

## Evolution of the Experiment

This is the second iteration of the Ax3l experimental framework. The [first iteration](/ver3.1.1/) demonstrated that an LLM could tune the Snake Lab AI's configuration. However, after establishing a baseline performance within the first 500 simulations, the LLM was unable to improve the Snake Lab AI's performance in any meaningful way.

The second iteration introduces several fundamental changes to the experimental framework.

| Feature | First Iteration | Second Iteration |
| :--- | :--- | :--- |
| LLM | Qwen 3.5 4B | Qwen 3.5 9B |
| Simulation feedback | Text only | Text and images |
| Experimental perspective | Individual parameters and predefined parameter groups | Four complementary simulation views |
| Tuning methodology | Round-robin | Randomized view order |
| Parameter selection | Individual parameters, with grouped tuning of epsilon and food reward values | Multiple related parameters within each view |
| Configuration space | Limited set of tunable parameters | Expanded set of tunable parameters |
| Experimental methodology | Parameter-driven optimization | Hypothesis-driven experimentation |

The second iteration is designed to provide the LLM with a more holistic view of the experimental environment, greater flexibility in exploring the configuration space, and additional tunable Snake AI parameters.

The fundamental research question remains unchanged: can an LLM autonomously improve the performance of a reinforcement learning system?

---

## Project Documentation

- [Ax3l Live](/live)
- [Environment Setup](/pages/env-setup)
- [Architecture](/pages/architecture)
- [Runtime Behaviour](/pages/runtime-behaviour)
- [Simulation Views](/pages/simulation-views)
- [Project Scripts](/pages/scripts)
- [LLM Security Architecture](/pages/llm-security)
- [Project Screenshots](/pages/gallery)
- [Ax3l on GitHub](https://github.com/NadimGhaznavi/ax3l)



