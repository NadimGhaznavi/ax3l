#!/usr/bin/env bash
# Queue a seed increment without interrupting the running experiment.
set -euo pipefail

usage() {
    cat <<'HELP'
Usage: sudo scripts/increment-seed.sh

Queues one seed increment after the current view finishes its normal selection,
simulation, comparison, and evaluation. Ax3l then runs the golden configuration
with seed +1 and adopts that result as the new golden baseline, even if lower.
Requests queued before a rotation starts are combined into one increment.
Does not restart services or interrupt conversations or simulations.
If Ax3l is stopped, the request remains queued until its normal workflow resumes.

Uses the installed application and /etc/ax3l/database.env.
Deploy this feature with scripts/upgrade.sh before using the helper.
HELP
}

if [[ $# == 1 && ( $1 == -h || $1 == --help ) ]]; then
    usage
    exit 0
fi
if [[ $# != 0 ]]; then
    usage >&2
    exit 2
fi
[[ $EUID == 0 ]] || { printf 'Run scripts/increment-seed.sh as root.\n' >&2; exit 1; }
install_dir=/opt/prod/ax3l
config_file=/etc/ax3l/database.env
[[ -x $install_dir/.venv/bin/python && -f $install_dir/ax3l/server/IncrementSeed.py && -f $config_file ]] || {
    printf 'Install or upgrade Ax3l before requesting a seed increment.\n' >&2
    exit 1
}

# Pass the generated environment literally; never execute the credentials file.
mapfile -t database_environment < "$config_file"
cd -- "$install_dir"
env -- "${database_environment[@]}" "$install_dir/.venv/bin/python" -B -m ax3l.server.IncrementSeed
