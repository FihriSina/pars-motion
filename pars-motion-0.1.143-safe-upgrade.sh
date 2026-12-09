#!/bin/sh
# Safe user-level upgrade from Pars Motion 0.1.142 to 0.1.143.
# Adds the verified full-range Plymouth progress setting to newly staged themes.
set -eu

if [ "$(id -u)" -eq 0 ]; then
    echo "Run this as your normal desktop user, not with sudo." >&2
    exit 1
fi

EXPECTED_SHA="__ZIP_SHA256__"
ZIP=${1:-}
if [ -z "$ZIP" ]; then
    ZIP=$(find "$HOME" -maxdepth 4 -type f -name 'pars-motion-0.1.143.zip' -print -quit 2>/dev/null || true)
fi
if [ -z "$ZIP" ] || [ ! -f "$ZIP" ]; then
    echo "Could not find pars-motion-0.1.143.zip under your home directory." >&2
    echo "Place the ZIP in Downloads/Indirilenler or pass its full path as the first argument." >&2
    exit 1
fi

ACTUAL_SHA=$(sha256sum "$ZIP" | awk '{print $1}')
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
    echo "ZIP checksum does not match the inspected source archive. No changes made." >&2
    echo "Expected: $EXPECTED_SHA" >&2
    echo "Found:    $ACTUAL_SHA" >&2
    exit 1
fi

DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
BIN="$HOME/.local/bin/pars-motion"
APP="$DATA_HOME/pars-motion/app"
APP_BACKUP="$DATA_HOME/pars-motion/app.before-0.1.143"
DESKTOP="$DATA_HOME/applications/pars-motion.desktop"

if [ ! -x "$BIN" ]; then
    echo "Expected user-level launcher is missing: $BIN" >&2
    echo "No changes made; inspect the installation before proceeding." >&2
    exit 1
fi
if [ -L "$BIN" ] || [ -L "$DESKTOP" ] || [ -L "$APP" ]; then
    echo "A user installation path is a symlink. Refusing to overwrite it." >&2
    exit 1
fi
if [ -e "$DESKTOP" ] && [ ! -f "$DESKTOP" ]; then
    echo "The user desktop entry is not a regular file. Refusing to overwrite it." >&2
    exit 1
fi
if [ -e "$APP_BACKUP" ]; then
    echo "The installer backup path already exists: $APP_BACKUP" >&2
    echo "No changes made; preserve and inspect that backup first." >&2
    exit 1
fi

CURRENT=$("$BIN" --version)
if [ "$CURRENT" != "0.1.142" ]; then
    echo "Expected user-level Pars Motion 0.1.142, found $CURRENT. No changes made." >&2
    exit 1
fi

TMP=$(mktemp -d)
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT HUP INT TERM

unzip -tq "$ZIP" >/dev/null
unzip -q "$ZIP" -d "$TMP"
SRC="$TMP/pars-motion"
if [ ! -f "$SRC/install.sh" ] \
    || ! grep -q '^version = "0.1.143"$' "$SRC/pyproject.toml" \
    || ! grep -q '__version__ = "0.1.143"' "$SRC/pars_motion/__init__.py" \
    || ! grep -q '"planet-golden-orange"' "$SRC/pars_motion/boot_artwork.py" \
    || ! grep -q "'planet-golden-orange':'splash_mascot_planet_golden_orange'" "$SRC/pars_motion/gui.py" \
    || ! grep -q 'drop_preexisting_sha' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'comment=False' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'test_adopts_exact_one_line_recovery_drop_in_and_preserves_it_on_restore' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'id = \"__timeout__\"' "$SRC/tools/generate_grub_v4.py" \
    || ! grep -q 'systemd.show_status=error' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'AUTO_PROGRESS_ARGS' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q "TAG='pars-motion-v10'" "$SRC/pars_motion/grub_native.py" \
    || ! grep -q 'test_v9_override_migrates_to_v10_and_restores' "$SRC/tests/test_grub_native.py" \
    || ! grep -q 'V9_TEXTLESS_TERMINAL_COLOR_SCRIPT' "$SRC/pars_motion/grub_native.py" \
    || ! grep -q 'test_v9_ice_glass_fullhd_activation_adopts_exact_legacy_terminal_helper' "$SRC/tests/test_grub_native.py" \
    || ! grep -q 'QComboBox#grubModeBox QAbstractItemView::item:selected' "$SRC/pars_motion/ui_theme.py" \
    || ! grep -q "setObjectName('grubModeBox')" "$SRC/pars_motion/gui.py" \
    || ! grep -q 'QUIET_PROGRESS_ARGS' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'loglevel=0' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'systemd.show_status=false' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'def configure_display' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'splashQuietCheck' "$SRC/pars_motion/gui.py" \
    || ! grep -q 'splash_display_action' "$SRC/pars_motion/gui.py" \
    || ! grep -q 'test_display_toggle_updates_adopted_drop_checksum_and_restore_preserves_it' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'test_display_status_does_not_read_root_only_private_journal' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'test_display_status_does_not_read_root_only_grub_config' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'The exact root-owned, world-readable drop-in is the persisted source' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'test_display_status_still_rejects_unknown_public_dropin' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'Privileged apply/restore operations continue to verify the private transaction journal' "$SRC/CHANGELOG.md" \
    || ! grep -q "'ShowAnimationPercent':'1.0'" "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'PROGRESS_THEME_DESCRIPTOR_REVISION' "$SRC/pars_motion/boot_splash.py" \
    || ! grep -q 'test_generated_progress_animation_uses_full_progress_range' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'test_descriptor_revision_stages_new_immutable_theme_directory' "$SRC/tests/test_boot_progress.py" \
    || ! grep -q 'Pars Motion 0.1.143 - safe Plymouth progress range' "$SRC/CHANGELOG.md" \
    || ! grep -q '__version__ = "0.1.143"' "$SRC/pars_motion/__init__.py"; then
    echo "Archive contents do not identify the expected Pars Motion 0.1.143 build. No changes made." >&2
    exit 1
fi

/usr/bin/python3 -I - "$SRC" <<'PY'
import sys
from pathlib import Path
src = Path(sys.argv[1])
sys.path.insert(0, str(src))
from pars_motion.boot_artwork import MASCOTS, prepare_mascot, read_rgba_png, color_hex
from pars_motion.grub_native import V9_TEXTLESS_TERMINAL_COLOR_SCRIPT
if len(V9_TEXTLESS_TERMINAL_COLOR_SCRIPT) != 1401:
    raise SystemExit('The exact V9 terminal-helper migration fixture is missing; no changes made.')
expected = {
    'moon-realistic': '#ffffff',
    'whale-classic': '#3b6bd1',
    'whale-moon-clouds': '#8495d1',
    'moon-crater-detail': '#ffffff',
    'whale-origami-geometric': '#2b99f6',
    'whale-origami-blue': '#2aabea',
    'planet-orange': '#f36602',
    'planet-golden-orange': '#f7b039',
    'moon-pastel': '#f5d8ad',
    'whale-origami-minimal': '#198cee',
}
if len(MASCOTS) != 20 or not set(expected) <= set(MASCOTS):
    raise SystemExit('The 20-choice boot mascot catalog is incomplete; no changes made.')
for key, glow in expected.items():
    path = MASCOTS[key]
    if not path.is_file() or path.is_symlink():
        raise SystemExit(f'Missing or unsafe mascot artwork: {key}')
    width, height, pixels = read_rgba_png(path)
    if max(width, height) > 512 or min(width, height) < 1 or pixels[3] != 0:
        raise SystemExit(f'Unexpected image geometry or opaque corner for {key}')
    _, detected = prepare_mascot(path)
    if color_hex(detected) != glow:
        raise SystemExit(f'Unexpected detected glow for {key}: {color_hex(detected)}')
labels = {
    'moon-realistic': 'splash_mascot_moon_realistic',
    'whale-classic': 'splash_mascot_whale_classic',
    'whale-moon-clouds': 'splash_mascot_whale_moon_clouds',
    'moon-crater-detail': 'splash_mascot_moon_crater',
    'whale-origami-geometric': 'splash_mascot_whale_origami_geometric',
    'whale-origami-blue': 'splash_mascot_whale_origami_blue',
    'planet-orange': 'splash_mascot_planet_orange',
    'planet-golden-orange': 'splash_mascot_planet_golden_orange',
    'moon-pastel': 'splash_mascot_moon_pastel',
    'whale-origami-minimal': 'splash_mascot_whale_origami_minimal',
}
gui = (src / 'pars_motion' / 'gui.py').read_text()
i18n = (src / 'pars_motion' / 'i18n.py').read_text()
for mascot, label in labels.items():
    if f"'{mascot}':'{label}'" not in gui or f"'{label}'" not in i18n:
        raise SystemExit(f'GUI selector or translation missing for {mascot}')
for token in ('splashQuietCheck', 'splashDisplayApply', 'splash_display_action'):
    if token not in gui:
        raise SystemExit(f'Quiet display GUI control missing: {token}')
for key in ('splash_display_title', 'splash_display_intro', 'splash_display_quiet', 'splash_display_result_quiet'):
    if f"'{key}'" not in i18n:
        raise SystemExit(f'Quiet display translation missing: {key}')
PY

STAMP=$(date +%Y%m%d-%H%M%S)
cp -a "$BIN" "$BIN.before-v0.1.143-$STAMP"
if [ -f "$DESKTOP" ]; then
    cp -a "$DESKTOP" "$DESKTOP.before-v0.1.143-$STAMP"
fi

echo "Source ZIP, SHA256, 20-mascot catalog, GRUB contrast, quiet-display status handling and Plymouth progress-range fix verified: Pars Motion 0.1.143"
echo "Current user launcher: $CURRENT"
echo "Scope: user app bundle and boot mascot catalog only. No Plymouth theme, initramfs, GRUB, SDDM, panel QML or native effect is changed by this app upgrade."
echo "Launcher backup: $BIN.before-v0.1.143-$STAMP"
if [ -f "$DESKTOP" ]; then
    echo "Desktop-entry backup: $DESKTOP.before-v0.1.143-$STAMP"
fi
echo
echo "The full target verification and Qt/QML preflight run before the app is replaced."
echo "If verification fails, installation stops and the existing app remains in place."
echo

sh -n "$SRC/install.sh"
cd "$SRC"
bash ./verify.sh --panel-qml
bash ./install.sh

INSTALLED=$("$BIN" --version)
if [ "$INSTALLED" != "0.1.143" ]; then
    echo "Unexpected user launcher version after upgrade: $INSTALLED" >&2
    echo "Do not continue; keep the backups and send this output." >&2
    exit 1
fi

/usr/bin/python3 -I - "$APP/pars_motion" <<'PY'
import sys
from pathlib import Path
app = Path(sys.argv[1])
names = ('moon-realistic.png', 'whale-classic.png', 'whale-moon-clouds.png',
         'moon-crater-detail.png', 'whale-origami-geometric.png',
         'whale-origami-blue.png', 'planet-orange.png', 'planet-golden-orange.png',
         'moon-pastel.png', 'whale-origami-minimal.png')
for name in names:
    path = app / 'boot_progress_assets' / 'mascots' / name
    if not path.is_file() or path.is_symlink():
        raise SystemExit(f'Installed mascot asset missing or unsafe: {name}')
PY

echo
echo "User-level Pars Motion is now $INSTALLED."
echo "PATH launcher: $(command -v pars-motion || true)"
echo "System DEB remains: $(dpkg-query -W -f='${Version}' pars-motion 2>/dev/null || echo not-installed)"
echo "Previous app backup: $APP_BACKUP"
echo "User settings and the existing wallpaper library were not intentionally changed."
echo
echo "NEXT: Open Pars Motion > Açılış menüsü (GRUB) > Açılış animasyonu. The app upgrade does not change active boot files. To apply the Plymouth progress-range fix to an existing managed theme, explicitly click Seçili simgeyi güncelle. This stages a new immutable theme and uses the existing verified initramfs backup/rollback transaction; no automatic reboot occurs."
echo "The current GRUB theme and selected mascot remain unchanged during this app upgrade. The selected mascot is retained when the user explicitly updates it."
echo "The app upgrade itself does not change GRUB, Plymouth, initramfs, the active theme, the selected boot mascot or the current console visibility setting. The quiet mode is changed only by the explicit in-app action."
