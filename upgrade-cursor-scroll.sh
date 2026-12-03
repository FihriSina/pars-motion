#!/bin/sh
# Standalone cursor-only native upgrade; does not install the app or modify panel QML.
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec /usr/bin/python3 "$DIR/launch.py" upgrade-cursor-scroll "$@"
