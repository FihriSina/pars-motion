"""Reversible user-scoped lock-screen wallpaper synchronization for Pars SDDM themes."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

from .sddm import BUNDLE, THEMES

SCHEMA = 1
PLUGIN_SECTION = "Greeter"
IMAGE_SECTION = "Greeter][Wallpaper][org.kde.image][General"
MANAGED_KEYS = {
    "plugin": (PLUGIN_SECTION, "WallpaperPlugin"),
    "image": (IMAGE_SECTION, "Image"),
    "preview": (IMAGE_SECTION, "PreviewImage"),
}


class LockScreenError(RuntimeError):
    """A safe lock-screen wallpaper operation could not be completed."""


def _check_no_symlink(path: Path) -> None:
    current = path
    while True:
        if current.is_symlink():
            raise LockScreenError(f"Refusing symlinked path: {current}")
        if current.parent == current:
            break
        current = current.parent


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    _check_no_symlink(path.parent)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise LockScreenError(f"Unsafe file path: {path}")
    if path.exists():
        mode = stat.S_IMODE(path.stat().st_mode)
    fd, temporary = tempfile.mkstemp(prefix=".pars-motion-", dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def _section_name(line: str) -> str | None:
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        return stripped[1:-1]
    return None


def _section_names(text: str) -> list[str]:
    return [name for name in (_section_name(line) for line in text.splitlines()) if name is not None]


def _remove_new_empty_sections(text: str, sections_before: set[str]) -> str:
    lines = text.splitlines()
    output = []
    index = 0
    while index < len(lines):
        section = _section_name(lines[index])
        if section is None:
            output.append(lines[index])
            index += 1
            continue
        end = index + 1
        while end < len(lines) and _section_name(lines[end]) is None:
            end += 1
        body = lines[index + 1:end]
        has_content = any(line.strip() and not line.lstrip().startswith(("#", ";")) for line in body)
        if section in sections_before or has_content or any(line.lstrip().startswith(("#", ";")) for line in body):
            output.extend(lines[index:end])
        index = end
    while output and not output[0].strip():
        output.pop(0)
    while output and not output[-1].strip():
        output.pop()
    return "\n".join(output) + ("\n" if output else "")


def _read_value(text: str, section: str, key: str) -> dict:
    current = None
    result = {"present": False, "value": None}
    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=(.*)$")
    for line in text.splitlines():
        candidate = _section_name(line)
        if candidate is not None:
            current = candidate
            continue
        if current == section:
            match = pattern.match(line)
            if match:
                result = {"present": True, "value": match.group(1).strip()}
    return result


def _write_value(text: str, section: str, key: str, value: str | None) -> str:
    """Set or remove one KConfig key while retaining unrelated lines and groups."""
    lines = text.splitlines()
    if text.endswith("\n"):
        trailing_newline = True
    else:
        trailing_newline = False
    section_start = None
    section_end = len(lines)
    current = None
    for index, line in enumerate(lines):
        candidate = _section_name(line)
        if candidate is not None:
            if current == section and section_start is not None:
                section_end = index
                break
            current = candidate
            if candidate == section:
                section_start = index
    if section_start is None:
        if value is None:
            return text
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([f"[{section}]", f"{key}={value}"])
        return "\n".join(lines) + "\n"

    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
    kept = []
    insertion = None
    for line in lines[section_start + 1:section_end]:
        if pattern.match(line):
            insertion = len(kept)
        else:
            kept.append(line)
    if value is not None:
        line = f"{key}={value}"
        if insertion is None:
            kept.append(line)
        else:
            kept.insert(insertion, line)
    lines = lines[:section_start + 1] + kept + lines[section_end:]
    result = "\n".join(lines)
    if trailing_newline or result:
        result += "\n"
    return result


class LockScreenWallpaperManager:
    """Sync only the KDE lock-screen wallpaper; never alter authentication or lock timing."""

    def __init__(self, home: Path | None = None, config_dir: Path | None = None,
                 data_home: Path | None = None, state_home: Path | None = None,
                 bundle: Path | None = None):
        self.home = Path(home or Path.home())
        self.config_dir = Path(config_dir or os.environ.get("XDG_CONFIG_HOME", self.home / ".config"))
        self.data_home = Path(data_home or os.environ.get("XDG_DATA_HOME", self.home / ".local/share"))
        self.state_home = Path(state_home or os.environ.get("XDG_STATE_HOME", self.home / ".local/state"))
        self.bundle = Path(bundle or BUNDLE)
        self.config = self.config_dir / "kscreenlockerrc"
        self.wallpaper_dir = self.data_home / "pars-motion" / "lockscreen"
        self.state_file = self.state_home / "pars-motion" / "lockscreen-wallpaper.json"

    def _read_config(self) -> tuple[str, bool, int]:
        _check_no_symlink(self.config)
        if not self.config.exists():
            return "", False, 0o600
        if not self.config.is_file():
            raise LockScreenError(f"Not a regular configuration file: {self.config}")
        try:
            data = self.config.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise LockScreenError(f"Cannot read {self.config}: {error}") from error
        return data, True, stat.S_IMODE(self.config.stat().st_mode)

    def _load_state(self) -> dict | None:
        _check_no_symlink(self.state_file)
        if not self.state_file.exists():
            return None
        if not self.state_file.is_file():
            raise LockScreenError(f"Unsafe state file: {self.state_file}")
        try:
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError) as error:
            raise LockScreenError(f"Lock-screen state is unreadable: {error}") from error
        if (not isinstance(state, dict) or state.get("schema") != SCHEMA
                or not isinstance(state.get("backup"), dict)
                or not isinstance(state.get("applied"), dict)
                or not isinstance(state.get("sections_before"), list)
                or set(state["backup"]) != set(MANAGED_KEYS)
                or set(state["applied"]) != set(MANAGED_KEYS)):
            raise LockScreenError("Unknown lock-screen state; no settings were changed.")
        return state

    @staticmethod
    def _values(text: str) -> dict:
        return {
            name: _read_value(text, section, key)
            for name, (section, key) in MANAGED_KEYS.items()
        }

    @staticmethod
    def _apply_values(text: str, values: dict) -> str:
        for name, (section, key) in MANAGED_KEYS.items():
            item = values[name]
            value = item["value"] if item["present"] else None
            if value is not None:
                value = value.replace("\n", "")
            text = _write_value(text, section, key, value)
        return text

    def _source_wallpaper(self, slug: str) -> tuple[Path, str]:
        if slug not in THEMES:
            raise ValueError("Unknown Pars SDDM theme.")
        source = self.bundle / "themes" / slug / "assets" / "background.jpg"
        _check_no_symlink(source)
        if not source.is_file():
            raise LockScreenError(f"Theme wallpaper is missing: {source}")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        payload_path = self.bundle / "payload.json"
        _check_no_symlink(payload_path)
        try:
            payload = json.loads(payload_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError) as error:
            raise LockScreenError(f"SDDM wallpaper manifest is unavailable: {error}") from error
        expected = payload.get(f"themes/{slug}/assets/background.jpg")
        if not expected or digest != expected:
            raise LockScreenError(f"Theme wallpaper failed integrity verification: {slug}")
        return source, digest

    def sync(self, slug: str) -> dict:
        source, digest = self._source_wallpaper(slug)
        config_text, config_existed, config_mode = self._read_config()
        state = self._load_state()
        current = self._values(config_text)

        _check_no_symlink(self.wallpaper_dir)
        target = self.wallpaper_dir / f"{slug}-{digest[:16]}.jpg"
        if target.exists() or target.is_symlink():
            if target.is_symlink() or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise LockScreenError(f"Existing managed wallpaper differs: {target}")
        else:
            _atomic_write(target, source.read_bytes(), 0o644)
        if state is None:
            backup = current
        else:
            backup = dict(state["backup"])
            # If the user changed one of these keys outside Pars Motion, preserve
            # that newer value as the restoration target before applying a theme.
            for name in MANAGED_KEYS:
                if current[name] != state["applied"][name]:
                    backup[name] = current[name]

        applied = {
            "plugin": {"present": True, "value": "org.kde.image"},
            "image": {"present": True, "value": str(target).replace("\\", "\\\\").replace(";", "\\;")},
            "preview": {"present": True, "value": str(target).replace("\\", "\\\\").replace(";", "\\;")},
        }
        updated = self._apply_values(config_text, applied)
        new_state = {
            "schema": SCHEMA,
            "theme": slug,
            "image": str(target),
            "backup": backup,
            "applied": applied,
            "config_existed": config_existed if state is None else bool(state.get("config_existed", True)),
            "config_mode": config_mode if state is None else int(state.get("config_mode", config_mode)),
            "sections_before": _section_names(config_text) if state is None else list(state.get("sections_before", [])),
        }
        old_config = self.config.read_bytes() if self.config.exists() else None
        old_state = self.state_file.read_bytes() if self.state_file.exists() else None
        try:
            _atomic_write(self.config, updated.encode("utf-8"), config_mode)
            _atomic_write(self.state_file, (json.dumps(new_state, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), 0o600)
        except BaseException:
            if old_config is None:
                self.config.unlink(missing_ok=True)
            else:
                _atomic_write(self.config, old_config, config_mode)
            if old_state is None:
                self.state_file.unlink(missing_ok=True)
            else:
                _atomic_write(self.state_file, old_state, 0o600)
            raise
        return {"theme": slug, "image": str(target), "changed": updated != config_text}

    def restore(self) -> dict:
        state = self._load_state()
        if state is None:
            return {"restored": False, "message": "No Pars Motion lock-screen wallpaper is managed."}
        config_text, config_existed, config_mode = self._read_config()
        current = self._values(config_text)
        restore_values = {}
        skipped = []
        for name in MANAGED_KEYS:
            if current[name] == state["applied"][name]:
                restore_values[name] = state["backup"][name]
            else:
                restore_values[name] = current[name]
                skipped.append(name)
        updated = self._apply_values(config_text, restore_values)
        updated = _remove_new_empty_sections(updated, set(state.get("sections_before", [])))
        old_config = self.config.read_bytes() if self.config.exists() else None
        old_state = self.state_file.read_bytes()
        try:
            has_non_section_content = any(
                line.strip() and _section_name(line) is None
                for line in updated.splitlines()
            )
            if not state.get("config_existed", True) and not has_non_section_content:
                self.config.unlink(missing_ok=True)
            elif updated != config_text:
                _atomic_write(self.config, updated.encode("utf-8"), int(state.get("config_mode", config_mode)))
            self.state_file.unlink()
        except BaseException:
            if old_config is None:
                self.config.unlink(missing_ok=True)
            else:
                _atomic_write(self.config, old_config, config_mode)
            _atomic_write(self.state_file, old_state, 0o600)
            raise
        return {"restored": True, "skipped_external_changes": skipped}

    def status(self) -> dict:
        state = self._load_state()
        config_text, _, _ = self._read_config()
        values = self._values(config_text)
        if state is None:
            return {"managed": False, "wallpaper_plugin": values["plugin"]["value"] if values["plugin"]["present"] else None,
                    "image": values["image"]["value"] if values["image"]["present"] else None}
        return {"managed": True, "theme": state["theme"], "image": state["image"],
                "matches": all(values[name] == state["applied"][name] for name in MANAGED_KEYS)}
