---
title: Architecture
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-architecture
---

The Ax3l Project runs on [Debian Linux](https://debian.org) and uses [systemd](https://systemd.io/) to manage its services.

The Ax3l server asks LlamaSrv for a proposal, sends a training run to Snake Lab
and saves the experiment in MariaDB. The reporting server reads the results
and requests game replays. The watchdog monitors both Ax3l services.

[![The watchdog supervises both servers. Only the Ax3l server requests inference. Both servers use Snake Lab and MariaDB.]({{ '/pages/images/architecture.svg' | relative_url }})]({{ '/pages/images/architecture.svg' | relative_url }})

[Full-size diagram]({{ '/pages/images/architecture.svg' | relative_url }}) · [Service management](#service-management) · [Reporting server](#reporting-server)

## System Components

| Component | Responsibility |
| :--- | :--- |
| Ax3l Server | Experimental orchestration |
| LlamaSrv | LLM inference |
| Snake Lab Server | Reinforcement learning and simulation |
| MariaDB | Data persistence |
| Reporting Server | Experiment visualization and reporting |
| Watchdog | Service monitoring and recovery |

## Ax3l Server

The Ax3l Server orchestrates the experimental process.

- Manages the experimental lifecycle.
- Constructs LLM prompts and generates simulation comparison images.
- Processes LLM responses using native function calls.
- Submits configurations to the Snake Lab Server.
- Manages the golden configuration and seed rotation.
- Persists experimental state and records events.

See [Runtime Behaviour]({{ '/pages/runtime-behaviour/' | relative_url }}) for details of the experimental process.

## LlamaSrv

[LlamaSrv](https://llamasrv.osoyalce.com/) is an independently managed application that provides locally hosted LLM inference through an OpenAI-compatible HTTP API.

Ax3l uses [Qwen 3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B), an open-weight language model developed by Alibaba.

Model provisioning, inference configuration and service management are the responsibility of LlamaSrv.

## Snake Lab Server

The [Snake Lab Server](https://snakelabserver.osoyalce.com) provides the reinforcement learning environment.

- Validates simulation configurations.
- Trains the Snake Lab AI.
- Executes training simulations.
- Records simulation results and performance metrics.
- Provides captured high-score games.

The Snake Lab Server operates independently of Ax3l.

## MariaDB

[MariaDB](https://mariadb.org/) provides persistent storage for the experimental environment.

| Database | Contents |
| :--- | :--- |
| Ax3l | Experimental state, hypotheses, observations, LLM conversations, events and reporting data |
| Snake Lab | Simulation configurations, training data and simulation results |

Persistent experimental state allows Ax3l to resume its work following a service restart or system interruption.

## Reporting Server

The Reporting Server provides a web-based interface for observing the experiment.

- Current experimental state and progress.
- LLM prompts, responses, hypotheses and observations.
- Simulation configurations and results.
- High-score history and score distributions.
- Animated high-score games.
- LLM token usage and timing metrics.
- Filterable event logs.

The Reporting Server reads experimental and simulation data from MariaDB and retrieves captured games from the Snake Lab Server using ZeroMQ.

Reporting operates independently of the experimental decision-making process.

See [Project Screenshots]({{ '/pages/gallery/' | relative_url }}).

## Watchdog

The Watchdog monitors the Ax3l Server and Reporting Server and restarts failed services using systemd.

Services are checked every 10 seconds. Recovery attempts are recorded in the systemd journal.

LlamaSrv and Snake Lab Server are managed independently.

## Service Management

Ax3l manages three systemd services:

| Service | Systemd Unit |
| :--- | :--- |
| Reporting Server | `reporting-server.service` |
| Ax3l Server | `ax3l-server.service` |
| Watchdog | `watchdog.service` |

Services start in the order listed above and stop in reverse order.

See [Project Scripts]({{ '/pages/scripts/' | relative_url }}) for service management commands.

[Documentation index]({{ '/' | relative_url }})
