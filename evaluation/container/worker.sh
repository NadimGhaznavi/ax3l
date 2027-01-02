#!/bin/sh
# One E1 operation per rootless container, with the request and reply on stdio.
set -eu
test "$(hostname -s)" = neuromancer
cd "$(dirname "$0")"
root=$PWD
image=78f1c629abc2e604f4bfd70ac5b0d7611d39daa49a9139e215619bca08d888dc
sha256sum --quiet -c worker.sha256
exec podman --root "$root/storage" --runroot "$root/runtime" \
    --storage-driver overlay --storage-opt overlay.ignore_chown_errors=true \
    run --rm -i --pull=never --userns=keep-id:uid=65532,gid=65532 --user=65532:65532 \
    --read-only --network=none --cap-drop=all --security-opt=no-new-privileges \
    --pids-limit=128 --memory=3g --cpus=2 --sysctl='net.ipv4.ping_group_range=65532 65532' \
    -v "$root/prototypes/e1/runtime.py:/app/prototypes/e1/runtime.py:ro" \
    -v "$root/prototypes/e1/worker.py:/app/prototypes/e1/worker.py:ro" \
    "$image" -IB /app/prototypes/e1/worker.py
