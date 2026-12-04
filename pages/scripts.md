---
title: Scripts
author_profile: true
classes: wide
layout: single
---

![Ax3l]({{ '/pages/images/ax3l.png' | relative_url }})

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
| `backup-db.sh` | Creates a timestamped backup of the Ax3l database. | `sudo scripts/backup-db.sh` |
| `wipe-db.sh` | Stops Ax3l services and deletes Ax3l events and Snake Lab simulations while preserving database schemas. **Deletes experimental data.** | `sudo scripts/wipe-db.sh` |
| `uninstall.sh` | Removes the Ax3l installation, service units, database, credentials and service account. **Deletes Ax3l data.** | `sudo scripts/uninstall.sh` |
| `new-release.sh` | Creates a release, updates the version and changelog, merges branches, tags and pushes the release, and creates the next feature branch. Requires a clean feature branch and up-to-date local `dev` and `main` branches. | `scripts/new-release.sh <version> "Release message"` |
