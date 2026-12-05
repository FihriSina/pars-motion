#!/bin/sh
# Staged v0.1.53 update. No automatic SDDM, Plymouth or unrelated theme action.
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
NEW_VERSION=$(/usr/bin/python3 "$DIR/launch.py" --version)
printf 'Source app: %s\n' "$NEW_VERSION"
if [ "$OLD_VERSION" != none ] && dpkg --compare-versions "$OLD_VERSION" gt "$NEW_VERSION"; then
    echo 'A newer version is installed; refusing downgrade.' >&2; exit 1
fi
# Require real target Qt and QML preflight, before replacing the app.
bash "$DIR/verify.sh" --panel-qml
if [ "$OLD_VERSION" != "$NEW_VERSION" ]; then bash "$DIR/install.sh"; fi
printf 'Installed app: '; "$BIN" --version
# The optional Control Station is prepared only when the user enables it.
# Refresh already-managed artwork with explicit consent and existing rollback.
if "$BIN" status --json | /usr/bin/python3 -c 'import json,sys; s=json.load(sys.stdin); sys.exit(0 if s.get("icon_update_available") else 1)'; then
    printf 'Konsole ve Control Station icin yonetilen panel kodlari guncellensin mi? Plasma paneli kisa sure yeniden yuklenir. [e/H] '
    read -r answer || answer=n
    case "$answer" in y|Y|yes|YES|e|E|evet|EVET)
        if ! "$BIN" refresh-icons --yes; then
            echo 'Panel refresh failed. Check recovery status; no further changes will be attempted.' >&2
            if [ "$OLD_VERSION" != none ] && [ "$OLD_VERSION" != "$NEW_VERSION" ] && "$BIN" status --json | /usr/bin/python3 -c 'import json,sys; s=json.load(sys.stdin); sys.exit(0 if not any(s.get(k) for k in ("pending","error","drift")) else 1)'; then
                bash "$DIR/install.sh" --rollback || true
            fi
            exit 1
        fi;;
        *) echo 'Panel kodlari degistirilmedi. Daha sonra Simgeleri guncelle dugmesini kullanabilirsiniz.';;
    esac
fi

# The user explicitly installs or updates the native Wind Shift plugin.
printf '\nKonsole: Efektler > Uygulama simgeleri. Konsole acik olmalidir.\nWind Shift: Efektler > Masaustu Efektleri > Pars Wind Shift > Kur / Native guncelleme gerekli.\n'

printf "
Magnified Capsule Scroll (native libraries): run pars-motion upgrade-cursor-scroll --yes for existing user-local effects. New wind styles: pars-motion install-wind --yes. Then log out and back in once. Check pars-motion cursor-scroll-status and pars-motion wind status.\n"
