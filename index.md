---
title: Can one AI help another play Snake?
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-home
permalink: /
---

One agent plays Snake. A second studies the games and suggests how to train the player.
Ax3l runs each experiment, compares high scores and gives the results back to the
local language model for its next attempt.

[Watch Ax3l Live]({{ '/live/' | relative_url }}){: .btn}
[How it works]({{ '/pages/runtime-behaviour/' | relative_url }}){: .btn}

![An orange snake winds across the board toward a blue apple.]({{ '/pages/images/snake.svg' | relative_url }})

## Inside the experiment

What happens if the snake earns a larger reward for moving closer to food?
[Qwen 3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B) can propose a change,
then study the scores and plots from [Snake Lab](https://snakelabserver.osoyalce.com).
A tie or a higher score makes the new settings the starting point for the next experiment.

- [Simulation views]({{ '/pages/runtime-behaviour/' | relative_url }}#simulation-views) · See what the model learns from rewards, architecture, training and exploration.
- [Gallery]({{ '/pages/gallery/' | relative_url }}) · Read the plots and compare record runs.
- [The Neuromancer experiment]({{ '/ver3.x/' | relative_url }}) · Follow the two runs that scored 58 and explore the Ax3l 3.x guides.
- [Neuromancer data and methods]({{ '/pages/neuromancer/' | relative_url }}) · Trace decisions from model replies to game records and download both databases.

## Ax3l 6.x in development

Explore the [Snake Lab use cases and interactive UML diagrams]({{ '/ver6.x/' | relative_url }}).
Follow an experiment from a client’s Python submission through isolated
execution on K3s and retrieval of the recorded games.

## Project guides

**Run Ax3l** · [Environment setup]({{ '/pages/env-setup/' | relative_url }}) · [Debian setup]({{ '/pages/os-setup/' | relative_url }}) · [Service scripts]({{ '/pages/scripts/' | relative_url }})

**Explore the system** · [Architecture]({{ '/pages/architecture/' | relative_url }}) · [LLM security]({{ '/pages/llm-security/' | relative_url }}) · [Event log]({{ '/pages/events/' | relative_url }})

**Develop** · [Snake Lab integration]({{ '/pages/snake-lab/developer/' | relative_url }}) · [Coding guidelines]({{ '/pages/coding-guidelines/' | relative_url }}) · [Source on GitHub](https://github.com/NadimGhaznavi/ax3l)
