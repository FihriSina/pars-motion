"""Independent per-artwork overrides, stored without touching KDE's accent.

A single compact KConfig key lets each QML reader fetch all overrides in one
request. Absent keys retain the original palette/appearance behaviour.
"""
from pathlib import Path
import re
from .engine import atomic

KEYS = ('folder','terminal','settings','launcher','wifi','sound','bluetooth','clipboard','clock','control','hover')
HEX = re.compile(r'#[0-9a-fA-F]{6}\Z')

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

    def read(self):
        if self.path.is_symlink(): raise ValueError('Refusing symlinked icon color file.')
        try: raw=self.path.read_text(encoding='utf-8')
        except FileNotFoundError: return {}
        section=''
        for line in raw.splitlines():
            if line.startswith('['): section=line.strip()
            elif section=='[Colors]' and line.startswith('Values='): return self.decode(line[7:])
        return {}

    def save(self, values, expected=None):
        before=self.read()
        if expected is not None and before!=expected: raise ValueError('Colors changed outside this window. Reload before applying.')
        encoded=self.encode(values)
        atomic(self.path, ('[Colors]\nValues='+encoded+'\n').encode('ascii'))
        if self.read()!=self.decode(encoded): raise ValueError('Color configuration verification failed.')
