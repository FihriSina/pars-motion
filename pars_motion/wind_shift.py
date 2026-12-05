"""Native desktop gesture settings and conservative user-local binary updates."""
from dataclasses import dataclass, asdict
from pathlib import Path
import configparser
import fcntl
import hashlib
import json
import math
import os
import re
import shlex
import tempfile
from functools import lru_cache
from .scroll_cursor import CapsuleController, CapsuleState, ScrollCursorError
from .engine import atomic

STYLES={'aero':'Aero Drift','gale':'Gale Ribbon','veil':'Air Veil','anime-wind':'Anime Wind','anime-waves':'Anime Waves','wave':'Wave Flow','anime-gust':'Anime Gust Arc','tidal-crest':'Tidal Crest','silk-current':'Silk Current','blue-breaker':'Blue Breaker','foam-twins':'Foam Twins','kanagawa-crest':'Kanagawa Crest'}
STYLE_IDS={key:i for i,key in enumerate(STYLES)}
COLORS={'Ice White':'#E6F5FF','Pars Turquoise':'#00BFAE','Nord Blue':'#81A1C1','Sage Green':'#A3BE8C','Ocean Blue':'#38A9DB','Graphite':'#9CA3AF','Pars Gold':'#D0AD72','Soft Violet':'#A78BFA'}
SIZES={'small':(210.,100.),'medium':(300.,145.)}
DEFAULTS={'style':'aero','color':'#E6F5FF','intensity':65,'position':8,'size':'medium','organic':False}
POSITION_MARKER=b'PARS_WIND_POSITION_V1'
MARKER=b'PARS_WIND_TIMING_V1'
ARTWORK_MARKER=b'PARS_WIND_ARTWORK_V1'
SHOWCASE_MARKER=b'PARS_WIND_ARTWORK_V2'
WAVE_MARKER=b'PARS_WIND_ARTWORK_V3'
ORGANIC_MARKER=b'PARS_WIND_ORGANIC_V1'
EDGE_MARKER=b'PARS_WIND_ARTWORK_V4'
ORGANIC_STEPS=80
ORGANIC_PROFILES=((10,10,1.65,1.30,.22),(15,12,1.30,.95,.28),(9,10,1.,.75,.20),
                  (18,11,1.85,1.50,.35),(19,12,1.35,1.05,.40),(12,13,1.55,1.25,.18),
                  (22,11,1.20,.85,.46),(25,13,1.10,.82,.53),(14,12,1.25,1.08,.31),
                  (28,12,1.10,.72,.58),(25,13,1.25,1.18,.52),(29,12,1.,.83,.62))

def organic_frame(phase):
    return math.floor(max(0.,min(1.,phase))*ORGANIC_STEPS+.5)

def organic_point(style,frame,x,y):
    """Identical to wind_organic.h; -1 is the exact lightweight path."""
    if frame<0:return x,y
    if isinstance(style,str):style=STYLE_IDS[style]
    a,b,cycles,wavelength,twist=ORGANIC_PROFILES[max(0,min(11,style))]
    u,v=max(0.,min(1.,x/192.)),max(0.,min(1.,y/64.))
    t=max(0,min(ORGANIC_STEPS,frame))/ORGANIC_STEPS
    angle=math.tau*(cycles*t-wavelength*u+twist*v);top=1.-v
    lateral=a*(.18+.82*top*top)*4.*u*(1.-u)
    vertical=b*4.*v*(1.-v)*(.42+.58*top)
    return (max(0.,min(192.,x+lateral*(.78*math.sin(angle)+.22*math.sin(2.*angle+.5)))),
            max(0.,min(64.,y+vertical*(.79*math.sin(angle+1.15)+.21*math.sin(2.*angle-.35)))))

WAVE_STYLES=('blue-breaker','foam-twins','kanagawa-crest')
WIND_DURATION_MS=1350


def wave_edge_alpha(x,y):
    """Match wind_edges.h: a feathered shoreline, never a hard rectangle."""
    def smooth(t):
        t=max(0.,min(1.,t));return t*t*(3.-2.*t)
    u=max(0.,min(1.,x/192.))
    shore=51.+10.*math.sin(math.pi*u)+2.*math.sin(4.*math.pi*u+.45)
    return smooth((x-2.)/22.)*smooth((190.-x)/24.)*smooth((y-1.)/4.)*smooth((shore-y)/12.)


@lru_cache(maxsize=1)
def wave_edge_rgba():
    """Static premultiplied RGBA mask, reused across all 81 organic phases."""
    w,h=384,128
    return bytes(v for y in range(h) for x in range(w)
                 for v in (int(wave_edge_alpha((x+.5)/2,(y+.5)/2)*255+.5),)*4)


def wind_area(x,y,w,h,position=8,size='medium'):
    """Same logical-pixel geometry as wind_geometry.h; preview scales the result."""
    if type(position) is not int or not 1<=position<=9:position=8
    mw,mh=SIZES.get(size,SIZES['medium'])
    w,h=max(0.,w),max(0.,h)
    cw,ch=min(mw,w/3*.84),min(mh,h/3*.84)
    col,row=(position-1)%3,(position-1)//3
    return x+(col+.5)*w/3-cw/2,y+(row+.5)*h/3-ch/2,cw,ch


def wind_strokes(phase,strength,direction,style):
    """Match wind_geometry.h and wind_timing.h; no Qt dependency."""
    def clamp(t):return max(0.,min(1.,t))
    def smoothstep(t):
        t=clamp(t);return t*t*(3.-2.*t)
    phase,strength=clamp(phase),clamp(strength)
    if style in WAVE_STYLES:
        # One bounded cached wave: swell, roll forward, then flatten and dissolve.
        rise=smoothstep(phase/.32);fall=smoothstep((phase-.55)/.43)
        w=.60+.20*rise+.01*fall
        peak=(.86,.75,.88)[WAVE_STYLES.index(style)]
        h=.32+(peak-.32)*rise-(peak-.42)*fall
        x=.035+.14*smoothstep(phase)
        if direction<0:x=1-x-w
        alpha=strength*smoothstep(phase/.10)*smoothstep((1.-phase)/.22)
        yield x,.94-h,w,h,alpha
        for _ in range(4):yield (1. if direction<0 else 0.),0.,0.,0.,0.
        return
    if style in SHOWCASE_LAYOUTS:
        for i in range(5):
            if i>=len(SHOWCASE_LAYOUTS[style]):
                yield (1. if direction<0 else 0.),0.,0.,0.,0.;continue
            y,w,h,delay,weight=SHOWCASE_LAYOUTS[style][i]
            q=clamp((phase-delay)/(.90-delay))
            x=.035+(.93-w)*q
            if direction<0:x=1-x-w
            opacity=strength*smoothstep(q/.18)*smoothstep((1.-q)/.28)*weight
            yield x,y-h/2,w,h,opacity
        return
    width_scale={'gale':1.12,'anime-wind':1.15,'anime-waves':1.18,'wave':1.25}.get(style,1.)
    h={'veil':.11,'gale':.16,'anime-wind':.14,'anime-waves':.19,'wave':.17}.get(style,.10)
    for i,(y,w) in enumerate(zip((.21,.39,.56,.72,.84),(.33,.53,.41,.28,.19))):
        q=clamp((phase-i*.075)/.70)
        w*=width_scale
        x=.08+(.84-w)*q
        if direction<0:x=1-x-w
        opacity=strength*smoothstep(q/.22)*smoothstep((1.-q)/.32)*(.48 if i==4 else .9)
        yield x,y-h/2,w,h,opacity


# Whole-wave compositions: fewer, larger cached sprites, with independent tracks.
SHOWCASE_LAYOUTS={
    'anime-gust':((.40,.72,.38,0.,.88),(.73,.47,.22,.15,.72),(.16,.35,.13,.10,.65)),
    'tidal-crest':((.46,.77,.64,0.,.96),(.78,.52,.24,.17,.70)),
    'silk-current':((.30,.72,.35,0.,.86),(.65,.70,.35,.13,.78),(.87,.36,.16,.21,.50)),
}

@lru_cache(maxsize=1)
def _wave_palettes():
    data={}
    for line in (Path(__file__).parent/'wind_native'/'wind_palette.inc').read_text().splitlines():
        match=re.fullmatch(r'PARS_PALETTE\(([^()]*)\)',line.strip())
        if not match:continue
        vals=tuple(int(x) for x in match.group(1).split(','))
        data[vals[0]]=tuple(tuple(vals[i:i+3]) for i in range(1,19,3))
    return data


@lru_cache(maxsize=32)
def wave_palette(style,color):
    """Default keeps reference colors; custom color tints all six related tones."""
    if style not in WAVE_STYLES:return ()
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):raise ValueError('Invalid wave tint')
    chosen=tuple(int(color[i:i+2],16) for i in (1,3,5))
    def tint(base,selected,reference):
        den=100*reference
        return min(255,max(0,(base*(35*reference+65*selected)+den//2)//den))
    return tuple('#'+''.join(f'{tint(base,s,r):02X}' for base,s,r in zip(rgb,chosen,(230,245,255)))
                 for rgb in _wave_palettes()[9+WAVE_STYLES.index(style)])


@lru_cache(maxsize=12)
def wind_art(style):
    """Read the same declarative vector commands compiled by the native effect."""
    style_id={key:i for i,key in enumerate(STYLES) if i>=3}.get(style)
    if style_id is None:return ()
    active=False;result=[]
    for line in (Path(__file__).parent/'wind_native'/'wind_art.inc').read_text().splitlines():
        match=re.fullmatch(r'PARS_([A-Z]+)\(([^()]*)\)',line.strip())
        if not match:continue
        op,raw=match.groups();args=tuple(float(x) for x in raw.split(',')) if raw else ()
        if op=='STYLE':active=args==(style_id,);continue
        if op=='END' and active:break
        if active:
            if op not in {'MOVE','CUBIC','CLOSE','FILL','STROKE','TONE','LINE'}:raise ValueError('Invalid Wind Shift artwork')
            result.append((op,args))
    return tuple(result)


def binary_current(data):return data.startswith(b'\x7fELF') and POSITION_MARKER in data and MARKER in data and ARTWORK_MARKER in data and SHOWCASE_MARKER in data and WAVE_MARKER in data and ORGANIC_MARKER in data and EDGE_MARKER in data

def digest(data):return hashlib.sha256(data).hexdigest()

@dataclass(frozen=True)
class WindState(CapsuleState):
    update_required: bool=False
    pending_login: bool=False
    disk_current: bool=False
    runtime_current: bool=False

class WindController(CapsuleController):
    effect='parswindshift'
    native_dir='wind_native'
    env_name='pars-wind-shift.sh'
    @property
    def settings_path(self):return self.config/'pars-motion-wind.ini'
    @property
    def native_state(self):return self.config/'pars-motion-wind-native'
    @property
    def receipt_path(self):return self.native_state/'update.json'
    @staticmethod
    def validate(values):
        values={**DEFAULTS,**values}
        style=values['style']; color=values['color']; strength=values['intensity'];position=values['position'];size=values['size'];organic=values['organic']
        if not isinstance(style,str) or style not in STYLES or not isinstance(color,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',color) or type(strength) is not int or not 15<=strength<=100 or type(position) is not int or not 1<=position<=9 or not isinstance(size,str) or size not in SIZES or type(organic) is not bool:
            raise ValueError('Invalid Wind Shift settings.')
        return {'style':style,'color':color.upper(),'intensity':strength,'position':position,'size':size,'organic':organic}
    def settings(self):
        p=self.settings_path
        if p.is_symlink():raise ScrollCursorError('Symlinked Wind Shift settings are unsupported.')
        if not p.exists():return dict(DEFAULTS)
        cfg=configparser.ConfigParser(interpolation=None)
        try:
            cfg.read_string(p.read_text());s=cfg['General']
            # Legacy files have neither position nor size. Invalid new keys fall back safely.
            try:position=int(s.get('position','8'))
            except ValueError:position=8
            size=s.get('size','medium')
            organic=s.get('organic','false').strip().lower()=='true'
            return self.validate({'style':s['style'],'color':s['color'],'intensity':int(s['intensity']), 'position':position if 1<=position<=9 else 8,'size':size if size in SIZES else 'medium','organic':organic})
        except (OSError,ValueError,KeyError,configparser.Error) as e:raise ScrollCursorError('Invalid Wind Shift configuration: '+str(e)) from e
    def save_settings(self,values):
        values=self.validate({**self.settings(),**values})
        p=self.settings_path
        if p.is_symlink():raise ScrollCursorError('Symlinked Wind Shift settings are unsupported.')
        atomic(p,('[General]\n'+''.join(f'{k}={str(v).lower() if type(v) is bool else v}\n' for k,v in values.items())).encode())
        if self.settings()!=values:raise ScrollCursorError('Wind Shift settings could not be verified.')
        return values
    def session_identity(self):
        # PID + kernel start time + boot id prevents PID reuse from clearing a pending update.
        pid=self.command('qdbus6','org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus.GetConnectionUnixProcessID','org.kde.KWin')
        if not pid.isdecimal() or int(pid)<=0:raise ScrollCursorError('Could not identify the current KWin session.')
        start=Path('/proc',pid,'stat').read_text().rsplit(')',1)[1].split()[19]
        boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        return f'{boot}:{pid}:{start}'
    def safe_path(self,path):
        if path.is_symlink() or path.resolve()!=path.absolute() or (path.exists() and (not path.is_file() or path.stat().st_uid!=os.geteuid())):
            raise ScrollCursorError('Unsafe native path: '+str(path))
        return path
    def receipt(self):
        p=self.safe_path(self.receipt_path)
        if not p.exists():return None
        try:
            r=json.loads(p.read_text())
            if not isinstance(r,dict) or not re.fullmatch(r'[0-9a-f]{64}',r['new_sha']) or not isinstance(r['session'],str) or (r['old_sha'] is not None and (not re.fullmatch(r'[0-9a-f]{64}',r['old_sha']) or type(r['old_mode']) is not int or not 0<=r['old_mode']<=0o777)):
                raise ValueError('Invalid receipt')
            return r
        except (ValueError,KeyError,TypeError) as e:raise ScrollCursorError('Invalid Wind Shift update record.') from e
    def status(self):
        st=super().status(); data=asdict(st)
        if st.error or not st.compatible:return WindState(**data)
        try:
            path=self.safe_path(self.plugin_path())
            r=self.receipt()
            if not path.exists():
                if r:raise ScrollCursorError('Interrupted Wind Shift native update: missing recorded library.')
                return WindState(**data,update_required=st.installed)
            raw=path.read_bytes();current=binary_current(raw)
            if r and digest(raw)!=r['new_sha']:raise ScrollCursorError('Wind Shift library differs from the recorded update; inspect or roll back before proceeding.')
            pending=bool(current and r and self.session_identity()==r['session'])
            support=self.dbus('supportInformation',self.effect) if st.loaded and current else ''
            runtime=bool(st.loaded and current and re.search(r'^positionGeometryRevision:[ \t]*1[ \t]*$',support,re.M) and re.search(r'^windTimingRevision:[ \t]*1[ \t]*$',support,re.M) and re.search(r'^windArtworkRevision:[ \t]*4[ \t]*$',support,re.M) and re.search(r'^windOrganicRevision:[ \t]*1[ \t]*$',support,re.M) and re.search(r'^windStyleCount:[ \t]*'+str(len(STYLES))+r'[ \t]*$',support,re.M))
            if current and st.loaded and not runtime:pending=True
            return WindState(**data,update_required=not current,pending_login=pending,disk_current=current,runtime_current=runtime)
        except (OSError,ValueError,ScrollCursorError,IndexError) as e:
            data['error']=str(e);return WindState(**data)
    def set_loaded(self,enabled):
        if enabled:
            st=self.status()
            if st.error or st.update_required or st.pending_login:
                raise ScrollCursorError(st.error or ('Wind Shift updated on disk; log out and back in.' if st.pending_login else 'Wind Shift native update required.'))
            if st.available and self.dbus('isEffectSupported',self.effect).lower()!='true':raise ScrollCursorError('Current KWin cannot support Wind Shift.')
            result=super().set_loaded(True)
            if not result.runtime_current or result.pending_login or result.error:
                # A stale cached library or failed capability readback must not be reported as success.
                if not st.loaded and self.loaded():self.dbus('unloadEffect',self.effect)
                raise ScrollCursorError(result.error or 'Loaded Wind Shift revision could not be verified; log out and back in.')
            return result
        # Disabling must remain possible even if the disk receipt is damaged.
        st=super().status();self.write_startup(False)
        if st.error:raise ScrollCursorError('Startup disabled; runtime could not be verified: '+st.error)
        if st.loaded:
            self.dbus('unloadEffect',self.effect)
            if self.loaded():raise ScrollCursorError('KWin still reports Wind Shift as loaded.')
        return self.status()
    def demo(self,direction):
        if direction not in ('left','right'):raise ValueError('Unknown demo direction.')
        st=self.status()
        if st.error or not st.runtime_current or st.pending_login:raise ScrollCursorError(st.error or 'Enable the updated Wind Shift in a new login first.')
        result=self.dbus('debug',self.effect,'preview-'+direction)
        if result!='started':raise ScrollCursorError('Live Wind Shift preview blocked (lock, reduced motion or active gesture).')
        return result
    def set_startup(self,enabled):
        if enabled:
            st=self.status()
            if st.error or st.update_required or st.pending_login or not st.runtime_current:raise ScrollCursorError(st.error or 'Update Wind Shift and verify it after a new login first.')
        return super().set_startup(enabled)
    def _build(self,build):
        source=Path(__file__).resolve().parent/self.native_dir
        print(self.command('cmake','-S',source,'-B',build,'-DCMAKE_BUILD_TYPE=Release','-DQT_NO_CREATE_VERSIONLESS_TARGETS=ON',timeout=120),flush=True)
        print(self.command('cmake','--build',build,'--parallel','2',timeout=600),flush=True)
        files=list(build.rglob(self.effect+'.so'))
        if len(files)!=1 or not binary_current(files[0].read_bytes()):raise ScrollCursorError('Expected one Wind Shift library with position, timing, layered wave and organic deformation capabilities.')
        if 'not found' in self.command('ldd',files[0]):raise ScrollCursorError('Wind Shift has unresolved dependencies.')
        return files[0].read_bytes()
    def _lock(self):
        path=self.native_state/'update.lock'
        self.safe_path(path);self.native_state.mkdir(parents=True,exist_ok=True,mode=0o700)
        return path.open('a')
    def install(self):
        """Fresh install or upgrade. Never reload a replaced binary in the same KWin process."""
        if os.geteuid()==0:raise ScrollCursorError('Run as the normal desktop user, not root.')
        with self._lock() as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            st=self.status()
            if st.error or not st.compatible:raise ScrollCursorError(st.error or 'KWin 6.3.6 Wayland required.')
            path=self.safe_path(self.plugin_path());old=path.read_bytes() if path.exists() else None
            if old is not None and binary_current(old):
                print('Wind Shift position, timing, layered wave and organic library already installed.',flush=True);return
            if old is None and (st.installed or st.available or st.startup):raise ScrollCursorError('Existing non-local effect or startup preference; no library replaced.')
            if old is not None and not old.startswith(b'\x7fELF'):raise ScrollCursorError('Existing library is not ELF.')
            if self.command('dpkg-query','-W','-f=${Version}','kwin-wayland')!=self.command('dpkg-query','-W','-f=${Version}','kwin-dev'):
                raise ScrollCursorError('kwin-dev and kwin-wayland package versions must match.')
            # Query existing compositor before building; never change its renderer.
            if not re.search(r'Compositing Type:\s*OpenGL',self.command('qdbus6','org.kde.KWin','/KWin','org.kde.KWin.supportInformation'),re.I):
                raise ScrollCursorError('Wind Shift requires OpenGL compositing.')
            session=self.session_identity();envfile=self.safe_path(self.config/'plasma-workspace/env'/self.env_name)
            envtext='export QT_PLUGIN_PATH='+shlex.quote(str(self.plugin_root()))+'${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}\n'
            if envfile.exists() and envfile.read_text().strip()!=envtext.strip():raise ScrollCursorError('Existing Wind Shift environment file differs.')
            with tempfile.TemporaryDirectory(prefix='pars-wind-build-') as tmp:data=self._build(Path(tmp)/'build')
            if not binary_current(data):raise ScrollCursorError('Build capability verification failed.')
            def unchanged():
                self.safe_path(path)
                return (path.read_bytes() if path.exists() else None)==old and self.session_identity()==session
            if not unchanged():raise ScrollCursorError('Wind Shift or KWin changed during build; no update applied.')
            previous_receipt=self.receipt_path.read_bytes() if self.receipt_path.exists() else None
            backup=None
            if old is not None:
                backup=self.safe_path(self.native_state/(digest(old)+'.so.bak'))
                if backup.exists() and backup.read_bytes()!=old:raise ScrollCursorError('Existing backup differs.')
                if not backup.exists():atomic(backup,old)
                if backup.read_bytes()!=old:raise ScrollCursorError('Backup verification failed.')
            r={'session':session,'old_sha':digest(old) if old is not None else None,'new_sha':digest(data),'old_mode':path.stat().st_mode&0o777 if old is not None else None}
            from .cursor_scroll_upgrade import stage_bytes
            path.parent.mkdir(parents=True,exist_ok=True);envfile.parent.mkdir(parents=True,exist_ok=True)
            staged=stage_bytes(path,data,0o755);created_env=False;replaced=False;unloaded=False
            try:
                if not unchanged() or staged.read_bytes()!=data:raise ScrollCursorError('Library changed during staging.')
                self.safe_path(envfile)
                if envfile.exists() and envfile.read_text().strip()!=envtext.strip():raise ScrollCursorError('Wind Shift environment file changed during build.')
                # Do not call set_loaded(False): it would overwrite startup preference.
                if st.loaded:
                    self.dbus('unloadEffect',self.effect);unloaded=True
                    if self.loaded():raise ScrollCursorError('KWin refused to unload the old Wind Shift.')
                if not unchanged():raise ScrollCursorError('Library changed before replacement.')
                if not envfile.exists():
                    with envfile.open('x') as f:f.write(envtext)
                    created_env=True
                atomic(self.receipt_path,json.dumps(r).encode())
                if old is None:os.link(staged,path)
                else:os.replace(staged,path)
                replaced=True
                if path.read_bytes()!=data:raise ScrollCursorError('Installed Wind Shift verification failed.')
            except BaseException:
                if replaced:
                    if path.read_bytes()!=data:raise ScrollCursorError('Concurrent library change; inspect backup '+str(backup))
                    if old is None:path.unlink()
                    else:
                        restore=stage_bytes(path,old,r['old_mode']);os.replace(restore,path)
                if previous_receipt is None:self.receipt_path.unlink(missing_ok=True)
                else:atomic(self.receipt_path,previous_receipt)
                if created_env and envfile.read_text()==envtext:envfile.unlink()
                if unloaded and not self.loaded():
                    if self.dbus('loadEffect',self.effect).lower()!='true' or not self.loaded():raise ScrollCursorError('Original library restored; could not reload original runtime.')
                raise
            finally:staged.unlink(missing_ok=True)
            print('Wind Shift installed on disk; log out and back in before enabling. Startup preference unchanged.',flush=True)
            if backup:print('Original Wind Shift backup:',backup,flush=True)
    def rollback_native(self):
        """Explicit rollback of the last replacement only; never overwrite a drifted library."""
        if os.geteuid()==0:raise ScrollCursorError('Run as the normal desktop user, not root.')
        with self._lock() as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            r=self.receipt()
            if not r:raise ScrollCursorError('No Wind Shift update record.')
            path=self.safe_path(self.plugin_path())
            if not r['old_sha']:
                if not path.exists():
                    self.receipt_path.unlink();print('Interrupted fresh install record cleared; retry installation.',flush=True);return
                raise ScrollCursorError('No previous Wind Shift library to restore.')
            backup=self.safe_path(self.native_state/(r['old_sha']+'.so.bak'))
            old=backup.read_bytes()
            if digest(old)!=r['old_sha'] or not old.startswith(b'\x7fELF'):raise ScrollCursorError('Backup drift; rollback refused.')
            actual=digest(path.read_bytes())
            if actual==r['old_sha']:
                self.receipt_path.unlink();print('Original library is already intact; interrupted record cleared.',flush=True);return
            if actual!=r['new_sha']:raise ScrollCursorError('Installed library drift; rollback refused.')
            if not self.compatible():raise ScrollCursorError('KWin 6.3.6 Wayland required.')
            state=super().status()
            if state.error:raise ScrollCursorError(state.error)
            from .cursor_scroll_upgrade import stage_bytes
            staged=stage_bytes(path,old,r['old_mode']);new=path.read_bytes()
            try:
                if state.loaded:
                    self.dbus('unloadEffect',self.effect)
                    if self.loaded():raise ScrollCursorError('Could not unload Wind Shift.')
                if digest(path.read_bytes())!=r['new_sha']:raise ScrollCursorError('Concurrent library change.')
                os.replace(staged,path)
                if path.read_bytes()!=old:raise ScrollCursorError('Rollback readback failed.')
                self.receipt_path.unlink()
            except BaseException:
                if path.read_bytes()==old:
                    restore=stage_bytes(path,new,0o755);os.replace(restore,path)
                raise
            finally:staged.unlink(missing_ok=True)
            print('Previous Wind Shift library restored. Log out and back in; startup preference unchanged.',flush=True)
