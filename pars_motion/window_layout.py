"""Wayland-safe, reversible KWin window-layout snapshots for Pars Motion.

The module captures normal application windows through KWin's supported
scripting API and writes Remember rules. KWin reapplies saved geometry on the
next mapping and remembers user changes when a window is withdrawn. It does not
launch/close apps or change KDE's session restore policy.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

SCHEMA = 1
RULE_PREFIX = "Pars Motion Window Layout: "
RULE_REMEMBER = 4


class WindowLayoutError(RuntimeError):
    pass


def _check_path(path: Path) -> None:
    if path.is_symlink():
        raise WindowLayoutError(f"Symlinked path is not allowed: {path}")
    for parent in path.parents:
        if parent.exists() and parent.is_symlink():
            raise WindowLayoutError(f"Symlinked parent is not allowed: {parent}")


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    _check_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _check_path(path.parent)
    fd, name = tempfile.mkstemp(prefix=".pars-motion-", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _run(command: list[str], timeout: int = 15) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WindowLayoutError(f"{command[0]}: {error}") from error
    if result.returncode:
        detail = (result.stderr or result.stdout or "").strip()
        raise WindowLayoutError(f"{command[0]} exited {result.returncode}: {detail}")
    return result


def _sections(text: str) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            current = stripped[1:-1]
            result.setdefault(current, {})
        elif current is not None and "=" in line and not stripped.startswith(("#", ";")):
            key, value = line.split("=", 1)
            result[current][key.strip().lower()] = value.strip()
    return result


def _set_key(text: str, section: str, key: str, value: str) -> str:
    lines = text.splitlines()
    header = f"[{section}]"
    start = next((i for i, line in enumerate(lines) if line.strip() == header), None)
    if start is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([header, f"{key}={value}"])
        return "\n".join(lines) + "\n"
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip().startswith("[") and lines[i].strip().endswith("]")), len(lines))
    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=", re.IGNORECASE)
    found = [i for i in range(start + 1, end) if pattern.match(lines[i])]
    if found:
        lines[found[0]] = f"{key}={value}"
        for index in reversed(found[1:]):
            del lines[index]
    else:
        lines.insert(end, f"{key}={value}")
    return "\n".join(lines) + ("\n" if text.endswith("\n") or lines else "")


def _remove_sections(text: str, names: set[str]) -> str:
    if not names:
        return text
    kept: list[str] = []
    dropping = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            dropping = stripped[1:-1] in names
        if not dropping:
            kept.append(line)
    result = "\n".join(kept)
    return result + ("\n" if text.endswith("\n") and result else "")


def _normalise_rule_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _safe_token(value: object) -> str:
    text = str(value or "")
    return text.replace("\\", "\\\\").replace("\n", " ").replace("\r", " ")


class WindowLayoutManager:
    def __init__(self, home: Path | None = None, config_dir: Path | None = None,
                 state_home: Path | None = None, runner=None):
        self.home = Path(home or Path.home())
        self.config_dir = Path(config_dir or os.environ.get("XDG_CONFIG_HOME", self.home / ".config"))
        self.state_home = Path(state_home or os.environ.get("XDG_STATE_HOME", self.home / ".local/state"))
        self.rules_file = self.config_dir / "kwinrulesrc"
        self.state_file = self.state_home / "pars-motion" / "window-layout.json"
        self.runner = runner or _run

    def _load_state(self) -> dict | None:
        _check_path(self.state_file)
        if not self.state_file.exists():
            return None
        if not self.state_file.is_file():
            raise WindowLayoutError(f"Unsafe state path: {self.state_file}")
        try:
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError) as error:
            raise WindowLayoutError(f"Window-layout state is unreadable: {error}") from error
        if (not isinstance(state, dict) or state.get("schema") != SCHEMA
                or not isinstance(state.get("snapshot"), dict)
                or not isinstance(state.get("rule_ids"), list)
                or not isinstance(state.get("original_existed"), bool)
                or not isinstance(state.get("original_config_b64"), (str, type(None)))):
            raise WindowLayoutError("Unknown window-layout state; no files were changed.")
        return state

    def _read_rules(self) -> tuple[str, bool, int]:
        _check_path(self.rules_file)
        if not self.rules_file.exists():
            return "", False, 0o600
        if not self.rules_file.is_file():
            raise WindowLayoutError(f"Not a regular KWin rules file: {self.rules_file}")
        try:
            text = self.rules_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise WindowLayoutError(f"Cannot read {self.rules_file}: {error}") from error
        return text, True, stat.S_IMODE(self.rules_file.stat().st_mode)

    @staticmethod
    def _probe_script(token: str) -> str:
        return f'''var token = {json.dumps(token)};
var wins = workspace.stackingOrder;
var rows = [];
for (var i = 0; i < wins.length; i++) {{
    var w = wins[i];
    if (!w || w.deleted || !w.normalWindow || w.specialWindow || w.transient || w.modal) continue;
    if (w.skipTaskbar || w.skipPager || w.skipSwitcher || w.onAllDesktops || w.fullScreen) continue;
    var app = String(w.desktopFileName || "");
    var cls = String(w.resourceClass || "");
    if (!app || !cls || !w.wantsInput) continue;
    var g = w.frameGeometry;
    var desktop = 1;
    var desktopId = "";
    if (w.desktops && w.desktops.length > 0) {{
        desktop = Number(w.desktops[0].x11DesktopNumber);
        desktopId = String(w.desktops[0].id || "");
    }}
    var output = w.output ? String(w.output.name) : "";
    var outputIndex = w.output ? workspace.screens.indexOf(w.output) : 0;
    rows.push({{
        app: app, class: cls, resourceName: String(w.resourceName || ""),
        role: String(w.windowRole || ""),
        x: Math.round(g.x), y: Math.round(g.y),
        width: Math.round(g.width), height: Math.round(g.height),
        desktop: desktop, desktopId: desktopId, output: output, outputIndex: outputIndex
    }});
}}
print("PARS_WINDOW_LAYOUT:" + token + ":" + JSON.stringify({{desktopCount:workspace.desktops.length, windows:rows}}));
'''

    @staticmethod
    def _apply_script(snapshot: dict, token: str) -> str:
        payload = json.dumps(snapshot.get("windows", []), ensure_ascii=False, separators=(",", ":"))
        return f'''var token = {json.dumps(token)};
var targets = {payload};
var wins = workspace.stackingOrder;
var used = [];
var applied = [];
var missing = [];
for (var i = 0; i < targets.length; i++) {{
    var t = targets[i];
    var found = null;
    for (var j = 0; j < wins.length; j++) {{
        var w = wins[j];
        if (!w || w.deleted || used.indexOf(j) >= 0 || !w.normalWindow) continue;
        if (String(w.desktopFileName || "") !== t.app || String(w.resourceClass || "") !== t.class) continue;
        if (t.role && String(w.windowRole || "") !== t.role) continue;
        found = w; used.push(j); break;
    }}
    if (!found) {{ missing.push(t.app); continue; }}
    try {{
        if (t.desktop > 0 && workspace.desktops.length >= t.desktop)
            found.desktops = [workspace.desktops[t.desktop - 1]];
        if (t.output) {{
            for (var s = 0; s < workspace.screens.length; s++) {{
                if (String(workspace.screens[s].name) === t.output) {{
                    workspace.sendClientToScreen(found, workspace.screens[s]); break;
                }}
            }}
        }}
        found.frameGeometry = Qt.rect(t.x, t.y, t.width, t.height);
        applied.push(t.app);
    }} catch (e) {{ missing.push(t.app + ": " + String(e)); }}
}}
print("PARS_WINDOW_LAYOUT_APPLY:" + token + ":" + JSON.stringify({{applied:applied,missing:missing}}));
'''

    def _run_kwin_script(self, source: str, marker: str, timeout: int = 20) -> str:
        qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
        journalctl = shutil.which("journalctl")
        if not qdbus:
            raise WindowLayoutError("qdbus6 is required to communicate with KWin.")
        if not journalctl:
            raise WindowLayoutError("journalctl is required to read KWin's script result.")
        if os.environ.get("XDG_SESSION_TYPE") != "wayland":
            raise WindowLayoutError("This first window-layout implementation is for KDE Wayland sessions.")
        if os.geteuid() == 0:
            raise WindowLayoutError("Run Pars Motion as the normal desktop user, not sudo.")
        script_name = "pars-motion-window-layout-" + uuid.uuid4().hex[:12]
        with tempfile.TemporaryDirectory(prefix="pars-motion-kwin-") as directory:
            script_path = Path(directory) / "probe.js"
            script_path.write_text(source, encoding="utf-8")
            loaded = self.runner([qdbus, "org.kde.KWin", "/Scripting",
                                  "org.kde.kwin.Scripting.loadScript", str(script_path), script_name], timeout=timeout)
            script_id = loaded.stdout.strip().splitlines()[-1] if loaded.stdout.strip() else ""
            match = re.search(r"(\d+)$", script_id)
            if not match:
                raise WindowLayoutError("KWin did not return a script ID: " + script_id)
            object_path = "/Scripting/Script" + match.group(1)
            try:
                self.runner([qdbus, "org.kde.KWin", object_path, "org.kde.kwin.Script.run"], timeout=timeout)
                deadline = time.monotonic() + 4.0
                while time.monotonic() < deadline:
                    result = self.runner([journalctl, "--user", "-b", "--no-pager", "-o", "cat", "--since", "1 minute ago"], timeout=timeout)
                    output = result.stdout or ""
                    found = [line.split(marker, 1)[1].strip() for line in output.splitlines() if marker in line]
                    if found:
                        return found[-1]
                    time.sleep(0.2)
                raise WindowLayoutError("KWin script ran but returned no result. Check the KWin journal for script errors.")
            finally:
                try:
                    self.runner([qdbus, "org.kde.KWin", "/Scripting",
                                 "org.kde.kwin.Scripting.unloadScript", script_name], timeout=timeout)
                except WindowLayoutError:
                    pass

    def capture(self) -> dict:
        token = uuid.uuid4().hex
        marker = "PARS_WINDOW_LAYOUT:" + token + ":"
        payload = self._run_kwin_script(self._probe_script(token), marker)
        try:
            decoded = json.loads(payload)
        except ValueError as error:
            raise WindowLayoutError("KWin returned invalid window data.") from error
        if isinstance(decoded, dict):
            windows = decoded.get("windows", [])
            desktop_count = int(decoded.get("desktopCount", 0) or 0)
        else:
            windows = decoded
            desktop_count = 0
        if not isinstance(windows, list):
            raise WindowLayoutError("KWin returned an unexpected window list.")
        counts: dict[tuple[str, str], int] = {}
        for item in windows:
            key = (str(item.get("class", "")), str(item.get("role", "")))
            counts[key] = counts.get(key, 0) + 1
        duplicates = [key for key, count in counts.items() if count > 1]
        unique = []
        for item in windows:
            key = (str(item.get("class", "")), str(item.get("role", "")))
            if key in duplicates:
                continue
            if not all(isinstance(item.get(key), str) and item.get(key) for key in ("app", "class")):
                continue
            if any(not isinstance(item.get(key), int) for key in ("x", "y", "width", "height", "desktop")):
                continue
            if item["width"] < 120 or item["height"] < 100 or item["desktop"] < 1:
                continue
            unique.append(item)
        if not unique:
            raise WindowLayoutError("No unique, normal application windows were found to save.")
        screens = sorted({(str(w.get("output", "")), int(w.get("outputIndex", 0))) for w in unique})
        return {
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "session_type": os.environ.get("XDG_SESSION_TYPE", ""),
            "desktop_count": desktop_count or max(int(w["desktop"]) for w in unique),
            "screens": [{"name": name, "index": index} for name, index in screens],
            "windows": unique,
            "skipped_duplicate_classes": [list(item) for item in duplicates],
        }

    @staticmethod
    def _build_rule(window: dict, rule_id: str) -> str:
        description = RULE_PREFIX + str(window["app"])
        lines = [
            f"[{rule_id}]",
            f"Description={_safe_token(description)}",
            f"wmclass={_safe_token(window['class'])}",
            "wmclassmatch=1",
            "wmclasscomplete=false",
            "types=1",
            f"position={int(window['x'])},{int(window['y'])}",
            f"positionrule={RULE_REMEMBER}",
            f"size={int(window['width'])},{int(window['height'])}",
            f"sizerule={RULE_REMEMBER}",
            f"desktops={_safe_token(window['desktopId'])}",
            f"desktopsrule={RULE_REMEMBER}",
            f"screen={max(0, int(window.get('outputIndex', 0)))}",
            f"screenrule={RULE_REMEMBER}",
        ]
        if window.get("role"):
            lines.extend([f"windowrole={_safe_token(window['role'])}", "windowrolematch=1"])
        return "\n".join(lines) + "\n"

    def _compose_rules(self, current: str, windows: list[dict], old_ids: list[str]) -> tuple[str, list[str]]:
        sections = _sections(current)
        managed = set(old_ids)
        for name, values in sections.items():
            if values.get("description", "").startswith(RULE_PREFIX):
                managed.add(name)
        current = _remove_sections(current, managed)
        sections = _sections(current)
        general = sections.get("General", {})
        if "order" in general:
            order = _normalise_rule_list(general.get("order", ""))
            order = [item for item in order if item not in managed]
        else:
            order = _normalise_rule_list(general.get("rules", ""))
            if not order and int(general.get("count", "0") or "0") > 0:
                order = [str(i) for i in range(1, int(general.get("count", "0")) + 1)]
            order = [item for item in order if item not in managed]
        new_ids = [str(uuid.uuid4()) for _ in windows]
        for window, rule_id in zip(windows, new_ids):
            current = current.rstrip() + ("\n\n" if current.strip() else "") + self._build_rule(window, rule_id)
        if "order" in general:
            current = _set_key(current, "General", "Order", ",".join(order + new_ids))
        else:
            all_ids = order + new_ids
            current = _set_key(current, "General", "rules", ",".join(all_ids))
            current = _set_key(current, "General", "count", str(len(all_ids)))
        return current, new_ids

    def save(self) -> dict:
        snapshot = self.capture()
        current, existed, mode = self._read_rules()
        state = self._load_state()
        if state is None:
            original = self.rules_file.read_bytes() if existed else None
            original_existed = existed
            original_mode = mode
            old_ids: list[str] = []
        else:
            original = base64.b64decode(state["original_config_b64"]) if state["original_config_b64"] is not None else None
            original_existed = bool(state["original_existed"])
            original_mode = int(state.get("original_mode", mode))
            old_ids = list(state["rule_ids"])
        updated, rule_ids = self._compose_rules(current, snapshot["windows"], old_ids)
        old_bytes = self.rules_file.read_bytes() if self.rules_file.exists() else None
        try:
            _atomic_write(self.rules_file, updated.encode("utf-8"), mode if existed else 0o600)
            qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
            if not qdbus:
                raise WindowLayoutError("qdbus6 is required to reload KWin window rules.")
            self.runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)
        except BaseException:
            if old_bytes is None:
                self.rules_file.unlink(missing_ok=True)
            else:
                _atomic_write(self.rules_file, old_bytes, mode)
            raise
        new_state = {
            "schema": SCHEMA,
            "snapshot": snapshot,
            "rule_ids": rule_ids,
            "original_existed": original_existed,
            "original_config_b64": base64.b64encode(original).decode("ascii") if original is not None else None,
            "original_mode": original_mode,
            "applied_sha256": hashlib.sha256(updated.encode("utf-8")).hexdigest(),
        }
        old_state_bytes = self.state_file.read_bytes() if self.state_file.exists() else None
        try:
            _atomic_write(self.state_file, json.dumps(new_state, ensure_ascii=False, indent=2).encode("utf-8"), 0o600)
        except BaseException:
            if old_bytes is None:
                self.rules_file.unlink(missing_ok=True)
            else:
                _atomic_write(self.rules_file, old_bytes, mode)
            try:
                self.runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)
            except WindowLayoutError:
                pass
            if old_state_bytes is not None:
                _atomic_write(self.state_file, old_state_bytes, 0o600)
            raise
        live = None
        try:
            live = self.apply()
        except WindowLayoutError as error:
            live = {"applied": [], "missing": [str(error)]}
        return {"saved": True, "window_count": len(snapshot["windows"]),
                "windows": snapshot["windows"], "skipped_duplicate_classes": snapshot["skipped_duplicate_classes"],
                "rules": rule_ids, "live_apply": live}

    def apply(self) -> dict:
        state = self._load_state()
        if state is None:
            raise WindowLayoutError("No saved window layout exists. Run 'window-layout save' first.")
        token = uuid.uuid4().hex
        marker = "PARS_WINDOW_LAYOUT_APPLY:" + token + ":"
        payload = self._run_kwin_script(self._apply_script(state["snapshot"], token), marker)
        try:
            result = json.loads(payload)
        except ValueError as error:
            raise WindowLayoutError("KWin returned invalid apply results.") from error
        return result

    def status(self) -> dict:
        state = self._load_state()
        current, existed, _ = self._read_rules()
        if state is None:
            return {"managed": False, "snapshot_exists": False, "rules_file_exists": existed}
        sections = _sections(current)
        present = [rule_id for rule_id in state["rule_ids"] if rule_id in sections]
        return {
            "managed": True,
            "captured_at": state["snapshot"].get("captured_at"),
            "window_count": len(state["snapshot"].get("windows", [])),
            "windows": state["snapshot"].get("windows", []),
            "rules_present": len(present),
            "rules_expected": len(state["rule_ids"]),
            "matches": len(present) == len(state["rule_ids"]),
            "rules_file": str(self.rules_file),
        }

    def restore(self) -> dict:
        state = self._load_state()
        if state is None:
            return {"restored": False, "reason": "No Pars Motion window-layout rules are installed."}
        current, existed, mode = self._read_rules()
        current_bytes = current.encode("utf-8")
        expected_hash = state.get("applied_sha256")
        original = base64.b64decode(state["original_config_b64"]) if state["original_config_b64"] is not None else None
        if hashlib.sha256(current_bytes).hexdigest() == expected_hash:
            if state["original_existed"] and original is not None:
                _atomic_write(self.rules_file, original, int(state.get("original_mode", mode)))
            else:
                self.rules_file.unlink(missing_ok=True)
            skipped_external = False
        else:
            managed = set(state["rule_ids"])
            sections = _sections(current)
            for name, values in sections.items():
                if values.get("description", "").startswith(RULE_PREFIX):
                    managed.add(name)
            updated = _remove_sections(current, managed)
            general = _sections(updated).get("General", {})
            if "order" in general:
                values = [item for item in _normalise_rule_list(general.get("order", "")) if item not in managed]
                updated = _set_key(updated, "General", "Order", ",".join(values))
            elif "rules" in general or "count" in general:
                values = _normalise_rule_list(general.get("rules", ""))
                if not values and int(general.get("count", "0") or "0") > 0:
                    values = [str(i) for i in range(1, int(general.get("count", "0")) + 1)]
                values = [item for item in values if item not in managed]
                updated = _set_key(updated, "General", "rules", ",".join(values))
                updated = _set_key(updated, "General", "count", str(len(values)))
            if updated.strip():
                _atomic_write(self.rules_file, updated.encode("utf-8"), mode)
            else:
                self.rules_file.unlink(missing_ok=True)
            skipped_external = True
        qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
        if qdbus:
            self.runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)
        self.state_file.unlink(missing_ok=True)
        return {"restored": True, "external_changes_preserved": skipped_external}
