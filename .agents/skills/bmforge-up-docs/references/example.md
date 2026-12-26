# UC-07 · Reschedule a collection

Worked example for a fictional dispatch application. The sample paths
illustrate links from `docs/up/UC-07.md`. Replace them with real project paths.
The [design workflow](usdp/design.md) shows the order of events when the
driver leaves while the editor is open.

**Intent** — The dispatcher may change a collection time until the driver
starts the route. Assume the architect approved this rule in decision D-04.
The interaction below is a proposed design.

## Use case

A dispatcher opens a scheduled collection and chooses a new time. The
dispatcher and driver should then see the same new time. If the driver
has already left, the old time must remain and the dispatcher must see why.

## Analysis

The dispatch boundary receives the proposal. Rescheduling coordinates
the change to a Collection with the state of its Route. The driver and
dispatcher both depend on the accepted time. An import offers another
way to propose a time, so it shares D-04.

## Design

The editor submits the proposed time through the application's HTTP boundary.
The scheduling activity requests a conditional update through the schedule
interface. It checks route state at write time, so a stale view cannot
overwrite a departure recorded while the editor was open.

An open route allows the schedule to commit 10:00. If the driver
has left, the schedule refuses the write. The editor restores 09:00
and tells the dispatcher why the proposed change failed.

<details>
<summary>Change the collection time · BMUml sequence</summary>

```json bmuml
{
  "type": "sequence",
  "title": "Change the collection time",
  "lifelines": [
    {"id": "dispatcher", "name": "Dispatcher"},
    {"id": "editor", "name": "Editor"},
    {"id": "scheduling", "name": "Scheduling"},
    {"id": "schedule", "name": "Schedule"}
  ],
  "messages": [
    {"id": "m1", "from": "dispatcher", "to": "editor", "label": "Move collection to 10:00"},
    {"id": "m2", "from": "editor", "to": "scheduling", "label": "Submit time and collection ID"},
    {"id": "m3", "from": "scheduling", "to": "schedule", "label": "Change time if route is open"},
    {"id": "m4", "from": "schedule", "to": "scheduling", "label": "Committed 10:00", "kind": "reply"},
    {"id": "m5", "from": "scheduling", "to": "editor", "label": "Confirm 10:00", "kind": "reply"},
    {"id": "m6", "from": "editor", "to": "dispatcher", "label": "Show saved time", "kind": "reply"},
    {"id": "m7", "from": "schedule", "to": "scheduling", "label": "Route started, still 09:00", "kind": "reply"},
    {"id": "m8", "from": "scheduling", "to": "editor", "label": "Return refusal", "kind": "reply"},
    {"id": "m9", "from": "editor", "to": "dispatcher", "label": "Restore 09:00 and explain", "kind": "reply"}
  ],
  "fragments": [
    {"operator": "alt", "operands": [
      {"guard": "route open", "messageIds": ["m4", "m5", "m6"]},
      {"guard": "route started", "messageIds": ["m7", "m8", "m9"]}
    ]}
  ]
}
```

</details>

## Artifacts

In the application page, write actual links such as the following.

```markdown
- [Timeline editing](components/timeline.md) owns the displayed result.
- [Scheduling activity](../../dispatch/activity/Reschedule.py) decides the response.
- [Schedule interface](../../dispatch/interface/ScheduleDb.py) owns the conditional write.
- [Scenario tests](../../tests/test_reschedule.py) exercise both route states.
```

The timeline page links back with `[UC-07](../UC-07.md)`. Searching for
`ScheduleDb.py` finds the decision even when the source file has no comments.

## Acceptance and gap

- Before departure, move a collection from 09:00 to 10:00. Reload both views.
  Both must show 10:00. Planned, not run.
- Open the editor at 09:00, record departure, then submit an edit to 10:00.
  Both views must retain 09:00 and the editor must explain the rejection.
  Planned, not run.

Suppose inspection finds only a browser-side check. Record the missing
write-time guard as a gap against D-04. Keep the approved rule intact.
A documentation-only iteration ends with that finding.
