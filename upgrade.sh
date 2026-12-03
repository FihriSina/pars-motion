#!/bin/sh
# Staged update; SDDM installation remains a separately authorized action.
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
    echo 'System-wide installation detected. Use the DEB package instead.'; exit 1
fi
printf 'Source app: '; /usr/bin/python3 "$DIR/launch.py" --version
case "$OLD_VERSION" in
    0.1.38|0.1.39|0.1.40|0.1.41)
        bash "$DIR/verify.sh"
        bash "$DIR/install.sh";;
    *)
        bash "$DIR/verify.sh" --panel-qml
        bash "$DIR/install.sh"
        if ! "$BIN" refresh-icons --yes; then
            echo 'Panel refresh failed. Existing transaction recovery is handled by Pars Motion.'
            if [ "$OLD_VERSION" != none ]; then bash "$DIR/install.sh" --rollback || true; fi
            exit 1
        fi;;
esac
printf 'Installed app: '; "$BIN" --version
if [ "$OLD_VERSION" != 0.1.40 ] && [ "$OLD_VERSION" != 0.1.41 ]; then
    printf 'Alti SDDM temasi test edilip kurulsun mu? [e/H] '
    read -r answer || answer=n
    case "$answer" in y|Y|yes|YES|e|E|evet|EVET) "$BIN" sddm-themes install --yes;; esac
fi
