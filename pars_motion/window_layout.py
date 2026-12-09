"""Session-scoped, one-shot window layout restoration for KDE Wayland.

Pars Motion stores a snapshot and installs one KDE autostart entry in phase 2,
which runs after KSMServer restores the previous application session. A KWin
script places each matching window at most once, including windows announced
within a short login-only observation period. No KWin polling timer, app launch,
or persistent per-application rules are installed.
"""
from __future__ import annotations

import base64
import configparser
import fcntl
import hashlib
import json
import os
import re
import shutil
import shlex
import stat
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

SCHEMA = 3
SESSION_SCHEMA = 2
LEGACY_SCHEMA = 1
RULE_REMEMBER = 4
LATE_WINDOW_BUDGET_MS = 30000  # Login-only window observation; no polling timer.
DUPLICATE_SETTLE_CHECK_MS = 8000  # One deferred check of unmatched duplicate windows.
RESTORE_STRATEGY = "window-events-once-per-window"
RULE_PREFIX = "Pars Motion Window Layout: "
EXCLUDED_APPS = {
    "flameshot", "org.kde.spectacle", "spectacle", "ksnip",
    "org.kde.ksnip", "org.kde.kruler", "org.kde.kcolorchooser",
    "pars-motion",
}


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


def _desktop_quote(value: str) -> str:
    # Desktop Entry Exec argument quoting (not shell quoting).
    value = value.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$").replace("%", "%%")
    return '"' + value + '"'


class WindowLayoutManager:
    def __init__(self, home: Path | None = None, config_dir: Path | None = None,
                 state_home: Path | None = None, runner=None):
        self.home = Path(home or Path.home())
        self.config_dir = Path(config_dir or os.environ.get("XDG_CONFIG_HOME", self.home / ".config"))
        self.state_home = Path(state_home or os.environ.get("XDG_STATE_HOME", self.home / ".local/state"))
        self.rules_file = self.config_dir / "kwinrulesrc"
        self.state_file = self.state_home / "pars-motion" / "window-layout.json"
        self.autostart_file = self.config_dir / "autostart" / "pars-motion-window-layout.desktop"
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
        schema = state.get("schema") if isinstance(state, dict) else None
        if schema == LEGACY_SCHEMA:
            required = (isinstance(state.get("snapshot"), dict)
                        and isinstance(state.get("rule_ids"), list)
                        and isinstance(state.get("original_existed"), bool)
                        and isinstance(state.get("original_config_b64"), (str, type(None))))
        elif schema == SESSION_SCHEMA:
            required = (isinstance(state.get("snapshot"), dict)
                        and isinstance(state.get("autostart_sha256"), str))
        elif schema == SCHEMA:
            mode = state.get("mode")
            required = isinstance(state.get("snapshot"), dict) and (
                (mode == "session" and isinstance(state.get("autostart_sha256"), str)) or
                (mode == "rules" and isinstance(state.get("rule_ids"), list)
                 and isinstance(state.get("original_existed"), bool)
                 and isinstance(state.get("original_config_b64"), (str, type(None)))
                 and isinstance(state.get("applied_sha256"), str))
            )
        else:
            required = False
        if not required:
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
    def _state_mode(state: dict | None) -> str | None:
        if not state:
            return None
        if state.get("schema") == LEGACY_SCHEMA:
            return "rules"
        if state.get("schema") == SESSION_SCHEMA:
            return "session"
        return state.get("mode")

    @staticmethod
    def _safe_token(value: object) -> str:
        return str(value or "").replace("\\", "\\\\").replace("\n", " ").replace("\r", " ")

    @classmethod
    def _build_rule(cls, window: dict, rule_id: str) -> str:
        description = RULE_PREFIX + str(window["app"])
        lines = [
            f"[{rule_id}]",
            f"Description={cls._safe_token(description)}",
            f"wmclass={cls._safe_token(window['class'])}",
            "wmclassmatch=1",
            "wmclasscomplete=false",
            "types=1",
            f"position={int(window['x'])},{int(window['y'])}",
            f"positionrule={RULE_REMEMBER}",
            f"size={int(window['width'])},{int(window['height'])}",
            f"sizerule={RULE_REMEMBER}",
            f"desktops={cls._safe_token(window.get('desktopId', ''))}",
            f"desktopsrule={RULE_REMEMBER}",
            f"screen={max(0, int(window.get('outputIndex', 0)))}",
            f"screenrule={RULE_REMEMBER}",
        ]
        if window.get("role"):
            lines.extend([f"windowrole={cls._safe_token(window['role'])}", "windowrolematch=1"])
        return "\n".join(lines) + "\n"

    def _compose_rules(self, current: str, windows: list[dict]) -> tuple[str, list[str]]:
        sections = _sections(current)
        managed = {name for name, values in sections.items()
                   if values.get("description", "").startswith(RULE_PREFIX)}
        current = _remove_sections(current, managed)
        sections = _sections(current)
        general = sections.get("General", {})
        if "order" in general:
            order = [item for item in _normalise_rule_list(general.get("order", "")) if item not in managed]
        else:
            order = _normalise_rule_list(general.get("rules", ""))
            if not order and int(general.get("count", "0") or "0") > 0:
                order = [str(i) for i in range(1, int(general.get("count", "0")) + 1)]
            order = [item for item in order if item not in managed]
        new_ids = [str(uuid.uuid4()) for _ in windows]
        for window, rule_id in zip(windows, new_ids):
            current = current.rstrip() + ("\n\n" if current.strip() else "") + self._build_rule(window, rule_id)
        all_ids = order + new_ids
        if "order" in general:
            current = _set_key(current, "General", "Order", ",".join(all_ids))
        else:
            current = _set_key(current, "General", "rules", ",".join(all_ids))
            current = _set_key(current, "General", "count", str(len(all_ids)))
        return current, new_ids

    @staticmethod
    def _probe_script(token: str) -> str:
        return f'''var token = {json.dumps(token)};
var wins = workspace.stackingOrder;
var rows = [];
var screens = [];
for (var si = 0; si < workspace.screens.length; si++) {{
    var so = workspace.screens[si];
    var sg = so.geometry;
    screens.push({{name:String(so.name),index:si,x:Math.round(sg.x),y:Math.round(sg.y),width:Math.round(sg.width),height:Math.round(sg.height)}});
}}
for (var i = 0; i < wins.length; i++) {{
    var w = wins[i];
    if (!w || w.deleted || !w.normalWindow || w.specialWindow || w.transient || w.modal) continue;
    if (w.skipTaskbar || w.skipPager || w.skipSwitcher) continue;
    var desktopFile = String(w.desktopFileName || "");
    var cls = String(w.resourceClass || "");
    var resourceName = String(w.resourceName || "");
    var app = desktopFile || cls || resourceName;
    if (!app || !cls || !w.wantsInput) continue;
    var excluded = {json.dumps(sorted(EXCLUDED_APPS))};
    if (excluded.indexOf(app.toLowerCase()) >= 0 || excluded.indexOf(cls.toLowerCase()) >= 0) continue;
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
        app: app, desktopFile: desktopFile, class: cls, resourceName: resourceName,
        role: String(w.windowRole || ""), title: String(w.caption || ""),
        x: Math.round(g.x), y: Math.round(g.y),
        width: Math.round(g.width), height: Math.round(g.height),
        desktop: desktop, desktopId: desktopId, output: output, outputIndex: outputIndex,
        minimized: !!w.minimized, fullScreen: !!w.fullScreen, onAllDesktops: !!w.onAllDesktops
    }});
}}
print("PARS_WINDOW_LAYOUT:" + token + ":" + JSON.stringify({{desktopCount:workspace.desktops.length,windows:rows,screens:screens}}));
'''

    @staticmethod
    def _apply_script(snapshot: dict, token: str) -> str:
        payload = json.dumps(snapshot.get("windows", []), ensure_ascii=False, separators=(",", ":"))
        screens = json.dumps(snapshot.get("screens", []), ensure_ascii=False, separators=(",", ":"))
        return r'''var token = __TOKEN__;
var targets = __PAYLOAD__;
var savedScreens = __SCREENS__;
var usedTargets = [];
var successfulTargets = [];
var placedKeys = [];
var retired = [];
var observing = __OBSERVE__;
var started = Date.now();
var deadline = started + __BUDGET__;
var running = false;
var subscriptions = [];
var watched = [];
var applied = [];
var matched = [];
var matchedKeys = [];
var exactTargets = [];
var verificationEvents = [];
var errors = [];
var observedKeys = [];
var observedWindows = [];
var alignedKeys = [];
var alignedTargets = [];
var settleTimer = null;
var settleCheckStatus = "not-needed";
var reportEvent = "initial";
function windowKey(w) {
    // Keep the live QObject reference as fallback on versions without internalId.
    var id = String(w.internalId || "");
    return /^[{]?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}[}]?$/i.test(id) ? id : w;
}
function retiredWindow(w) { return retired.indexOf(windowKey(w)) >= 0; }
function targetGroup(t) {
    return JSON.stringify([String(t.class || ""),String(t.role || ""),String(t.desktopFile || t.desktop_file || t.app || "")]);
}
function liveGroup(w) {
    return JSON.stringify([String(w.resourceClass || ""),String(w.windowRole || ""),String(w.desktopFileName || w.resourceClass || "")]);
}
function normTitle(value) {
    // Notification counts change without changing the identity of a window.
    return String(value || "").toLowerCase().replace(/^\s*\(\d+\+?\)\s*/, "").replace(/\s+/g, " ").trim();
}
function genericCaption(w,group) {
    // A browser can expose only its common application suffix during startup.
    // Do not infer identity from an unrelated nonempty page title.
    var title=normTitle(w.caption), count=0;
    if (!title) return false;
    for (var i=0;i<targets.length;i++) {
        if (targetGroup(targets[i])!==group) continue;
        var parts=normTitle(targets[i].title).split(/\s+[-\u2013\u2014]\s+/);
        if (parts.length<2 || parts[parts.length-1]!==title) return false;
        count++;
    }
    return count>=2;
}
function onSiblingDesktop(w,group,slot) {
    for (var i=0;i<targets.length;i++) {
        if (i!==slot && targetGroup(targets[i])===group && exactTargets.indexOf(i)>=0 &&
            isOnTargetDesktop(w,targets[i])) return true;
    }
    return false;
}
function readyForPlacement(w) {
    // An explicit false readiness flag means the Wayland surface is not ready yet.
    // Older KWin versions may not expose it, so fall back to a valid frame.
    var g=geometryOf(w);
    return w.readyForPainting!==false && !!(g && g.width>0 && g.height>0);
}
function desiredDesktopFor(t) {
    for (var d=0;d<workspace.desktops.length;d++) {
        if (t.desktopId && String(workspace.desktops[d].id || "") === t.desktopId) return workspace.desktops[d];
    }
    return t.desktop > 0 && workspace.desktops.length >= t.desktop ? workspace.desktops[t.desktop-1] : null;
}
function isOnTargetDesktop(w,t) {
    var d=desiredDesktopFor(t);
    return !!(d && !t.onAllDesktops && !w.onAllDesktops && w.desktops && w.desktops.length===1 &&
              String(w.desktops[0].id || "")===String(d.id || ""));
}
function isOnTargetOutput(w,t) {
    // Geometry-only fallback never moves a window between outputs.
    if (t.output && w.output && String(w.output.name)===String(t.output)) return true;
    return !t.output && w.output && workspace.screens.indexOf(w.output)===t.outputIndex;
}
function alignedTarget(w) {
    var i=alignedKeys.indexOf(windowKey(w));
    return i<0 ? -1 : alignedTargets[i];
}
function compatibleDesktopChange(w) {
    // KWin's signal does not distinguish session restoration from a user desktop move.
    // Only retain an unambiguous destination already belonging to the same duplicate group.
    // A subsequent different desktop move still wins; never rewrite an external assignment.
    if (!w || w.deleted || w.move || w.resize) return -1;
    var group=liveGroup(w), count=0, slot=-1, matchingDesktopCount=0;
    var title=normTitle(w.caption);
    for (var i=0;i<targets.length;i++) {
        var t=targets[i];
        if (targetGroup(t)!==group) continue;
        count++;
        if (isOnTargetDesktop(w,t)) {
            matchingDesktopCount++;
            if (usedTargets.indexOf(i)<0) slot=i;
        }
    }
    if (count<2 || matchingDesktopCount!==1 || slot<0) return -1;
    for (var j=0;j<targets.length;j++) {
        if (j!==slot && targetGroup(targets[j])===group && title && title===normTitle(targets[j].title)) return -1;
    }
    return slot;
}
function geometryOf(w) {
    var g=w.frameGeometry;
    return g ? {x:Number(g.x),y:Number(g.y),width:Number(g.width),height:Number(g.height)} : null;
}
function geometryMatches(a,b) {
    return !!(a && b && Math.abs(a.x-b.x)<=0.5 && Math.abs(a.y-b.y)<=0.5 &&
        Math.abs(a.width-b.width)<=0.5 && Math.abs(a.height-b.height)<=0.5);
}
function refreshVerification(w,reason) {
    var i=matchedKeys.indexOf(windowKey(w));
    if (i<0) return false;
    var row=matched[i];
    if (row.geometry_status==="user-controlled" || row.geometry_status==="closed") return false;
    var g=geometryOf(w), before=row.geometry_status;
    var changed=!geometryMatches(row.geometry_latest,g);
    row.geometry_latest=g;
    if (reason==="interactive-move" || reason==="external-desktop-change") row.geometry_status="user-controlled";
    else if (reason==="removed") row.geometry_status="closed";
    else if (geometryMatches(g,row.requested_geometry)) {
        row.geometry_status="confirmed";
        if (row.geometry_confirmed_ms===undefined) row.geometry_confirmed_ms=Date.now()-started;
    } else row.geometry_status=row.geometry_confirmed_ms===undefined ? "pending" : "changed-after-confirmation";
    row.geometry_verified=row.geometry_status==="confirmed";
    var observed=observedKeys.indexOf(windowKey(w));
    if (observed>=0) {
        observedWindows[observed].retired_reason=row.geometry_verified ? "placed" :
            (row.geometry_status==="pending" ? "assignment-issued" : row.geometry_status);
    }
    if (changed || before!==row.geometry_status) {
        row.geometry_last_change_ms=Date.now()-started;
        return true;
    }
    return false;
}
function screensNow() {
    var result=[];
    for (var i=0;i<workspace.screens.length;i++) {
        var screen=workspace.screens[i], g=screen.geometry;
        if (g) result.push({name:String(screen.name),index:i,x:Number(g.x),y:Number(g.y),width:Number(g.width),height:Number(g.height)});
    }
    return result;
}
function relevant(w) {
    var cls=String(w.resourceClass || ""), entry=String(w.desktopFileName || "");
    for (var n=0;n<targets.length;n++) {
        var t=targets[n], de=String(t.desktopFile || t.desktop_file || "");
        if ((cls && cls===String(t.class || "")) || (entry && entry===de)) return true;
    }
    return false;
}
function observe(w, event) {
    // Keep only bounded, local diagnostics for saved application identities.
    if (!w || w.deleted || !relevant(w)) return;
    var key=windowKey(w), i=observedKeys.indexOf(key);
    if (i<0) {
        if (observedKeys.length>=64) return;
        i=observedKeys.length; observedKeys.push(key);
        observedWindows.push({first_seen_ms:Date.now()-started});
    }
    var row=observedWindows[i];
    row.last_seen_ms=Date.now()-started;
    if (event!=="scan" || !row.last_event) row.last_event=event;
    row.desktop_file=String(w.desktopFileName || "");
    row.resource_class=String(w.resourceClass || "");
    row.title=String(w.caption || "");
    row.role=String(w.windowRole || "");
    row.eligible=!!(w.normalWindow && !w.specialWindow && !w.transient && !w.modal &&
        !w.skipTaskbar && !w.skipPager && !w.skipSwitcher && w.wantsInput &&
        String(w.resourceClass || ""));
    row.interactive=!!(w.move || w.resize);
    row.ready_for_placement=readyForPlacement(w);
    row.ready_for_painting=typeof w.readyForPainting==="boolean" ? w.readyForPainting : null;
    row.output_name=w.output ? String(w.output.name || "") : "";
    row.desktop_ids=[];
    if (w.desktops) for (var d=0;d<w.desktops.length;d++) row.desktop_ids.push(String(w.desktops[d].id || ""));
    row.geometry=geometryOf(w);
    refreshVerification(w, "scan");
    if (event==="desktop-change") row.desktop_change_ms=Date.now()-started;
    var slot=alignedTarget(w);
    if (slot>=0) row.aligned_target_title=String(targets[slot].title || "");
    row.retired=retiredWindow(w);
}
function retire(w, reason) {
    if (!retiredWindow(w)) retired.push(windowKey(w));
    var i=observedKeys.indexOf(windowKey(w));
    if (i>=0) { observedWindows[i].retired=true; observedWindows[i].retired_reason=reason || "placed"; }
}
function pendingDuplicate(w) {
    if (!w || w.deleted || retiredWindow(w)) return false;
    var count=0, missing=0, group=liveGroup(w);
    for (var k=0;k<targets.length;k++) {
        if (targetGroup(targets[k])!==group) continue;
        count++;
        if (usedTargets.indexOf(k)<0) missing++;
    }
    return count>1 && missing>0;
}
function pendingStateChanged(w) {
    if (!pendingDuplicate(w)) return false;
    var i=observedKeys.indexOf(windowKey(w));
    if (i<0) return true;
    var row=observedWindows[i];
    return row.title!==String(w.caption || "") || row.ready_for_placement!==readyForPlacement(w) ||
        row.output_name!==(w.output ? String(w.output.name || "") : "");
}
function hasUnmatchedDuplicates() {
    for (var i=0;i<targets.length;i++) {
        if (usedTargets.indexOf(i)>=0) continue;
        var group=targetGroup(targets[i]), count=0;
        for (var j=0;j<targets.length;j++) if (targetGroup(targets[j])===group) count++;
        if (count>1) return true;
    }
    return false;
}
function place(announced, duplicatesOnly) {
var wins = [];
for (var wi=0;wi<workspace.stackingOrder.length;wi++) wins.push(workspace.stackingOrder[wi]);
if (announced && wins.indexOf(announced) < 0) wins.push(announced);
var candidates = [];
var appGroupIndexes = {};
var classGroupIndexes = {};
var pairs = [];
var usedCandidates = [];
var targetGroupCounts = Object.create(null);
for (var ti = 0; ti < targets.length; ti++) {
    var tg = targetGroup(targets[ti]);
    targetGroupCounts[tg] = (targetGroupCounts[tg] || 0) + 1;
}
for (var j = 0; j < wins.length; j++) {
    var w = wins[j];
    observe(w, "scan");
    if (!w || w.deleted || !w.normalWindow || w.specialWindow || w.transient || w.modal) continue;
    if (w.skipTaskbar || w.skipPager || w.skipSwitcher) continue;
    var desktopFile = String(w.desktopFileName || "");
    var cls = String(w.resourceClass || "");
    var resourceName = String(w.resourceName || "");
    var app = desktopFile || cls || resourceName;
    if (!app || !cls || !w.wantsInput) continue;
    var role = String(w.windowRole || "");
    var groupKey = app + "|" + cls + "|" + role;
    var classGroupKey = cls + "|" + role;
    var groupIndex = appGroupIndexes[groupKey] || 0;
    var classGroupIndex = classGroupIndexes[classGroupKey] || 0;
    appGroupIndexes[groupKey] = groupIndex + 1;
    classGroupIndexes[classGroupKey] = classGroupIndex + 1;
    candidates.push({window:w,index:j,app:app,desktopFile:desktopFile,cls:cls,role:role,
                     resourceName:resourceName,title:String(w.caption || ""),
                     groupIndex:groupIndex,classGroupIndex:classGroupIndex});
}
// Assign all compatible pairs globally. Exact titles and desktop identities win;
// saved instance order outranks temporary geometry so one window cannot take another's slot.
for (var i = 0; i < targets.length; i++) {
    if (usedTargets.indexOf(i) >= 0) continue;
    var t = targets[i];
    if (duplicatesOnly && (targetGroupCounts[targetGroup(t)] || 0)<2) continue;
    var targetDesktop = String(t.desktopFile || t.desktop_file || "");
    var targetResource = String(t.resourceName || "");
    var targetTitle = normTitle(t.title);
    for (var c = 0; c < candidates.length; c++) {
        var candidate = candidates[c];
        if (retiredWindow(candidate.window) || candidate.window.move || candidate.window.resize) continue;
        var lockedSlot=alignedTarget(candidate.window);
        if (lockedSlot>=0 && (lockedSlot!==i || !isOnTargetDesktop(candidate.window,t))) continue;
        // A verified exact desktop-entry ID may survive a resource-class change,
        // particularly for installed web apps. Never confuse distinct desktop IDs.
        var exactEntry = !!targetDesktop && targetDesktop === candidate.desktopFile;
        if (candidate.cls !== String(t.class || "") && !exactEntry) continue;
        if (candidate.role !== String(t.role || "")) continue;
        if (targetDesktop && candidate.desktopFile && targetDesktop !== candidate.desktopFile) continue;
        if (targetResource && candidate.resourceName && targetResource !== candidate.resourceName &&
            !(targetDesktop && candidate.desktopFile && targetDesktop === candidate.desktopFile)) continue;
        var candidateTitle = normTitle(candidate.title);
        var titleExact = !!targetTitle && targetTitle === candidateTitle;
        var desktopExact = !!targetDesktop && targetDesktop === candidate.desktopFile;
        var resourceExact = !!targetResource && targetResource === candidate.resourceName;
        var appExact = candidate.app === String(t.app || "");
        var targetOrdinal = (typeof t.class_instance_index === "number") ?
                           t.class_instance_index : Number(t.instance_index || 0);
        var candidateOrdinal = appExact ? candidate.groupIndex : candidate.classGroupIndex;
        var ordinalDelta = Math.abs(candidateOrdinal - targetOrdinal);
        var g = candidate.window.frameGeometry;
        var geometryDelta = Math.abs(Number(g.x) - Number(t.x)) + Math.abs(Number(g.y) - Number(t.y)) +
                            Math.abs(Number(g.width) - Number(t.width)) + Math.abs(Number(g.height) - Number(t.height));
        // A lone window of a multi-window app must not steal a different title's slot.
        var sameGroupTargetCount = targetGroupCounts[targetGroup(t)] || 0;
        var sameGroupCandidateCount = appGroupIndexes[candidate.app + "|" + candidate.cls + "|" + candidate.role] || 0;
        if (sameGroupTargetCount > 1) {
            // At login avoid assigning an ambiguous or not-yet-loaded browser title.
            // Exact unique titles can be placed even before sibling windows appear.
            if (observing && (!titleExact || !readyForPlacement(candidate.window))) continue;
            if (!titleExact && sameGroupCandidateCount < sameGroupTargetCount) continue;
            if (observing && titleExact && sameGroupCandidateCount < sameGroupTargetCount) {
                var equalTitles = 0;
                for (var k=0;k<targets.length;k++) {
                    if (targetGroup(targets[k]) === targetGroup(t) && normTitle(targets[k].title) === targetTitle) equalTitles++;
                }
                if (equalTitles > 1) continue;
            }
        }
        var score = 0;
        if (titleExact) score += 100000000;
        if (desktopExact) score += 1000000;
        if (resourceExact) score += 100000;
        if (appExact) score += 10000;
        score += Math.max(0, 50000 - ordinalDelta * 10000);
        score += Math.max(0, 1000 - Math.min(1000, geometryDelta / 10));
        pairs.push({targetIndex:i,candidateIndex:c,score:score,titleExact:titleExact,
                    desktopExact:desktopExact,resourceExact:resourceExact,appExact:appExact});
    }
}
pairs.sort(function(a, b) {
    if (b.score !== a.score) return b.score - a.score;
    if (a.targetIndex !== b.targetIndex) return a.targetIndex - b.targetIndex;
    return a.candidateIndex - b.candidateIndex;
});
for (var phase=0;phase<2;phase++) {
if (phase===1) {
    // Exact matches have claimed their slots. Recover a uniquely remaining duplicate
    // after a compatible external assignment, or from a generic shared caption on
    // a saved sibling desktop. Never infer identity from an unrelated page title.
    if (!observing) break;
    pairs=[];
    for (var i=0;i<targets.length;i++) {
        if (usedTargets.indexOf(i)>=0) continue;
        var t=targets[i], group=targetGroup(t);
        if ((targetGroupCounts[group] || 0)<2) continue;
        var remaining=0;
        for (var k=0;k<targets.length;k++) {
            if (targetGroup(targets[k])===group && successfulTargets.indexOf(k)<0) remaining++;
        }
        if (remaining!==1) continue;
        var candidateIndex=-1, candidateCount=0;
        for (var c=0;c<candidates.length;c++) {
            var w=candidates[c].window;
            if (liveGroup(w)!==group || placedKeys.indexOf(windowKey(w))>=0 || w.deleted) continue;
            candidateCount++; candidateIndex=c;
        }
        if (candidateCount!==1) continue;
        var w=candidates[candidateIndex].window;
        if (retiredWindow(w) || w.move || w.resize || w.fullScreen || w.minimized || t.fullScreen || t.minimized ||
            w.onAllDesktops || t.onAllDesktops || !readyForPlacement(w) || !isOnTargetOutput(w,t)) continue;
        var aligned=alignedTarget(w)===i && compatibleDesktopChange(w)===i;
        if (aligned) {
            pairs.push({targetIndex:i,candidateIndex:candidateIndex,desktopAligned:true});
            continue;
        }
        // Only after all sibling slots were positively identified by exact caption.
        // A manually moved/externally reassigned candidate is never recovered here.
        if (alignedTarget(w)>=0 || !genericCaption(w,group) || !desiredDesktopFor(t) ||
            !(isOnTargetDesktop(w,t) || onSiblingDesktop(w,group,i))) continue;
        var exactSiblings=true;
        for (var k=0;k<targets.length;k++) {
            if (k!==i && targetGroup(targets[k])===group && exactTargets.indexOf(k)<0) exactSiblings=false;
        }
        if (!exactSiblings) continue;
        pairs.push({targetIndex:i,candidateIndex:candidateIndex,genericRemaining:true});
    }
}
for (var p = 0; p < pairs.length; p++) {
    var pair = pairs[p];
    if (usedTargets.indexOf(pair.targetIndex) >= 0 || usedCandidates.indexOf(pair.candidateIndex) >= 0) continue;
    usedTargets.push(pair.targetIndex);
    usedCandidates.push(pair.candidateIndex);
    var target = targets[pair.targetIndex];
    var found = candidates[pair.candidateIndex].window;
    retire(found); // Before any setter can emit another signal.
    try {
        if (found.deleted || found.move || found.resize) {
            errors.push(target.app + ": interactive or closed window left untouched");
            continue;
        }
        var desiredDesktop = desiredDesktopFor(target);
        if (target.onAllDesktops) {
            if (!found.onAllDesktops) found.desktops = [];
        } else if (desiredDesktop && (!found.desktops || found.desktops.length !== 1 || String(found.desktops[0].id || "") !== String(desiredDesktop.id || ""))) {
            found.desktops = [desiredDesktop];
        }
        var output = null;
        for (var si = 0; si < workspace.screens.length; si++) {
            if (String(workspace.screens[si].name) === target.output) { output = workspace.screens[si]; break; }
        }
        if (!output && target.outputIndex >= 0 && target.outputIndex < workspace.screens.length)
            output = workspace.screens[target.outputIndex];
        if (!output) output = found.output || workspace.screens[0];
        if (!pair.desktopAligned && output && (!found.output || String(found.output.name) !== String(output.name))) workspace.sendClientToScreen(found, output);
        if (pair.desktopAligned) output=found.output;
        // Map saved logical coordinates to the current output. Fractional scaling changes the logical screen size.
        var rect = {x:target.x,y:target.y,width:target.width,height:target.height};
        if (output) {
            var old = null;
            for (var ss = 0; ss < savedScreens.length; ss++) {
                if (savedScreens[ss].name === target.output) { old = savedScreens[ss]; break; }
            }
            if (!old && Number.isInteger(target.outputIndex)) old = savedScreens[target.outputIndex];
            var now = output.geometry;
            if (now && old && old.width > 0 && old.height > 0) {
                var sx = now.width / old.width, sy = now.height / old.height;
                rect = {x:Math.round(now.x+(target.x-old.x)*sx), y:Math.round(now.y+(target.y-old.y)*sy),
                        width:Math.round(target.width*sx), height:Math.round(target.height*sy)};
            }
            var area = now;
            try {
                if (typeof KWin !== "undefined" && desiredDesktop && workspace.clientArea)
                    area = workspace.clientArea(KWin.MaximizeArea, output, desiredDesktop);
            } catch (ignored) { area = now; }
            if (area && area.width > 0 && area.height > 0) {
                rect.width = Math.max(1, Math.min(rect.width, Math.floor(area.width)));
                rect.height = Math.max(1, Math.min(rect.height, Math.floor(area.height)));
                rect.x = Math.round(Math.max(area.x, Math.min(rect.x, area.x+area.width-rect.width)));
                rect.y = Math.round(Math.max(area.y, Math.min(rect.y, area.y+area.height-rect.height)));
            }
        }
        var current = geometryOf(found);
        if (Math.abs(current.x-rect.x)>0.5 || Math.abs(current.y-rect.y)>0.5 ||
            Math.abs(current.width-rect.width)>0.5 || Math.abs(current.height-rect.height)>0.5)
            found.frameGeometry = rect;
        // A desktop-aligned fallback changes geometry only; do not override visibility or fullscreen state.
        if (!pair.desktopAligned) {
            if (target.fullScreen && !found.fullScreen) found.fullScreen = true;
            else if (!target.fullScreen && found.fullScreen) found.fullScreen = false;
            if (!!found.minimized !== !!target.minimized) found.minimized = !!target.minimized;
        }
        successfulTargets.push(pair.targetIndex);
        if (pair.titleExact) exactTargets.push(pair.targetIndex);
        placedKeys.push(windowKey(found));
        applied.push(target.app);
        matched.push({app:target.app,target_title:String(target.title || ""),window_title:String(found.caption || ""),
                      target_desktop:Number(target.desktop || 0),
                      desktop_id_after_assignment:found.desktops && found.desktops.length ? String(found.desktops[0].id || "") : "",
                      strategy:pair.titleExact ? "title" : (pair.desktopAligned ? "desktop-aligned-remaining-slot" : (pair.genericRemaining ? "generic-caption-remaining-slot" : (pair.desktopExact ? "desktop-entry" :
                      (pair.resourceExact ? "resource-name" : "instance-order")))),
                      saved_geometry:{x:target.x,y:target.y,width:target.width,height:target.height},
                      requested_geometry:rect,geometry_before:current,geometry_after_assignment:geometryOf(found)});
        matchedKeys.push(windowKey(found));
        verificationEvents.push(0);
        refreshVerification(found,"assignment");
    } catch (e) {
        errors.push(target.app + (target.title ? ": " + target.title : "") + ": " + String(e));
    }
}
}
// Two bounded matching phases; claimed windows and target slots are never reused.
}
function report() {
    var missing = errors.slice();
    for (var m = 0; m < targets.length; m++) {
        if (usedTargets.indexOf(m) < 0) missing.push(targets[m].app + (targets[m].title ? ": " + targets[m].title : ""));
    }
    var unverified=[];
    for (var i=0;i<matched.length;i++) {
        var row=matched[i];
        if (row.geometry_status!=="confirmed" && row.geometry_status!=="user-controlled")
            unverified.push(row.app + ": " + row.target_title);
    }
    print("PARS_WINDOW_LAYOUT_APPLY:" + token + ":" + JSON.stringify({applied:applied,missing:missing,matched:matched,unverified_geometry:unverified,observed_windows:observedWindows,saved_screens:savedScreens,current_screens:screensNow(),elapsed_ms:Date.now()-started,report_event:reportEvent,settle_check_status:settleCheckStatus,settle_check_ms:__SETTLE__}));
}
function subscribe(signal, callback) {
    try {
        if (!signal || typeof signal.connect !== "function") return false;
        signal.connect(callback);
        subscriptions.push([signal,callback]);
        return true;
    } catch (e) { return false; }
}
function stopObserving() {
    observing=false;
    if (settleTimer) { try { settleTimer.stop(); } catch (ignored) {} }
    for (var n=0;n<subscriptions.length;n++) {
        try { subscriptions[n][0].disconnect(subscriptions[n][1]); } catch (ignored) {}
    }
    subscriptions=[];
    watched=[];
}
function permitted() {
    if (!observing) return false;
    if (Date.now() >= deadline) {
        stopObserving(); return false;
    }
    return true;
}
function onChange(w, event) {
    if (!permitted() || running || !w || w.deleted || retiredWindow(w) || usedTargets.length>=targets.length) return;
    // A window may become eligible after it is announced, or its real title may arrive later.
    if (!relevant(w)) return;
    observe(w, event || "identity");
    reportEvent=event || "identity";
    running=true;
    try { place(w); report(); } finally { running=false; }
}
function watch(w) {
    if (!w || w.deleted || !w.normalWindow || w.specialWindow) return;
    var key=windowKey(w);
    if (watched.indexOf(key)>=0 || retiredWindow(w)) return;
    watched.push(key);
    observe(w, "announced");
    // Interactive movement always wins. External desktop reassignment is preserved;
    // a unique, compatible duplicate slot may still receive one geometry-only placement.
    subscribe(w.interactiveMoveResizeStarted,function(){
        if (!permitted() || running) return;
        if (retiredWindow(w)) {
            if (refreshVerification(w,"interactive-move")) report();
            return;
        }
        observe(w,"interactive-move"); retire(w,"interactive-move"); if (relevant(w)) report();
    });
    subscribe(w.desktopsChanged,function(){
        if (!permitted() || running) return;
        if (retiredWindow(w)) {
            if (refreshVerification(w,"external-desktop-change")) report();
            return;
        }
        observe(w,"desktop-change");
        var slot=compatibleDesktopChange(w), previous=alignedTarget(w);
        if (slot<0 || (previous>=0 && previous!==slot)) {
            retire(w,"external-desktop-change"); if (relevant(w)) report(); return;
        }
        if (previous<0) { alignedKeys.push(windowKey(w)); alignedTargets.push(slot); }
        onChange(w,"desktop-change");
    });
    subscribe(w.frameGeometryChanged,function(){
        if (!permitted() || running) return;
        if (!retiredWindow(w)) {
            // A pending duplicate may have become ready or changed title without
            // a usable identity signal. Do not rescan for ordinary geometry changes.
            if (pendingStateChanged(w)) onChange(w,"pending-geometry");
            return;
        }
        var i=matchedKeys.indexOf(windowKey(w));
        if (i<0) return;
        // Observe asynchronous commits, never enforce geometry again. Limit log volume.
        var previous=matched[i].geometry_status;
        if (refreshVerification(w,"geometry")) {
            observe(w,"geometry");
            if (verificationEvents[i]++<12 || previous!==matched[i].geometry_status) { reportEvent="geometry"; report(); }
        }
    });
    subscribe(w.captionChanged,function(){onChange(w,"caption");});
    subscribe(w.clientGeometryChanged,function(){if (permitted() && !running && pendingStateChanged(w)) onChange(w,"pending-client-geometry");});
    subscribe(w.activeChanged,function(){if (permitted() && !running && pendingStateChanged(w)) onChange(w,"pending-active");});
    subscribe(w.outputChanged,function(){if (permitted() && !running && pendingStateChanged(w)) onChange(w,"pending-output");});
    subscribe(w.desktopFileNameChanged,function(){onChange(w,"desktop-entry");});
    subscribe(w.windowClassChanged,function(){onChange(w,"class");});
    subscribe(w.windowRoleChanged,function(){onChange(w,"role");});
    subscribe(w.readyForPaintingChanged,function(){onChange(w,"ready");});
    subscribe(w.windowShown,function(){onChange(w,"shown");});
    subscribe(w.skipTaskbarChanged,function(){onChange(w,"taskbar");});
    subscribe(w.skipPagerChanged,function(){onChange(w,"pager");});
    subscribe(w.skipSwitcherChanged,function(){onChange(w,"switcher");});
    subscribe(w.transientChanged,function(){onChange(w,"transient");});
    subscribe(w.modalChanged,function(){onChange(w,"modal");});
}
if (observing) {
    for (var z=0;z<workspace.stackingOrder.length;z++) watch(workspace.stackingOrder[z]);
    if (!subscribe(workspace.windowAdded,function(w){
        if (!permitted() || usedTargets.length>=targets.length) return;
        watch(w); onChange(w,"added");
    })) stopObserving();
    if (observing) subscribe(workspace.windowRemoved,function(w){
        if (!w || !permitted()) return;
        if (retiredWindow(w)) {
            if (refreshVerification(w,"removed")) report();
        } else {
            observe(w,"removed"); retire(w,"removed"); if (relevant(w)) report();
        }
    });
}
running=true;
try { place(); report(); } finally { running=false; }
// A single bounded startup checkpoint, only when duplicate targets are missing.
// It recovers a missed identity/readiness signal without touching placed or retired windows.
// Never guess the identity of two windows with the same generic caption.
if (observing && hasUnmatchedDuplicates()) {
    try {
        settleTimer=new QTimer();
        settleTimer.singleShot=true;
        settleTimer.interval=__SETTLE__;
        if (!subscribe(settleTimer.timeout,function(){
            if (!permitted() || running) return;
            settleCheckStatus="completed";
            reportEvent="duplicate-settle-check";
            running=true;
            try {
                if (hasUnmatchedDuplicates()) {
                    // Watch only pending windows already discovered or newly visible.
                    for (var z=0;z<workspace.stackingOrder.length;z++) {
                        var w=workspace.stackingOrder[z];
                        if (pendingDuplicate(w)) watch(w);
                    }
                    place(null,true);
                }
                report();
            } finally { running=false; }
        })) throw new Error("single-shot timer signal unavailable");
        settleCheckStatus="scheduled";
        settleTimer.start();
    } catch (error) {
        settleCheckStatus="unavailable: "+String(error);
        if (settleTimer) { try { settleTimer.stop(); } catch (ignored) {} }
    }
    reportEvent="duplicate-settle-schedule";
    report();
}
// The Python owner unloads this script at the original deadline. Claimed windows
// are never placed again; their geometry signals are read-only diagnostics.
'''.replace("__TOKEN__", json.dumps(token)).replace("__PAYLOAD__", payload).replace("__SCREENS__", screens).replace("__OBSERVE__", "true" if snapshot.get("_login_restore") else "false").replace("__BUDGET__", str(LATE_WINDOW_BUDGET_MS)).replace("__SETTLE__", str(DUPLICATE_SETTLE_CHECK_MS))

    def _run_kwin_script(self, source: str, marker: str, timeout: int = 20, observe_ms: int = 0) -> str:
        qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
        journalctl = shutil.which("journalctl")
        if not qdbus:
            raise WindowLayoutError("qdbus6 is required to communicate with KWin.")
        if not journalctl:
            raise WindowLayoutError("journalctl is required to read KWin's script result.")
        if os.environ.get("XDG_SESSION_TYPE") != "wayland":
            raise WindowLayoutError("Window-layout restoration currently supports KDE Wayland sessions.")
        if os.geteuid() == 0:
            raise WindowLayoutError("Run Pars Motion as the normal desktop user, not sudo.")
        script_name = "pars-motion-window-layout-" + uuid.uuid4().hex[:12]
        with tempfile.TemporaryDirectory(prefix="pars-motion-kwin-") as directory:
            script_path = Path(directory) / "layout.js"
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
                # Wait only in this separate Python process. KWin.run has returned;
                # the compositor can service input, rendering and window events.
                if observe_ms:
                    time.sleep(observe_ms / 1000.0)
            finally:
                # In KWin 6.3.6 Script.run replies after initial JS evaluation.
                # Unload the temporary script after its observation budget (immediately for manual actions).
                # The script also guards its own deadline if cleanup fails.
                try:
                    self.runner([qdbus, "org.kde.KWin", "/Scripting",
                                 "org.kde.kwin.Scripting.unloadScript", script_name], timeout=timeout)
                except WindowLayoutError:
                    # All placements are one-shot and the event handler has a hard deadline.
                    pass
            # Read only this invocation's marker, not the entire recent journal.
            # At most one short log-delivery retry, after the script was unloaded.
            for attempt in range(2):
                if attempt:
                    time.sleep(0.15)
                try:
                    result = self.runner([journalctl, "--user", "-b", "--no-pager", "-o", "cat",
                                          "--since", "2 minutes ago", "--grep", re.escape(marker)], timeout=timeout)
                except WindowLayoutError as error:
                    if str(error).startswith(journalctl + " exited 1:"):
                        continue
                    raise
                output = result.stdout or ""
                found = [line.split(marker, 1)[1].strip() for line in output.splitlines() if marker in line]
                if found:
                    return found[-1]
            raise WindowLayoutError("KWin script finished but returned no result. It was not retried; check the KWin journal for script errors.")

    @staticmethod
    def _normalise_captured_windows(windows: list[dict], include_duplicate_windows: bool = True) -> tuple[list[dict], list[list[str]], list[list[str]]]:
        """Validate captured windows and assign stable per-app instance ordinals.

        Multiple top-level windows from one browser share the same WM_CLASS.
        They must remain separate in session mode; title, resource name and the
        ordinal are used later to match each restored window to its snapshot.
        """
        valid: list[dict] = []
        for item in windows:
            if not isinstance(item, dict):
                continue
            if not all(isinstance(item.get(key), str) and item.get(key) for key in ("app", "class")):
                continue
            if any(not isinstance(item.get(key), int) for key in ("x", "y", "width", "height", "desktop")):
                continue
            if item["width"] < 120 or item["height"] < 100 or item["desktop"] < 1:
                continue
            valid.append(dict(item))

        counts: dict[tuple[str, str, str], int] = {}
        for item in valid:
            key = (item["app"], item["class"], str(item.get("role", "")))
            counts[key] = counts.get(key, 0) + 1
        duplicate_groups = [list(key) + [str(count)] for key, count in counts.items() if count > 1]

        result: list[dict] = []
        skipped: list[list[str]] = []
        seen: set[tuple[str, str, str]] = set()
        ordinals: dict[tuple[str, str, str], int] = {}
        class_ordinals: dict[tuple[str, str], int] = {}
        for item in valid:
            key = (item["app"], item["class"], str(item.get("role", "")))
            class_key = (item["class"], str(item.get("role", "")))
            if counts[key] > 1 and not include_duplicate_windows:
                if key in seen:
                    if list(key) not in skipped:
                        skipped.append(list(key))
                    continue
                seen.add(key)
            item["instance_index"] = ordinals.get(key, 0)
            ordinals[key] = item["instance_index"] + 1
            item["class_instance_index"] = class_ordinals.get(class_key, 0)
            class_ordinals[class_key] = item["class_instance_index"] + 1
            result.append(item)
        return result, duplicate_groups, skipped

    def capture(self, include_duplicate_windows: bool = True, launch_missing_apps: bool = False) -> dict:
        token = uuid.uuid4().hex
        marker = "PARS_WINDOW_LAYOUT:" + token + ":"
        payload = self._run_kwin_script(self._probe_script(token), marker)
        try:
            decoded = json.loads(payload)
        except ValueError as error:
            raise WindowLayoutError("KWin returned invalid window data.") from error
        if not isinstance(decoded, dict) or not isinstance(decoded.get("windows"), list):
            raise WindowLayoutError("KWin returned an unexpected window list.")
        windows = decoded["windows"]
        desktop_count = int(decoded.get("desktopCount", 0) or 0)
        screens = decoded.get("screens", []) if isinstance(decoded.get("screens", []), list) else []
        normalised, duplicate_groups, skipped_duplicates = self._normalise_captured_windows(
            windows, include_duplicate_windows=include_duplicate_windows
        )
        if not normalised:
            raise WindowLayoutError("No eligible normal application windows were found to save.")
        return {
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "session_type": os.environ.get("XDG_SESSION_TYPE", ""),
            "desktop_count": desktop_count or max(int(w["desktop"]) for w in normalised),
            "screens": screens,
            "windows": normalised,
            "duplicate_window_groups": duplicate_groups,
            "skipped_duplicate_classes": skipped_duplicates,
            "include_duplicate_windows": bool(include_duplicate_windows),
            "launch_missing_apps": bool(launch_missing_apps),
            "excluded_apps": sorted(EXCLUDED_APPS),
        }

    def _probe_current_windows(self) -> list[dict]:
        """Read the current KWin window inventory without requiring any windows."""
        token = uuid.uuid4().hex
        marker = "PARS_WINDOW_LAYOUT:" + token + ":"
        payload = self._run_kwin_script(self._probe_script(token), marker, timeout=12)
        try:
            decoded = json.loads(payload)
        except ValueError as error:
            raise WindowLayoutError("KWin returned invalid window data during session restoration.") from error
        if not isinstance(decoded, dict) or not isinstance(decoded.get("windows"), list):
            raise WindowLayoutError("KWin returned an unexpected window inventory during session restoration.")
        return decoded["windows"]

    @staticmethod
    def _window_group_key(window: dict) -> tuple[str, str, str]:
        desktop_file = str(window.get("desktopFile") or window.get("desktop_file") or "")
        app = desktop_file or str(window.get("app", "")) or str(window.get("resourceName", ""))
        return (app, str(window.get("class", "")), str(window.get("role", "")))

    @staticmethod
    def _window_identity_matches(target: dict, candidate: dict) -> bool:
        """Compare KWin identities while tolerating a missing desktop-file ID."""
        if str(target.get("class", "")) != str(candidate.get("class", "")):
            return False
        if str(target.get("role", "")) != str(candidate.get("role", "")):
            return False
        target_desktop = str(target.get("desktopFile") or target.get("desktop_file") or "")
        candidate_desktop = str(candidate.get("desktopFile") or candidate.get("desktop_file") or "")
        if target_desktop and candidate_desktop and target_desktop != candidate_desktop:
            return False
        target_resource = str(target.get("resourceName", ""))
        candidate_resource = str(candidate.get("resourceName", ""))
        if target_resource and candidate_resource and target_resource != candidate_resource:
            return False
        return True

    def _desktop_entry_command(self, desktop_id: str) -> tuple[list[str], str | None]:
        """Resolve a desktop-file ID to an argv list without invoking a shell."""
        desktop_id = desktop_id.removesuffix(".desktop")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", desktop_id):
            raise WindowLayoutError("The saved desktop-entry ID is not safe to resolve.")
        data_home = Path(os.environ.get("XDG_DATA_HOME", self.home / ".local/share"))
        data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
        roots = [data_home, *(Path(item) for item in data_dirs.split(":") if item)]
        desktop_path = next((root / "applications" / f"{desktop_id}.desktop"
                             for root in roots
                             if (root / "applications" / f"{desktop_id}.desktop").is_file()
                             and not (root / "applications" / f"{desktop_id}.desktop").is_symlink()), None)
        if desktop_path is None:
            raise WindowLayoutError("No matching .desktop entry was found in the XDG application directories.")
        _check_path(desktop_path)
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read(desktop_path, encoding="utf-8")
        except (OSError, UnicodeError, configparser.Error) as error:
            raise WindowLayoutError(f"Cannot read desktop entry: {error}") from error
        if not parser.has_section("Desktop Entry"):
            raise WindowLayoutError("The desktop entry has no [Desktop Entry] section.")
        section = parser["Desktop Entry"]
        if section.get("Type", "Application") != "Application" or section.getboolean("Hidden", fallback=False):
            raise WindowLayoutError("The desktop entry is not a launchable application.")
        if section.getboolean("Terminal", fallback=False):
            raise WindowLayoutError("Terminal-only applications are not auto-launched by window restoration.")
        try_exec = section.get("TryExec", "").strip()
        if try_exec and not (Path(try_exec).is_absolute() and Path(try_exec).exists()) and not shutil.which(try_exec):
            raise WindowLayoutError("The desktop entry's TryExec program is unavailable.")
        exec_line = section.get("Exec", "").strip()
        if not exec_line:
            raise WindowLayoutError("The desktop entry has no Exec command and no D-Bus launcher is available.")
        try:
            tokens = shlex.split(exec_line, posix=True)
        except ValueError as error:
            raise WindowLayoutError(f"Invalid desktop Exec syntax: {error}") from error
        argv: list[str] = []
        name = section.get("Name", desktop_id)
        icon = section.get("Icon", "")
        for token in tokens:
            if token == "%i":
                if icon:
                    argv.extend(["--icon", icon])
                continue
            token = token.replace("%%", "\0")
            for field in ("%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%v", "%m"):
                token = token.replace(field, "")
            token = token.replace("%c", name).replace("%k", str(desktop_path)).replace("\0", "%")
            if re.search(r"%[A-Za-z]", token):
                raise WindowLayoutError("The desktop Exec command contains an unsupported field code.")
            if token:
                argv.append(token)
        if not argv:
            raise WindowLayoutError("The desktop Exec command is empty after field-code expansion.")
        executable = argv[0]
        if not (Path(executable).is_absolute() and Path(executable).exists()) and not shutil.which(executable):
            raise WindowLayoutError("The desktop entry's executable is unavailable.")
        working_directory = section.get("Path", "").strip() or None
        if working_directory and (not Path(working_directory).is_dir() or Path(working_directory).is_symlink()):
            working_directory = None
        return argv, working_directory

    def _launch_missing_applications(self, snapshot: dict) -> dict:
        """Launch each wholly absent app once; never spawn duplicate app windows."""
        targets = snapshot.get("windows", [])
        target_groups: dict[tuple[str, str, str], list[dict]] = {}
        for window in targets:
            target_groups.setdefault(self._window_group_key(window), []).append(window)

        try:
            current_raw = self._probe_current_windows()
        except WindowLayoutError as error:
            return {"launched": [], "already_present": [], "partial": [],
                    "unavailable": [], "probe_error": str(error)}
        current, _, _ = self._normalise_captured_windows(current_raw, include_duplicate_windows=True)

        launcher = shutil.which("gtk-launch")
        launcher_kind = "gtk-launch" if launcher else "desktop-exec"
        launched: list[dict] = []
        already_present: list[dict] = []
        partial: list[dict] = []
        unavailable: list[dict] = []
        launch_deadline = time.monotonic() + 30.0

        for key, group in target_groups.items():
            if time.monotonic() >= launch_deadline:
                unavailable.append({"app": key[0], "reason": "The shared application-launch time budget was reached."})
                continue
            matching = [candidate for candidate in current
                        if any(self._window_identity_matches(target, candidate) for target in group)]
            if matching:
                record = {"app": key[0], "windows_seen": len(matching), "windows_expected": len(group)}
                already_present.append(record)
                if len(matching) < len(group):
                    partial.append({**record,
                                    "reason": "At least one window is already open; Pars Motion will not launch the same app again. The app's own session restore must reopen its remaining windows."})
                continue

            if "desktopFile" in group[0] or "desktop_file" in group[0]:
                desktop_id = str(group[0].get("desktopFile") or group[0].get("desktop_file") or "")
            else:
                desktop_id = str(group[0].get("app") or "")
            if not desktop_id or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:\.desktop)?", desktop_id):
                unavailable.append({"app": key[0], "reason": "No safe desktop-entry ID was reported by KWin."})
                continue
            desktop_id = desktop_id.removesuffix(".desktop")
            try:
                if launcher_kind == "gtk-launch":
                    command, working_directory = [launcher, desktop_id], None
                else:
                    command, working_directory = self._desktop_entry_command(desktop_id)
            except WindowLayoutError as error:
                unavailable.append({"app": key[0], "reason": str(error)})
                continue

            try:
                subprocess.Popen(command, cwd=working_directory, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True, close_fds=True)
            except OSError as error:
                unavailable.append({"app": key[0], "reason": f"Could not launch desktop entry: {error}"})
                continue

            deadline = min(time.monotonic() + 8.0, launch_deadline)
            refreshed = current
            while time.monotonic() < deadline:
                time.sleep(0.5)
                try:
                    refreshed_raw = self._probe_current_windows()
                    refreshed, _, _ = self._normalise_captured_windows(
                        refreshed_raw, include_duplicate_windows=True
                    )
                except WindowLayoutError:
                    continue
                matching = [candidate for candidate in refreshed
                            if any(self._window_identity_matches(target, candidate) for target in group)]
                if matching:
                    break
            current = refreshed
            if not matching:
                unavailable.append({"app": key[0],
                                    "reason": "The desktop launcher did not produce a KWin window; the app may require its own session-restore setting."})
                continue
            record = {"app": key[0], "desktop_id": desktop_id, "windows_seen": len(matching),
                      "windows_expected": len(group)}
            launched.append(record)
            if len(matching) < len(group):
                partial.append({**record,
                                "reason": "The app was launched once. Its own session restore must reopen any additional saved windows."})

        return {"launched": launched, "already_present": already_present,
                "partial": partial, "unavailable": unavailable}

    def _read_autostart(self) -> bytes | None:
        _check_path(self.autostart_file)
        if not self.autostart_file.exists():
            return None
        if not self.autostart_file.is_file():
            raise WindowLayoutError(f"Autostart path is not a regular file: {self.autostart_file}")
        return self.autostart_file.read_bytes()

    def _autostart_data(self) -> bytes:
        module_root = Path(__file__).resolve().parent.parent
        system_root = Path("/usr/lib/pars-motion")
        user_root = (self.home / ".local/share/pars-motion/app").resolve()

        if module_root == system_root:
            candidate = Path("/usr/bin/pars-motion")
            executable = str(candidate) if candidate.is_file() and os.access(candidate, os.X_OK) else None
        elif module_root == user_root:
            candidate = self.home / ".local/bin/pars-motion"
            executable = str(candidate) if candidate.is_file() and os.access(candidate, os.X_OK) else shutil.which("pars-motion")
        else:
            executable = shutil.which("pars-motion")

        if not executable:
            raise WindowLayoutError("Pars Motion launcher was not found; cannot enable automatic session restoration.")

        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Pars Motion Window Layout Restore\n"
            "Comment=Restore saved window positions once after KDE restores the previous session\n"
            f"Exec={_desktop_quote(executable)} window-layout restore-session --yes\n"
            "OnlyShowIn=KDE;\n"
            "NoDisplay=true\n"
            "X-KDE-autostart-phase=2\n"
        )
        return content.encode("utf-8")

    @staticmethod
    def _valid_autostart(data: bytes) -> bool:
        try:
            config = configparser.ConfigParser(interpolation=None, strict=True)
            config.read_string(data.decode("utf-8"))
            entry = config["Desktop Entry"]
            return (data.startswith(b"[Desktop Entry]\n") and
                    entry.get("Type") == "Application" and
                    entry.get("Name") == "Pars Motion Window Layout Restore" and
                    entry.get("Exec", "").endswith(" window-layout restore-session --yes") and
                    entry.get("X-KDE-autostart-phase") == "2" and
                    entry.get("OnlyShowIn") == "KDE;")
        except (UnicodeError, configparser.Error, KeyError):
            return False

    def repair_autostart(self) -> dict:
        """Repair our historical escaped-newline desktop entry without recapture."""
        state = self._load_state()
        if self._state_mode(state) != "session":
            raise WindowLayoutError("No managed session layout to repair.")
        old = self._read_autostart()
        if old is None:
            raise WindowLayoutError("Autostart file is missing or disabled; not recreated implicitly.")
        expected = state["autostart_sha256"]
        old_hash = hashlib.sha256(old).hexdigest()
        if old_hash == expected and self._valid_autostart(old):
            return {"repaired": False, "valid": True, "window_count": len(state["snapshot"].get("windows", []))}
        corrected = old.replace(b"\\n", b"\n")
        # Accept only an exact previous generator output with the recorded digest.
        if old_hash != expected or corrected == old or not self._valid_autostart(corrected) or corrected != self._autostart_data():
            raise WindowLayoutError("Autostart differs from the owned legacy entry; no files were changed.")
        old_state = self.state_file.read_bytes()
        backup = self.state_file.parent / ("layout-autostart-backup-" + uuid.uuid4().hex)
        backup.mkdir(mode=0o700)
        _atomic_write(backup / "autostart.desktop", old)
        _atomic_write(backup / "window-layout.json", old_state)
        new_state = dict(state, autostart_sha256=hashlib.sha256(corrected).hexdigest())
        try:
            _atomic_write(self.autostart_file, corrected)
            _atomic_write(self.state_file, json.dumps(new_state, ensure_ascii=False, indent=2).encode("utf-8"))
        except BaseException:
            _atomic_write(self.autostart_file, old)
            _atomic_write(self.state_file, old_state)
            raise
        return {"repaired": True, "valid": True, "backup": str(backup),
                "window_count": len(state["snapshot"].get("windows", [])), "snapshot_preserved": True}

    def _legacy_rules_cleaned(self, current: str, state: dict | None) -> tuple[str | None, bool]:
        """Remove only v0.1.114-managed Remember rules, preserving user edits."""
        sections = _sections(current)
        managed = set(state.get("rule_ids", [])) if state and self._state_mode(state) == "rules" else set()
        for name, values in sections.items():
            if values.get("description", "").startswith(RULE_PREFIX):
                managed.add(name)
        if not managed:
            return (current if current.strip() else None), False
        if state and self._state_mode(state) == "rules":
            expected = state.get("applied_sha256")
            original = base64.b64decode(state["original_config_b64"]) if state.get("original_config_b64") is not None else None
            if expected and hashlib.sha256(current.encode("utf-8")).hexdigest() == expected:
                if state.get("original_existed") and original is not None:
                    return original.decode("utf-8"), False
                return None, False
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
        return (updated if updated.strip() else None), True

    def _reconfigure_kwin(self) -> None:
        qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
        if not qdbus:
            raise WindowLayoutError("qdbus6 is required to reload KWin configuration.")
        self.runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)

    def _write_optional(self, path: Path, data: bytes | None, mode: int = 0o600) -> None:
        if data is None:
            _check_path(path)
            path.unlink(missing_ok=True)
        else:
            _atomic_write(path, data, mode)

    def save(self, mode: str = "session", include_duplicate_windows: bool = True,
             launch_missing_apps: bool = False) -> dict:
        """Save either a one-shot session layout or persistent per-app Remember rules.

        Session mode is the default: restore once after KDE reopens the previous
        session. KDE and each application own application/content restoration.
        The legacy launch_missing_apps flag is accepted but disabled for safety.
        Rules mode is opt-in: matching applications use saved geometry whenever
        a matching window is created.
        """
        if mode not in ("session", "rules"):
            raise WindowLayoutError("Unknown window-layout mode. Choose 'session' or 'rules'.")
        snapshot = self.capture(include_duplicate_windows=include_duplicate_windows,
                                launch_missing_apps=False)
        if mode == "rules" and snapshot.get("duplicate_window_groups") and include_duplicate_windows:
            raise WindowLayoutError(
                "Persistent KWin rules cannot safely distinguish multiple windows of the same application. "
                "Use session mode for separate browser windows, or disable duplicate-window capture."
            )
        return self._save_session(snapshot) if mode == "session" else self._save_rules(snapshot)

    def _save_session(self, snapshot: dict) -> dict:
        current, existed, mode = self._read_rules()
        state = self._load_state()
        cleaned_rules, external_edits = self._legacy_rules_cleaned(current, state)
        if state and self._state_mode(state) == "rules" and not external_edits:
            mode = int(state.get("original_mode", mode))
        old_rules = self.rules_file.read_bytes() if existed else None
        old_state = self.state_file.read_bytes() if self.state_file.exists() else None
        old_autostart = self._read_autostart()
        autostart_data = self._autostart_data()
        old_mode = self._state_mode(state)
        if old_autostart is not None and old_autostart != autostart_data:
            owned = bool(state and old_mode == "session" and
                         state.get("autostart_sha256") == hashlib.sha256(old_autostart).hexdigest())
            if not owned:
                raise WindowLayoutError("An existing autostart entry has different contents; it was not overwritten.")
        new_state = {
            "schema": SCHEMA,
            "mode": "session",
            "snapshot": snapshot,
            "autostart_sha256": hashlib.sha256(autostart_data).hexdigest(),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "restore_mode": "once-after-ksmserver-session-restore",
            "persistent_kwin_rules": False,
        }
        cleaned_bytes = cleaned_rules.encode("utf-8") if cleaned_rules is not None else None
        rules_changed = cleaned_bytes != old_rules
        try:
            if rules_changed:
                self._write_optional(self.rules_file, cleaned_bytes, mode)
                self._reconfigure_kwin()
            _atomic_write(self.autostart_file, autostart_data, 0o600)
            _atomic_write(self.state_file, json.dumps(new_state, ensure_ascii=False, indent=2).encode("utf-8"), 0o600)
        except BaseException:
            self._write_optional(self.autostart_file, old_autostart, 0o600)
            self._write_optional(self.state_file, old_state, 0o600)
            self._write_optional(self.rules_file, old_rules, mode)
            if rules_changed:
                try:
                    self._reconfigure_kwin()
                except WindowLayoutError:
                    pass
            raise
        return {
            "saved": True, "mode": "session", "window_count": len(snapshot["windows"]),
            "windows": snapshot["windows"], "duplicate_window_groups": snapshot.get("duplicate_window_groups", []),
            "skipped_duplicate_classes": snapshot["skipped_duplicate_classes"],
            "excluded_apps": snapshot["excluded_apps"],
            "launch_missing_apps": bool(snapshot.get("launch_missing_apps", False)),
            "automatic_restore": str(self.autostart_file),
            "restore_phase": 2, "persistent_kwin_rules": False,
            "legacy_rules_removed": bool(rules_changed), "external_kwin_edits_preserved": external_edits,
        }

    def _save_rules(self, snapshot: dict) -> dict:
        current, existed, file_mode = self._read_rules()
        state = self._load_state()
        old_mode = self._state_mode(state)
        cleaned_rules, external_edits = self._legacy_rules_cleaned(current, state)
        base_text = cleaned_rules or ""
        base_bytes = base_text.encode("utf-8") if cleaned_rules is not None else None
        base_existed = base_bytes is not None
        base_mode = file_mode
        if state and old_mode == "rules" and not external_edits:
            base_existed = bool(state.get("original_existed"))
            base_b64 = state.get("original_config_b64")
            base_bytes = base64.b64decode(base_b64) if base_b64 is not None else None
            base_mode = int(state.get("original_mode", file_mode))
            base_text = base_bytes.decode("utf-8") if base_bytes is not None else ""
        updated, rule_ids = self._compose_rules(base_text, snapshot["windows"])
        updated_bytes = updated.encode("utf-8")
        old_rules = self.rules_file.read_bytes() if existed else None
        old_state = self.state_file.read_bytes() if self.state_file.exists() else None
        old_autostart = self._read_autostart()
        remove_autostart = False
        if old_mode == "session" and old_autostart is not None:
            expected = state.get("autostart_sha256") if state else None
            if expected and hashlib.sha256(old_autostart).hexdigest() == expected:
                remove_autostart = True
            else:
                raise WindowLayoutError("The session-restore autostart entry was changed externally; it was not removed.")
        new_state = {
            "schema": SCHEMA, "mode": "rules", "snapshot": snapshot,
            "rule_ids": rule_ids, "original_existed": base_existed,
            "original_config_b64": base64.b64encode(base_bytes).decode("ascii") if base_bytes is not None else None,
            "original_mode": base_mode, "applied_sha256": hashlib.sha256(updated_bytes).hexdigest(),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "restore_mode": "persistent-kwin-remember-rules", "persistent_kwin_rules": True,
        }
        qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
        if not qdbus:
            raise WindowLayoutError("qdbus6 is required to reload KWin window rules.")
        try:
            _atomic_write(self.rules_file, updated_bytes, file_mode if existed else 0o600)
            self.runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)
            if remove_autostart:
                self.autostart_file.unlink(missing_ok=True)
            _atomic_write(self.state_file, json.dumps(new_state, ensure_ascii=False, indent=2).encode("utf-8"), 0o600)
        except BaseException:
            self._write_optional(self.rules_file, old_rules, file_mode)
            self._write_optional(self.autostart_file, old_autostart, 0o600)
            self._write_optional(self.state_file, old_state, 0o600)
            try:
                self.runner([qdbus, "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)
            except WindowLayoutError:
                pass
            raise
        return {
            "saved": True, "mode": "rules", "window_count": len(snapshot["windows"]),
            "windows": snapshot["windows"], "duplicate_window_groups": snapshot.get("duplicate_window_groups", []), "rules": rule_ids,
            "persistent_kwin_rules": True, "external_kwin_edits_preserved": external_edits,
            "note": "Matching applications use these Remember rules whenever a matching window is created. No session autostart is installed.",
        }

    def _apply_once(self, snapshot: dict) -> dict:
        token = uuid.uuid4().hex
        marker = "PARS_WINDOW_LAYOUT_APPLY:" + token + ":"
        if snapshot.get("_login_restore"):
            payload = self._run_kwin_script(self._apply_script(snapshot, token), marker, observe_ms=LATE_WINDOW_BUDGET_MS)
        else:
            payload = self._run_kwin_script(self._apply_script(snapshot, token), marker)
        try:
            result = json.loads(payload)
        except ValueError as error:
            raise WindowLayoutError("KWin returned invalid apply results.") from error
        if not isinstance(result, dict) or not isinstance(result.get("applied"), list) or not isinstance(result.get("missing"), list):
            raise WindowLayoutError("KWin returned an unexpected apply result.")
        return result

    def apply(self) -> dict:
        state = self._load_state()
        if state is None:
            raise WindowLayoutError("No saved window layout exists. Run 'window-layout save' first.")
        return self._apply_once(state["snapshot"])

    def restore_session(self) -> dict:
        """One login, bounded event observation; KDE alone owns app launching."""
        state = self._load_state()
        if state is None:
            return {"restored": False, "reason": "No saved window layout exists."}
        if self._state_mode(state) != "session":
            return {"restored": False, "reason": "The selected layout mode uses persistent KWin rules, not session restoration."}
        windows = state["snapshot"].get("windows", [])
        if not windows:
            return {"restored": False, "reason": "Saved layout contains no windows."}
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
        _check_path(runtime)
        marker = runtime / "pars-motion-window-layout-restored"
        lock = runtime / "pars-motion-window-layout.lock"
        session_id = os.environ.get("XDG_SESSION_ID", "")
        if not session_id:
            qdbus = shutil.which("qdbus6") or shutil.which("qdbus")
            if not qdbus:
                raise WindowLayoutError("Cannot identify the KWin session.")
            session_id = self.runner([qdbus, "org.freedesktop.DBus", "/org/freedesktop/DBus",
                                      "org.freedesktop.DBus.GetNameOwner", "org.kde.KWin"], timeout=3).stdout.strip()
            if not session_id.startswith(":"):
                raise WindowLayoutError("Cannot identify the KWin session.")
        _check_path(lock)
        _check_path(marker)
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return {"restored": False, "already_running": True}
            if marker.is_file() and marker.read_text(encoding="utf-8").strip() == session_id:
                return {"restored": False, "already_restored_this_login": True}
            # Claim before mutation: even a partial/failed restore cannot start a second automatic observer.
            _atomic_write(marker, (session_id + "\n").encode("utf-8"), 0o600)
            result = self._apply_once({**state["snapshot"], "_login_restore": True})
            return {"restored": bool(result["applied"]), "partial": bool(result["missing"] or result.get("unverified_geometry")),
                    "once_per_login": True, "attempts": 1, "late_window_budget_ms": LATE_WINDOW_BUDGET_MS,
                    "restore_strategy": RESTORE_STRATEGY,
                    "application_launch": {"launched": [], "unavailable": [], "managed_by": "KDE"}, **result}
        finally:
            os.close(fd)

    def status(self) -> dict:
        state = self._load_state()
        current, existed, _ = self._read_rules()
        sections = _sections(current)
        legacy_rules = [name for name, values in sections.items()
                        if values.get("description", "").startswith(RULE_PREFIX)]
        if state is None:
            return {"managed": False, "snapshot_exists": False, "rules_file_exists": existed,
                    "available_modes": ["session", "rules"], "default_mode": "session"}
        mode = self._state_mode(state)
        common = {
            "managed": True, "mode": mode,
            "captured_at": state["snapshot"].get("captured_at"),
            "window_count": len(state["snapshot"].get("windows", [])),
            "windows": state["snapshot"].get("windows", []),
            "saved_screens": state["snapshot"].get("screens", []),
            "duplicate_window_groups": state["snapshot"].get("duplicate_window_groups", []),
            "include_duplicate_windows": bool(state["snapshot"].get("include_duplicate_windows", True)),
            "launch_missing_apps": False,
            "launch_missing_apps_saved_preference": bool(state["snapshot"].get("launch_missing_apps", False)),
            "application_launch_managed_by": "KDE",
            "available_modes": ["session", "rules"], "default_mode": "session",
        }
        if mode == "rules":
            ids = state.get("rule_ids", [])
            present = [rule_id for rule_id in ids if rule_id in sections]
            return {**common, "persistent_kwin_rules": True,
                    "rules_present": len(present), "rules_expected": len(ids),
                    "matches": len(present) == len(ids), "rules_file": str(self.rules_file),
                    "automatic_restore_enabled": False, "unexpected_legacy_rules": legacy_rules}
        autostart_data = self._read_autostart()
        expected = state.get("autostart_sha256")
        autostart_ok = (autostart_data is not None and isinstance(expected, str)
                        and hashlib.sha256(autostart_data).hexdigest() == expected
                        and self._valid_autostart(autostart_data))
        return {**common, "persistent_kwin_rules": False,
                "automatic_restore_enabled": autostart_ok, "restore_phase": 2,
                "autostart_format_valid": bool(autostart_data is not None and self._valid_autostart(autostart_data)),
                "restore_strategy": RESTORE_STRATEGY, "late_window_budget_ms": LATE_WINDOW_BUDGET_MS,
                "duplicate_settle_check_ms": DUPLICATE_SETTLE_CHECK_MS,
                "unexpected_legacy_rules": legacy_rules,
                "autostart_file": str(self.autostart_file)}

    def restore(self) -> dict:
        """Disable the selected mode and remove only Pars Motion-owned state."""
        state = self._load_state()
        if state is None:
            return {"restored": False, "reason": "No Pars Motion window-layout state exists."}
        mode_name = self._state_mode(state)
        current, existed, file_mode = self._read_rules()
        old_rules = self.rules_file.read_bytes() if existed else None
        old_autostart = self._read_autostart()
        old_state = self.state_file.read_bytes() if self.state_file.exists() else None
        cleaned_rules, external_edits = self._legacy_rules_cleaned(current, state)
        if state and mode_name == "rules" and not external_edits:
            file_mode = int(state.get("original_mode", file_mode))
        cleaned_bytes = cleaned_rules.encode("utf-8") if cleaned_rules is not None else None
        rules_changed = old_rules != cleaned_bytes
        remove_autostart = False
        if mode_name == "session" and old_autostart is not None:
            expected = state.get("autostart_sha256")
            if expected and hashlib.sha256(old_autostart).hexdigest() == expected:
                remove_autostart = True
            else:
                external_edits = True
        try:
            if rules_changed:
                self._write_optional(self.rules_file, cleaned_bytes, file_mode)
                self._reconfigure_kwin()
            if remove_autostart:
                self.autostart_file.unlink(missing_ok=True)
            self.state_file.unlink(missing_ok=True)
        except BaseException:
            self._write_optional(self.rules_file, old_rules, file_mode)
            self._write_optional(self.autostart_file, old_autostart, 0o600)
            self._write_optional(self.state_file, old_state, 0o600)
            if rules_changed:
                try:
                    self._reconfigure_kwin()
                except WindowLayoutError:
                    pass
            raise
        return {"restored": True, "previous_mode": mode_name,
                "automatic_restore_removed": remove_autostart,
                "persistent_rules_removed": rules_changed,
                "external_changes_preserved": external_edits}
