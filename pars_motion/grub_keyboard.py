"""Read the first configured XKB layout and build a disposable GRUB keymap."""
from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path
import re
import shlex
import shutil
import subprocess


_LAYOUT = re.compile(r"[A-Za-z0-9_+-]{1,32}\Z")
_VARIANT = re.compile(r"[A-Za-z0-9_+-]{0,32}\Z")
_MODEL = re.compile(r"[A-Za-z0-9_+-]{1,32}\Z")


@dataclass(frozen=True)
class KeyboardLayout:
    layout: str
    variant: str = ""
    model: str = "pc105"
    source: str = "system"

    @property
    def label(self) -> str:
        return self.layout + (f" ({self.variant})" if self.variant else "")


def _first(values: str, index: int = 0) -> str:
    parts = values.split(",") if values else []
    return parts[index].strip() if index < len(parts) else ""


def _make_layout(layouts: str, variants: str, model: str, source: str) -> KeyboardLayout | None:
    names = [item.strip() for item in layouts.split(",")] if layouts else []
    index = next((i for i, item in enumerate(names) if item), None)
    if index is None:
        return None
    name = names[index]
    variant = _first(variants, index)
    model = model.strip() or "pc105"
    if not _LAYOUT.fullmatch(name) or not _VARIANT.fullmatch(variant) or not _MODEL.fullmatch(model):
        return None
    return KeyboardLayout(name, variant, model, source)


def _from_kde(path: Path) -> KeyboardLayout | None:
    try:
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.read_string(path.read_text(encoding="utf-8", errors="replace"))
        section = parser["Layout"]
        if section.get("Use", "false").strip().lower() not in ("true", "1", "yes", "on"):
            return None
        return _make_layout(section.get("LayoutList", ""), section.get("VariantList", ""),
                            section.get("Model", "pc105"), "KDE")
    except (OSError, KeyError, configparser.Error):
        return None


def _from_system(path: Path) -> KeyboardLayout | None:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        match = re.match(r"^\s*(XKBMODEL|XKBLAYOUT|XKBVARIANT|XKBOPTIONS)\s*=\s*(.*?)\s*$", line)
        if not match:
            continue
        try:
            tokens = shlex.split(match.group(2), comments=True, posix=True)
        except ValueError:
            continue
        values[match.group(1)] = tokens[0] if tokens else ""
    return _make_layout(values.get("XKBLAYOUT", ""), values.get("XKBVARIANT", ""),
                        values.get("XKBMODEL", "pc105"), "system")


def first_system_layout(home: Path | None = None, root: Path = Path("/")) -> KeyboardLayout | None:
    """Prefer the active user's first KDE XKB layout, then system XKB defaults."""
    home = Path(home) if home is not None else Path.home()
    kde = _from_kde(home / ".config" / "kxkbrc")
    if kde is not None:
        return kde
    return _from_system(Path(root) / "etc/default/keyboard")


def build_keymap(layout: KeyboardLayout, output: Path) -> Path:
    """Compile a GRUB .gkb keymap without changing host keyboard settings."""
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise RuntimeError("Refusing to overwrite an existing GRUB keymap.")
    output.parent.mkdir(parents=True, exist_ok=True)
    grub_kbdcomp = shutil.which("grub-kbdcomp")
    ckbcomp = shutil.which("ckbcomp")
    grub_mklayout = shutil.which("grub-mklayout")
    if not ckbcomp or not grub_mklayout:
        raise RuntimeError("GRUB keymap tools missing: install grub-common and console-setup.")
    args = ["-model", layout.model, "-layout", layout.layout]
    if layout.variant:
        args += ["-variant", layout.variant]
    try:
        if grub_kbdcomp:
            subprocess.run([grub_kbdcomp, "-o", str(output), *args], check=True,
                           capture_output=True, text=True, timeout=60)
        else:
            compiled = subprocess.run([ckbcomp, *args], check=True, capture_output=True,
                                      timeout=60)
            subprocess.run([grub_mklayout, "-o", str(output)], input=compiled.stdout,
                           check=True, capture_output=True, timeout=30)
    except (subprocess.SubprocessError, OSError) as exc:
        output.unlink(missing_ok=True)
        raise RuntimeError("Could not compile the first system keyboard layout for GRUB.") from exc
    if output.is_symlink() or not output.is_file() or not 16 <= output.stat().st_size <= 1024 * 1024:
        output.unlink(missing_ok=True)
        raise RuntimeError("GRUB keymap output failed validation.")
    return output
