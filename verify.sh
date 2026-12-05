#!/bin/sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$DIR"
exec "${PARS_TEST_PYTHON:-/usr/bin/python3}" verify.py "$@"
