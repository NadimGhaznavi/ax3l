# Ax3l · Project model

[Analysis](analysis.md) · [Design](design.md) · [Browse locally](README.md#browse-the-project-model) · [Baseline](UC-05.md) · [Dashboard](UC-04.md)

An experiment designer can run the 6.x baseline on a workstation.
A dashboard viewer reads a published experiment snapshot. The local
baseline produces JSON and leaves the published dashboard unchanged.

```json bmuml
{
  "type":"use-case",
  "title":"Run a baseline or read a published experiment",
  "subject":{"id":"ax3l","name":"Ax3l"},
  "actors":[
    {"id":"designer","modelId":"actor/designer","name":"Experiment designer"},
    {"id":"viewer","modelId":"actor/viewer","name":"Dashboard viewer"}
  ],
  "useCases":[
    {"id":"baseline","modelId":"UC-05","name":"Run the default baseline"},
    {"id":"dashboard","modelId":"UC-04","name":"Read a current experiment dashboard"}
  ],
  "relationships":[
    {"id":"request","type":"association","source":"designer","target":"baseline"},
    {"id":"read","type":"association","source":"viewer","target":"dashboard"}
  ]
}
```
