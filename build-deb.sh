#!/bin/sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
VERSION=0.1.5
OUT=${1:-"$DIR/dist"}
MAINTAINER=${PARS_MAINTAINER:-'Pars Motion contributors <maintainer@example.invalid>'}
if [ -z "${PARS_MAINTAINER:-}" ]; then
    echo 'NOTICE: using a placeholder maintainer. Set PARS_MAINTAINER before public release.'
fi
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT HUP INT TERM
ROOT="$TMP/pars-motion"
mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/lib/pars-motion" "$ROOT/usr/bin" "$ROOT/usr/share/applications" "$ROOT/usr/share/icons/hicolor/scalable/apps" "$ROOT/usr/share/doc/pars-motion" "$OUT"
cp -a "$DIR/pars_motion" "$DIR/assets" "$DIR/launch.py" "$ROOT/usr/lib/pars-motion/"
chmod 755 "$ROOT/usr/lib/pars-motion/pars_motion/askpass"
find "$ROOT/usr/lib/pars-motion" -type d -name __pycache__ -exec rm -rf {} +
find "$ROOT/usr/lib/pars-motion" -type f -name '*.pyc' -delete
cp "$DIR/assets/pars-motion.desktop" "$ROOT/usr/share/applications/"
cp "$DIR/assets/pars-motion.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/"
cp "$DIR/LICENSE" "$ROOT/usr/share/doc/pars-motion/copyright"
cp "$DIR/NOTICE.md" "$DIR/README.md" "$DIR/README.tr.md" "$ROOT/usr/share/doc/pars-motion/"
cp "$DIR/CHANGELOG.md" "$ROOT/usr/share/doc/pars-motion/"
cp -a "$DIR/docs" "$ROOT/usr/share/doc/pars-motion/"
cat > "$ROOT/usr/bin/pars-motion" <<'WRAPPER'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/pars-motion/launch.py "$@"
WRAPPER
chmod 755 "$ROOT/usr/bin/pars-motion"
cat > "$ROOT/DEBIAN/control" <<EOF
Package: pars-motion
Version: $VERSION
Section: kde
Priority: optional
Architecture: all
Maintainer: $MAINTAINER
Depends: python3 (>= 3.10), python3-pyqt6, sudo
Recommends: fontconfig
Description: State-aware animation manager for KDE Plasma 6.3.6
 Experimental Qt6 manager for selective task and tray animations.
 The application stages and verifies reversible QML changes only when
 explicitly applied by the desktop user. Plasma 6.3.6 is required.
EOF
dpkg-deb --build --root-owner-group "$ROOT" "$OUT/pars-motion_${VERSION}_all.deb"
