#!/bin/sh
# Read-only, three-phase panel performance sampler for KDE Plasma on Linux.
set -eu
python3 - <<'PY'
import glob
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
OUT = HOME / ("pars-motion-panel-performance-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".txt")
HZ = os.sysconf("SC_CLK_TCK")
TARGETS = {"plasmashell", "kwin_wayland", "kwin_wayland_wr", "kwin_x11", "Xwayland", "Xorg"}
PREP_SECONDS = max(0, min(10, int(os.environ.get("PARS_DIAG_PREP_SECONDS", "5"))))
SAMPLE_OVERRIDE = os.environ.get("PARS_DIAG_SAMPLE_SECONDS")
PHASES = [
    ("IDLE_BASELINE", "Keep the pointer away from the panel. Leave the same applications open.", 15),
    ("PANEL_HOVER", "Move the pointer continuously across panel icons and the system tray.", 20),
    ("IDLE_RECOVERY", "Move the pointer away from the panel and leave it still.", 15),
]


def process_snapshot():
    result = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            raw = (entry / "stat").read_text()
            end = raw.rfind(")")
            comm = raw[raw.find("(") + 1:end]
            if comm not in TARGETS and not comm.startswith("kwin_"):
                continue
            fields = raw[end + 2:].split()
            ticks = int(fields[11]) + int(fields[12])
            result[(int(entry.name), comm)] = ticks
        except (OSError, ValueError, IndexError):
            continue
    return result


def thread_snapshot():
    """Sample per-thread CPU for Plasma/KWin without tracing user content."""
    result = {}
    for process in Path("/proc").iterdir():
        if not process.name.isdigit():
            continue
        try:
            raw = (process / "stat").read_text()
            end = raw.rfind(")")
            process_name = raw[raw.find("(") + 1:end]
            if process_name not in TARGETS and not process_name.startswith("kwin_"):
                continue
            pid = int(process.name)
            for task in (process / "task").iterdir():
                try:
                    task_raw = (task / "stat").read_text()
                    task_end = task_raw.rfind(")")
                    fields = task_raw[task_end + 2:].split()
                    ticks = int(fields[11]) + int(fields[12])
                    thread_name = (task / "comm").read_text().strip()
                    result[(process_name, pid, int(task.name), thread_name)] = ticks
                except (OSError, ValueError, IndexError):
                    continue
        except (OSError, ValueError, IndexError):
            continue
    return result


def active_applets():
    """Return plugin IDs only; do not expose applet settings or user content."""
    path = HOME / ".config" / "plasma-org.kde.plasma.desktop-appletsrc"
    if not path.is_file():
        return ["(applet configuration unavailable)"]
    found = []
    section = ""
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("[") and line.endswith("]"):
                section = line
            elif section.startswith("[Containments]") and "[Applets]" in section and line.startswith("plugin="):
                plugin = line.split("=", 1)[1].strip()
                if plugin:
                    found.append(section + " plugin=" + plugin)
    except OSError as error:
        return ["(applet configuration unavailable: " + str(error) + ")"]
    return sorted(set(found)) or ["(no panel applet plugin IDs found)"]


def gpu_snapshot():
    result = {}
    for name in sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
        try:
            card = Path(name).parts[-3]
            result[card] = float(Path(name).read_text().strip())
        except (OSError, ValueError, IndexError):
            continue
    return result


def countdown(label):
    print("\n" + label, flush=True)
    for left in range(PREP_SECONDS, 0, -1):
        print(f"  sampling starts in {left}s", flush=True)
        time.sleep(1)


def measure(label, instruction, seconds):
    print("\n===== " + label + " =====", flush=True)
    print(instruction, flush=True)
    countdown("Prepare for the next phase.")
    previous = process_snapshot()
    previous_threads = thread_snapshot()
    previous_at = time.monotonic()
    cpu_samples = {}
    gpu_samples = {}
    thread_samples = {}
    for index in range(seconds):
        time.sleep(1)
        current_at = time.monotonic()
        current = process_snapshot()
        current_threads = thread_snapshot()
        elapsed = max(0.001, current_at - previous_at)
        deltas = {}
        for key, ticks in current.items():
            if key in previous:
                deltas[key[1]] = deltas.get(key[1], 0) + max(0, ticks - previous[key])
        for name, ticks in deltas.items():
            cpu_samples.setdefault(name, []).append(ticks * 100.0 / HZ / elapsed)
        for key, ticks in current_threads.items():
            if key in previous_threads:
                delta = max(0, ticks - previous_threads[key])
                thread_samples.setdefault(key, []).append(delta * 100.0 / HZ / elapsed)
        gpu = gpu_snapshot()
        for card, busy in gpu.items():
            gpu_samples.setdefault(card, []).append(busy)
        previous = current
        previous_threads = current_threads
        previous_at = current_at
        print(".", end="", flush=True)
    print("", flush=True)
    lines = []
    for name in sorted(TARGETS):
        values = cpu_samples.get(name, [])
        if values:
            line = f"{name}: avg={sum(values)/len(values):.1f}% peak={max(values):.1f}% samples={len(values)}"
            print("  " + line)
            lines.append(line)
    for card, values in sorted(gpu_samples.items()):
        line = f"{card} GPU busy: avg={sum(values)/len(values):.1f}% peak={max(values):.1f}% samples={len(values)}"
        print("  " + line)
        lines.append(line)
    top_threads = sorted(
        ((key, values) for key, values in thread_samples.items() if values),
        key=lambda entry: sum(entry[1]) / len(entry[1]),
        reverse=True,
    )[:10]
    print("  Top CPU threads:")
    lines.append("Top CPU threads:")
    if top_threads:
        for (process, pid, tid, thread_name), values in top_threads:
            avg = sum(values) / len(values)
            peak = max(values)
            line = (f"{process} pid={pid} tid={tid} thread={thread_name}: "
                    f"avg={avg:.1f}% peak={peak:.1f}% samples={len(values)}")
            print("    " + line)
            lines.append(line)
    else:
        lines.append("(no matching thread samples available)")
    if not lines:
        lines.append("No process or GPU samples were available.")
        print("  No process or GPU samples were available.")
    return lines


def command_output(args, timeout=12):
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
        text = (proc.stdout or "") + (proc.stderr or "")
        return text.strip() or f"(no output; exit {proc.returncode})"
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"(unavailable: {error})"


sections = []
print("PARS MOTION PANEL PERFORMANCE TEST", flush=True)
print("Keep the same applications open for all three phases.", flush=True)
print("CPU percentages are relative to one logical CPU (100% = one full core).", flush=True)
for label, instruction, seconds in PHASES:
    if SAMPLE_OVERRIDE is not None:
        seconds = max(1, min(30, int(SAMPLE_OVERRIDE)))
    sections.append((label, measure(label, instruction, seconds)))

OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8") as report:
    report.write("PARS MOTION PANEL PERFORMANCE REPORT\n")
    report.write("Created: " + datetime.now().astimezone().isoformat(timespec="seconds") + "\n")
    report.write("CPU percentage is relative to one logical CPU.\n\n")
    report.write("===== VERSIONS =====\n")
    report.write("pars-motion: " + command_output(["/usr/bin/pars-motion", "--version"]) + "\n")
    report.write("Plasma: " + command_output(["plasmashell", "--version"]) + "\n")
    report.write("KWin: " + command_output(["kwin_wayland", "--version"]) + "\n\n")
    for label, lines in sections:
        report.write("===== " + label + " =====\n")
        report.write("\n".join(lines) + "\n\n")

    report.write("===== ACTIVE PLASMA APPLETS (PLUGIN IDS ONLY) =====\n")
    report.write("\n".join(active_applets()) + "\n\n")

    user_journal = command_output(["journalctl", "--user", "-b", "--since", "15 minutes ago", "--no-pager"], timeout=20)
    user_patterns = re.compile(r"PARS_MOTION_PANEL_WAVE_(TRAY_OBSERVER_FALLBACK|TRAY_FOCUS|POINTER|PERF|FRAME_DELAY|FRAME_HEALTH|RESET)|QML.*(?:Error|error)|GL_INVALID_OPERATION")
    user_lines = [line for line in user_journal.splitlines() if user_patterns.search(line)]
    report.write("===== RELEVANT USER JOURNAL =====\n")
    report.write("\n".join(user_lines[-200:]) if user_lines else "No matching panel, QML or OpenGL errors found.")
    report.write("\n\n")

    kernel_journal = command_output(["journalctl", "-k", "-b", "--since", "15 minutes ago", "--no-pager"], timeout=20)
    kernel_patterns = re.compile(r"amdgpu|drm|gpu|ring|timeout|reset|fence|fault", re.I)
    kernel_lines = [line for line in kernel_journal.splitlines() if kernel_patterns.search(line)]
    report.write("===== RELEVANT KERNEL / DRM JOURNAL =====\n")
    report.write("\n".join(kernel_lines[-120:]) if kernel_lines else "No matching recent GPU/DRM kernel messages found.")
    report.write("\n")

print("\nReport saved to: " + str(OUT), flush=True)
print("This diagnostic is read-only; it does not change panel, GPU or display settings.", flush=True)
PY
