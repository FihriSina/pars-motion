#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOME_PLUGIN="${HOME}/.local/lib/$(dpkg-architecture -qDEB_HOST_MULTIARCH)/qt6/plugins"
ENV_DIR="${HOME}/.config/plasma-workspace/env"
ENV_FILE="${ENV_DIR}/pars-capsule-scroll.sh"
STATE_DIR="${HOME}/.local/share/pars-capsule-scroll"
BUILD_DIR="${ROOT}/build"

fail() { echo "HATA: $*" >&2; exit 1; }

[[ "${XDG_SESSION_TYPE:-}" == "wayland" ]] || fail "Bu eklenti Wayland oturumu gerektirir."
command -v cmake >/dev/null || fail "CMake bulunamadi."
command -v c++ >/dev/null || fail "C++ derleyicisi bulunamadi."
command -v dpkg-architecture >/dev/null || fail "dpkg-architecture bulunamadi."

KWIN_VERSION="$(dpkg-query -W -f='${Version}' kwin-wayland 2>/dev/null || true)"
DEV_VERSION="$(dpkg-query -W -f='${Version}' kwin-dev 2>/dev/null || true)"
[[ -n "$KWIN_VERSION" && "$KWIN_VERSION" == "$DEV_VERSION" ]] || fail "kwin-wayland ve kwin-dev surumleri ayni degil. KWin: ${KWIN_VERSION:-yok}; kwin-dev: ${DEV_VERSION:-yok}"
[[ "$KWIN_VERSION" == *"6.3.6"* ]] || fail "Bu ilk surum KWin 6.3.6 icin hazirlandi. Bulunan: $KWIN_VERSION"

mkdir -p "$STATE_DIR" "$ENV_DIR"

if [[ ! -f "$STATE_DIR/kwinrc.previous" ]]; then
    PREVIOUS="$(kreadconfig6 --file kwinrc --group Plugins --key capsulescrollEnabled --default false 2>/dev/null || echo false)"
    printf '%s\n' "$PREVIOUS" > "$STATE_DIR/kwinrc.previous"
fi

printf '\nCapsule Scroll derleniyor...\n'
cmake -S "$ROOT" -B "$BUILD_DIR" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$HOME/.local" \
    -DKDE_INSTALL_LIBDIR="lib/$(dpkg-architecture -qDEB_HOST_MULTIARCH)" \
    -DKDE_INSTALL_PLUGINDIR="lib/$(dpkg-architecture -qDEB_HOST_MULTIARCH)/qt6/plugins"

cmake --build "$BUILD_DIR" --parallel "$(nproc)"

printf '\nKullanici eklenti dizinine kuruluyor...\n'
cmake --install "$BUILD_DIR"

PLUGIN_FILE="$HOME_PLUGIN/kwin/effects/plugins/capsulescroll.so"
[[ -f "$PLUGIN_FILE" ]] || fail "Derleme tamamlandi ancak eklenti dosyasi beklenen konumda bulunamadi: $PLUGIN_FILE"

mkdir -p "$HOME_PLUGIN"
cat > "$ENV_FILE" <<EOF
# Pars Capsule Scroll - make the per-user KWin effect plugin discoverable.
export QT_PLUGIN_PATH="$HOME_PLUGIN\${QT_PLUGIN_PATH:+:\$QT_PLUGIN_PATH}"
EOF
chmod +x "$ENV_FILE"

kwriteconfig6 --file kwinrc --group Plugins --key capsulescrollEnabled true

cat > "$STATE_DIR/uninstall.sh" <<'UNINSTALL'
#!/usr/bin/env bash
set -Eeuo pipefail
MULTIARCH="$(dpkg-architecture -qDEB_HOST_MULTIARCH)"
PLUGIN_DIR="$HOME/.local/lib/$MULTIARCH/qt6/plugins/kwin/effects/plugins"
ENV_FILE="$HOME/.config/plasma-workspace/env/pars-capsule-scroll.sh"
STATE_DIR="$HOME/.local/share/pars-capsule-scroll"

if command -v qdbus6 >/dev/null; then
    qdbus6 org.kde.KWin /Effects unloadEffect capsulescroll >/dev/null 2>&1 || true
fi

PREVIOUS="false"
if [[ -f "$STATE_DIR/kwinrc.previous" ]]; then
    PREVIOUS="$(cat "$STATE_DIR/kwinrc.previous")"
fi
kwriteconfig6 --file kwinrc --group Plugins --key capsulescrollEnabled "$PREVIOUS"
rm -f "$PLUGIN_DIR/capsulescroll.so" "$ENV_FILE"
rmdir "$PLUGIN_DIR" 2>/dev/null || true
rm -rf "$STATE_DIR"
echo "Capsule Scroll kaldirildi. Degisikliklerin tamamen uygulanmasi icin oturumu kapatip ac."
UNINSTALL
chmod +x "$STATE_DIR/uninstall.sh"

printf '\n============================================\n'
printf 'CAPSULE SCROLL KURULUMU TAMAMLANDI\n'
printf '============================================\n'
printf 'KWin: %s\n' "$KWIN_VERSION"
printf 'Eklenti: %s/kwin/effects/plugins/capsulescroll.so\n' "$HOME_PLUGIN"
printf '\nBu ilk kurulum icin oturumu kapatip yeniden ac.\n'
printf 'Sonra Capsule Scroll otomatik yuklenecek.\n'
printf 'Kaldirmak icin: bash "%s/uninstall.sh"\n' "$STATE_DIR"
printf '\nMevcut Material Cursors temasi degistirilmedi.\n'
