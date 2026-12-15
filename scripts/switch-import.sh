#!/usr/bin/env bash
# Run on the machine with the Switch USB connected.
# Pulls the server's Switch bridge dir back to the Switch's MTP save folder.
#
# Usage: ./scripts/switch-import.sh [K20_HOST]
# WARNING: overwrites the Switch save files. A copy of the old files is kept
#          in the container's /data/backups automatically by the sync engine.
set -euo pipefail
K20="${1:-${K20_HOST:-root@192.168.3.195}}"
CONTAINER="${CONTAINER:-silksong-save-share}"
GAME_DIR_HINT="${GAME_DIR_HINT:-Hollow Knight Silksong}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

MTP_URI="$(gio mount -l -i 2>/dev/null | awk '/activation_root=mtp:/{sub(/.*activation_root=/,"");print;exit}')"
if [ -z "$MTP_URI" ]; then
  echo "ERROR: no MTP device found. Put DBI into MTP mode and reconnect USB." >&2
  exit 1
fi
gio mount "$MTP_URI" >/dev/null 2>&1 || true
ROOT="$(find /run/user/$(id -u)/gvfs -maxdepth 1 -type d -name 'mtp:host=*' | head -1)"
GAME_DIR="$(find "$ROOT" -type d -name "$GAME_DIR_HINT" -print -quit)"
SAVE_DIR="$(find "$GAME_DIR" -mindepth 1 -maxdepth 1 -type d | head -1)"
if [ -z "${SAVE_DIR:-}" ]; then
  echo "ERROR: Switch save dir not found." >&2
  exit 1
fi

ssh "$K20" "docker exec -i $CONTAINER tar cf - -C /data/endpoints/switch ." \
  | tar -C "$STAGE" -xf -

for name in user4.dat shared.dat; do
  src="$STAGE/$name"
  if [ -s "$src" ]; then
    cp -- "$src" "$SAVE_DIR/$name"
    echo "Imported $name -> $SAVE_DIR ($(stat -c %s "$src") bytes)"
  fi
done
echo "Done. Exit DBI and launch the game to verify slot 4."
