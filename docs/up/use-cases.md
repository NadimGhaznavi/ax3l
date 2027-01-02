# Ax3l · Project model

[Analysis](analysis.md) · [Design](design.md) · [Browse locally](README.md#browse-the-project-model) · [Baseline](UC-05.md) · [Astra experiments](UC-06.md) · [Dashboard](UC-04.md)

The designer sets the objective. Astra chooses how to play and what
to run. Ax3l records the results and collects feedback on missing simulation
information. Viewers can open the private 6.x dashboard independently of
the published 5.x snapshot.

```json bmuml
{
  "type":"use-case",
  "title":"Run and review experiments or read the dashboard",
  "subject":{"id":"ax3l","name":"Ax3l"},
  "actors":[
    {"id":"designer","modelId":"actor/designer","name":"Experiment designer"},
    {"id":"astra","modelId":"actor/astra","name":"Astra"},
    {"id":"lab","modelId":"actor/lab","name":"Snake Lab"},
    {"id":"viewer","modelId":"actor/viewer","name":"Dashboard viewer"}
  ],
  "useCases":[
    {"id":"baseline","modelId":"UC-05","name":"Run the default baseline"},
    {"id":"review","modelId":"UC-06","name":"Run an experiment directed by Astra"},
    {"id":"dashboard","modelId":"UC-04","name":"Read a current experiment dashboard"}
  ],
  "relationships":[
    {"id":"request","type":"association","source":"designer","target":"baseline"},
    {"id":"compare","type":"association","source":"designer","target":"review"},
    {"id":"choose","type":"association","source":"astra","target":"review"},
    {"id":"serve","type":"association","source":"lab","target":"review"},
    {"id":"read","type":"association","source":"viewer","target":"dashboard"}
  ]
}
```
