#!/usr/bin/env bash
# Run on the machine where the Switch USB is connected (with DBI in MTP mode).
# Copies the Switch's plain-JSON saves into the server's Switch bridge dir.
#
# Usage: ./scripts/switch-export.sh [K20_HOST]
# Requires: gio (GLib), ssh, tar. The Switch must be showing DBI MTP (SD/system).
set -euo pipefail
K20="${1:-${K20_HOST:-root@192.168.3.195}}"
CONTAINER="${CONTAINER:-silksong-save-share}"
GAME_DIR_HINT="${GAME_DIR_HINT:-Hollow Knight Silksong}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

# 1. Find the MTP volume and mount it if needed.
MTP_URI="$(gio mount -l -i 2>/dev/null | awk '/activation_root=mtp:/{sub(/.*activation_root=/,"");print;exit}')"
if [ -z "$MTP_URI" ]; then
  echo "ERROR: no MTP device found. Put DBI into MTP mode and reconnect USB." >&2
  exit 1
fi
gio mount "$MTP_URI" >/dev/null 2>&1 || true
ROOT="$(find /run/user/$(id -u)/gvfs -maxdepth 1 -type d -name 'mtp:host=*' | head -1)"
if [ -z "$ROOT" ]; then
  echo "ERROR: MTP volume did not mount." >&2
  exit 1
fi

# 2. Locate the game's save folder (DBI exposes a virtual "存档" tree).
GAME_DIR="$(find "$ROOT" -type d -name "$GAME_DIR_HINT" -print -quit)"
if [ -z "$GAME_DIR" ]; then
  echo "ERROR: '$GAME_DIR_HINT' not found under $ROOT" >&2
  exit 1
fi
SAVE_DIR="$(find "$GAME_DIR" -mindepth 1 -maxdepth 1 -type d | head -1)"
if [ -z "$SAVE_DIR" ]; then
  echo "ERROR: no profile folder under $GAME_DIR" >&2
  exit 1
fi
echo "Switch save dir: $SAVE_DIR"

# 3. Copy to staging, refusing empty sources (never truncate a target).
found=0
for name in user4.dat shared.dat; do
  src="$SAVE_DIR/$name"
  if [ -s "$src" ]; then
    cp -- "$src" "$STAGE/$name"
    echo "  + $name ($(stat -c %s "$STAGE/$name") bytes)"
    found=1
  fi
done
if [ "$found" -eq 0 ]; then
  echo "ERROR: no save files found; nothing exported." >&2
  exit 1
fi

# 4. Stream into the container's Switch bridge directory.
tar -C "$STAGE" -cf - . | ssh "$K20" \
  "docker exec -i $CONTAINER tar xf - -C /data/endpoints/switch"
echo "Exported Switch saves -> $CONTAINER:/data/endpoints/switch"
echo "Now run: ./scripts/sync-now.sh $K20"
