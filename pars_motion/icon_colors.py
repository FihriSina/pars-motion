"""Independent per-artwork overrides, stored without touching KDE's accent.

A single compact KConfig key lets each QML reader fetch all overrides in one
request. Absent keys retain the original palette/appearance behaviour.
"""
from pathlib import Path
from configparser import ConfigParser, Error as ConfigError
from colorsys import rgb_to_hsv
import os
import stat
import fcntl
from contextlib import contextmanager
import re
from .engine import atomic
from .patches import PALETTES

KEYS = ('folder','terminal','settings','launcher','wifi','sound','bluetooth','clipboard','clock','control','hover')
CONTROL_PALETTES = {**PALETTES, "pars_gold":"#D0AD72", "violet":"#A78BFA"}

def recommended_colors(key):
    return CONTROL_PALETTES if key in ("control", "terminal") else PALETTES

HEX = re.compile(r'#[0-9a-fA-F]{6}\Z')

@contextmanager
def appearance_lock(path):
    # Colors and artwork share a single existing preference read in QML.
    # Serialize their read-modify-write operations across GUI instances.
    path.parent.mkdir(parents=True,exist_ok=True)
    lock=path.with_name(path.name+'.lock')
    fd=os.open(lock,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise ValueError('Unsafe appearance lock.')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally: os.close(fd)

class IconColors:
    def __init__(self, config_dir):
        self.path = Path(config_dir)/'pars-motion-colors.rc'

    @staticmethod
    def decode(value):
        result = {}
        for token in value.split(';'):
            key,sep,color=token.partition(':')
            if sep and key in KEYS and HEX.fullmatch(color): result[key]=color.upper()
        return result

    @staticmethod
    def encode(values):
        if not isinstance(values,dict) or set(values)-set(KEYS): raise ValueError('Unknown icon color key.')
        for color in values.values():
            if not isinstance(color,str) or not HEX.fullmatch(color): raise ValueError('Expected #RRGGBB color.')
        return ';'.join(k+':'+values[k].upper() for k in KEYS if k in values)

    def serialized(self):
        if self.path.is_symlink(): raise ValueError('Refusing symlinked icon color file.')
        try: raw=self.path.read_text(encoding='utf-8')
        except FileNotFoundError: return ''
        section=''
        for line in raw.splitlines():
            if line.startswith('['): section=line.strip()
            elif section=='[Colors]' and line.startswith('Values='): return line[7:]
        return ''

    def read(self): return self.decode(self.serialized())

    def write_serialized(self,value):
        if self.path.is_symlink(): raise ValueError('Refusing symlinked icon color file.')
        atomic(self.path, ('[Colors]\nValues='+value+'\n').encode('ascii'))
        if self.serialized()!=value: raise ValueError('Appearance configuration verification failed.')

    def save_one(self, key, color, expected):
        """Save one override only, rejecting concurrent external edits."""
        if key not in KEYS: raise ValueError("Unknown icon color key.")
        updated=dict(expected)
        if color is None: updated.pop(key,None)
        else: updated[key]=color
        self.save(updated,expected)
        return self.read()

    def save(self, values, expected=None):
        with appearance_lock(self.path):
            raw=self.serialized(); before=self.decode(raw)
            if expected is not None and before!=expected: raise ValueError('Colors changed outside this window. Reload before applying.')
            encoded=self.encode(values)
            # Preserve artwork tokens and any other unrelated preferences.
            others=[t for t in raw.split(';') if t and t.partition(':')[0] not in KEYS]
            self.write_serialized(';'.join(([encoded] if encoded else [])+others))
            if self.read()!=self.decode(encoded): raise ValueError('Color configuration verification failed.')

# Resolve the same settings as ParsMotionPrefs.qml, without writing defaults or
# starting a subprocess for each row. The Qt palette is a last-resort fallback.
def parse_color(value):
    value = str(value or '').strip()
    if HEX.fullmatch(value):
        return value.upper()
    parts = value.split(',')
    if len(parts) in (3, 4) and all(re.fullmatch(r'[0-9]{1,3}',p.strip()) for p in parts):
        rgb = [int(p) for p in parts]
        if all(0 <= n <= 255 for n in rgb) and (len(rgb) == 3 or rgb[3] != 0):
            return '#' + ''.join(f'{n:02X}' for n in rgb[:3])
    return None


def _config(path=None):
    cfg = ConfigParser(interpolation=None, strict=False)
    cfg.optionxform = str
    try:
        if path is not None: cfg.read(path, encoding='utf-8')
    except (OSError, UnicodeError, ConfigError):
        cfg.clear()
        return cfg
    return cfg


def _get(cfg, section, key):
    return cfg.get(section, key, fallback='')


def folder_color(accent, mode='auto'):
    if mode in PALETTES and PALETTES[mode]:
        return PALETTES[mode]
    if not parse_color(accent):
        return None
    accent = parse_color(accent)
    h, s, _ = rgb_to_hsv(*(int(accent[i:i+2], 16)/255 for i in (1,3,5)))
    h *= 360
    # Match the five palette thresholds in ParsMotionPrefs.qml.
    if s < .18: return PALETTES['grey']
    if 65 <= h < 155: return PALETTES['green']
    if 155 <= h < 190: return PALETTES['teal']
    if 190 <= h < 260: return PALETTES['nord' if s < .52 else 'blue']
    return PALETTES['grey']


class ColorDefaults:
    """Read effective animation tints; keep explicit overrides distinct from automatic values."""
    def __init__(self, config_dir, home=None, *, qt_highlight=None, qt_text=None,
                 data_roots=None, config_roots=None):
        config_dir = Path(config_dir)
        home = Path(home or Path.home())
        if config_roots is None:
            config_roots = [Path(p) for p in os.environ.get('XDG_CONFIG_DIRS','/etc/xdg').split(':') if p]
        if data_roots is None:
            data_roots = [Path(os.environ.get('XDG_DATA_HOME', str(home/'.local/share')))] + [Path(p) for p in os.environ.get('XDG_DATA_DIRS','/usr/local/share:/usr/share').split(':') if p]
        def merged(name):
            # Lower-priority system files first, user's file last.
            result = _config()
            for root in [*reversed(config_roots),config_dir]:
                other = _config(Path(root)/name)
                for group in other.sections():
                    if not result.has_section(group): result.add_section(group)
                    for key,value in other.items(group): result.set(group,key,value)
            return result
        kde, prefs, plasma = (merged(name) for name in ('kdeglobals','pars-motionrc','plasmarc'))
        theme = _get(plasma,'Theme','name') or 'default'
        scheme = _get(kde,'General','ColorScheme')
        def palette(name, relative):
            if not name or Path(name).name != name or name in ('.','..'):return _config()
            for root in data_roots:
                p = Path(root)/relative(name)
                if p.is_file():return _config(p)
            return _config()
        panel = palette(theme,lambda n:Path('plasma/desktoptheme')/n/'colors')
        selected = palette(scheme,lambda n:Path('color-schemes')/(n+'.colors'))
        def theme_color(group,key,fallback):
            return next((c for cfg in (panel,kde,selected) if (c:=parse_color(_get(cfg,group,key)))),parse_color(fallback))
        system = parse_color(_get(kde,'General','AccentColor')) or theme_color('Colors:Selection','BackgroundNormal',None)
        self.system_known = system is not None
        self.system = system or parse_color(qt_highlight)
        # Qt Quick ignores non-hex custom accent values; mirror that rule.
        custom = _get(prefs,'Appearance','AccentColor').strip()
        self.accent_known = bool(HEX.fullmatch(custom)) or self.system_known
        self.accent = custom.upper() if HEX.fullmatch(custom) else self.system
        text = theme_color('Colors:Window','ForegroundNormal',None)
        self.text_known = text is not None
        self.text = text or parse_color(qt_text)
        self.folder_mode = _get(prefs,'Folder','Palette') or 'auto'

    def automatic(self,key):
        if key == 'folder': return folder_color(self.accent,self.folder_mode)
        if key == 'clock': return self.text
        return self.accent

    def automatic_known(self,key):
        if key == 'clock': return self.text_known
        if key == 'folder' and PALETTES.get(self.folder_mode): return True
        return self.accent_known

    def effective(self,key,overrides):
        return overrides.get(key) or self.automatic(key)
