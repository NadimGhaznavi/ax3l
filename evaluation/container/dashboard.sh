#!/bin/sh
# Render a private snapshot in a second network-disabled container.
set -eu
test "$(hostname -s)" = neuromancer
cd "$(dirname "$0")"
root=$PWD
image=78f1c629abc2e604f4bfd70ac5b0d7611d39daa49a9139e215619bca08d888dc
umask 077
mkdir -p web
podman --root "$root/storage" --runroot "$root/runtime" \
    --storage-driver overlay --storage-opt overlay.ignore_chown_errors=true \
    run --rm --pull=never --userns=keep-id:uid=65532,gid=65532 --user=65532:65532 \
    --read-only --network=none --cap-drop=all --security-opt=no-new-privileges \
    --pids-limit=32 --memory=512m --cpus=1 --sysctl='net.ipv4.ping_group_range=65532 65532' \
    -v "$root/pages:/pages:ro" -v "$root/dashboard:/dashboard:ro" "$image" -B /dashboard/build_dashboard.py \
    --plotly /dashboard/plotly.min.js > web/index.tmp
mv web/index.tmp web/index.html
