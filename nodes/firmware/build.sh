#!/bin/sh
# Build (and optionally flash) the shelter node with the Arduino ESP32 core.
#   ./build.sh                    compile only
#   ./build.sh /dev/ttyACM0       compile and upload
# Needs node_secrets.h outside the repo:
#   nodes/gateway/.venv/bin/python nodes/gateway/provision.py --node-id 1 --key-id 1 \
#       --header ~/.config/cassini/node_secrets.h
set -e
cd "$(dirname "$0")"
SECRETS_DIR="${CASSINI_SECRETS_DIR:-$HOME/.config/cassini}"
CLI="${ARDUINO_CLI:-$(command -v arduino-cli || echo /opt/arduino-ide/resources/app/lib/backend/resources/arduino-cli)}"
CFG="${ARDUINO_CLI_CONFIG:-$HOME/.arduinoIDE/arduino-cli.yaml}"
FQBN="esp32:esp32:esp32s3:CDCOnBoot=cdc,USBMode=hwcdc"
[ -f "$SECRETS_DIR/node_secrets.h" ] || { echo "missing $SECRETS_DIR/node_secrets.h (see header of this script)"; exit 1; }
"$CLI" --config-file "$CFG" compile --fqbn "$FQBN" \
  --build-property "compiler.cpp.extra_flags=-I$SECRETS_DIR" \
  --build-property "compiler.c.extra_flags=-I$SECRETS_DIR" \
  --build-path "${BUILD_PATH:-/tmp/cassini-shelter-node-build}" \
  ${1:+--upload --port "$1"} shelter_node
