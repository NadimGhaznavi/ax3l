# Ax3l scenarios

[Application model](../../bmforge-docs/index.md) · [Deployment cases](../../bmforge-docs/use-case/index.md)

Keep UC-01 through UC-03 in the existing model. The dashboard is a separate
reader interaction. No training, model selection or prompt changes are involved.

- [UC-04 · Read a current experiment dashboard](UC-04.md)
- [UC-06-07 · Managed research sessions](UC-06.md#uc-06-07--managed-research-sessions)

## Browse the project model

From the Ax3l root, create a separate documentation environment once.
The [builder pin](../../requirements-model.txt) supplies the browser.
The application keeps its own runtime requirements.

```sh
python3 -m venv .venv-model
.venv-model/bin/python -m pip install -r requirements-model.txt
scripts/build-model --open
```

Run `scripts/build-model` to print a local URL without launching a browser.
Every build reads the working tree and writes a new standalone directory.
Keep its assets together. The browser runs offline. Rebuild after editing
a diagram. Use `--output DIR` for a new or empty destination.

Select **Analysis** to see which responsibilities belong together or
**Design** to inspect the code that carries them out. Each section has
a class diagram for [the baseline](UC-05.md), [the replay review](UC-06.md)
and [the dashboard](UC-04.md).
In [Analysis](analysis.md), select **Baseline evaluation**, then follow
**Also appears in** to `run_baseline.py` in [Design](design.md).

Or start at [the overview](use-cases.md). Select **Run the default baseline**,
then **Open scenario**. In UC-05 select **Ax3l evaluation** and follow
**Also appears in** to its deployment. Search for **UC-04** to inspect
dashboard publication. The source link shows the original file and line
range. UC-01 through UC-03 use the earlier [Mermaid model](../../bmforge-docs/index.md).

The [script](../../scripts/build-model) lists the reviewed sources in
display order. Add new BMUml scenarios there deliberately. Only the
diagram fences are exported. For a site build, use a clean checkout whose diagrams match the
supplied revision. The builder uses that revision for source links. It
does not verify the checkout or publish the assets.

```sh
scripts/build-model --site --repository NadimGhaznavi/ax3l \
  --revision "$(git rev-parse HEAD)" --output "$(mktemp -d)"
```

### 6.0.5 release review

[UC-06-10](UC-06.md#uc-06-10--supervise-a-budgeted-session) adds a session
budget, scoped token checks and the persistent Neuromancer worker to
the 6.0.4 workflow. [UC-04](UC-04.md#live-scores-and-usage) receives
completed results and scoped usage through a read-only mount.
[BMOps #17](https://github.com/NadimGhaznavi/bmops/issues/17) tracks
deployment and acceptance separately from the local image checks.
[BMOps #18](https://github.com/NadimGhaznavi/bmops/issues/18) tracks
the delayed receipt. A missing total must remain visible.

Keep both the short integration run and the three measured reports.
The former checks the predicted trajectory and exclusion from scoring.
The latter confirm [Astra’s solution](../../evaluation/uc06-10/README.md)
and preserve the three peaks outside the neural-network KPI.
Retain archive tests for offline readers,
live checks for freshness and receipt isolation, and the native database,
installation, ZeroMQ, HTTP, reporting and viewer fixtures for existing
interfaces. No obligations or dependencies were retired. Verify the
image using the release recipe and exercise feed replacement separately.
The developer records the verified feature commit locally because this
release script predates automatic checkpoint enforcement.

### 6.0.4 release review

Since 6.0.3, [UC-06](UC-06.md) connects the experiment brief, source
index, native reporting tools and managed research sessions. The
[score checks](../../tests/test_evaluation_scoring.py) share the scorer
with the brief and [UC-04 dashboard](UC-04.md#persistent-6x-dashboard).
Keep the original UC-05 baseline, the historical submissions and the
pinned source copy. They preserve distinct evidence for replay, scoring
and API inspection. The installed prompt templates and offline reference
have separate readers. The dashboard image contains only its backend and
the rendered page. Pages excludes the build and enrollment inputs.

The [dashboard checks](../../tests/test_dashboard6.py) cover readiness,
identity, cache separation and the checked scores. Keep the native database,
installer, HTTP, ZeroMQ, reporting and model viewer fixtures for the shared
application paths. No test obligations were withdrawn. The local release
checkpoint ties the final suite and package checks to the feature commit.
The release script predates automatic checkpoint enforcement.

BMOps confirmed enrollment event 235 for `ax3l6/dev`. Track publication,
activation and verification separately in
[BMOps #16](https://github.com/NadimGhaznavi/bmops/issues/16). UC-01
through UC-03, the 5.x experiment and the older public dashboard keep
their existing service boundaries.

### 6.0.2 release review

UC-05 and UC-04 each gained an analysis and a design class diagram.
In Chrome, both scenarios linked their responsibilities to the code
and the sequence of calls. The [viewer checks](../../tests/test_model_viewer.py)
compare all eight diagrams with their source ranges in both builds
and check the shared identifiers used for navigation.

The baseline, dashboard and deployment inputs are unchanged since
v6.0.1. Their regression tests and fixtures still apply. The local
release checkpoint records the reviewed commit and suite result.

### 6.0.1 release review

The [viewer checks](../../tests/test_model_viewer.py) build both modes,
compare all four views with their Markdown ranges and follow the local
source paths. Install the viewer environment above before running the
suite so both checks run. In Chrome, the overview opened UC-05, the
evaluation linked to its deployment and search found UC-04. At phone
width the diagram chooser also worked with the keyboard.

Since v6.0.0 only the development viewer and its documentation changed.
The Pages build excludes the new requirements file. The native service,
baseline execution and dashboard still use their existing dependencies
and regression fixtures. The local release checkpoint records the exact
candidate and full suite result.

## Ax3l 6.x evaluation

[Simulation data access](UC-06.md#simulation-data-access) describes the
agreed client boundary and the first acceptance check for reporting.

- [UC-05 · Run the default baseline](UC-05.md) · [6.0.0 review](UC-05.md#release-review)
- [UC-06 · Run an experiment directed by Astra](UC-06.md)
- [UC-06-12 · Learn a strategy from play](UC-06.md#uc-06-12--learn-a-strategy-from-play)
- [UC-06-11 · Train a neural network to play Snake](UC-06.md#uc-06-11--train-a-neural-network-to-play-snake)
- [UC-06-10 · Supervise a budgeted session](UC-06.md#uc-06-10--supervise-a-budgeted-session) · [The first perfect game](../../evaluation/uc06-10/README.md) · [Live scores and usage](UC-04.md#live-scores-and-usage)
- [UC-06-08 · Give Astra the research brief](UC-06.md#uc-06-08--give-astra-the-research-brief) · [Trial details](../../evaluation/README.md#share-current-trial-details)
- [UC-06-09 · Inspect a copy of Snake Lab](UC-06.md#uc-06-09--inspect-a-copy-of-snake-lab)
- [UC-06-06 · Manage Astra’s prompts](UC-06.md#uc-06-06--manage-astras-prompts) · [Offline preview](../../evaluation/README.md#preview-offline)
- [UC-06-05 · Native reporting tools](UC-06.md#uc-06-05--native-reporting-tools) · [Prompt files](../../evaluation/README.md#astra-prompts)
- [UC-06-04 · Neuromancer results and feedback](UC-06.md#assessment-of-uc-06-04)
- [UC-04 · Managed dashboard](UC-04.md#persistent-6x-dashboard) · [Offline 6.x dashboard](UC-04.md#offline-6x-dashboard)
- [One-week experiment evaluation and token budget](experiment-evaluation.md)
