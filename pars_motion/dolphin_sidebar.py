"""Opt-in, process-scoped Qt stylesheet for Dolphin's native PlacesPanel.

No replacement file manager, no global Qt/KDE settings, no bookmark writes,
no injection, plugin, background service, polling or compositor pass.
The actual KFilePlacesView remains responsible for models, icons and input.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile


class SidebarError(RuntimeError):
    pass


@dataclass(frozen=True)
class Theme:
    name: str
    stops: tuple[str, ...]
    opacity: int
    text: str
    border: str
    accent: str
    radius: int


# Original palettes inspired by the six approved concept images. Opacity is
# deliberately bounded so light/dark text remains readable over any wallpaper.
THEMES = {
    'apple-light': Theme('Apple Light Pastel', ('#FCEAF1', '#F3E9FA', '#D8EAFB'), 232, '#202B3D', '#FFFFFF', '#007AFF', 19),
    'apple-graphite': Theme('Apple Dark Graphite', ('#303947', '#252D35', '#263D39'), 224, '#F5F7FA', '#75818C', '#8C9BAE', 19),
    'fluent-light': Theme('Fluent Light Acrylic', ('#EAF5FF', '#D8ECF8', '#E7E0F8'), 232, '#15283B', '#FFFFFF', '#0078D4', 15),
    'fluent-dark': Theme('Fluent Dark Acrylic', ('#203F61', '#183C53', '#353258'), 229, '#F5F8FF', '#6089BF', '#60A5FA', 15),
    'apple-aqua': Theme('Apple Aqua Colorful', ('#164F9C', '#493485', '#792B69', '#80542B', '#286A54', '#136879'), 241, '#FFFFFF', '#8BDFF8', '#64D2FF', 19),
    'hybrid-glass': Theme('Hybrid Modern Glass', ('#234F79', '#1C5366', '#265744', '#36592B'), 235, '#F5FAFF', '#73C8CC', '#8D8AFF', 19),
}

ACCENTS = {
    'theme': None,
    'apple-blue': '#007AFF', 'apple-cyan': '#32ADE6',
    'apple-indigo': '#5856D6', 'apple-purple': '#AF52DE',
    'apple-pink': '#FF2D55', 'apple-red': '#FF3B30',
    'apple-orange': '#FF9500', 'apple-yellow': '#FFCC00',
    'apple-green': '#34C759', 'apple-teal': '#30B0C7',
    'apple-graphite': '#8E8E93',
    'fluent-blue': '#0078D4', 'fluent-mint': '#00B7C3',
    'fluent-violet': '#8764B8', 'pars-turquoise': '#00BFAE',
    'pars-gold': '#D0AD72',
}
PROFILES = ('system', *THEMES)
# PlacesPanel (KFilePlacesView) and its native dock exist in these KDE releases.
# This is a source compatibility gate, not an assertion of a live rendered test.
SUPPORTED_SERIES = ('24.12', '25.04', '25.08')


def rgb(value: str) -> tuple[int, int, int]:
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
        raise SidebarError('Invalid colour.')
    return tuple(int(value[i:i+2], 16) for i in (1, 3, 5))


def color_hex(values) -> str:
    return '#' + ''.join(f'{round(v):02X}' for v in values)


def mix(a: str, b: str, amount: float) -> str:
    return color_hex(x * (1-amount) + y * amount for x, y in zip(rgb(a), rgb(b)))


def contrast(a: str, b: str) -> float:
    def luminance(color):
        linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
                  for v in (c/255 for c in rgb(color))]
        return sum(x*y for x,y in zip(linear, (.2126, .7152, .0722)))
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light+.05)/(dark+.05)


def selection_color(theme: Theme, accent='theme') -> str:
    if accent not in ACCENTS:
        raise SidebarError('Unknown Dolphin sidebar accent.')
    base = ACCENTS[accent] or theme.accent
    # Keep the native inactive/active text legible, without white-on-white
    # icons like the previous Control Station regression. Adjust the selection
    # hue only as far as required by a 4.5:1 text contrast floor.
    endpoint = '#000000' if contrast(theme.text, '#000000') > contrast(theme.text, '#FFFFFF') else '#FFFFFF'
    result = base
    for i in range(101):
        result = mix(base, endpoint, i/100)
        if contrast(theme.text, result) >= 4.5:
            return result
    raise SidebarError('No readable selection colour.')


def rgba(value: str, alpha: int) -> str:
    return 'rgba(%d, %d, %d, %d)' % (*rgb(value), alpha)


def gradient(theme: Theme) -> str:
    stops = ', '.join(f'stop:{i/(len(theme.stops)-1):.4f} {rgba(c, theme.opacity)}'
                      for i,c in enumerate(theme.stops))
    return f'qlineargradient(x1:0, y1:0, x2:0.85, y2:1, {stops})'


def stylesheet(profile: str, accent='theme') -> str:
    if profile not in PROFILES or accent not in ACCENTS:
        raise SidebarError('Unknown Dolphin sidebar profile or accent.')
    if profile == 'system':
        return ''
    t = THEMES[profile]
    selected = selection_color(t, accent)
    # Native KIO delegate does its own row layout and may ask the base style
    # to paint selection. Set the palette too; do not replace its delegate,
    # use per-row height rules, or conceal its device/drop/focus indicators.
    # Only PlacesPanel, never QListView globally, QMainWindow or QToolBar.
    return f'''/* PARS_MOTION_DOLPHIN_SIDEBAR_V1: {profile}/{accent} */
PlacesPanel {{
    background-color: {gradient(t)};
    border: 1px solid {rgba(t.border, 172)};
    border-radius: {t.radius}px;
    margin: 5px 5px 5px 5px;
    padding: 5px;
    color: {t.text};
    selection-color: {t.text};
    selection-background-color: {selected};
}}
PlacesPanel::item:selected {{
    background-color: {selected};
    border: 1px solid {rgba(t.border, 150)};
    border-radius: 11px;
    color: {t.text};
}}
PlacesPanel::item:hover:!selected {{
    background-color: {rgba(t.text, 24)};
    border-radius: 11px;
}}
'''


@dataclass(frozen=True)
class Preference:
    profile: str = 'system'
    accent: str = 'theme'

    def validate(self):
        if self.profile not in PROFILES or self.accent not in ACCENTS:
            raise SidebarError('Unknown Dolphin sidebar preference; original file retained.')
        return self


def _check_dir(path: Path, *, create=False):
    # Refuse symlinks at every existing path component (including dangling
    # links). No arbitrary file locations or system-wide writes.
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or (part.exists() and not part.is_dir()):
            raise SidebarError(f'Unsafe Dolphin sidebar directory: {part}')
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def _read_file(path: Path, limit=16384) -> bytes | None:
    _check_dir(path.parent)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_size > limit:
            raise SidebarError(f'Unsafe Dolphin sidebar file: {path}')
        data = f.read(limit+1)
        if len(data) > limit:
            raise SidebarError(f'Oversized Dolphin sidebar file: {path}')
        return data


def _atomic(path: Path, data: bytes):
    _check_dir(path.parent, create=True)
    previous = _read_file(path)
    if previous == data:
        return
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.sidebar-', delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        # Atomic swap, never follow a file link or modify an existing inode.
        if _read_file(path) != previous:
            raise SidebarError('Dolphin sidebar file changed while saving; retry.')
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class SidebarController:
    def __init__(self, config_dir=None):
        root = Path(config_dir) if config_dir is not None else Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config')))
        if not root.is_absolute():
            raise SidebarError('XDG_CONFIG_HOME must be absolute.')
        self.root = root/'pars-motion-dolphin-sidebar'
        self.preference = self.root/'profile.json'

    def load(self) -> Preference:
        raw = _read_file(self.preference)
        if raw is None:
            return Preference()
        try:
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {'schema', 'profile', 'accent'} or data['schema'] != 1:
                raise ValueError('schema')
            if not isinstance(data['profile'], str) or not isinstance(data['accent'], str):
                raise ValueError('type')
            return Preference(data['profile'], data['accent']).validate()
        except (ValueError, TypeError, UnicodeError) as e:
            raise SidebarError('Invalid Dolphin sidebar preference; original file retained.') from e

    def save(self, profile, accent=None) -> Preference:
        old = self.load()
        choice = Preference(profile, old.accent if accent is None else accent).validate()
        payload = (json.dumps({'schema': 1, **asdict(choice)}, indent=2)+'\n').encode()
        if choice != old or self.preference.exists():
            _atomic(self.preference, payload)
        return choice

    def status(self):
        pref = self.load()
        return {**asdict(pref), 'enabled': pref.profile != 'system',
                'dolphin_available': bool(shutil.which('dolphin')),
                'scope': 'new Dolphin windows launched through Pars Motion only',
                'live_verified': False, 'revision': 'V1'}

    @staticmethod
    def dolphin_version(binary: str) -> str:
        # Qt's --version reports the actual selected executable, not just a
        # package name. Set an explicit timeout; no background process remains.
        env = {**os.environ, 'LC_ALL': 'C'}
        result = subprocess.run([binary, '--version'], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=8, check=False, env=env)
        match = re.search(r'\b[dD]olphin\s+(\d+\.\d+\.\d+)\b', result.stdout)
        if result.returncode or not match:
            raise SidebarError('Could not verify the installed Dolphin version.')
        return match.group(1)

    def launch_args(self, urls=()) -> list[str]:
        if os.geteuid() == 0:
            raise SidebarError('Open Dolphin as your normal desktop user, not root.')
        executable = shutil.which('dolphin')
        if not executable:
            raise SidebarError('Dolphin is not installed.')
        binary = str(Path(executable).resolve(strict=True))
        if not Path(binary).is_file():
            raise SidebarError('Dolphin executable is not a regular file.')
        # A file/URL is passed as a positional argument, never a shell string or
        # a Qt command-line flag. Preserve spaces, Unicode and remote KIO URLs.
        urls = list(urls)
        if any(not isinstance(url, str) or not url or url.startswith('-') or '\0' in url for url in urls):
            raise SidebarError('Invalid Dolphin path or URL.')
        pref = self.load()
        if pref.profile == 'system':
            return [binary, *(['--', *urls] if urls else [])]
        try:
            version = self.dolphin_version(binary)
        except subprocess.TimeoutExpired as e:
            raise SidebarError('Dolphin version check timed out; no theme applied.') from e
        if '.'.join(version.split('.')[:2]) not in SUPPORTED_SERIES:
            raise SidebarError(f'Dolphin {version} is not source-verified for this profile. Select System appearance to open the original file manager.')
        css = stylesheet(pref.profile, pref.accent).encode('utf-8')
        digest = hashlib.sha256(css).hexdigest()[:16]
        path = self.root/'styles'/f'{pref.profile}-{pref.accent}-{digest}.qss'
        old = _read_file(path)
        if old is not None and old != css:
            raise SidebarError('A generated Dolphin style file was modified; not overwritten.')
        if old is None:
            _atomic(path, css)
        # Dolphin 25.04 main.cpp skips attachToExistingInstance for --new-window.
        # Qt consumes -stylesheet before Dolphin parses its native options.
        return [binary, '-stylesheet', str(path), '--new-window', *(['--', *urls] if urls else [])]

    def launch(self, urls=()):
        command = self.launch_args(urls)
        # Replace this short-lived CLI process; no Pars Motion background job.
        os.execv(command[0], command)
