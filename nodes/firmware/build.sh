#!/bin/sh
# Build (and optionally flash) the shelter node with the Arduino ESP32 core.
#   ./build.sh                    compile only
#   ./build.sh /dev/ttyACM0       compile and upload
# Needs node_secrets.h outside the repo:
#   nodes/gateway/.venv/bin/python nodes/gateway/provision.py --node-id 1 --key-id 1 \
#       --header ~/.config/cassini/node_secrets.h
#
# Nonce safety: each (node id, key id) may be flashed once. A second board with the
# same secrets, or a reflash after erase_flash, would restart the frame counter under
# the same key and reuse nonces. Successful uploads are recorded in
# $SECRETS_DIR/flashed.txt and a repeat is refused: provision a new --key-id instead.
# ALLOW_SAME_KEY=1 overrides, only for reflashing the SAME board with its NVS intact.
set -e
cd "$(dirname "$0")"
SECRETS_DIR="${CASSINI_SECRETS_DIR:-$HOME/.config/cassini}"
CLI="${ARDUINO_CLI:-$(command -v arduino-cli || echo /opt/arduino-ide/resources/app/lib/backend/resources/arduino-cli)}"
CFG="${ARDUINO_CLI_CONFIG:-$HOME/.arduinoIDE/arduino-cli.yaml}"
FQBN="esp32:esp32:esp32s3:CDCOnBoot=cdc,USBMode=hwcdc"
SECRETS="$SECRETS_DIR/node_secrets.h"
LEDGER="$SECRETS_DIR/flashed.txt"
PORT="$1"

[ -f "$SECRETS" ] || { echo "missing $SECRETS (see header of this script)"; exit 1; }
NODE_ID=$(sed -n 's/^#define NODE_ID \([0-9][0-9]*\).*/\1/p' "$SECRETS")
KEY_ID=$(sed -n 's/^#define NODE_KEY_ID \([0-9][0-9]*\).*/\1/p' "$SECRETS")
[ -n "$NODE_ID" ] && [ -n "$KEY_ID" ] || { echo "could not read NODE_ID / NODE_KEY_ID from $SECRETS"; exit 1; }
ENTRY="node=$NODE_ID key=$KEY_ID"

if [ -n "$PORT" ] && [ -f "$LEDGER" ] && grep -q "^$ENTRY " "$LEDGER"; then
  if [ "${ALLOW_SAME_KEY:-0}" = "1" ]; then
    echo "WARNING: $ENTRY was already flashed. Only safe on the same board with its NVS intact."
  else
    echo "refusing to flash $ENTRY again: it was already flashed ($(grep "^$ENTRY " "$LEDGER" | tail -1))."
    echo "Reusing a key after erase_flash or on another board reuses nonces. Provision a new --key-id:"
    echo "  nodes/gateway/.venv/bin/python nodes/gateway/provision.py --node-id $NODE_ID --key-id $((KEY_ID + 1)) --header $SECRETS"
    exit 2
  fi
fi

"$CLI" --config-file "$CFG" compile --fqbn "$FQBN" \
  --build-property "compiler.cpp.extra_flags=-I$SECRETS_DIR" \
  --build-property "compiler.c.extra_flags=-I$SECRETS_DIR" \
  --build-path "${BUILD_PATH:-/tmp/cassini-shelter-node-build}" \
  ${PORT:+--upload --port "$PORT"} shelter_node

if [ -n "$PORT" ]; then
  echo "$ENTRY $(date -u +%Y-%m-%dT%H:%M:%SZ) port=$PORT" >> "$LEDGER"
  echo "recorded $ENTRY in $LEDGER"
fi
