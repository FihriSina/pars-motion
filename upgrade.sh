#!/bin/sh
# Staged user-level app update. SDDM theme files change only after a separate explicit collection update.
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
if [ "$("$BIN" --version)" != "$NEW_VERSION" ]; then
    echo 'Installed app version differs from source. Native update stopped.' >&2; exit 1
fi
ACTIVE=$(command -v pars-motion || true)
if [ "$ACTIVE" != "$BIN" ]; then printf 'PATH resolves pars-motion to %s; use %s gui explicitly.\n' "$ACTIVE" "$BIN"; fi
# The optional Control Station is prepared only when the user enables it.
# Refresh already-managed artwork with explicit consent and existing rollback.
if "$BIN" status --json | /usr/bin/python3 -c 'import json,sys; s=json.load(sys.stdin); sys.exit(0 if s.get("icon_update_available") else 1)'; then
    printf 'Ozel simgeler dahil yonetilen panel kodlari guncellensin mi? Plasma paneli kisa sure yeniden yuklenir. [e/H] '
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

# The popup is an independent appearance choice, never an implicit animation toggle.
if "$BIN" control-glass status | /usr/bin/python3 -c 'import json,sys; s=json.load(sys.stdin); sys.exit(0 if s.get("available") and s.get("widget_version") == "2.11.0" and (s.get("state")=="off" or s.get("update_available") or s.get("native_update_available") or s.get("profile") in ("native","cupertino","modular")) else 1)'; then
    printf '\nKDE Control Station Rounded Glass V17 uygulansin mi? Yalniz widget icin kose ve golge yardimcisi yerelde derlenir; ayarlar korunur. Basarisiz olursa mevcut gorunum kalir. [e/H] '
    read -r answer || answer=n
    case "$answer" in y|Y|yes|YES|e|E|evet|EVET)
        if ! "$BIN" control-glass on --profile rounded --yes; then
            echo 'Control Station skin not applied. Original files retained or recovery required; inspect control-glass status. No further changes will be attempted.' >&2
            exit 1
        fi;;
        *) echo 'Control Station appearance unchanged. Enable later from its Pars Motion card.';;
    esac
fi

# One explicit consent, all existing native libraries, independent failures visible.
printf '\nMevcut native imlec ve ruzgar eklentileri de guvenli guncellensin mi? [e/H] '
read -r answer || answer=n
case "$answer" in y|Y|yes|YES|e|E|evet|EVET)
    if ! "$BIN" native-update --yes; then
        echo 'Application updated; one or more native updates failed. Do not assume the effects are updated.' >&2
        "$BIN" native-report || true
        exit 1
    fi;;
    *) echo 'Native update skipped; old effects can remain. Run native-update later.';;
esac
"$BIN" native-report
printf '\nClose and reopen Pars Motion from the verified wrapper. Log out and back in if native libraries changed.\n'

