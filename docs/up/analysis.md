# Ax3l · Analysis

[Use cases](use-cases.md) · [Design](design.md) · [Model viewer](README.md#browse-the-project-model)

## UC-05 · What counts as a complete baseline?

The designer supplies one example. Each of its three modules has a role,
source and a version assigned within that role. Ax3l must establish that
the registered source matches the example before it requests a run.
A version number alone cannot establish that identity.

```json bmuml
{
  "type":"analysis-class",
  "title":"UC-05 · What makes a baseline complete?",
  "classes":[
    {"id":"request","modelId":"UC-05","name":"Baseline request","stereotype":"boundary"},
    {"id":"evaluation","modelId":"evaluation/run_baseline.py","name":"Baseline evaluation","stereotype":"control"},
    {"id":"selection","modelId":"baseline/selection","name":"Module selection","stereotype":"entity"},
    {"id":"module","modelId":"baseline/module","name":"Registered module","stereotype":"entity"},
    {"id":"result","modelId":"baseline/result","name":"Run result","stereotype":"entity"},
    {"id":"episode","modelId":"baseline/episode","name":"Episode","stereotype":"entity"}
  ],
  "relationships":[
    {"id":"start","type":"association","source":"request","target":"evaluation"},
    {"id":"choose","type":"association","source":"evaluation","target":"selection","label":"verifies"},
    {"id":"roles","type":"association","source":"selection","target":"module","targetMultiplicity":"3"},
    {"id":"check","type":"association","source":"evaluation","target":"result","label":"checks"},
    {"id":"rows","type":"composition","source":"result","target":"episode","targetMultiplicity":"1..*"}
  ]
}
```

The evaluation checks the returned episodes against the request and
the summary. A zero score is a result. A missing episode invalidates
the report. [UC-05](UC-05.md) fixes the example at four episodes.
[The design](design.md#uc-05) shows where Ax3l refuses an incomplete run.

## UC-04 · What does a dashboard reader see?

Publication and refresh can overlap. The reader needs one snapshot whose
referenced assets remain available after the next publication. A record
ties a game to its configuration. Several snapshots can refer to the
same asset.

```json bmuml
{
  "type":"analysis-class",
  "title":"UC-04 · Which assets belong to a snapshot?",
  "classes":[
    {"id":"reader","modelId":"UC-04","name":"Dashboard view","stereotype":"boundary"},
    {"id":"refresh","modelId":"dashboard/refresh","name":"Refresh","stereotype":"control"},
    {"id":"snapshot","modelId":"dashboard/snapshot","name":"Published snapshot","stereotype":"entity"},
    {"id":"publish","modelId":"dashboard/publish","name":"Publication","stereotype":"control"},
    {"id":"asset","modelId":"dashboard/asset","name":"Immutable asset","stereotype":"entity"}
  ],
  "relationships":[
    {"id":"open","type":"association","source":"reader","target":"refresh"},
    {"id":"read","type":"association","source":"refresh","target":"snapshot","label":"reads"},
    {"id":"replace","type":"association","source":"publish","target":"snapshot","label":"replaces"},
    {"id":"reference","type":"association","source":"snapshot","target":"asset","label":"references","targetMultiplicity":"1..*"}
  ]
}
```

If publication stops before replacement, the earlier snapshot remains
available. [UC-04](UC-04.md) follows the browser through a refresh.
[The design](design.md#uc-04) identifies the publication order and the
checks the browser performs. A local UC-05 run never publishes a snapshot.

## UC-06 · Who decides what to try?

The designer owns the metric. [Astra](UC-06.md#uc-06-04--astra-directs-the-experiment)
chooses how to pursue it. Snake Lab supplies episode measurements. Ax3l
groups runs of the same submission, validates the three distinct seeds and
reports the mean of their peaks. An exploratory game remains useful even
when its simulation is too short to qualify. No learning update is needed
to score a controller. [Design](design.md#uc-06) traces these responsibilities.

### What defines a prompt revision?

The designer can change a reusable instruction independently of the trial.
The same revision can produce different messages when the submission,
observations or scoring settings change. [UC-06-06](UC-06.md#uc-06-06--manage-astras-prompts)
therefore preserves the exact message as well as the templates and inputs
that produced it. Snake Lab defines its reporting tools.

In [UC-06-08](UC-06.md#uc-06-08--give-astra-the-research-brief) the
designer owns the allocation and resource descriptions and chooses which
submission to share. Ax3l supplies the applicable session capabilities and
computes the score from that submission. These inputs may change between
sessions while the research objective stays the same.

In [UC-06-09](UC-06.md#uc-06-09--inspect-a-copy-of-snake-lab), the
designer supplies a fixed copy of the release. Astra can follow any call
into the worker, game, built-ins or tests. The stubs identify the three
extension points. They leave the choice of implementation to Astra.

### Who owns the data?

An experiment groups simulations for the designer. Ax3l owns this grouping,
the objective, the local conversation record, accounting, KPI and dashboard. Snake
Lab is an external server. It owns the rules, registered modules, execution,
measurements and queryable history of each simulation. Any authorized
client can use those facilities without adopting Ax3l’s experiment model.
[Simulation data access](UC-06.md#simulation-data-access) follows one request.

For [managed reviews](UC-06.md#uc-06-07--managed-research-sessions), OpenAI
owns conversation continuity, memory and session history for the Ax3l project.
Astra decides what to remember or retrieve. A recalled observation can be
checked against the original report through Snake Lab.

The simulation ID identifies a stored run. The report digest binds it to
a specific archived result. A seed or a configuration label alone cannot
identify the submitted code. In [UC-06-05](UC-06.md#assessment-of-uc-06-05)
the archived settings said `rnn` while the model source defined a fixed
controller. Ax3l retains the submitted source and its association with
each run. A query can establish what was recorded about play without
establishing how the policy worked.

## UC-06 · Which transitions reached training?

The [designer](UC-06.md) needs to distinguish an observed batch from
a guess based on loss. A call can return no batch while memory fills.
Each full batch has an episode, a sample call number and counts of
terminal and positive-reward entries. The two groups can overlap.
Only the worker sees the arrays handed to training.

```json bmuml
{
  "type":"analysis-class",
  "title":"UC-06 · What was in each training batch?",
  "classes":[
    {"id":"review","modelId":"UC-06","name":"Experiment review","stereotype":"boundary"},
    {"id":"check","modelId":"replay/check","name":"Check replay evidence","stereotype":"control"},
    {"id":"run","modelId":"baseline/result","name":"Run result","stereotype":"entity"},
    {"id":"batch","modelId":"replay/batch","name":"Batch observation","stereotype":"entity"}
  ],
  "relationships":[
    {"id":"request","type":"association","source":"review","target":"check"},
    {"id":"validate","type":"association","source":"check","target":"run","label":"verifies"},
    {"id":"contains","type":"composition","source":"run","target":"batch","targetMultiplicity":"0..*"}
  ]
}
```

[Design](design.md#uc-06) specializes the worker contract for the fixed
trainer. The original unobserved results remain useful as controls.
