#!/usr/bin/env bash
# Publish the live dashboard without restarting Ax3l or changing experimental state.
set -euo pipefail

if [[ $# == 1 && ( $1 == -h || $1 == --help ) ]]; then
    cat <<'HELP'
Usage: sudo scripts/export-golden-game.sh [--output-dir DIR] [--gif-dir DIR] [--gif-duration-ms MS]

Publishes stats, plots, and all-time record configurations and games to
/srv/ax3llive/dashboard.json and immutable assets. Reuses published record assets
and cached animations; otherwise reads captured frames from Snake Lab.
Leaves the previous snapshot available if publication fails. A second publisher
is rejected immediately. Failures are silent and return a nonzero exit status.
Uses the installed application and /etc/ax3l/database.env.
Does not restart services or change experiment data.
HELP
    exit 0
fi
[[ $EUID == 0 ]] || { printf 'Run scripts/export-golden-game.sh as root.\n' >&2; exit 1; }
install_dir=/opt/prod/ax3l
config_file=/etc/ax3l/database.env
[[ -x $install_dir/.venv/bin/python && -f $install_dir/ax3l/server/PublishLive.py && -f $config_file ]] || {
    printf 'Install the live publisher before running this helper.\n' >&2
    exit 1
}

# Pass the generated environment literally; never execute the credentials file.
mapfile -t database_environment < "$config_file"
cd -- "$install_dir"
env -- "${database_environment[@]}" \
    "$install_dir/.venv/bin/python" -B -m ax3l.server.PublishLive "$@"
