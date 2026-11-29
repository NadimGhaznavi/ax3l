---
title: Scripts
author_profile: true
layout: single
---

![Ax3l]({{ '/pages/images/ax3l.png' | relative_url }})

# Project Scripts

Run these commands from the project checkout as root. Ax3l uses
`/opt/prod/ax3l`, `/etc/ax3l/database.env`, the `ax3l` MariaDB database/account,
and the `ax3l` Linux service account. Deployment between machines is owned by
DevOps; these helpers manage the local Ax3l installation.

Inference is provided by the independently managed [LlamaSrv](https://llamasrv.osoyalce.com/)
service. Ax3l's helpers manage only `ax3l-server.service`,
`reporting-server.service`, and `watchdog.service`.

| Script | Purpose | Command |
| --- | --- | --- |
| `install.sh` | Creates the installation, accounts, database, and credentials, then installs and starts Ax3l services. | `sudo scripts/install.sh` |
| `upgrade.sh` | Updates modules and service units, preserving the database, credentials, and accounts. | `sudo scripts/upgrade.sh` |
| `install-services.sh` | Copies modules, installs three systemd units, and starts Ax3l services. | `sudo scripts/install-services.sh` |
| `restart.sh` | Validates configuration, regenerates service units, and restarts Ax3l services. | `sudo scripts/restart.sh` |
| `reset-conversation.sh` | Restarts the pending conversation with a fresh prompt and image from the saved stage. | `sudo scripts/reset-conversation.sh` |
| `increment-seed.sh` | Queues a seed increment after the current view finishes, then establishes a new golden baseline. | `sudo scripts/increment-seed.sh` |
| `services.sh` | Starts or stops Ax3l services in dependency order. | `sudo scripts/services.sh start` or `sudo scripts/services.sh stop` |
| `uninstall.sh` | Removes Ax3l service units, installation, credentials, database/account, and Linux account/group. **Deletes Ax3l data.** | `sudo scripts/uninstall.sh` |
| `backup-db.sh` | Dumps the configured Ax3l database to a private timestamped file. | `sudo scripts/backup-db.sh` |
| `wipe-db.sh` | Deletes Ax3l events and SnakeLab simulations, preserves schemas, and leaves services stopped. | `sudo scripts/wipe-db.sh` |

MariaDB must already be running for database setup/removal. These operations
use local root socket authentication. Installation requires Python's venv/pip
support and package-index access. Model binaries, weights, GPU drivers, and
inference settings belong to LlamaSrv.

PNG/GIF images are generated with Pillow; interactive Plotly charts render in
the viewer's web browser. Installation does not download Chrome or require
Kaleido.

Runtime setup shows eight numbered stages. Virtual-environment creation and
package installation print a working message with elapsed seconds every five
seconds, followed by completion or failure. Package output and download progress
remain visible. Existing virtual environments are reported as reused.

If installation fails after creating the account, database, and credentials,
correct the reported problem and resume runtime preparation and service setup:

```sh
sudo scripts/install-services.sh
```

The fresh-installation entry point refuses resources already created by that
partial installation. Resuming service installation preserves those resources.

## Restart the current conversation

To discard an in-flight LLM conversation and regenerate both its prompt and image:

```sh
sudo scripts/reset-conversation.sh
```

The helper restarts only `ax3l-server.service`, temporarily pausing a running
watchdog and restoring it afterward, including if the restart fails. The saved
selection, duplicate revision, or evaluation stage rebuilds its prompt from the
installed templates and renders a new plot from the recorded run data. Previous
assistant replies and corrective tool feedback are discarded for the new request.
Experiment progress, completed simulations, and past conversation logs are
preserved. Reporting, SnakeLab, and LlamaSrv keep running. Outside a conversation
stage, Ax3l resumes its saved workflow normally.

Deploy prompt or plot changes before resetting; this helper uses the installed
application and does not copy code from the checkout or install dependencies.
Use `sudo scripts/upgrade.sh` to update the local installation; an upgrade also
restarts Ax3l and rebuilds a pending conversation.

## Request a seed increment

```sh
sudo scripts/increment-seed.sh
```

The helper queues a request in Ax3l's event database. It does not restart services
or interrupt the current selection, simulation, comparison, or evaluation. Once
that view finishes, Ax3l increments the current golden configuration's seed by
one and runs it. That result becomes the new golden baseline even if its high
score is lower. The counter and comparison history clear when the baseline
completes, then the next pending view runs normally.

Queued requests survive checkpoints and restarts. Multiple requests queued
before rotation starts combine into one increment. A request made while Ax3l is
stopped waits until its saved workflow resumes and reaches the next completed
view or baseline. The helper uses the installed application and database
credentials; deploy the feature with `sudo scripts/upgrade.sh` before using it.

## Network configuration

`DAx3l.CMDB_NETWORK` declares only listeners owned by Ax3l:

| Use | Interface | TCP port |
| --- | --- | --- |
| `report` | `0.0.0.0` | 28870 |
| `zmq` | `127.0.0.1` | 61970 |

Install and upgrade create `/opt/prod/ax3l/conf/ax3l.json` if missing and
preserve valid existing files. The generated file contains both listener
entries and the outbound `llamasrv_url` (default `http://127.0.0.1:51001`).
CMDB discovers the listener defaults in code;
LlamaSrv's ports belong to LlamaSrv's inventory.

For example, use a shared LlamaSrv on Wintermute and override the report port:

```json
{
  "llamasrv_url": "http://wintermute:51001",
  "network": {
    "report": {
      "port": 28871
    }
  }
}
```

Listener entries accept an IPv4 `interface` and an integer `port` from 1 to
65535. Omitted entries and fields use defaults. A missing file also uses
defaults. `llamasrv_url` accepts an HTTP(S) base URL without credentials,
path, query, or fragment; Ax3l appends `/v1/chat/completions`. Unknown settings,
invalid addresses or ports, malformed URLs, and malformed JSON fail with a
field-specific error.

Edit the configuration and apply it from the current release checkout:

```sh
sudoedit /opt/prod/ax3l/conf/ax3l.json
sudo scripts/restart.sh
```

The restart helper validates configuration and generated units before stopping
Ax3l services. It regenerates reporting, Ax3l, and watchdog units, reloads
systemd, and restarts them without installing code or Python dependencies.
Use it when changing listener settings, because a plain `systemctl restart`
does not regenerate listener arguments. Network values are cached per Python
process and reloaded in new processes. The shared LLM interface can use the configured LlamaSrv URL.

Internal ZeroMQ clients use `127.0.0.1` for a wildcard `0.0.0.0` binding.
Reporting's `--host`/`--port`, Ax3l's `--zmq-endpoint`, and the
`AX3L_ZMQ_ENDPOINT` variable remain available for individual invocations.
Database and SnakeLab connections retain their separate outbound settings.
Uninstall removes the application configuration with the application directory.

## Shared inference and service lifecycle

Provision LlamaSrv separately with a model supporting native function calls.
Ax3l supplies the `submit_view` tool definition per request and handles accepted
values locally. It starts no MCP sessions and registers no tools with the shared
inference service.

Check the shared endpoint without sending an inference request:

```sh
curl -fsS http://wintermute:51001/health
curl -fsS http://wintermute:51001/props
```

Start the continuous four-view experiment service with:

```sh
.venv/bin/python -m ax3l.server.Ax3lServer
```

Use `--cycles 1` to stop after one view's selection, simulation, and evaluation,
or `--cycles 4` for four view turns. Initial and rotated-seed baselines do not
count toward that limit. Each round shuffles the views; each turn starts from the
current golden. Seed rotation is automatic after 16 consecutive scores equal to
or lower than the golden. Equal scores promote the candidate and increment that
counter; only strictly higher scores reset it. See
[runtime behavior](runtime-behaviour.md).
`--llm-url http://HOST:51001` overrides the configured
inference URL. The old optimization entry point and raw-output options remain
removed. Fresh installations generate configuration without the retired
decision-grace setting. See [Runtime Behaviour](/pages/runtime-behaviour) for the
cycle and restart semantics.

Startup order is **reporting → Ax3l → watchdog**; shutdown uses the reverse
order. The watchdog recovers only Ax3l and reporting. LlamaSrv's configuration,
model selection, health recovery, and lifecycle are managed independently, so
stopping, upgrading, or uninstalling Ax3l leaves shared inference running.

To update the local installation, run `sudo scripts/upgrade.sh` from the
desired release checkout. Upgrade requires an existing installation and needs
no MariaDB administrative access. It does not pull Git changes.

## Releases

The operator runs releases:

```sh
scripts/new-release.sh <version> "Release message"
```

Run from a clean feature branch with local `dev` and `main` up to date. The script
updates the version and changelog, merges through `dev` to `main`, tags and pushes
the release, then creates the next feature branch. It does not deploy the release on a remote system.
