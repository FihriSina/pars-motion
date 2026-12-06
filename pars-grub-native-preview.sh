#!/usr/bin/env bash
# Stage the requested V5 theme; do not select it or reboot.
set -euo pipefail
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$base"
exec /usr/bin/python3 -m pars_motion grub-theme stage "${1:-pars-glass}" --resolution "${2:-standard}" --yes
