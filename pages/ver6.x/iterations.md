---
title: "Snake Lab rewrite · Iteration plan"
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-ver6-iterations
permalink: /ver6.x/iterations/
description: "Snake Lab Server and Ax3l 6.x · Unified Process draft for review"
---
{% include ver6-nav.html %}

**Current position — Inception, I1.** The first requirements draft is in `ff0a94b`. The client can supply any combination of three learning modules. The experimenter decides what works. Assume the [BMOps services]({{ '/ver6.x/deployment/' | relative_url }}#services-requested-from-bmops) are available for design. Demonstrating isolation and measuring its cost remain open.

## Planning basis

The value of the rewrite is that a researcher can vary one algorithm without forking Snake Lab or adopting a particular orchestrator. The smallest demonstration is an independent client submitting [A and B]({{ '/ver6.x/uc-001/' | relative_url }}) with the same settings, then reconnecting to [read both runs]({{ '/ver6.x/uc-002/' | relative_url }}). Comparing scores is the client's choice. A contract error must be distinguishable from an unsuccessful learning strategy.

The plan follows *The Unified Software Development Process*, local BMForge reference collection, chapters 8–9 (realizations and deployment), §§12.5.2 and 12.8 (risk and reassessment), chapters 13–16 (phase work) and §17.1 (milestones). Each iteration revisits requirements, analysis, design, implementation and test as needed. Each ends in a review of evidence and a revised plan. Only the evaluation week has a fixed duration. Scope and estimates for later iterations depend on the preceding review.

## Inception

**I1 · One week to specify a usable experiment.** The architect and evaluator run the [Astra evaluation]({{ '/ver6.x/' | relative_url }}#one-week-requirements-evaluation). Start with A and B. Ask an independent client author to interpret the same contract. Record every assumption needed to prepare a submission and interpret results. At this stage use a paper walkthrough or recorded example wherever execution is unavailable. Distinguish mock exchanges from actual runs. Never execute submissions on the workstation to fill an evidence gap.

- At the start, freeze the contract revision for the first comparison. Capture missing imports, input fields, response data and questions asked before submission.
- Midweek, try a second module combination, an omitted role, an invalid signature and a valid but deliberately unhelpful model. Check whether feedback is actionable without rating the algorithm. Record caller-side tokens, including failed attempts. Record requirements for separate, disposable check and run environments with the platform owner.
- At review, replay a corrected submission against the revised contract. Report the gaps still open, cost range and sample sizes. Decide whether the draft runtime, storage needs and intended client audience justify E1. Feed any gaps into the BMOps service design.

**Life Cycle Objectives milestone.** The architect agrees on system scope, core scenarios, limits of validation, cost envelope, major risks and a credible candidate architecture. Decide whether observation and control belong in the release. Record any missing evidence before committing to elaboration. This milestone is open.

## Elaboration

| Iteration | Risk and working increment | Evidence for review |
| --- | --- | --- |
| E1 · Admit a replacement | Demonstrate the BMOps isolation contract with a disposable checker and a fresh execution environment. Exercise [UC-001]({{ '/ver6.x/uc-001/' | relative_url }}) with an independent client, one built-in baseline, one supplied replay module and a bad signature. | Refusal produces no run. The valid submission uses exactly the selected versions. Prove check state is discarded, permissions and resource limits hold, and unavailable isolation prevents loading. Stop supplied-code work if the platform cannot enforce this. |
| E2 · Recover a run | Join execution to durable [UC-002]({{ '/ver6.x/uc-002/' | relative_url }}) retrieval. Exercise a lost reply, a service restart and a wrong-shaped model result after acceptance. Measure startup, step throughput, memory and result volume on representative hardware. | One logical submission yields one run across retries. A fresh client reads the original configuration and recorded episodes. A failed run remains distinct from a completed zero-score game. Review measured capacity and cost with the architect. |

**Life Cycle Architecture milestone.** Require an executable, integrated demonstration in a representative approved environment, recorded isolation evidence and a revised construction estimate. An unresolved execution boundary, unacceptable throughput or missing recovery path sends the affected scenario back through analysis and design. The documentation alone cannot close this milestone.

## Construction

| Iteration | Increment | Evidence for review |
| --- | --- | --- |
| C1 · Complete the contract | Integrate all eight module combinations, dependency diagnostics, client documentation and result retrieval. | Independent client exercises A–H and refusal cases. Retrieve two revisions with the same module name. Verify the recorded identities and episode data, irrespective of score. |
| C2 · Operate under contention | Exercise concurrent clients, bounded work, retention and interruption. Add [observation]({{ '/ver6.x/uc-003/' | relative_url }}) and [control]({{ '/ver6.x/uc-004/' | relative_url }}) only if retained at review. | Two clients cannot mix data or control each other's runs without authority. Confirm behavior under load and during replacement of a worker. If included, test disconnect and cancellation racing completion. |

**Initial Operational Capability milestone.** Review an integrated candidate, client migration path, support instructions, residual risks and evidence against agreed workload limits. Advance only when an independent beta user and operator can exercise and recover the core flow.

## Transition

**T1 · Rehearse and adopt.** After the release checkpoint and separate approval, use BMOps to deliver the candidate to the intended K3s environment. Run A and B through the approved client path. Verify the active revision and recovery across a rollout. Rehearse restoration with retained data. Repeat failed cases after fixes. The operator records delivery evidence and the owner accepts or disputes the application outcome.

**Product Release milestone.** Require user acceptance, operating and recovery evidence, disposition of open defects and a support owner. Carry deferred scenarios into the next cycle. No deployment, release or evaluation is implied by this plan.

## Review record

| Review | Evidence so far | Next decision |
| --- | --- | --- |
| I1 preparation | Four use cases and eight combinations documented. Current built-ins and the Codex prototype supplied examples. No Astra trial, cost measurement or live platform test. | Architect reviews contract gaps and budget after the week. Use the requested services to guide BMOps work for E1. |

At each review record the revision, environment, expected and observed result, remaining exposure, responsible person and change to the next iteration. Keep completed observations separate from proposed tests.

---

[Ax3l home]({{ '/' | relative_url }}) · [UP overview]({{ '/ver6.x/' | relative_url }}) · [Source at 3bed92a](https://github.com/NadimGhaznavi/snake-lab/blob/3bed92a5d205180683b4acff71689a6bffa64a83/docs/up/iterations.md)
