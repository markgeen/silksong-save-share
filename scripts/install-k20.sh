#!/usr/bin/env bash
# Build and start the save-share container on a K20/DroidSpace Docker host.
# Run from the project root on your admin machine (or copy the folder to K20).
set -euo pipefail
K20="${1:-${K20_HOST:-root@192.168.3.195}}"
CONTAINER="${CONTAINER:-silksong-save-share}"
REMOTE_DIR="${REMOTE_DIR:-/opt/silksong-save-share}"

# K20's old kernel cannot run BuildKit (bpf cgroup device error).
echo "[1/3] copying project to $K20:$REMOTE_DIR"
ssh "$K20" "mkdir -p $REMOTE_DIR"
tar cf - --exclude=.git --exclude=data --exclude=.env . | \
  ssh "$K20" "tar xf - -C $REMOTE_DIR"

echo "[2/3] building image (BuildKit disabled for K20)"
ssh "$K20" "cd $REMOTE_DIR && DOCKER_BUILDKIT=0 docker build --network host -t silksong-save-share:latest ."

echo "[3/3] (re)creating container"
ssh "$K20" "docker rm -f $CONTAINER >/dev/null 2>&1 || true; \
  docker run -d --name $CONTAINER --restart unless-stopped --network host \
    --env-file $REMOTE_DIR/.env \
    -v $REMOTE_DIR/data:/data \
    -v $REMOTE_DIR/data/switch:/data/endpoints/switch \
    -v /root/.ssh/silksong_sync_ed25519:/root/.ssh/id_ed25519:ro \
    silksong-save-share:latest"

echo "Container started. Open http://192.168.3.195:8093/ (user/password from .env)."
echo "If port 8093 is not reachable from LAN, run scripts/k20-open-port.sh."
