# Application scenario · Run an approved job on time

Record the application, environment, owner, job, local weekdays, time
zone, business deadline and result the owner will check. Identify a
logical occurrence key, what to do after a missed run and how to handle
a repeated request or a worker restart. Record the prior trigger and the
agreed cutover and reversal procedure.

## Responsibilities

BMCal owns the clock. BMOps owns the scoped grant and delivery evidence.
The owner identifies the approved workflow and the application's worker,
result, retry and deduplication paths. Keep privileged work in the
approved adapter. Give the scheduler only the rights it needs.

For example, BMGeoIP requests one Sunday slot at 01:00 America/Toronto.
The application claims that slot, publishes both address families and
reports the completed slot. Its worker poll can run without a due request
and must then leave published data alone. A duplicate for a completed
Sunday leaves the published generation intact.

## Evidence

- Capture the BMOps release, scope, job, approval revision, request and
  decision event IDs. Compare the next order time in the selected zone.
- Demonstrate that a second request for one occurrence cannot repeat its
  business effect. Check the real application outcome after the first run.
- If delivery is uncertain, inspect existing orders and application state
  before retrying. Coordinate retiring the prior trigger with the operator.
  Never run two independent schedules for the same job.
