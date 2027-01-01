# Ax3l · Design

[Use cases](use-cases.md) · [Analysis](analysis.md) · [Model viewer](README.md#browse-the-project-model)

## UC-05

[The evaluation driver](../../evaluation/run_baseline.py) coordinates
three Snake Lab interfaces. After each registration it uses a separate
reader to verify the source. Only a complete selection reaches
`Experiment.run`. The diagram labels Python modules and mappings
explicitly so they can be distinguished from runtime classes.

```json bmuml
{
  "type":"design-class",
  "title":"UC-05 · How does Ax3l verify a request?",
  "classes":[
    {"id":"driver","modelId":"evaluation/run_baseline.py","name":"run_baseline.py","stereotype":"module",
     "operations":[{"id":"submit","modelId":"UC-05","label":"request_baseline(…)"}]},
    {"id":"catalogue","modelId":"snake-lab/catalogue","name":"Catalogue",
     "operations":[{"id":"register","label":"register(role, source)"}]},
    {"id":"reader","modelId":"baseline/module","name":"CatalogueDb",
     "operations":[{"id":"read","label":"read(role, version)"}]},
    {"id":"config","modelId":"baseline/selection","name":"config","stereotype":"dict",
     "attributes":[{"id":"model","label":"model_version"},{"id":"memory","label":"replay_memory_version"},{"id":"trainer","label":"training_version"}]},
    {"id":"experiment","modelId":"snake-lab/experiment","name":"Experiment",
     "operations":[{"id":"run","label":"run(config)"}]},
    {"id":"result","modelId":"baseline/result","name":"result","stereotype":"dict",
     "attributes":[{"id":"status","label":"status"},{"id":"rows","modelId":"baseline/episode","label":"epochs[]"},{"id":"summary","label":"summary"}]}
  ],
  "relationships":[
    {"id":"assign","type":"dependency","source":"driver","target":"catalogue"},
    {"id":"verify","type":"dependency","source":"driver","target":"reader"},
    {"id":"resolve","type":"dependency","source":"driver","target":"config"},
    {"id":"execute","type":"dependency","source":"driver","target":"experiment"},
    {"id":"report","type":"dependency","source":"experiment","target":"result","label":"returns"}
  ]
}
```

The [sequence](UC-05.md#design) shows the refusal path. The
[client tests](../../tests/test_evaluation_baseline.py) give each role
a different version, change a source and interrupt the result in turn.
The [deployment](UC-05.md#where-does-the-baseline-run) places the worker
outside the process that reads the catalogue.

## UC-04

[LiveDashboardExport](../../ax3l/app/reporting/LiveDashboardExport.py)
prepares the chart and game assets. [LiveExportStore](../../ax3l/interface/LiveExportStore.py)
writes them before replacing `dashboard.json`. The
[browser](../../live/snapshot.js) checks the snapshot and resolves
asset URLs against the approved origin.

```json bmuml
{
  "type":"design-class",
  "title":"UC-04 · How does a refresh survive publication?",
  "classes":[
    {"id":"export","modelId":"dashboard/publish","name":"LiveDashboardExport",
     "operations":[{"id":"publish","label":"publish()"}]},
    {"id":"store","modelId":"dashboard/store","name":"LiveExportStore",
     "operations":[{"id":"write","modelId":"dashboard/asset","label":"asset(body, suffix, folder)"},{"id":"replace","label":"publish_dashboard(snapshot)"}]},
    {"id":"snapshot","modelId":"dashboard/snapshot","name":"dashboard.json","stereotype":"document",
     "attributes":[{"id":"time","label":"exported_at"},{"id":"records","label":"records[]"},{"id":"plots","label":"plots_url"}]},
    {"id":"client","modelId":"dashboard/refresh","name":"snapshot.js","stereotype":"script",
     "operations":[{"id":"load","modelId":"UC-04","label":"loadSnapshot()"},{"id":"validate","label":"readSnapshot(data)"},{"id":"resolve","label":"assetUrl(value)"}]}
  ],
  "relationships":[
    {"id":"save","type":"dependency","source":"export","target":"store"},
    {"id":"writeJson","type":"dependency","source":"store","target":"snapshot","label":"replaces"},
    {"id":"readJson","type":"dependency","source":"client","target":"snapshot","label":"fetches"}
  ]
}
```

The [read sequence](UC-04.md#reader-goal-and-design) follows the HTTPS
requests. The [publication tests](../../tests/test_live_dashboard.py)
exercise concurrent publication and preservation of the previous snapshot.
