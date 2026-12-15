#!/bin/sh
set -e
python3 -m app.sync &
SYNC_PID=$!
python3 -m app.web &
WEB_PID=$!
trap 'kill $SYNC_PID $WEB_PID 2>/dev/null || true' TERM INT
wait -n $SYNC_PID $WEB_PID
