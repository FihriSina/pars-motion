"""One explicit native maintenance path; never silently activate or install effects."""
from dataclasses import asdict
from pathlib import Path
import shutil
from . import __version__
from .cursor_scroll_upgrade import scroll_pair_status, upgrade_cursor_scroll
from .scroll_cursor import ScrollCursorError
from .wind_shift import STYLES


def report(shake,capsule,wind):
    pair=scroll_pair_status(shake,capsule)
    for controller in (shake,capsule):
        entry=pair['effects'][controller.effect]
        if entry['compatible'] and not entry['error']:
            try:entry['path']=str(controller.plugin_path())
            except (OSError,ScrollCursorError) as exc:entry['error']=str(exc)
    st=wind.status();w=asdict(st)
    if st.compatible and not st.error:
        try:
            w['path']=str(wind.plugin_path())
            if st.loaded:
                # KWin exposes the live Q_PROPERTY values, not a disk guess.
                support=wind.dbus('supportInformation',wind.effect)
                for line in support.splitlines():
                    key,_,value=line.partition(':')
                    if key in ('windArtworkRevision','windOrganicRevision','organicWindActive','organicWindUploads','windStyleCount','activeWindStyle','windGestureCount','windVisibleFrames','windPaintFrames'):
                        w[key]=value.strip()
        except (OSError,ScrollCursorError) as exc:w['error']=str(exc)
    try:w['settings']=wind.settings()
    except (OSError,ScrollCursorError,ValueError) as exc:w['settings_error']=str(exc)
    return {'app_version':__version__,'app_source':str(Path(__file__).resolve().parent),'path_command':shutil.which('pars-motion'), 'wind_styles':dict(STYLES),'cursor':pair,'wind':w}


def update_existing(shake,capsule,wind):
    """Return errors separately; never install missing optional effects or reset preferences."""
    errors=[]
    try:
        states=[c.status() for c in (shake,capsule)]
        if any(s.error for s in states):raise ScrollCursorError('; '.join(s.error for s in states if s.error))
        if any(s.installed or s.available for s in states):upgrade_cursor_scroll(shake,capsule,require_shake=False)
        else:print('Cursor plugins not installed; skipped.',flush=True)
    except (OSError,ScrollCursorError,ValueError) as exc:errors.append('Cursor: '+str(exc))
    try:
        state=wind.status()
        if state.error:raise ScrollCursorError(state.error)
        if state.installed or state.available:wind.install()
        else:print('Wind Shift not installed; skipped.',flush=True)
    except (OSError,ScrollCursorError,ValueError) as exc:errors.append('Wind Shift: '+str(exc))
    return errors
