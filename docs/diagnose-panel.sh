#!/usr/bin/env bash
# Read-only Pars Motion / Plasma panel diagnostics. No sudo, installs or config edits.
set -u

STAMP=$(date +%Y%m%d-%H%M%S 2>/dev/null || printf 'unknown')
OUT=${1:-"$HOME/pars-motion-panel-diagnostics-${STAMP}.txt"}
case "$OUT" in /*) ;; *) OUT="$PWD/$OUT" ;; esac
mkdir -p "$(dirname "$OUT")" 2>/dev/null || exit 1
exec > >(tee "$OUT") 2>&1

section() { printf '\n===== %s =====\n' "$1"; }
run_if() {
    label=$1; shift
    section "$label"
    if command -v "$1" >/dev/null 2>&1; then
        "$@" 2>&1 || true
    else
        printf 'Unavailable: %s\n' "$1"
    fi
}

section "REPORT"
printf 'Created: '; date --iso-8601=seconds 2>/dev/null || date
printf 'Session type: %s\n' "${XDG_SESSION_TYPE:-unknown}"
printf 'Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-unknown}"
printf 'KDE session version: %s\n' "${KDE_SESSION_VERSION:-unknown}"
printf 'Qt platform: %s\n' "${QT_QPA_PLATFORM:-default}"
printf 'Kernel: '; uname -srmo
printf 'Load average: '; cat /proc/loadavg 2>/dev/null || true

section "OS AND DESKTOP VERSIONS"
if [ -r /etc/os-release ]; then
    grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release || true
fi
run_if "Plasma version" plasmashell --version
if command -v kwin_wayland >/dev/null 2>&1; then
    run_if "KWin Wayland version" kwin_wayland --version
elif command -v kwin_x11 >/dev/null 2>&1; then
    run_if "KWin X11 version" kwin_x11 --version
fi
run_if "Pars Motion version" /usr/bin/pars-motion --version
run_if "Pars Motion managed status" /usr/bin/pars-motion status --json

section "MEMORY AND RUNNING DESKTOP SERVICES"
run_if "Memory" free -h
if command -v systemctl >/dev/null 2>&1; then
    systemctl --user --no-pager --plain --type=service --state=running 2>&1 \
        | grep -Ei 'plasma|kwin|pipewire|wireplumber' | head -n 60 || true
fi
ps -C plasmashell,kwin_wayland,kwin_wayland_wrapper,kwin_x11,Xwayland,Xorg,pipewire,wireplumber \
   -o pid,comm,stat,pcpu,pmem,rss,nlwp,etime --sort=-pcpu 2>&1 || true

section "SIX-SECOND PROCESS CPU/RSS SAMPLE"
python3 - <<'PY'
from pathlib import Path
import os, time

wanted = {
    "plasmashell", "kwin_wayland", "kwin_wayland_wrapper", "kwin_x11",
    "Xwayland", "Xorg", "pipewire", "wireplumber"
}
clk = os.sysconf("SC_CLK_TCK")

def sample():
    found = {}
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            pid = int(proc.name)
            comm = (proc / "comm").read_text().strip()
            if comm not in wanted:
                continue
            stat = (proc / "stat").read_text()
            tail = stat[stat.rfind(")") + 2:].split()
            ticks = int(tail[11]) + int(tail[12])
            status = (proc / "status").read_text(errors="replace").splitlines()
            rss = next((int(x.split()[1]) for x in status if x.startswith("VmRSS:")), 0)
            threads = next((int(x.split()[1]) for x in status if x.startswith("Threads:")), 0)
            found[pid] = (comm, ticks, rss, threads)
        except (OSError, ValueError, IndexError, StopIteration):
            continue
    return found

before = sample()
start = time.monotonic()
time.sleep(6)
elapsed = max(.001, time.monotonic() - start)
after = sample()
print("CPU is percent of one logical CPU; RSS is MiB. New/exited processes are marked.")
for pid in sorted(set(before) | set(after)):
    a, b = before.get(pid), after.get(pid)
    if a and b:
        cpu = max(0, b[1] - a[1]) / clk / elapsed * 100
        print(f"{b[0]:24s} pid={pid:<7d} cpu={cpu:6.1f}% rss={b[2]/1024:7.1f} MiB threads={b[3]}")
    elif b:
        print(f"{b[0]:24s} pid={pid:<7d} appeared during sample rss={b[2]/1024:7.1f} MiB threads={b[3]}")
    else:
        print(f"{a[0]:24s} pid={pid:<7d} exited during sample")
if not before and not after:
    print("No matching desktop processes found.")
PY

section "DISPLAY OUTPUTS AND MODES"
run_if "KScreen outputs" kscreen-doctor -o
run_if "Xrandr outputs (X11/Xwayland view only)" xrandr --current

section "GPU DEVICES AND DRM CONNECTORS"
run_if "PCI graphics devices and drivers" sh -c "lspci -nnk | grep -A4 -Ei 'VGA compatible controller|3D controller|Display controller'"
for card in /sys/class/drm/card[0-9]*; do
    [ -d "$card/device" ] || continue
    case "$(basename "$card")" in *-*) continue ;; esac
    printf '%s: ' "$(basename "$card")"
    driver=$(readlink -f "$card/device/driver" 2>/dev/null || true)
    printf 'driver=%s ' "${driver##*/}"
    for key in vendor device gpu_busy_percent mem_info_vram_used mem_info_vram_total; do
        file="$card/device/$key"
        if [ -r "$file" ]; then printf '%s=%s ' "$key" "$(cat "$file" 2>/dev/null)"; fi
    done
    printf '\n'
done
for connector in /sys/class/drm/card*-*; do
    [ -r "$connector/status" ] || continue
    printf '%s status=%s modes=' "$(basename "$connector")" "$(cat "$connector/status" 2>/dev/null)"
    if [ -r "$connector/modes" ]; then tr '\n' ',' < "$connector/modes"; fi
    printf '\n'
done
run_if "OpenGL renderer" sh -c "glxinfo -B 2>/dev/null | grep -Ei 'direct rendering|vendor|renderer|version|device' | head -n 20"
run_if "Vulkan summary" sh -c "vulkaninfo --summary 2>/dev/null | head -n 45"
run_if "NVIDIA telemetry" nvidia-smi --query-gpu=name,driver_version,utilization.gpu,memory.used,memory.total,temperature.gpu --format=csv,noheader

section "KWIN COMPOSITOR DETAILS"
if command -v qdbus6 >/dev/null 2>&1; then
    timeout 5s qdbus6 org.kde.KWin /KWin supportInformation 2>/dev/null \
        | grep -Ei 'Composit|OpenGL|EGL|Renderer|Driver|Backend|XRender|GL version|scale|screen' \
        | head -n 55 || printf 'KWin supportInformation unavailable.\n'
else
    printf 'qdbus6 unavailable.\n'
fi

section "RECENT USER JOURNAL: PLASMA / KWIN / PARS MOTION"
journalctl --user -b --since '20 minutes ago' --no-pager -o short-iso 2>&1 \
    | grep -Ei 'PARS_MOTION_PANEL_WAVE|PARS_MOTION_TASK_WAVE|plasmashell|kwin_wayland|kwin_x11|QML|qml|segfault|crash|freeze|stall|frame|GPU|OpenGL|Vulkan|observer' \
    | tail -n 140 || true

section "RECENT KERNEL JOURNAL: DRM / GPU / DISPLAY"
journalctl -k -b --since '20 minutes ago' --no-pager -o short-iso 2>&1 \
    | grep -Ei 'drm|gpu|amdgpu|i915|xe |nvidia|nouveau|hang|timeout|reset|atomic|underflow|flip_done|vblank|page flip|ring|fence|firmware|display' \
    | tail -n 100 || true

section "END"
printf 'Report saved to: %s\n' "$OUT"
printf 'This report is read-only; no system settings or panel preferences were changed.\n'
