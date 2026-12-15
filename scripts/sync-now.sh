#!/usr/bin/env bash
# Trigger one immediate sync cycle inside the running container.
# Usage: ./scripts/sync-now.sh [K20_HOST]
set -euo pipefail
K20="${1:-${K20_HOST:-root@192.168.3.195}}"
CONTAINER="${CONTAINER:-silksong-save-share}"
ssh "$K20" "docker exec $CONTAINER python3 -m app.sync once"
