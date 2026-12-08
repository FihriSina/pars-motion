#!/bin/sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
VERSION=0.1.142
OUT=${1:-"$DIR/dist"}
MAINTAINER=${PARS_MAINTAINER:-'Pars Motion contributors <maintainer@example.invalid>'}
if [ -z "${PARS_MAINTAINER:-}" ]; then
    echo 'NOTICE: using a placeholder maintainer. Set PARS_MAINTAINER before public release.'
fi
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT HUP INT TERM
ROOT="$TMP/pars-motion"
mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/lib/pars-motion" "$ROOT/usr/bin" "$ROOT/usr/share/applications" "$ROOT/usr/share/icons/hicolor/scalable/apps" "$ROOT/usr/share/doc/pars-motion" "$OUT"
cp -a "$DIR/pars_motion" "$DIR/assets" "$DIR/launch.py" "$DIR/tests" "$DIR/verify.py" "$DIR/verify.sh" "$DIR/tools" "$DIR/pars-grub-vm-test.sh" "$DIR/install.py" "$DIR/docs" "$ROOT/usr/lib/pars-motion/"
chmod 755 "$ROOT/usr/lib/pars-motion/pars_motion/askpass"
find "$ROOT/usr/lib/pars-motion" -type d -name __pycache__ -exec rm -rf {} +
find "$ROOT/usr/lib/pars-motion" -type f -name '*.pyc' -delete
cp "$DIR/assets/pars-motion.desktop" "$ROOT/usr/share/applications/"
cp "$DIR/assets/pars-motion.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/pars-motion.svg"
for size in 16 22 24 32 48 64 128 256; do
    install -D -m 0644 "$DIR/assets/icons/pars-motion-$size.png" "$ROOT/usr/share/icons/hicolor/${size}x${size}/apps/pars-motion.png"
done
cp "$DIR/LICENSE" "$ROOT/usr/share/doc/pars-motion/copyright"
cp "$DIR/NOTICE.md" "$DIR/README.md" "$DIR/README.tr.md" "$ROOT/usr/share/doc/pars-motion/"
cp "$DIR/CHANGELOG.md" "$ROOT/usr/share/doc/pars-motion/"
cp -a "$DIR/docs" "$ROOT/usr/share/doc/pars-motion/"
if [ -d "$DIR/wallpapers" ]; then
    mkdir -p "$ROOT/usr/share/pars-motion"
    cp -a "$DIR/wallpapers" "$ROOT/usr/share/pars-motion/"
fi
cat > "$ROOT/usr/bin/pars-motion" <<'WRAPPER'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/pars-motion/launch.py "$@"
WRAPPER
chmod 755 "$ROOT/usr/bin/pars-motion"
cat > "$ROOT/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -eu
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi
exit 0
POSTINST
chmod 0755 "$ROOT/DEBIAN/postinst"
cat > "$ROOT/DEBIAN/control" <<EOF
Package: pars-motion
Version: $VERSION
Section: kde
Priority: optional
Architecture: all
Maintainer: $MAINTAINER
Depends: python3 (>= 3.10), python3-pyqt6, sudo
Recommends: fontconfig, git, sassc, gnome-themes-extra, gtk2-engines-murrine, pulseaudio-utils
Description: State-aware animation manager for KDE Plasma 6.3.6
 Experimental Qt6 manager for selective task and tray animations.
 The application stages and verifies reversible QML changes only when
 explicitly applied by the desktop user. Plasma 6.3.6 is required.
EOF
dpkg-deb --build --root-owner-group "$ROOT" "$OUT/pars-motion_${VERSION}_all.deb"
