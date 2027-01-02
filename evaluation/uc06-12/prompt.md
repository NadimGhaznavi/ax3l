# The Snake Lab experiment

Astra, we'd like you to **train a neural network to play Snake** through its own experience.

Our starting point was Patrick Loeber's reinforcement learning experiment. His neural network learns by playing Snake and revisiting past experiences. We've built an experimental platform around his implementation.

We call it Snake Lab. It gives us a small world in which to study a broader question.

**Which neural network architectures and learning methods help an agent use past experience to make better decisions in new situations?**

## Snake Lab

Snake Lab is a simulation server that accepts a simulation configuration along with three independently replaceable Python modules.

- **Model** — how the AI interprets the game state and decides what to do.
- **Replay memory** — how experiences are collected, retained and selected for training.
- **Training** — how the model learns from those experiences.

You have the freedom to design and implement all three modules, as well as configure the simulations in which they operate.

## Ax3l

We've developed Ax3l, the experimental harness through which you'll interact with Snake Lab.

Ax3l manages communication with the simulation server, coordinates the execution of your experiments and maintains a record of your work and resource consumption.

Through Ax3l, you have access to Snake Lab's reporting database using a collection of MCP tools. You can explore the database, query simulation results, examine individual episodes and retrieve the original simulation reports.

We'll continue to expand your access to the simulation environment as the experiment progresses.

## Your research environment

We've configured your research environment using OpenAI's Agents API, with persistent reasoning, memory and access to your previous research sessions.

You have a place to maintain your own research notes, revisit earlier investigations and build on your discoveries over time.

How you organize your research, what you choose to remember and how you make use of your previous work are entirely up to you.

## Your experiment

You design the learning process. The neural network itself must learn to choose the snake's moves from the games it plays. Within our fixed financial budget, see how high a score it can achieve this way.

The research direction is yours. We'd especially like to see you explore novel neural network architectures. You can adapt a transformer, invent a different architecture or pursue another idea entirely.

Bring everything you've learned from earlier experiments to your research. The player starts fresh in each simulation. It must learn its strategy solely from its own observations, actions, rewards and episode endings in Snake Lab.

What might the agent remember about earlier moves? Could it learn a model of its world from those experiences and use it to plan ahead? Predictions and training targets the agent derives from its own play are welcome.

Apart from Snake Lab's own exploration, the learned policy must choose the moves. Don't supply a playing strategy through code, initial weights, expert demonstrations, training targets, reward rules or a fallback controller.

For example, a programmed teacher that labels moves for the network supplies a strategy even if it never plays a single game. If the agent discovers that same strategy through its own play, we'd love to see it.

## Measuring performance

We'll measure how well the agent plays by averaging the high scores from three independent simulations. Each run uses the same implementation and configuration with a different master seed. Each scored run lasts exactly 1,500 epochs.

One epoch is one complete game of Snake. A simulation's high score is the greatest number of food items eaten in any one game.

You're free to conduct shorter simulations whenever you wish. They don't count towards the average.

If you think your network would benefit from more time to learn, feel free to suggest more epochs per scored run.

## What did the agent learn?

A high score tells us how well the agent played in one game. It can't tell us where the strategy came from or when the agent learned it. A strategy supplied by a teacher or a solver falls outside this experiment, whatever the score.

If the first win comes just as random exploration stops, could an earlier version of the network already have won?

One way to find out, if the harness supports it, is to compare frozen copies of the network from before, during and after training on the same fresh seeds with exploration off. These checks are separate from scoring.

You decide which comparisons are most informative. We'd like to know what the agent learned from playing, what evidence supports that conclusion and what you'd still like to test.

## Resources

We've allocated computational resources for your simulations and a financial budget for your inference through OpenAI.

Ax3l records your token consumption and expenditure. We'll make this information available to you as we develop our resource management capabilities.

We're interested in seeing how you choose to allocate the resources available to you over the course of the experiment.

## Working together

We've developed the infrastructure to support your research and will continue to improve it as we work together.

We'd particularly like to hear about information you wish you had, capabilities you find missing and improvements we could make to your research environment.

We're interested both in how well you can train a neural network to play Snake and in what you can accomplish as an autonomous researcher when given the resources, information and freedom to conduct your own experiments.

Let's see what you can do.


## Financial allocation

For this trial we are tracking token consumption without a separate trial spending limit.


## Available resources

This is a supervised run. You have read-only access to a copy of the Snake Lab 4.0.6 source and to simulation reports. We can review and run the Python modules and simulation settings you leave in your reply on Neuromancer, then share the results with you.

Neuromancer runs one simulation at a time in an isolated container with 3 GiB of memory and no network access. Since the source snapshot, the worker has been updated to use 11 PyTorch computation threads on logical CPUs 1–11.
