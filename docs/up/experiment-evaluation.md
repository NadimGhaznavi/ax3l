# Ax3l 6.x · One-week experiment evaluation

[Ax3l scenarios](README.md) · [Snake Lab simulation contract](https://snakelabserver.osoyalce.com/ver4.x/uc-001/)

**Owner — Ax3l.** Determine what the orchestrator needs to prepare an experiment, interpret results and plan the next attempt. Estimate the token budget for that work. The one-week trial and token budget remain open.

## Current procedure

1. Give Astra the [experiment prompt](../../ax3l/presentation/prompts/astra/experiment.md)
   with the [trial inputs](../../evaluation/README.md#preview-offline).
   The designer may supply [allocation, resources and selected results](../../evaluation/README.md#share-current-trial-details).
   Keep the [source copy and defaults](../../evaluation/README.md#read-only-snake-lab-copy)
   available on demand. Use [updates](../../evaluation/README.md#continue-a-managed-experiment)
   for later managed messages.
   Astra trains a neural network to choose the snake's moves. She chooses
   the architecture, training method, modules, settings, seeds and run lengths.
   No rationale or predictions are required.
   She can suggest a longer scoring run if the network needs more time to
   learn. A proposal alone leaves the current scoring rule in place.
2. Run her submission in isolation. Preserve the original prompts, replies,
   settings, sources, outcomes and usage. Keep shorter explorations visible.
3. For a given submission, take the highest score in each of three completed
   simulations of exactly 1,500 epochs on distinct master seeds. Their
   arithmetic mean is the KPI. Short runs never enter it. A missing seed
   leaves it pending. See [UC-06-04](UC-06.md#acceptance-for-uc-06-04).
4. Share measured results. In a separate metered call invite Astra to
   identify [missing simulation information](../../ax3l/presentation/prompts/astra/feedback.md).
   Preserve her response for discussion.

## Earlier evidence

The following baseline and replay studies document past iterations.
Their constraints do not carry over to Astra’s current experiments.

## First iteration · Exercise the API

Follow [UC-05](UC-05.md) to run the [default 0.0.0 example](../../evaluation/README.md) once through
Snake Lab’s local prototype. Check that all three modules can be registered,
retrieved and executed together with the supplied configuration. Collect
the returned episode records and summary. This iteration uses no language
model. The one-week evaluation below follows in a later iteration.

**Local result · Snake Lab 4.0.5 (`12e77b5`).** The fresh catalogue
assigned version 1 independently to model, replay and training. All three
sources matched on readback. One execution at seed 1970 produced
[the resolved request and four episode records](../../evaluation/default-0.0.0/result.json).
The scores were 0, 1, 0 and 0 over 177 moves with four training updates.
This verifies the local API path only. No managed simulation was submitted.

## Second iteration · Supervised review and feedback

[UC-06-01](UC-06.md) used the saved baseline to propose a replay change,
then reviewed one new local execution. Astra predicted an increase in
first-episode training loss and the measured value rose from 0.01118 to
4.42351. Scores stayed at 0, 1, 0, 0. The
[feedback and designer discussion](UC-06.md#designer-discussion) keep
the question of useful learning open.

| Phase | Input | Output | Total |
| --- | ---: | ---: | ---: |
| Review and plan | 2,833 | 976 | 3,809 |
| Post-run feedback | 3,934 | 694 | 4,628 |
| One supervised experiment | 6,767 | 1,670 | 8,437 |

Both `gpt-6.3-astra` calls matched authenticated `ax3l6/dev` usage.
The [record](../../evaluation/uc06-01/usage.json) includes all attempts.
No missing counts, discarded calls or retries. Corrections consumed zero
tokens (0%). The 39 reasoning tokens are already in output. Cached input
was zero. Effort and verbosity were left to the provider.

The two calls are the recurring cost of this procedure, including context
supplied anew. Setup and contract inspection used no separate Astra calls.
This excludes earlier access checks and development work. One successful
pair and zero retry-heavy examples cannot establish a weekly cap. Measure
further iterations before extrapolating. No week-long run has started.

## Follow-up · Observe replay before extending the trial

[UC-06-02](UC-06.md#assessment-of-uc-06-02) compared both policies with
reporting off and on. Only the fourth uniform batch sampled a food reward.
All four replacement batches sampled a terminal transition. These local
checks cost zero Astra tokens. Keep them separate from the single
metered experiment when estimating the weekly budget.

## UC-06-03 · Reconsider replay

The [trial](UC-06.md#assessment-of-uc-06-03) used two observed controls
to revise the sampling rule. Both `gpt-6.3-astra` responses matched their
authenticated `ax3l6/dev` transactions. See the [call record](../../evaluation/uc06-03/usage.json).

| Phase | Input | Output | Total |
| --- | ---: | ---: | ---: |
| Reconsider strategy and plan | 1,986 | 1,170 | 3,156 |
| Post-run feedback | 4,055 | 687 | 4,742 |
| UC-06-03 | 6,041 | 1,857 | 7,898 |

The 32 reasoning tokens are included in output. No cached input, missing
usage, failed calls, discarded answers or retries. Correction share was
0%. The planning transaction succeeded despite an interruption in the
supervising session. No separate discovery call was needed.

UC-06-01 and UC-06-03 together used **16,335 tokens** for two supervised
experiments with feedback. UC-06-02 used none. The two planning prompts
covered different material. Neither iteration measured retry-heavy work,
so the weekly cap remains open.

## UC-06-04 · Token consumption

[Astra’s first scored experiment](UC-06.md#assessment-of-uc-06-04) used
two metered calls. Both matched authenticated `ax3l6/dev` transactions.
The [usage record](../../evaluation/uc06-04/usage.json) includes digests,
model settings and timing.

| Phase | Input | Output | Total |
| --- | ---: | ---: | ---: |
| Objective and API to submission | 1,221 | 2,703 | 3,924 |
| Post-run feedback | 2,064 | 2,554 | 4,618 |
| UC-06-04 | 3,285 | 5,257 | 8,542 |

Output includes 1,259 reasoning tokens. No cached input, missing counts,
retries, corrections or discarded responses. Cumulative Astra consumption
was **24,877 tokens** across UC-06-01 to UC-06-04. Only UC-06-04 measured
this procedure. One scored experiment cannot establish the weekly budget.

## UC-06-05 · Reporting access

The [single question](../../evaluation/uc06-05/question.md) took five
metered turns. Each turn includes the preceding context. The
[record](../../evaluation/uc06-05/usage.json) retains the exact tool
arguments, reply digests and usage without private transaction IDs.
Prompt bytes here measure the full serialized native request, including
tools and history. Earlier one-shot records measure prompt text.

| Turn | Tool calls | Input | Output | Total |
| --- | ---: | ---: | ---: | ---: |
| Discover tables and rules | 2 | 257 | 44 | 301 |
| Inspect fields and count simulations | 3 | 923 | 68 | 991 |
| Read settings and outcomes | 2 | 1,705 | 140 | 1,845 |
| Compare episodes and check replay | 3 | 4,581 | 213 | 4,794 |
| Answer | 0 | 5,392 | 3,017 | 8,409 |
| UC-06-05 | 10 | 12,858 | 3,482 | 16,340 |

All five authenticated receipts matched. The output includes 28 reasoning
tokens. No cached input, retries, corrections or missing usage. Cumulative
consumption through UC-06-05 is **41,217 tokens**. This read-only inquiry
measures discovery and analysis separately from a scored experiment.

## UC-06-07 · Managed sessions

Use the authenticated session total once. Tool result submissions and status
polls share that total. Compare the reported input and output with the
development receipt and keep the reasoning and cached subsets separate.
Report OpenAI’s best-effort session spend in whole US cents when available.
An absent value is unknown. Keep this project usage separate from plan
allowance and distinguish a history lookup from a fresh simulation query.

[The first managed session](../../evaluation/uc06-07/usage.json) used
520,953 input tokens (480,800 cached) and 8,600 output tokens (1,450
reasoning). OpenAI and shared accounting agreed on **529,553 total**.
The completed session reported an estimated US$0.93. The final OpenAI Analytics
view showed 21 requests and matched all three token counts. The earlier
US$0.51 and 239,569 tokens were a partial observation. The 21 requests,
43 Snake Lab results and one accounting receipt describe different parts
of the same review. No scoring run was involved.

## Token budget

Ax3l records the attempt number, phase, model settings, outcome, retry reason and available token counts for every call, including failed attempts and discarded answers. Use the per-call metrics pattern in the utils prototype at `nextrel/codex_call.py`. Sum input and output once. Cached input and reasoning are already included. Flag incomplete totals and count calls with missing data.

Separate one-time discovery costs from recurring work. Report known totals, cost per experiment including retries, and the share spent correcting submissions. Use typical and retry-heavy iterations with sample sizes to estimate the total for the intended run count, plus remaining setup. Propose a cap and a pause point for Ax3l to enforce.

## Local cost estimate

The [dashboard reader](../../evaluation/live_dashboard.py) uses completed
Ax3l receipts. It counts input and output once and partitions input into
cache reads, cache writes and ordinary input. Reasoning is part of output.
For GPT-6.3 Astra the [Standard text rates](https://developers.openai.com/api/docs/models/gpt-6.3-astra)
used here are US$0.40, US$10 and US$8 per million tokens for those input
categories and US$40 per million for output. The estimate assumes short
context and 30-minute writes. If write counts are missing it prices
uncached input as writes and identifies that assumption. A missing cache
read count leaves the estimate unavailable.

These are estimates for comparable text traffic. The journal aggregates
a whole session, so its total cannot identify an individual long-context
request. Other service tiers, cache lifetimes and tool charges may change
billing. Compare with the provider separately. A pending transaction does
not establish token counts or zero spend.

### UC-06-10 · One supervised session

[The first perfect game](../../evaluation/uc06-10/README.md) records how
Astra reached the scoring ceiling on every seed. The owner classified the
controller outside the neural-network experiment. Retain the scores and
the full cost of the session. No neural-network KPI was awarded.

Ax3l started one US$5 session. The local coordinator was interrupted
after 35 calls. Recovery matched the original prompt, catalog, session
and pending transaction, served the outstanding action and completed
the same turn. No second session or feedback request was opened.

The [saved counts](../../evaluation/uc06-10/usage.json) matched the completed
turn and session. Input was 3,545,825 tokens including 3,460,888 cached.
Output was 33,659 including 11,887 reasoning. The total was 3,579,484.
For the 84,937 input tokens outside cache reads the write count was
unavailable. Pricing them all as 30-minute writes gives US$3.5800852,
compared with the provider's US$3.57 reading. This was one observation.

During the turn Astra checked usage 35 times. The provider reported
changing spend but token counts stayed null. The recovery client finished
the journal transaction too early, before the counters arrived.
[BMOps #18](https://github.com/NadimGhaznavi/bmops/issues/18) tracks the
original receipt. The dashboard shows incomplete accounting until that
record is reconciled. The managed runner now waits up to 30 seconds for
delayed terminal usage on the same session and flags missing totals.

### UC-06-11 · Neural policy and feedback

The [submission](../../evaluation/uc06-11/plan.md) and
[post-run feedback](../../evaluation/uc06-11/feedback.md) used two
managed sessions under the same US$5 allocation. The second received the
unspent balance of the first. Both used the same project memory and
history stores. The records do not tell us which memories Astra recalled.

| Session | Limit | Reported spend | Input | Cached input | Output | Reasoning | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Submission | $4.25 | $3.61 | 4,348,023 | 4,273,186 | 29,004 | 7,983 | 4,377,027 |
| Feedback | $1.39 | $1.21 | 990,295 | 949,170 | 10,578 | 1,677 | 1,000,873 |
| Combined | $5.00 | $4.82 | 5,338,318 | 5,222,356 | 39,582 | 9,660 | 5,377,900 |

All dollar amounts are US dollars. Cached and reasoning counts are
subsets of input and output respectively. Both [saved readings](../../evaluation/uc06-11/usage.json)
agreed with the original journal receipts. That left US$0.18
of the allocation unspent. Treating all noncached input
as 30-minute cache writes gives a dashboard estimate of US$4.8318424.
The two receipts omit cache write counts. No charges for simulation
compute are included. See the [measured games](UC-06.md#uc-06-11--train-a-neural-network-to-play-snake).

### UC-06-12 · Research and handoff

The revised [research brief](../../evaluation/uc06-12/prompt.md) used
the existing managed memory and history. No trial-level spend control
was requested. Both turns returned `usage_limit_exceeded`. A subsequent
check of organization billing confirmed that the API credit balance had
fallen below zero while spend was below the monthly ceiling.

| Turn | Input | Cached input | Output | Reasoning | Total | Reported spend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Research | 16,487,552 | 16,339,402 | 57,936 | 33,355 | 16,545,488 | US$10.32 |
| Handoff request | 0 | 0 | 0 | 0 | 0 | US$0.00 |

The first turn’s counts match the original receipt. The second turn
had no separate usage object. The session counters and spend were
unchanged, so its incremental usage is zero. The recovery client
originally left this transaction pending when the counters did not
advance. We closed that same receipt as failed after checking both
turn outcomes. [Usage and tool counts](../../evaluation/uc06-12/usage.json)
preserve the source of each reading. Cache writes were unavailable.
The dashboard estimate of US$10.3347008 uses the 30-minute write
assumption. The organization dashboard has a broader scope.

During UC-06-11 research, all 51 requests for `session_usage` preceded
the first non-null session token count. The session reported spending
during the turn. For UC-06-12, the original tool list omitted the usage
function. See [usage during research](UC-06.md#usage-during-research)
for the change and its remaining live check.

See [UC-06-12](UC-06.md#uc-06-12-research-handoff) for the difference
between replica observations and measured games.
