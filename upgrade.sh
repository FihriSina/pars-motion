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
    0.1.38|0.1.39|0.1.40|0.1.41|0.1.42|0.1.43|0.1.44|0.1.45)
        bash "$DIR/verify.sh" --panel-qml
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
if [ "$OLD_VERSION" != 0.1.42 ] && [ "$OLD_VERSION" != 0.1.43 ] && [ "$OLD_VERSION" != 0.1.44 ] && [ "$OLD_VERSION" != 0.1.45 ]; then
    printf 'Sekiz SDDM temasi test edilip kurulsun mu? [e/H] '
    read -r answer || answer=n
    case "$answer" in y|Y|yes|YES|e|E|evet|EVET) "$BIN" sddm-themes install --yes;; esac
fi

# Installed artwork is refreshed only with consent; the existing transaction
# manager keeps the enabled effects, styles, colors, panel layout and rollback.
if "$BIN" status --json | /usr/bin/python3 -c 'import json,sys; s=json.load(sys.stdin); sys.exit(0 if s.get("icon_update_available") else 1)'; then
    printf 'Optimize edilmis panel dalgalanma kodlari uygulansin mi? Plasma paneli kisa sure yeniden yuklenir. [e/H] '
    read -r answer || answer=n
    case "$answer" in y|Y|yes|YES|e|E|evet|EVET)
        if ! "$BIN" refresh-icons --yes; then
            echo 'Panel refresh failed; existing transaction recovery is preserved. Use diagnostics before retrying.' >&2
            exit 1
        fi;;
        *) echo 'Panel kodlari degistirilmedi. Daha sonra Simgeleri guncelle dugmesini kullanabilirsiniz.';;
    esac
fi
