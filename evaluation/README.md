# Ax3l 6.x evaluation

[The first perfect game](uc06-10/README.md) · [UC-06-04 archive](#uc-06-04-on-neuromancer) · [Experiment dashboard](#experiment-dashboard)

## Managed sessions

Use [UC-06-07](../docs/up/UC-06.md#uc-06-07--managed-research-sessions)
for OpenAI project sessions. Continue to use `--session` for plan-funded
Responses. There is no automatic switch between them.

### One-time setup on Sally

1. An owner creates the `ax3l6` project in the linked Personal organization
   and issues a project service account key for `ax3l6-dev`. Enter it with
   `evaluation/scripts/stage-key` at the hidden terminal prompt. Do not use
   an organization admin key or pass the key on the command line.
2. Confirm the intended lab identity and realm with `klist`. Use an identity
   authorized for this shared vault, scoped to provisioning. The
   operator runs `.venv/bin/python -B evaluation/scripts/provision-openai.py`.
   This checks model and Agents access, imports the key into the dedicated
   FreeIPA vault if missing, verifies private delivery and removes staging.
   It refuses to rotate an existing key. If the source vault is empty or
   different, inspect the issuer and vault before proceeding. For reinstall
   use `evaluation/scripts/credentials.sh provision` and `verify` with the
   same provisioning identity. Run the application as the ordinary evaluation
   user with the delivered file. Neither OpenAI nor FreeIPA credentials go
   to Snake Lab. The staged key is never selected by the evaluation CLI.
3. With the existing BMOps development accounting tunnel active, run
   `.venv/bin/python -B -m evaluation.ask_astra --prepare-agents`. This
   creates and verifies the history and memory stores once. Keep the
   identifiers under `~/.config/ax3l6/stores` across sessions and upgrades.
   Recover a missing identifier from the project before provisioning again.
   An empty file means creation was interrupted. Check the project before
   repairing it. OpenAI currently provides no API to delete a memory store.

### Run one managed review

Use the same literal files or template options as the offline preview.
The following command uses project credits and saves the prompt, private
session log, answer and reconciled usage in a new owner-only directory.

```sh
.venv/bin/python -B -m evaluation.ask_astra --managed ~/.local/share/ax3l6/review-1 evaluation/uc06-05/question.md
```

Every new managed session offers the read-only `session_usage` function.
It returns cumulative token counts and session spending in US cents.
If the session count is missing when Astra asks, Ax3l checks the single
[root turn](https://developers.openai.com/api/reference/resources/beta/subresources/agents/subresources/sessions/subresources/turns/methods/retrieve).
Either figure can lag or remain unknown. With a token breakdown, Ax3l
returns `ax3l.estimated_usd` using the same calculation as the dashboard.
`assumed_cache_writes` flags unclassified input priced as 30-minute writes.
Only the final receipt enters the journal totals.

Omit `--budget-cents` to leave the session uncapped. Add `--budget-cents 500`
to request a best-effort US$5 limit on this session. The positive integer
applies only to `--managed`. OpenAI may exceed the requested limit. Check the
[provider contract](https://developers.openai.com/api/docs/guides/agents-api/sessions/manage#set-a-session-budget).

Each invocation creates a new session with the same two stores. OpenAI
manages the conversation. Tool access remains read-only. The session ID and accounting
transaction are in `session.jsonl`. After an interruption, check that
session and its usage before any new run. Closing the CLI does not cancel
a remote turn. A new directory starts a new billable turn.

## Astra prompts

### Edit a prompt

Edit the [Astra templates](../ax3l/presentation/prompts/astra) in the
checkout. Each conversation reads the current Markdown once. Leave the
numbered UC-06 directories intact as records of past experiments.

| Edit | File |
| --- | --- |
| Experiment layout and ordering | [experiment.md](../ax3l/presentation/prompts/astra/experiment.md) |
| Managed follow-up | [update.md](../ax3l/presentation/prompts/astra/update.md) |
| Research brief and managed environment | [objective.md](../ax3l/presentation/prompts/astra/common/objective.md) |
| KPI wording | [scoring.md](../ax3l/presentation/prompts/astra/common/scoring.md) |
| Linked table of contents | [snake-lab.md](../ax3l/presentation/prompts/astra/common/snake-lab.md) |
| Shared monthly ceiling for managed sessions | [shared-budget.md](../ax3l/presentation/prompts/astra/dynamic/shared-budget.md) |
| Trial allocation | [budget.md](../ax3l/presentation/prompts/astra/dynamic/budget.md) |
| Available resources | [resources.md](../ax3l/presentation/prompts/astra/dynamic/resources.md) |
| Checked simulation results | [results.md](../ax3l/presentation/prompts/astra/dynamic/results.md) |
| Feedback layout and optional question | [feedback.md](../ax3l/presentation/prompts/astra/feedback.md) |

### Read-only Snake Lab copy

[UC-06-09](../docs/up/UC-06.md#uc-06-09--inspect-a-copy-of-snake-lab)
uses individual files under [reference/snake-lab](reference/snake-lab).
They come from Snake Lab v4.0.6, commit `7461fa41342b74d08bcbdc2e3c5c410b0f4079ff`.
The copy includes the simulator, worker, reporting service, clients, schemas,
deployment and build files, scripts, examples, test suite and license.
The website, development skills, project notes, saved runs and weights are
outside the copy.

The [stubs](reference/stubs) sit beside the release. Compare them with
[the module loader](reference/snake-lab/prototypes/e1/runtime.py)
and the [built-ins](reference/snake-lab/prototypes/e1/builtin).
Ax3l treats these files as text. Never import them into the trial runner.
A new Snake Lab deployment leaves this copy unchanged. For a new reference
release, review the tagged files, refresh the stubs and update the release,
commit and SHA-256 entries in [reference.json](reference.json) together.

At experiment startup, Ax3l checks each listed file and loads it once.
The private session saves the release, commit, manifest digest and trial
defaults in `source.json`. Neither the index nor the files appear in the
opening message. The native function `kb_tool` reads the copy locally.
Simulation reports still come from the external MCP service.

| Request | Result |
| --- | --- |
| `kb_tool(url="/")` | One expanded directory tree with a direct link to every file |
| `kb_tool(url="/snake-lab/prototypes/e1/runtime.py", start=158, end=169)` | The block that connects the three modules |
| `kb_tool(url="/stubs/training.py")` | The complete training stub |
| `kb_tool(url="/defaults.json")` | The current trial defaults |
| `kb_tool(url="/", search="build_trainer")` | Matching lines and file paths, with an offset for further matches |

Astra can open any known file without requesting the index. These links
are local keys passed to the tool. A call cannot open a host path or a
network URL. To see the complete index offline, run the following command.

```sh
.venv/bin/python -EsB -m evaluation.ask_astra --preview-kb --experiment evaluation/uc06-04
```

### Preview offline

Use `--preview` for the message sent by `--managed`. Use `--preview-session`
for the message sent by `--session`, which omits the managed memory and
history section. Both previews run offline without credentials, SSH or
inference. From the checkout root, try the following examples.

```sh
.venv/bin/python -EsB -m evaluation.ask_astra --preview --experiment evaluation/uc06-04
.venv/bin/python -EsB -m evaluation.ask_astra --preview-session --experiment evaluation/uc06-04
.venv/bin/python -EsB -m evaluation.ask_astra --preview --feedback evaluation/uc06-04
```

For a new trial, `--experiment DIR` makes `defaults.json` available through `kb_tool`.
The [scorer](score_experiment.py) supplies `scoring.epochs` and
`scoring.seed_count`. The defaults describe the API's starting settings.
The KPI defines which completed simulations count. The new experiment
template uses the approved [UC-06-08 brief](../docs/up/UC-06.md#uc-06-08--give-astra-the-research-brief).
To reproduce the original UC-06-04 planning message, use the literal files below.

### Share current trial details

Keep the shared ceiling in sync with the owner's settings. It describes
the organization’s monthly spending limit. Never subtract spend from the
ceiling to report available credits. Share a verified balance only as a
dated reading in the private session update.

Put the approved allocation in `budget.md` and available compute or other
resources in `resources.md` beside a new trial's `defaults.json`. Both files
are optional. Write only what you intend to share with Astra. An absent
file omits its section. An empty file stops the render. These are literal
Markdown snapshots. They do not fetch a balance or enforce a spending limit.

Use `--results-from DIR` to include the seed, epochs and high score of
each completed run of one local submission. The scorer checks its configuration,
Python source hashes and reports. The average stays pending until three
qualifying runs are available. No completed reports means the requested
summary cannot be produced. Omit the option to share no results.

```sh
.venv/bin/python -EsB -m evaluation.ask_astra --preview \
  --experiment evaluation/uc06-04 --results-from evaluation/uc06-04
```

The optional sections follow the research brief. Preview and
delivery read the inputs independently. Review the preview again after
changing any inputs.

### Continue a managed experiment

Use the full brief once. For later messages, add `--update FILE` to
`--experiment DIR`. This sends the new message literally, plus results
only if selected with `--results-from`. It skips the introduction, scoring
rule, budget and resource sections. Include any changes in the message.
The knowledge base, reporting tools and OpenAI memory and history stores
remain available. Astra chooses what to retrieve. Ax3l keeps no separate
record of what she remembers.

```sh
.venv/bin/python -EsB -m evaluation.ask_astra --preview --experiment evaluation/uc06-04 --update tmp/message.md
```

For delivery replace `--preview` with `--managed NEW_PRIVATE_DIRECTORY`.
Omitting `--update` deliberately opens with the full brief again. To ask for
feedback when Astra already has the observations, preview the question alone.

```sh
.venv/bin/python -EsB -m evaluation.ask_astra --preview --experiment evaluation/uc06-04 --update evaluation/uc06-04/feedback-form.md
```

### Feedback

For `--feedback DIR`, supply the trial introduction in `context.md`, Astra’s
original submission in `plan.md` and the measured summary in
`observations.json`. These become `context`, `submission` and `observations`.
Keep details specific to a controller in that trial’s introduction.
Inputs are inserted literally, including their line endings. Preview the
spacing after editing a template. Only trusted Markdown templates are
evaluated as Jinja2.

### Historical inputs

The [native client](ask_astra.py) also accepts literal files in order
without inserting separators. Both modes supply one user message.
The service publishes its tools separately.

| Purpose | Prompt files in order |
| --- | --- |
| UC-06-05 reporting check | [Question](uc06-05/question.md) |
| UC-06-04 planning | [Objective and API](uc06-04/objective.md), [defaults](uc06-04/defaults.json) |
| UC-06-04 feedback | [Context](uc06-04/context.md), [submission](uc06-04/plan.md), [observations](uc06-04/observations.json), [optional question](uc06-04/feedback-form.md) |

### Ask Astra about recorded simulations

From the checkout on the registered workstation, use the [development
bridge](../docs/up/UC-05.md#development-inference-access) and authorized
SSH access to Neuromancer. The native path imports the workstation's
private ax3l6 client from `~/.local/share/ax3l6`. Keep the shared
accounting tunnel active. Snake Lab needs no credentials for Astra.

Each invocation below spends inference allowance. Supply a new private
directory under the ignored `tmp/` tree. The first example asks the
[verified question](../docs/up/UC-06.md#assessment-of-uc-06-05). The
second renders the current experiment template and serves UC-06-04 defaults on demand.
Use `--feedback DIR` in its place for a separate feedback conversation.

```sh
.venv/bin/python -EsB -m evaluation.ask_astra --session tmp/history-review evaluation/uc06-05/question.md
.venv/bin/python -EsB -m evaluation.ask_astra --session tmp/planning --experiment evaluation/uc06-04
```

Astra can answer immediately or request more data across multiple billed
turns. Only the native function calls reach the read-only service. The
driver cannot run simulations or execute submitted code.

Keep the session directory private. Before inference, Ax3l writes
`prompt.md` and, for templates, `prompt.json` containing the template
sources, resolved variables and SHA-256 digests of the source set and
rendered text. A preview and a later send each read the files afresh.
The session copy records what went into the actual request.
See [UC-06-06](../docs/up/UC-06.md#uc-06-06--manage-astras-prompts).

Keep `session.jsonl` private. It contains the prompt, catalog, transaction
receipts, model messages and tool exchanges. The answer and usage
summary are saved separately. If interrupted, check the private transaction
with `ax3l6-ask --usage "$id"` before considering a new request.

To exercise the [acceptance checks](../tests/test_astra_reporting.py)
without any inference, use the following command. Omit the environment
variable to run offline.

```sh
AX3L_CHECK_REPORTING=1 .venv/bin/python -B -m unittest discover -s tests -p test_astra_reporting.py
```

## Request the default baseline

[UC-05](../docs/up/UC-05.md) · [Observed result](default-0.0.0/result.json)

This first iteration checks the Snake Lab 4.x prototype API while the
harness and server contract are evolving. The [evaluation plan](../docs/up/experiment-evaluation.md)
covers later experiment design. This check needs no inference, account,
deployed server or existing experiment data.

## Run once

Use the local Snake Lab checkout at v4.0.5 with its Linux CPU test
environment, Bubblewrap and MariaDB tools. From the Ax3l checkout run

```sh
lab=/opt/dev/snake-lab
PYTHONPATH="$lab" "$lab/venv/bin/python" -B evaluation/run_baseline.py
```

[The driver](run_baseline.py) creates a private, temporary MariaDB instance
with TCP disabled and uses Snake Lab’s E1 catalogue fixture. It calls
`Catalogue.register` for each source, reads it back from a second connection
and fills in the three returned version IDs in [the request](default-0.0.0/config.json).
It calls `Experiment.run` once. Snake Lab inspects and executes the sources
in isolated workers. The temporary catalogue disappears on exit.

The JSON output contains the resolved request, environment, episode rows
and summary. Success requires four ordered episodes, matching move and reward
totals, high score, final loss and evidence of training. A zero score is valid.
This exercises the local Python API only. Managed submission, durable
simulation IDs and subsequent retrieval still need a separate trial.

## What default 0.0.0 means

The version identifies this set of client examples. Each Snake Lab
catalogue assigns its own positive integer IDs. The examples adapt
[Patrick Loeber’s MIT-licensed Python code](https://github.com/patrickloeber/snake-ai-pytorch/tree/7ea69e6b79c59db731d8befc9ec174b075efc808)
under the [original licence](default-0.0.0/LICENSE).

- [Model](default-0.0.0/model.py) combines wall and body danger in the
  newest frame and maps the 24 observations to the original 11 flags.
  It retains the 256-unit ReLU layer and reorders the three action values.
- [Replay](default-0.0.0/replay.py) draws uniformly from up to 100,000
  transitions. Each transition carries four frames padded within its own
  episode. The smoke test uses eight samples per batch.
- [Training](default-0.0.0/training.py) uses the same network for the
  next-state estimate, Adam at 0.001, mean squared error and a discount
  of 0.9. Snake Lab calls the trainer once per episode. Loeber also trains
  after each move and accepts partial batches.

Snake Lab owns the 20 × 20 board, collision rules and exponential exploration
schedule. Distance rewards are disabled. The current schema requires
sequence-model settings even for a custom model. The registered network
ignores the RNN settings, target update rate and gradient limit. Four
episodes at seed 1970 test execution only. They cannot establish learning
quality or equivalence to the standalone game.

## Supervised replay review

[UC-06](../docs/up/UC-06.md) preserves a single supervised iteration.
The files under [uc06-01](uc06-01/) and the [feedback form](feedback-form.md)
are the original evidence. Copy the form for future edits. Preserve the
designer’s decisions separately from Astra’s answers.

Run the offline checks from the Ax3l root. The sampling check uses Snake
Lab’s NumPy environment and only the two reviewed replay files. It feeds
synthetic transitions with unique move IDs, without training or inference.

```sh
.venv/bin/python -B -m unittest discover -s tests -p 'test_evaluation*.py'
/opt/dev/snake-lab/venv/bin/python -B evaluation/uc06-01/check_sampling.py
```

To inspect the exact prompts locally, concatenate these inputs in order.
Neither command spends tokens. The response files include the final newline
printed by the workstation client, which is excluded from response digests.

```sh
cd evaluation
cat uc06-01/brief.md default-0.0.0/result.json default-0.0.0/model.py default-0.0.0/replay.py default-0.0.0/training.py
cat feedback-form.md default-0.0.0/result.json uc06-01/plan.md uc06-01/result.json
```

The operator sent each prompt separately through `ax3l6-ask`, checked
`ax3l6-ask --usage "$id"` after each answer, and reviewed the source before
execution. The second call used the actual validated report. To reproduce
only the simulation in a future authorized trial, run the following from
the Ax3l root. It creates a new catalogue and submits once. It makes no
inference calls and prints a new report without replacing the evidence.

```sh
lab=/opt/dev/snake-lab
PYTHONPATH="$lab" "$lab/venv/bin/python" -B evaluation/run_baseline.py --uc06-01
```

## Inspect replay batches

[UC-06-02](../docs/up/UC-06.md#observing-replay) requires the Snake Lab
E1 checkout with the optional `Experiment.run(config, observe_replay=True)`
interface documented in its `docs/up/UC-002.md`. The original v4.0.5 tag
supports the unobserved commands only. The option never enters the
simulation configuration or the three learning modules.

To repeat the four local checks from the Ax3l root, keep the reports in
a new directory. Each invocation runs once with a private catalogue.

```sh
(
  set -e
  lab=/opt/dev/snake-lab
  export PYTHONPATH="$lab"
  output=$(mktemp -d)
  echo "$output"
  "$lab/venv/bin/python" -B evaluation/run_baseline.py > "$output/uniform-off.json"
  "$lab/venv/bin/python" -B evaluation/run_baseline.py --observe-replay > "$output/uniform.json"
  "$lab/venv/bin/python" -B evaluation/run_baseline.py --uc06-01 > "$output/terminal-off.json"
  "$lab/venv/bin/python" -B evaluation/run_baseline.py --uc06-01 --observe-replay > "$output/terminal.json"
  python3 - "$output" <<'PY'
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
for name in ("uniform", "terminal"):
    control = json.loads((root / f"{name}-off.json").read_text())
    observed = json.loads((root / f"{name}.json").read_text())
    batches = observed["result"].pop("replay_batches")
    if observed != control:
        raise SystemExit(f"{name} changed with reporting enabled")
    print(name, batches)
PY
)
```

For this trainer the episode and sample numbers match. Read each batch
beside that episode’s loss. Counts refer to sampled entries, so the same
move could appear in different batches. Missing counts are an error
when requested. The stored [uniform](uc06-02/uniform.json) and
[replacement](uc06-02/terminal.json) reports are independent of the
original Astra prompts.

## Reconsider replay with measured counts

[UC-06-03](../docs/up/UC-06.md#assessment-of-uc-06-03) uses the same
observation-capable E1 checkout as UC-06-02. The planning input was
[brief.md](uc06-03/brief.md), [controls.json](uc06-03/controls.json) and
the [previous replay](uc06-01/replay.py), concatenated in that order.
The feedback input was the [form](feedback-form.md), the same controls,
[Astra’s plan](uc06-03/plan.md) and the [actual result](uc06-03/result.json).
The [usage record](uc06-03/usage.json) identifies both inputs and responses
by digest. The original evidence stays unchanged.

The evaluation tests above check this record offline. To check sampling
with synthetic move IDs in the Snake Lab environment, run
`/opt/dev/snake-lab/venv/bin/python -B evaluation/uc06-03/check_sampling.py`.

The operator used the following command once from the Ax3l checkout.
It selects the screened revision, requests observations automatically and
prints the report without making any model calls.

```sh
lab=/opt/dev/snake-lab
PYTHONPATH="$lab" "$lab/venv/bin/python" -B evaluation/run_baseline.py --uc06-03
```

`review.matches_predicted_counts` compares the measured counts with
Astra’s four fixed predictions. Interpret a mismatch alongside actual
food availability and retained memory. A malformed report stops execution.

## UC-06-04 on Neuromancer

[Scenario and results](../docs/up/UC-06.md#assessment-of-uc-06-04) ·
[Submission](uc06-04/plan.md) · [Feedback](uc06-04/feedback.md) ·
[Accounting](uc06-04/usage.json)

The saved submission is Astra's response to `objective.md` followed by
`defaults.json`. The second call combined `context.md`, `plan.md`,
`observations.json` and `feedback-form.md` in that order. Sally's registered
`ax3l6` client initiated both calls. Credentials stayed on the workstation.
Neither the driver nor the dashboard calls OpenAI.

To check the stored evidence offline from Ax3l's root, run

```sh
.venv/bin/python -B -m unittest discover -s tests -p 'test_evaluation*.py'
.venv/bin/python -B evaluation/score_experiment.py
```

### Container inputs

The development run used the local Snake Lab 4.x owner candidate image
identified in [worker.sh](container/worker.sh), plus the two read-only E1
files from the 4.0.5 checkout with UC-06-02 observations. Verify them
against [worker.sha256](container/worker.sha256). This requires the cached
image, rootless Podman on both hosts and an existing SSH account on
Neuromancer. No registry or production installation is involved.

For a fresh staging directory, use Bash from the Ax3l root. The dedicated
Podman storage stays on local disk outside the network home directory.

```bash
set -euo pipefail
lab=/opt/dev/snake-lab
image=$(sed -n 's/^image=//p' evaluation/container/worker.sh)
root=$(ssh -o BatchMode=yes neuromancer 'set -e; test "$(hostname -s)" = neuromancer; umask 077; mktemp -d /var/tmp/ax3l6-uc0604.XXXXXXXX')
[[ $root =~ ^/var/tmp/ax3l6-uc0604\.[a-zA-Z0-9]+$ ]] || exit 2
podman save --format oci-archive "$image" | ssh -o BatchMode=yes neuromancer \
  "set -e; cd $root; umask 077; cat > base.oci; podman --root $root/storage --runroot $root/runtime --storage-driver overlay --storage-opt overlay.ignore_chown_errors=true load -i base.oci"
tar -C "$lab" -cf - prototypes/e1/runtime.py prototypes/e1/worker.py |
  ssh -o BatchMode=yes neuromancer "cd $root && tar -xf -"
tar -C evaluation/container -cf - worker.sh worker.sha256 |
  ssh -o BatchMode=yes neuromancer "cd $root && tar -xf - && sha256sum -c worker.sha256"
```

### Simulation execution

The following command starts three new simulations. Use only for a
deliberate repeat. Choose an unused output directory to keep the archived
reports intact. The workstation resolves the settings and checks catalogue
readback. The [driver](run_experiment.py) relays E1 requests over SSH.
Each worker receives its request on standard input and returns JSON. No
network, database, credentials or writable project tree enter the worker.
Registration failure or an invalid reply stops execution.

```bash
PYTHONPATH="$lab" "$lab/venv/bin/python" -B evaluation/run_experiment.py "$root" tmp/repeat-uc06-04
```

## Experiment dashboard

The [private dashboard](https://ax3l6.lab.osoyalce.com/) runs the
[accepted 6.0.4 snapshot](https://github.com/NadimGhaznavi/bmops/issues/16#issuecomment-8302967703).
The next version reads updated scores and usage from the
[managed feed](https://github.com/NadimGhaznavi/bmops/issues/17).

For offline review, run the following commands and open
`tmp/ax3l6-dashboard.html` in a browser.

```sh
mkdir -p tmp
.venv/bin/python -B evaluation/build_dashboard.py > tmp/ax3l6-dashboard.html
```

The [page template](dashboard.html.in) embeds the [Ax3l logo](../pages/images/ax3l.png)
and [landscape](assets/landscape.png). The landscape is an unmodified copy
of the Bear & Moose graphics 0.1.0 background. Both images are decorative.
The text heading identifies Ax3l and each seed has a named, patterned line.
On phones, the page displays table columns as labeled values under each seed.

To rebuild the private
snapshot from the archived reports in the staged Neuromancer environment,
run `bash evaluation/container/render.sh "$root"`. A separate network-disabled
container builds `web/index.html` and returns it to the workspace. Plotly.js
comes from the existing Ax3l environment. No web service is required.

To reproduce the same file locally from the reports for a byte comparison,
run `.venv/bin/python -B evaluation/build_dashboard.py | cmp - tmp/ax3l6-dashboard.html`.
The [reader scenario](../docs/up/UC-04.md#offline-6x-dashboard) covers
seed filters, score distribution and the downloadable CSV.

### Live dashboard reader

Run the reader on the authorized evaluation host with the accounting
tunnel and Snake Lab MCP access. It makes no inference requests. For one
refresh of the scores under `evaluation/uc06-*/runs` and the receipts
listed in each trial's usage record, use the following command.

```sh
.venv/bin/python -EsB -m evaluation.live_dashboard tmp/dashboard.json
```

When a budgeted session begins for an `evaluation/uc06-NN` trial, Ax3l
links the trial name to its scoped receipt in the evaluation user's
private `~/.local/state/ax3l6/dashboard/current.json`. The reader uses this
association to find pending work. To inspect a specific session instead,
append `--active TRIAL SESSION` with the trial directory and the owner-only
managed session directory. The reader checks the input reports against the
source and configuration, matches the archived SHA-256 and compares every
episode from the database. Run it again after indexing completes if the
report is still in transit. A failed read leaves the previous file intact.
The [BMOps contract](https://github.com/NadimGhaznavi/bmops/issues/17#issuecomment-8303349691)
limits the entire feed to 512 KiB. Schedule fresh reads every 30 seconds. The
output file is private. Only the reduced JSON belongs on the read-only
[dashboard mount](../docs/container.md). Keep the session, SSH key,
accounting grant and database access off the web server.

### Supervised reporting worker

After reviewing the chosen implementation, put the three Python modules,
`defaults.json` and `config.json` in a new trial directory. Set `trial`
to that path. The following invocation starts simulations. Run it only when
the owner has approved execution. It uses the installed isolated worker
and its existing report queue. Never replay a run to retry reporting.

```sh
lab=/opt/dev/snake-lab
PYTHONPATH="$lab" "$lab/venv/bin/python" -B evaluation/run_experiment.py --service "$trial" "$trial/runs"
```

The driver stages results privately until validation. Inspect any partial
report and the remote outcome before deciding whether to run again.
