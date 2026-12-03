#!/bin/sh
# User-authorized staged upgrade. Never restart SDDM or the desktop session.
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BIN="$HOME/.local/bin/pars-motion"
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user (not sudo).'; exit 1; fi
OLD_VERSION=none
if [ -x "$BIN" ]; then
    OLD_VERSION=$("$BIN" --version)
    printf 'Installed app: %s\n' "$OLD_VERSION"
    "$BIN" status
elif command -v pars-motion >/dev/null 2>&1; then
    echo 'System-wide installation detected. Use the DEB package and the documented refresh command instead.'; exit 1
fi
printf 'Source app: '; /usr/bin/python3 "$DIR/launch.py" --version
# Fail closed before changing any installed file if Qt/KDE preflight fails.
bash "$DIR/verify.sh" --panel-qml
bash "$DIR/install.sh"
if ! "$BIN" refresh-icons --yes; then
    echo 'Panel refresh failed. Existing transaction recovery is handled by Pars Motion.'
    echo 'Restoring the previous app if available.'
    if [ "$OLD_VERSION" != 0.1.38 ] && [ "$OLD_VERSION" != none ]; then bash "$DIR/install.sh" --rollback || true; fi
    exit 1
fi
printf 'Dort SDDM temasi da guncellensin mi? [e/H] '
read -r answer || answer=n
case "$answer" in y|Y|yes|YES|e|E|evet|EVET) "$BIN" sddm-themes install --yes;; esac
printf 'Installed app: '; "$BIN" --version
