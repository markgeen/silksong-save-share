#!/usr/bin/env bash
# Open the web panel port on the K20 Android host layer.
# Only needed when the container is NOT using --network host.
# Run from an admin machine with adb access to K20:5555.
set -euo pipefail
K20_ADB="${K20_ADB:-192.168.3.195:5555}"
HOST_IP="${HOST_IP:-192.168.3.195}"
CONTAINER_IP="${1:-}"
PORT="${PORT:-8093}"

if [ -z "$CONTAINER_IP" ]; then
  echo "Usage: $0 <container-ip>   (skip if container runs --network host)" >&2
  exit 1
fi

adb connect "$K20_ADB" >/dev/null
adb -s "$K20_ADB" shell "
  iptables -t nat -C PREROUTING -p tcp --dport $PORT -j DNAT --to-destination $CONTAINER_IP:$PORT 2>/dev/null \\
    || iptables -t nat -I PREROUTING -p tcp --dport $PORT -j DNAT --to-destination $CONTAINER_IP:$PORT
  iptables -I INPUT -p tcp --dport $PORT -j ACCEPT
"
echo "Opened $HOST_IP:$PORT -> $CONTAINER_IP:$PORT"
