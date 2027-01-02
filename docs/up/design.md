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

## UC-06

For [UC-06-04](UC-06.md#uc-06-04--astra-directs-the-experiment), the
[driver](../../evaluation/run_experiment.py) registers Astra’s files and
compares the catalogue readback before submitting each seed to the
[isolated worker](../../evaluation/container/worker.sh). The
[scorer](../../evaluation/score_experiment.py) checks source digests,
settings, ordered episodes and summaries. It supplies both the feedback
observations and the [dashboard](UC-04.md#offline-6x-dashboard). Missing
seeds leave the KPI pending. Inconsistent reports stop the build.

### Agreed reporting boundary

Ax3l is the deterministic MCP client. It presents the service’s published
tools to Astra, forwards her calls, preserves replies and associates public
run identifiers with experiments. The existing inference bridge retains
its metering role. The dashboard consumes the same public data. Neither
consumer depends on Snake Lab’s private tables or database credentials.

The services have separate storage and release lifecycles, even on one
container host. The UC-06-04 checkout imports and temporary catalogue
describe the prototype only. The target [interaction](UC-06.md#simulation-data-access)
does not require access to a Snake Lab checkout. The dashboard still
uses the saved reports. UC-06-05 covers the client for Astra.

The [driver](../../evaluation/ask_astra.py) passes the discovered
functions separately from the [rendered prompt](#astra-prompt-management). The
[SSH client](../../ax3l/interface/SnakeLabMcp.py) initializes MCP over a
fixed stdio command and accepts only advertised read-only tools. The
server enforces its database grants. Descriptions, argument schemas and
optional fields come from the server. Ax3l adds no research instructions.

The [native bridge](../../ax3l/interface/Astra.py) uses the private
ax3l6 workstation registration and accounting adapter. It checks the
authenticated receipt before releasing a completed turn. With storage
disabled, Ax3l carries forward all provider output in memory, appending
each MCP result under its native call ID in order. A refusal is data for
Astra. Unknown tools, mismatched IDs, broken transports and unconfirmed
usage stop the session. No text is parsed for instructions. The original
one-shot command remains available.

### Managed sessions

[UC-06-07](UC-06.md#uc-06-07--managed-research-sessions) reuses the same
prompt renderer and accounting adapter. [Agents](../../ax3l/interface/Agents.py)
handles project authentication, store provisioning, session requests and
paginated items. [ManagedSession](../../ax3l/app/ManagedSession.py)
attaches the two project stores and the live native function definitions.
It checks the resolved configuration and returns MCP results only for
pending calls with matching turn and call identifiers. A repeated pending
action never triggers a second execution. A fresh SSH channel per reporting batch
allows long periods of reasoning without holding the reporting connection.
One new session per review gives a single cumulative accounting boundary.
An interrupted or uncertain request requires inspection before continuing.

### Astra prompt management

For [UC-06-06](UC-06.md#uc-06-06--manage-astras-prompts), the designer
owns two Markdown entry points. [AstraPrompts](../../ax3l/presentation/AstraPrompts.py)
renders the experiment or feedback template with strict undefined-variable
checks. The driver supplies the scorer’s eligibility constants and reads
trial files as data. A fresh Jinja2 environment captures each source as it
loads, including nested templates. Editing a file cannot change an ongoing
conversation.

Preview stops after rendering. A live session saves the exact text and
[render inputs](../../ax3l/entities/RenderedPrompt.py) before opening
the bridge. The template revision is the SHA-256 digest of the sorted
source mapping, so it also identifies uncommitted edits. The rendered
message has its own digest. MCP replies stay in the conversation and
never enter the template engine. Literal files still pass through unchanged.

For [UC-06-08](UC-06.md#uc-06-08--give-astra-the-research-brief),
[`experiment_prompt`](../../evaluation/ask_astra.py) reads the optional
trial files as literal text. When the designer selects results, it calls
[`current`](../../evaluation/score_experiment.py) and passes only the
submission name, KPI and per-run seed, epoch count and high score.
The [experiment layout](../../ax3l/presentation/prompts/astra/experiment.md)
renders the brief before the three optional
[trial sections](../../ax3l/presentation/prompts/astra/dynamic).
The managed flag controls the paragraph on persistent reasoning, memory
and history. Both preview and delivery resolve that flag before rendering.

### Read-only source copy

For [UC-06-09](UC-06.md#uc-06-09--inspect-a-copy-of-snake-lab),
[SourceCopy](../../ax3l/interface/SourceCopy.py) verifies the
[manifest](../../evaluation/reference.json) before a session opens.
Only files listed there enter the read-only mapping. A model-supplied
path is a key in that mapping. The process never opens a path from a call,
imports the copied code or checks a live source repository.

[The TOC template](../../ax3l/presentation/prompts/astra/common/snake-lab.md)
renders a single nested list with a direct link to every file. Each
session adds the selected defaults under `/defaults.json`. Only a request
for `/` returns the TOC. A known URL works immediately.

The driver and managed session add `kb_tool` to the discovered reporting
catalog. A name collision stops the session. This follows the local
reader in Ax3l v4.22.0, where `PageBrowser` served `kb_tool(url)`.
Each source call reads the same mapping throughout the conversation.
Only reporting calls need the remote client after catalog discovery.
Private records preserve the revision, defaults and actual tool responses.

The [update template](../../ax3l/presentation/prompts/astra/update.md)
renders the new message and any selected results. The designer chooses
when to open with the full brief and when to continue. The same stores
and native functions are available in either managed session.

### Earlier replay studies

[Analysis](analysis.md#uc-06--which-transitions-reached-training) separates
batch membership from loss. The [driver](../../evaluation/run_baseline.py)
requests counts outside the simulation configuration. Snake Lab measures
the validated batch once, before the trainer consumes it. Ax3l owns the
checks for this trainer, which calls sample once at each episode end.

```json bmuml
{
  "type":"design-class",
  "title":"UC-06 · Where is replay evidence checked?",
  "classes":[
    {"id":"client","modelId":"evaluation/run_baseline.py","name":"run_baseline.py","stereotype":"module",
     "operations":[{"id":"request","modelId":"UC-06","label":"request_baseline(…)"},
                   {"id":"validate","modelId":"replay/check","label":"check_replay_batches(…)"}]},
    {"id":"api","modelId":"snake-lab/experiment","name":"Experiment",
     "operations":[{"id":"run","label":"run(config, observe_replay=True)"}]},
    {"id":"batch","modelId":"replay/batch","name":"replay_batches[]","stereotype":"dict",
     "attributes":[{"id":"episode","label":"episode"},{"id":"sample","label":"sample"},
                   {"id":"size","label":"size"},{"id":"terminal","label":"terminal"},
                   {"id":"positive","label":"positive_reward"}]}
  ],
  "relationships":[
    {"id":"invoke","type":"dependency","source":"client","target":"api"},
    {"id":"return","type":"dependency","source":"api","target":"batch","label":"reports"},
    {"id":"inspect","type":"dependency","source":"client","target":"batch","label":"checks"}
  ]
}
```

The [sequence and refusal path](UC-06.md#observing-replay) reuse the
[UC-05 deployment](UC-05.md#where-does-the-baseline-run). No new service,
database table or model call is needed.
