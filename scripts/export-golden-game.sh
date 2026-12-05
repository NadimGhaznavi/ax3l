#!/usr/bin/env bash
# Publish one snapshot without restarting Ax3l or changing experimental state.
set -euo pipefail

if [[ $# == 1 && ( $1 == -h || $1 == --help ) ]]; then
    cat <<'HELP'
Usage: sudo scripts/export-golden-game.sh [--output-dir DIR] [--gif-dir DIR] [--gif-duration-ms MS]

Publishes the current completed golden run to /srv/ax3llive/golden.json and
an immutable GIF under /srv/ax3llive/games/. Reuses a cached animation when
available; otherwise reads captured frames from Snake Lab and renders a copy.
Leaves the previous snapshot available if publication fails.
Uses the installed application and /etc/ax3l/database.env.
Does not restart services, write experiment data, or schedule future exports.
HELP
    exit 0
fi
[[ $EUID == 0 ]] || { printf 'Run scripts/export-golden-game.sh as root.\n' >&2; exit 1; }
install_dir=/opt/prod/ax3l
config_file=/etc/ax3l/database.env
[[ -x $install_dir/.venv/bin/python && -f $install_dir/ax3l/server/ExportGoldenGame.py && -f $config_file ]] || {
    printf 'Install the golden-game exporter before running this helper.\n' >&2
    exit 1
}

# Pass the generated environment literally; never execute the credentials file.
mapfile -t database_environment < "$config_file"
cd -- "$install_dir"
env -- "${database_environment[@]}" nice -n 10 \
    "$install_dir/.venv/bin/python" -B -m ax3l.server.ExportGoldenGame "$@"
