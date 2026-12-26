---
title: Scripts
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-scripts
---

Run the following commands from the project checkout.

| Script | Purpose | Command |
| :--- | :--- | :--- |
| `install.sh` | Creates the installation, service account, database and credentials. Installs and starts Ax3l services. | `sudo scripts/install.sh` |
| `upgrade.sh` | Updates application modules and service units while preserving existing data, credentials and accounts. | `sudo scripts/upgrade.sh` |
| `install-services.sh` | Installs application modules and systemd service units and starts Ax3l services. Can also resume an incomplete installation. | `sudo scripts/install-services.sh` |
| `restart.sh` | Validates the configuration, regenerates service units and restarts Ax3l services. | `sudo scripts/restart.sh` |
| `services.sh` | Starts or stops Ax3l services in dependency order. | `sudo scripts/services.sh start` or `sudo scripts/services.sh stop` |
| `reset-conversation.sh` | Resets the current LLM conversation, regenerating its prompt and image while preserving experiment progress. | `sudo scripts/reset-conversation.sh` |
| `increment-seed.sh` | Requests a random seed increment after the current view completes and establishes a new golden baseline. | `sudo scripts/increment-seed.sh` |
| `export-golden-game.sh` | Manually publishes the [Ax3l Live]({{ '/live/' | relative_url }}) dashboard, plots, record configurations and game replays. Rejects overlapping publishers and silently preserves the previous snapshot on failure. | `sudo scripts/export-golden-game.sh` |
| `backup-db.sh` | Creates a timestamped backup of the Ax3l database. | `sudo scripts/backup-db.sh` |
| `wipe-db.sh` | Stops Ax3l services and deletes Ax3l events and Snake Lab simulations while preserving database schemas. **Deletes experimental data.** | `sudo scripts/wipe-db.sh` |
| `uninstall.sh` | Removes the Ax3l installation, service units, database, credentials and service account. **Deletes Ax3l data.** | `sudo scripts/uninstall.sh` |
| `new-release.sh` | Creates a release, updates the version and changelog, merges branches, tags and pushes the release, and creates the next feature branch. Requires a clean feature branch and up-to-date local `dev` and `main` branches. | `scripts/new-release.sh <version> "Release message"` |

## Live snapshot export

The main experiment launches a standalone publisher after each completed
simulation's comparison and state have been saved. It continues immediately;
the publisher reads source data, refreshes derived reporting summaries, renders
assets and writes the public snapshot in a separate process at normal priority.
It does not change experiment state or the LLM conversation.

Run `sudo scripts/export-golden-game.sh` for a manual publication using the
installed application and its existing database credentials. Both entry points
share a nonblocking filesystem lock under `/srv/ax3llive`; a second publication
request exits without queueing. Failures are silent and return a nonzero exit
status. The previous published snapshot remains available.

The BMOps origin serves `https://ax3llive.osoyalce.com/dashboard.json` for the
[Ax3l Live page]({{ '/live/' | relative_url }}). Its version 1 payload includes the six statistics,
`exported_at` in UTC, the best completed record's game, the newest-first record
history, and relative URLs for Plotly data and its JavaScript bundle. Record
history includes the initial completed score and subsequent strict all-time
improvements across all seeds. Ties and lower seed baselines add no records.
Game and move totals cover completed simulations, matching reporting summaries.

Configurations, replay pages, game GIFs, plots, and the Plotly bundle are
immutable assets published before the JSON pointer is atomically replaced.
Existing record assets are reused; new records use cached game GIFs or captured
frames without changing the reporting GIF cache. Earlier exported assets remain
available. The browser checks for a newer snapshot every 30 seconds while the
page is visible and supports manual refresh. The publication timestamp stays
unchanged after a failed export. No scheduled publisher is needed.

Install or upgrade the application to deploy the new publisher and service
write permissions. BMOps mounts /srv/ax3llive read-only in K3s.
Request route changes under ax3l/prod. Verify revalidation on dashboard.json
and golden.json. Publish website changes through the normal Pages release.

[Documentation index]({{ '/' | relative_url }})
