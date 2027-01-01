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
