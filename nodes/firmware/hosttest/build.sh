#!/bin/sh
# Builds the host-side tests from the same C sources the firmware uses.
set -e
cd "$(dirname "$0")"
SRC=../shelter_node/src
cc -std=c99 -O2 -Wall -Wextra -I $SRC -o hosttest hosttest.c $SRC/frame.c $SRC/monocypher.c
cc -std=c99 -O2 -Wall -Wextra -I $SRC -o countertest countertest.c $SRC/counter.c
cc -std=c99 -O2 -Wall -Wextra -I $SRC -o sensortest sensortest.c
cc -std=c99 -O2 -Wall -Wextra -I $SRC -o otaauthtest otaauthtest.c
