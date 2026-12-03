"""User-scoped KDE/GTK appearance discovery and application.

No sudo is used and no desktop/panel layout is changed.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

STORE_ITEMS = {
    "icons": {"title": "Tela icon theme", "url": "https://store.kde.org/p/1279924/", "id": "1279924"},
    "cursor": {"title": "Material Cursors", "url": "https://store.kde.org/p/1346778/", "id": "1346778"},
    "decoration": {"title": "Selected window decoration (KDE Store #2132516)", "url": "https://store.kde.org/p/2132516/", "id": "2132516"},
    "plasma": {"title": "Ant-Dark Plasma Style (KDE Store #1464321)", "url": "https://store.kde.org/p/1464321/", "id": "1464321"},
    "darkly": {"title": "Darkly application style", "url": "https://github.com/Bali10050/Darkly", "id": "github-darkly"},
    "gtk": {"title": "Graphite GTK theme", "url": "https://github.com/vinceliuice/Graphite-gtk-theme", "id": "github-graphite-gtk"},
}

class ThemeError(RuntimeError):
    pass


def _run(args, *, timeout=30, check=True):
    try:
        result = subprocess.run([str(x) for x in args], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ThemeError(f"{args[0]}: {exc}") from exc
    if check and result.returncode:
        raise ThemeError((result.stderr or result.stdout or str(args[0])).strip())
    return result


def _read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def _name(path):
    path = Path(path)
    for filename in ("metadata.json", "metadata.desktop", "index.theme"):
        raw = _read_text(path / filename)
        if not raw:
            continue
        if filename == "metadata.json":
            try:
                data = json.loads(raw)
                plugin = data.get("KPlugin", {})
                return str(plugin.get("Name") or data.get("Name") or path.name)
            except (ValueError, AttributeError):
                pass
        else:
            m = re.search(r"(?m)^Name(?:\[[^]]+\])?\s*=\s*(.+)$", raw)
            if m:
                return m.group(1).strip()
    return path.name


def _dirs(roots):
    seen = set()
    for root in roots:
        try:
            for path in Path(root).iterdir():
                if not path.is_dir() or path.is_symlink():
                    continue
                resolved = str(path.resolve())
                if resolved not in seen:
                    seen.add(resolved)
                    yield path
        except OSError:
            continue


def _write_ini(path, group, key, value):
    path = Path(path)
    if path.is_symlink():
        raise ThemeError(f"Refusing to edit a symlinked GTK settings file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = _read_text(path).splitlines()
    header = f"[{group}]"
    start = next((i for i, line in enumerate(lines) if line.strip() == header), None)
    if start is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([header, f"{key}={value}"])
    else:
        end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
        idx = next((i for i in range(start + 1, end) if pattern.match(lines[i])), None)
        if idx is None:
            lines.insert(end, f"{key}={value}")
        else:
            lines[idx] = f"{key}={value}"
    tmp = path.with_name("." + path.name + ".pars-motion-tmp")
    tmp.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    os.replace(tmp, path)


class ThemeManager:
    def __init__(self, home=None, config_dir=None, data_home=None, state_dir=None):
        self.home = Path(home or Path.home())
        self.config = Path(config_dir or os.environ.get("XDG_CONFIG_HOME", self.home / ".config"))
        self.data = Path(data_home or os.environ.get("XDG_DATA_HOME", self.home / ".local/share"))
        self.state = Path(state_dir or os.environ.get("XDG_STATE_HOME", self.home / ".local/state")) / "pars-motion" / "appearance"

    def _config(self, filename, group, key, default=""):
        if not shutil.which("kreadconfig6"):
            return default
        r = _run(["kreadconfig6", "--file", filename, "--group", group, "--key", key, "--default", default], check=False, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else default

    def _write(self, filename, group, key, value):
        if not shutil.which("kwriteconfig6"):
            raise ThemeError("kwriteconfig6 was not found.")
        _run(["kwriteconfig6", "--file", filename, "--group", group, "--key", key, str(value)], timeout=8)

    def current(self):
        gtk = self._config("gtk-3.0/settings.ini", "Settings", "gtk-theme-name", "") or self._config("gtk-4.0/settings.ini", "Settings", "gtk-theme-name", "")
        decoration = self._config("kwinrc", "org.kde.kdecoration2", "theme", "")
        if decoration.startswith("__aurorae__svg__"):
            decoration = decoration.removeprefix("__aurorae__svg__")
        return {
            "icons": self._config("kdeglobals", "Icons", "Theme", "Breeze"),
            "cursor": self._config("kcminputrc", "Mouse", "cursorTheme", "Breeze"),
            "plasma": self._config("plasmarc", "Theme", "name", "breeze"),
            "decoration": decoration,
            "application": self._config("kdeglobals", "KDE", "widgetStyle", "Breeze"),
            "colorscheme": self._config("kdeglobals", "General", "ColorScheme", "BreezeDark"),
            "accent": self._config("pars-motionrc", "Appearance", "AccentColor", "auto"),
            "gtk": gtk,
        }

    def scan(self, qt_styles=()):
        icon_roots = [self.data / "icons", self.home / ".icons", Path("/usr/local/share/icons"), Path("/usr/share/icons")]
        plasma_roots = [self.data / "plasma/desktoptheme", Path("/usr/local/share/plasma/desktoptheme"), Path("/usr/share/plasma/desktoptheme")]
        decoration_roots = [self.data / "aurorae/themes", Path("/usr/local/share/aurorae/themes"), Path("/usr/share/aurorae/themes")]
        gtk_roots = [self.home / ".themes", self.data / "themes", Path("/usr/local/share/themes"), Path("/usr/share/themes")]
        color_roots = [self.data / "color-schemes", Path("/usr/local/share/color-schemes"), Path("/usr/share/color-schemes")]
        icon_dirs = list(_dirs(icon_roots))
        icons = [{"id": p.name, "name": _name(p), "path": str(p)} for p in icon_dirs if (p / "index.theme").is_file()]
        cursors = [{"id": p.name, "name": _name(p), "path": str(p)} for p in icon_dirs if (p / "cursors").is_dir()]
        plasma = [{"id": p.name, "name": _name(p), "path": str(p)} for p in _dirs(plasma_roots) if (p / "metadata.json").is_file() or (p / "metadata.desktop").is_file()]
        decorations = [{"id": p.name, "name": _name(p), "path": str(p)} for p in _dirs(decoration_roots) if (p / "metadata.desktop").is_file() or (p / "metadata.json").is_file()]
        gtk = [{"id": p.name, "name": _name(p), "path": str(p)} for p in _dirs(gtk_roots) if (p / "gtk-3.0").is_dir() or (p / "gtk-4.0").is_dir()]
        colors=[]
        for root in color_roots:
            try:
                for path in root.glob("*.colors"):
                    if path.is_file() and not path.is_symlink():
                        colors.append({"id":path.stem,"name":path.stem,"path":str(path)})
            except OSError:
                pass
        def sort(items): return sorted(items, key=lambda x: (x["name"].casefold(), x["id"].casefold()))
        return {"icons": sort(icons), "cursors": sort(cursors), "plasma": sort(plasma), "decorations": sort(decorations), "gtk": sort(gtk), "colorscheme": sort(colors), "application": sorted(set(str(x) for x in qt_styles), key=str.casefold), "current": self.current(), "recommendations": STORE_ITEMS}

    def apply(self, selections, qt_styles=()):
        scan = self.scan(qt_styles)
        current = scan["current"]
        changes = {k: v for k, v in selections.items() if v and v != current.get(k)}
        if not changes:
            return "Appearance is already up to date."
        checks = {"icons": "icons", "cursor": "cursors", "plasma": "plasma", "decoration": "decorations", "gtk": "gtk", "colorscheme": "colorscheme"}
        for key, list_key in checks.items():
            value = changes.get(key)
            if value and value not in {x["id"] for x in scan[list_key]}:
                raise ThemeError(f"{value} is not installed. Install it first, then refresh the list.")
        if changes.get("application") and changes["application"].casefold() not in {x.casefold() for x in scan["application"]}:
            raise ThemeError(f"Qt application style '{changes['application']}' is not installed. Install Darkly first, then refresh the list.")
        if changes.get("accent") and changes["accent"] != "auto" and not re.fullmatch(r"#[0-9a-fA-F]{6}", changes["accent"]):
            raise ThemeError("Custom accent must be 'auto' or a six-digit hex color such as #00BFAE.")
        config_paths = {
            "kdeglobals": self.config / "kdeglobals", "kcminputrc": self.config / "kcminputrc",
            "plasmarc": self.config / "plasmarc", "kwinrc": self.config / "kwinrc",
            "gtk3": self.config / "gtk-3.0/settings.ini", "gtk4": self.config / "gtk-4.0/settings.ini",
            "pars-motionrc": self.config / "pars-motionrc",
        }
        for path in config_paths.values():
            if path.is_symlink():
                raise ThemeError(f"Refusing to edit a symlinked appearance config: {path}")
        self.state.mkdir(parents=True, exist_ok=True)
        backup = self.state / ("backup-" + time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}")
        backup.mkdir(mode=0o700)
        manifest = {}
        for key, path in config_paths.items():
            if path.is_file() and not path.is_symlink():
                shutil.copy2(path, backup / key)
                manifest[key] = {"existed": True, "path": str(path)}
            else:
                manifest[key] = {"existed": False, "path": str(path)}
        (backup / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        try:
            if "icons" in changes: self._write("kdeglobals", "Icons", "Theme", changes["icons"])
            if "cursor" in changes:
                if shutil.which("plasma-apply-cursortheme"):
                    _run(["plasma-apply-cursortheme", changes["cursor"]], timeout=20)
                else: self._write("kcminputrc", "Mouse", "cursorTheme", changes["cursor"])
            if "plasma" in changes:
                if shutil.which("plasma-apply-desktoptheme"):
                    _run(["plasma-apply-desktoptheme", changes["plasma"]], timeout=30)
                else: self._write("plasmarc", "Theme", "name", changes["plasma"])
            if "decoration" in changes:
                self._write("kwinrc", "org.kde.kdecoration2", "library", "org.kde.kwin.aurorae")
                self._write("kwinrc", "org.kde.kdecoration2", "theme", "__aurorae__svg__" + changes["decoration"])
            if "application" in changes: self._write("kdeglobals", "KDE", "widgetStyle", changes["application"])
            if "colorscheme" in changes:
                if shutil.which("plasma-apply-colorscheme"):
                    _run(["plasma-apply-colorscheme", changes["colorscheme"]], timeout=25)
                else:
                    self._write("kdeglobals", "General", "ColorScheme", changes["colorscheme"])
            if "accent" in changes:
                self._write("pars-motionrc", "Appearance", "AccentColor", changes["accent"])
            if "gtk" in changes:
                for filename in ("gtk-3.0/settings.ini", "gtk-4.0/settings.ini"):
                    _write_ini(self.config / filename, "Settings", "gtk-theme-name", changes["gtk"])
                if shutil.which("gsettings"):
                    _run(["gsettings", "set", "org.gnome.desktop.interface", "gtk-theme", changes["gtk"]], check=False, timeout=8)
            if "icons" in changes and shutil.which("kbuildsycoca6"):
                _run(["kbuildsycoca6", "--noincremental"], check=False, timeout=25)
            if "decoration" in changes:
                dbus = shutil.which("qdbus6") or shutil.which("qdbus")
                if dbus: _run([dbus, "org.kde.KWin", "/KWin", "reconfigure"], check=False, timeout=10)
        except BaseException:
            self.restore_backup(backup)
            raise
        return "Appearance applied. Backup: " + str(backup)

    def restore_backup(self, backup=None):
        if backup is None:
            candidates = sorted(self.state.glob("backup-*"), key=lambda p: p.stat().st_mtime, reverse=True)
            if not candidates: raise ThemeError("No appearance backup found.")
            backup = candidates[0]
        backup = Path(backup)
        manifest_path = backup / "manifest.json"
        if not manifest_path.is_file(): raise ThemeError("Appearance backup manifest is missing.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key, record in manifest.items():
            target = Path(record["path"])
            try:
                target.parent.resolve().relative_to(self.config.resolve())
            except ValueError:
                raise ThemeError("Appearance backup points outside the user config directory.")
            if record["existed"]:
                source = backup / key
                if not source.exists(): raise ThemeError("Backup file is missing: " + key)
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.is_dir() and not target.is_symlink(): shutil.rmtree(target)
                elif target.exists() or target.is_symlink(): target.unlink()
                if source.is_dir(): shutil.copytree(source, target)
                else: shutil.copy2(source, target)
            else:
                if target.is_dir() and not target.is_symlink(): shutil.rmtree(target)
                else: target.unlink(missing_ok=True)
        if shutil.which("kbuildsycoca6"):
            _run(["kbuildsycoca6", "--noincremental"], check=False, timeout=25)
        dbus = shutil.which("qdbus6") or shutil.which("qdbus")
        if dbus:
            _run([dbus, "org.kde.KWin", "/KWin", "reconfigure"], check=False, timeout=10)
        return "Previous appearance restored from " + str(backup)

    def install_github_recommendations(self, *, tela=True, graphite=True):
        if not shutil.which("git"): raise ThemeError("Git is required to install the recommended themes.")
        results=[]; self.data.mkdir(parents=True, exist_ok=True)
        jobs=[]
        if tela:
            jobs.append(("Tela", "https://github.com/vinceliuice/Tela-icon-theme.git", ["-d", str(self.data / "icons"), "-n", "Tela", "standard"]))
            # Graphite GTK documents Tela Circle as an icon-theme dependency.
            jobs.append(("Tela Circle (Graphite dependency)", "https://github.com/vinceliuice/Tela-circle-icon-theme.git", ["-d", str(self.data / "icons"), "-n", "Tela-circle", "standard"]))
        if graphite:
            jobs.append(("Graphite GTK", "https://github.com/vinceliuice/Graphite-gtk-theme.git", ["-d", str(self.home / ".themes"), "-n", "Graphite", "-t", "blue", "-c", "light", "-s", "compact", "-l"]))
        # Graphite's optional libadwaita link replaces four GTK4 user files.
        # Keep exact pre-install copies in the same reversible appearance-backup format.
        if graphite:
            config_paths = {
                "gtk4css": self.config / "gtk-4.0/gtk.css",
                "gtk4dark": self.config / "gtk-4.0/gtk-dark.css",
                "gtk4tweaks": self.config / "gtk-4.0/libadwaita-tweaks.css",
                "gtk4assets": self.config / "gtk-4.0/assets",
            }
            for path in config_paths.values():
                if path.is_symlink():
                    raise ThemeError(f"Refusing to replace a symlinked GTK4 override: {path}")
            self.state.mkdir(parents=True, exist_ok=True)
            backup = self.state / ("backup-graphite-" + time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}")
            backup.mkdir(mode=0o700)
            manifest = {}
            for key, path in config_paths.items():
                if path.is_file():
                    shutil.copy2(path, backup / key)
                    manifest[key] = {"existed": True, "path": str(path)}
                elif path.is_dir():
                    shutil.copytree(path, backup / key)
                    manifest[key] = {"existed": True, "path": str(path), "directory": True}
                else:
                    manifest[key] = {"existed": False, "path": str(path)}
            (backup / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        try:
            with tempfile.TemporaryDirectory(prefix="pars-motion-themes-") as temp:
                for name, url, args in jobs:
                    folder=Path(temp) / re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
                    _run(["git", "clone", "--depth", "1", url, str(folder)], timeout=240)
                    script=folder / "install.sh"
                    if not script.is_file(): raise ThemeError(f"{name}: install.sh not found in the repository.")
                    _run(["bash", str(script), *args], timeout=300)
                    results.append(name + " installed for the current user")
        except BaseException:
            if graphite and 'backup' in locals():
                self.restore_backup(backup)
            raise
        return "; ".join(results) or "No themes selected."
