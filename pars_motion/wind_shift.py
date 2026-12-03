"""Opt-in native desktop gesture effect. No Plasma configuration patches."""
from .scroll_cursor import CapsuleController, ScrollCursorError
from .engine import atomic
from pathlib import Path
import configparser
import re

STYLES={'aero':'Aero Drift','gale':'Gale Ribbon','veil':'Air Veil'}
COLORS={'Ice White':'#E6F5FF','Pars Turquoise':'#00BFAE','Nord Blue':'#81A1C1','Sage Green':'#A3BE8C','Ocean Blue':'#38A9DB','Graphite':'#9CA3AF','Pars Gold':'#D0AD72','Soft Violet':'#A78BFA'}
DEFAULTS={'style':'aero','color':'#E6F5FF','intensity':65}

class WindController(CapsuleController):
    effect='parswindshift'
    native_dir='wind_native'
    env_name='pars-wind-shift.sh'
    @property
    def settings_path(self):return self.config/'pars-motion-wind.ini'
    @staticmethod
    def validate(values):
        style=values['style']; color=values['color']; strength=values['intensity']
        if style not in STYLES or not isinstance(color,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',color) or not isinstance(strength,int) or not 15<=strength<=100:
            raise ValueError('Invalid Wind Shift settings.')
        return {'style':style,'color':color.upper(),'intensity':strength}
    def settings(self):
        p=self.settings_path
        if p.is_symlink():raise ScrollCursorError('Symlinked Wind Shift settings are unsupported.')
        if not p.exists():return dict(DEFAULTS)
        cfg=configparser.ConfigParser(interpolation=None)
        try:
            cfg.read_string(p.read_text());s=cfg['General'];return self.validate({'style':s['style'],'color':s['color'],'intensity':int(s['intensity'])})
        except (OSError,ValueError,KeyError,configparser.Error) as e:raise ScrollCursorError('Invalid Wind Shift configuration: '+str(e)) from e
    def save_settings(self,values):
        values=self.validate(values)
        p=self.settings_path
        if p.is_symlink():raise ScrollCursorError('Symlinked Wind Shift settings are unsupported.')
        atomic(p,('[General]\nstyle='+values['style']+'\ncolor='+values['color']+'\nintensity='+str(values['intensity'])+'\n').encode())
        if self.settings()!=values:raise ScrollCursorError('Wind Shift settings could not be verified.')
        return values
