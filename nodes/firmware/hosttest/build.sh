#!/bin/sh
# Builds the host-side interop test from the same C sources the firmware uses.
set -e
cd "$(dirname "$0")"
cc -std=c99 -O2 -Wall -Wextra -I ../shelter_node/src -o hosttest hosttest.c ../shelter_node/src/frame.c ../shelter_node/src/monocypher.c
