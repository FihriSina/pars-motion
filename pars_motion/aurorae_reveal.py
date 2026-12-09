"""Experimental Aurorae reveal. Optional discrete top-border collapse; no kwinrc writes.

The stock SVG renderer is copied from the installed KWin package, not bundled.
KWin 6.3.6 resolves this renderer using QStandardPaths::GenericDataLocation.
A user-local override is staged only by explicit opt-in, and is removed on opt-out.
"""
from __future__ import annotations

import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from .engine import atomic
from .titlebar import TitlebarManager as LegacyManager, TitlebarError, PLUGIN, DEFAULTS, validated

AURORAE = 'org.kde.kwin.aurorae'
SYSTEM_SOURCE = Path('/usr/share/kwin/aurorae')
MARKER = '// Pars Motion: Aurorae reveal v6'
GEOMETRY_FILES = {'parsgeometry/qmldir', 'parsgeometry/libparsgeometry.so'}

def needs_geometry(settings):
    return settings['collapse_header'] and not settings['only_maximized']

def overlay_name(name):
    return isinstance(name, str) and (name in GEOMETRY_FILES or (Path(name).name == name and (name.endswith('.qml') or name == 'qmldir')))
REVEAL_DEFAULTS = {**DEFAULTS, 'collapse_header': True}


def reveal_settings(duration=240, delay=750, only_maximized=True, exceptions='', collapse_header=True):
    if type(collapse_header) is not bool:
        raise TitlebarError('Invalid collapse-header setting.')
    return {**validated(duration, delay, only_maximized, exceptions), 'collapse_header': collapse_header}
RECEIPT = '.pars-motion-reveal.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise TitlebarError('Unrecognized Aurorae source anchor: '+anchor.strip().splitlines()[0])
    return text.replace(anchor, replacement, 1)


def patch_qml(source, **settings):
    """Preserve native controls; collapse the top border only when snapped or maximized."""
    settings = reveal_settings(**settings)
    if MARKER in source or 'parsReveal' in source:
        raise TitlebarError('Aurorae source is already modified.')
    # The actual KWin 6.3.6 SVG source must have these unmodified border bindings.
    for anchor in ('borders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTop);});',
                   'maximizedBorders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTopMaximized);});',
                   'decoration.installTitleItem(titleRect);', 'property bool animate: false',
                   'property alias decorationMask: maskItem.mask',
                   'id: decorationActive\n', 'id: decorationMaximized\n', 'id: maskItem\n'):
        if source.count(anchor) != 1:
            raise TitlebarError('Unsupported Aurorae renderer; no override created.')
    # windowClass is not a Q_PROPERTY in KDecoration3 6.3.6. Match captions,
    # not an invented application-class property. Patterns are literal glob syntax.
    patterns = []
    for pattern in settings['exceptions'].split(';'):
        if pattern:
            regex = ''.join('.*' if c == '*' else '.' if c == '?' else re.escape(c) for c in pattern)
            patterns.append('^'+regex+'$')
    regexes = json.dumps(patterns, ensure_ascii=True)
    max_only = 'true' if settings['only_maximized'] else 'false'
    collapse = 'true' if settings['collapse_header'] else 'false'
    native = needs_geometry(settings)
    code = '''
    %s
    readonly property bool parsRevealOnlyMaximized: %s
    readonly property bool parsRevealCollapseHeader: %s
    readonly property var parsRevealPatterns: %s
    readonly property bool parsRevealExcluded: parsRevealMatches(decoration.client.caption)
    function parsRevealMatches(captionText) {
        for (var i = 0; i < parsRevealPatterns.length; ++i) {
            if (new RegExp(parsRevealPatterns[i], "i").test(captionText)) return true;
        }
        return false;
    }
    readonly property bool parsRevealEligible: (!parsRevealOnlyMaximized || decoration.client.maximized)
        && !decoration.client.shaded && !decoration.client.modal
        && decoration.client.width >= 240 && decoration.client.height >= 120
        && !parsRevealExcluded
    // The full border is restored before revealing, and reduced only after
    // the hide animation completes. Do not animate the integer border size.
    readonly property int parsRevealNormalFullTop: Math.max(0, auroraeTheme.borderTop)
    readonly property int parsRevealMaxFullTop: Math.max(0, auroraeTheme.borderTopMaximized)
    readonly property int parsRevealFullTop: decoration.client.maximized ? parsRevealMaxFullTop : parsRevealNormalFullTop
    // Never slide away a theme's functional side/bottom borders. On bordered
    // normal windows use visual-only animation instead of damaging the frame.
    readonly property bool parsRevealBorderless: decoration.client.maximized
        ? (auroraeTheme.borderLeftMaximized <= 0 && auroraeTheme.borderRightMaximized <= 0 && auroraeTheme.borderBottomMaximized <= 0)
        : (auroraeTheme.borderLeft <= 0 && auroraeTheme.borderRight <= 0 && auroraeTheme.borderBottom <= 0)
    // Real tiles/maximization or verified perpendicular screen-edge contact.
    // Unknown geometry fails closed; a single touching edge is not enough.
    readonly property bool parsRevealDocked: decoration.client.maximized
        || decoration.client.maximizedVertically
        || ((decoration.client.adjacentScreenEdges & (Qt.TopEdge | Qt.LeftEdge | Qt.RightEdge | Qt.BottomEdge)) !== 0)
        || parsRevealCorner
    readonly property bool parsRevealCanHideBackground: parsRevealEligible
        && parsRevealFullTop > 3 && parsRevealBorderless
    readonly property bool parsRevealCanCollapse: parsRevealCollapseHeader
        && parsRevealCanHideBackground && parsRevealDocked
    property bool parsRevealCollapsed: false
    property bool parsRevealShown: true
    readonly property int parsRevealTop: parsRevealCanCollapse && parsRevealCollapsed ? 3 : parsRevealFullTop
    readonly property int parsRevealNormalTop: !decoration.client.maximized ? parsRevealTop : parsRevealNormalFullTop
    readonly property int parsRevealMaxTop: decoration.client.maximized ? parsRevealTop : parsRevealMaxFullTop
    property real parsRevealProgress: (!parsRevealEligible || parsRevealShown) ? 1.0 : 0.0
    readonly property real parsRevealOffset: -(parsRevealCanHideBackground ? parsRevealFullTop : Math.min(12, titleRect.height * 0.5)) * (1.0 - parsRevealProgress)
    readonly property real parsRevealBackgroundOpacity: parsRevealCanHideBackground ? parsRevealProgress : 1.0
    readonly property real parsRevealBackgroundOffset: parsRevealCanHideBackground ? parsRevealOffset : 0
    // KWin's Aurorae C++ reads this mask independently of the SVG opacity.
    // Clear it when the entire borderless header is hidden. For non-maximized
    // windows updateBlur() converts an undefined QVariant into an empty QRegion.
    // On maximized windows the stock C++ ignores the mask and uses the frame rect;
    // the collapsed 3px strip may therefore still receive a little blur.
    readonly property bool parsRevealMaskVisible: !parsRevealCanHideBackground || parsRevealProgress > 0.001
    function parsRevealShow() {
        parsRevealCollapsed = false;
        parsRevealShown = true;
    }
    function parsRevealCommitHidden() {
        if (root.animate && parsRevealCanCollapse && !parsRevealShown && parsRevealProgress <= 0.0
                && parsRevealHover && !parsRevealHover.hovered && !decoration.client.applicationMenuActive) {
            parsRevealCollapsed = true;
        }
    }
    onParsRevealProgressChanged: parsRevealCommitHidden()
    onParsRevealCanCollapseChanged: {
        if (!parsRevealCanCollapse) parsRevealCollapsed = false;
    }
    // Changing snap state while hidden must never inherit a collapsed border.
    // Show briefly and start a fresh delay using the new geometry.
    onParsRevealDockedChanged: {
        if (root.animate) {
            parsRevealShow();
            parsRevealRefresh();
        }
    }
    Behavior on parsRevealProgress {
        enabled: root.animate
        NumberAnimation { duration: %d; easing.type: root.parsRevealShown ? Easing.OutCubic : Easing.InOutCubic }
    }
    function parsRevealRefresh() {
        if (!parsRevealTimer || !parsRevealHover) return;
        if (!parsRevealEligible || parsRevealHover.hovered || decoration.client.applicationMenuActive) {
            parsRevealTimer.stop();
            parsRevealShow();
        } else {
            parsRevealTimer.restart();
        }
    }
    onParsRevealEligibleChanged: parsRevealRefresh()
    Connections {
        target: decoration.client
        function onApplicationMenuActiveChanged() { root.parsRevealRefresh(); }
        function onMaximizedChanged() {
            root.parsRevealShow();
            root.parsRevealRefresh();
        }
    }
    Timer {
        id: parsRevealTimer
        interval: %d
        repeat: false
        onTriggered: {
            if (root.parsRevealEligible && !parsRevealHover.hovered && !decoration.client.applicationMenuActive)
                root.parsRevealShown = false;
        }
    }
    // Passive pointer observation: the existing title and buttons still own presses.
    // Its top edge remains fixed; in collapsed mode the 3px strip still receives hover.
    Item {
        id: parsRevealZone
        z: 100
        x: 0
        y: decoration.client.maximized ? 0 : root.padding.top
        width: root.width
        height: Math.max(0, decoration.client.maximized ? root.parsRevealMaxTop : root.parsRevealNormalTop)
        HoverHandler {
            id: parsRevealHover
            blocking: false
            onHoveredChanged: root.parsRevealRefresh()
        }
    }
''' % (MARKER,max_only,collapse,regexes,settings['duration'],settings['delay'])
    if native:
        code += "\n    PG.EdgeProbe { id: parsGeometry; sourceDecoration: decoration }\n    readonly property bool parsRevealCorner: parsGeometry.corner\n"
        source = once(source, 'import QtQuick\n', 'import QtQuick\nimport "parsgeometry" as PG\n')
    else:
        code += "\n    readonly property bool parsRevealCorner: false\n"
    result = once(source, '    property bool animate: false\n', '    property bool animate: false\n'+code)
    result = once(result, '    property alias decorationMask: maskItem.mask',
                  '    property var decorationMask: root.parsRevealMaskVisible ? maskItem.mask : undefined')
    result = once(result, '        root.animate = true;\n', '        root.animate = true;\n        root.parsRevealRefresh();\n')
    result = once(result,
                  'borders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTop);});',
                  'borders.top    = Qt.binding(function() { return root.parsRevealNormalTop;});')
    result = once(result,
                  'maximizedBorders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTopMaximized);});',
                  'maximizedBorders.top    = Qt.binding(function() { return root.parsRevealMaxTop;});')
    # Retain each original theme's own active/inactive opacity binding. Only
    # maximized full-collapse mode animates these background layers. The two
    # ordinary frame layers also cover themes without a maximized SVG prefix.
    for name, expression in (
        ('decorationActive', 'shown ? 1 : 0'),
        ('decorationInactive', '(!decoration.client.active && backgroundSvg.supportsInactive) ? 1 : 0'),
        ('decorationMaximized', 'shown ? 1 : 0'),
        ('decorationMaximizedInactive', '(!decoration.client.active && decoration.client.maximized && backgroundSvg.supportsMaximizedInactive) ? 1 : 0'),
    ):
        start = result.index('        id: '+name+'\n') if result.count('        id: '+name+'\n') == 1 else -1
        if start < 0:
            raise TitlebarError('Unsupported Aurorae background: '+name)
        end = result.find('\n    }',start)
        if end < 0:
            raise TitlebarError('Unsupported Aurorae background block: '+name)
        block = result[start:end]
        # The native active/inactive opacity Behavior is retained for normal
        # windows. It must not double-ease the already animated reveal phase.
        block = once(block, '        opacity: '+expression+'\n',
                     '        opacity: ('+expression+') * root.parsRevealBackgroundOpacity\n'
                     '        transform: Translate { y: root.parsRevealBackgroundOffset }\n')
        block = once(block, '            enabled: root.animate\n',
                     '            enabled: root.animate && !root.parsRevealCanHideBackground\n')
        result = result[:start]+block+result[end:]
    for name in ('leftButtonGroup','rightButtonGroup','caption'):
        anchor = '        id: '+name+'\n'
        controls = ('        opacity: root.parsRevealProgress\n'
                    '        visible: root.parsRevealProgress > 0.001\n'
                    '        transform: Translate { y: root.parsRevealOffset }\n')
        # The buttons remain native, with their existing ordering and actions.
        # A fully hidden control cannot receive clicks. During reveal, its actual
        # translated visible position (not an invisible overlay) is interactive.
        result = once(result,anchor,anchor+controls)
    return result


class AuroraeRevealManager(LegacyManager):
    """User-only, next-login overlay; old native plugin can only be restored/disabled."""
    def __init__(self,*args,source_dir=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.source_dir=Path(source_dir or SYSTEM_SOURCE)
        data=Path(self.env.get('XDG_DATA_HOME') or self.home/'.local/share')
        self.overlay=data/'kwin/aurorae'

    def preferences(self):
        base = super().preferences()
        if not self.settings_path.exists():
            return {**base, 'collapse_header': True}
        c = configparser.ConfigParser(interpolation=None)
        try:
            c.read(self.settings_path, encoding='utf-8')
            return reveal_settings(**base, collapse_header=c['Reveal'].getboolean('collapse_header', True))
        except (ValueError, KeyError, configparser.Error) as exc:
            raise TitlebarError('Invalid Aurorae reveal preferences.') from exc

    def _legacy(self):
        return self._read_json(self.record) is not None or self._read_key('library')==PLUGIN

    def _overlay_path(self):
        if not self.overlay.is_absolute() or not self.overlay.is_relative_to(self.home):
            raise TitlebarError('Aurorae override must be inside the user home directory.')
        return self.safe(self.overlay)

    def _source(self):
        p=self.source_dir
        if not p.is_dir(): raise TitlebarError('Installed Aurorae renderer not found.')
        names={x.name:x for x in p.iterdir() if x.suffix=='.qml' or x.name=='qmldir'}
        if not {'aurorae.qml','Decoration.qml','AuroraeButtonGroup.qml','AuroraeButton.qml','AuroraeMaximizeButton.qml','DecorationButton.qml','MenuButton.qml','AppMenuButton.qml'} <= names.keys():
            raise TitlebarError('Installed Aurorae renderer is incomplete.')
        if any(not x.is_file() or x.is_symlink() for x in names.values()):
            raise TitlebarError('Unrecognized Aurorae renderer file.')
        return {name:x.read_bytes() for name,x in names.items()}

    def _formatter(self):
        for candidate in ('/usr/lib/qt6/bin/qmlformat','/usr/lib/qt6/bin/qmlformat6',shutil.which('qmlformat6')):
            if candidate and Path(candidate).is_file() and os.access(candidate,os.X_OK):return candidate
        raise TitlebarError('Qt 6 qmlformat not found. Install the matching qt6-declarative-dev-tools package before enabling.')

    def _check_eligible(self):
        if not self.compatible():raise TitlebarError('KWin 6.3.6 Wayland required.')
        if self._legacy():raise TitlebarError('Disable the previous native Pars Reveal first.')
        if self._read_key('NoPlugin','false').lower()=='true':raise TitlebarError('Window decorations are disabled.')
        if self._read_key('library')!=AURORAE or not self._read_key('theme','').startswith('__aurorae__svg__'):
            raise TitlebarError('An existing Aurorae SVG decoration is required. The current theme is not changed.')
        self._overlay_path()

    def _geometry_payload(self):
        # Build and test in a separate process before touching the active overlay.
        source=Path(__file__).resolve().parent/'reveal_geometry_native'
        with tempfile.TemporaryDirectory(prefix='pars-reveal-geometry-') as d:
            tmp=Path(d);build=tmp/'build';module=tmp/'parsgeometry';module.mkdir()
            try:
                self.command('cmake','-S',source,'-B',build,'-DCMAKE_BUILD_TYPE=Release',timeout=120)
                self.command('cmake','--build',build,'--parallel','2',timeout=180)
            except RuntimeError as exc:
                raise TitlebarError('Edge detection build failed (matching Qt 6 Qml development files required, e.g. qt6-declarative-dev). Previous Reveal unchanged: '+str(exc)) from exc
            library=build/'libparsgeometry.so';probe=build/'parsgeometry-probe'
            if not library.is_file() or not probe.is_file() or not library.read_bytes().startswith(b'\x7fELF'):
                raise TitlebarError('Geometry module build incomplete.')
            qmldir=b'plugin parsgeometry\n'
            (module/'qmldir').write_bytes(qmldir)
            shutil.copyfile(library,module/'libparsgeometry.so')
            self.command(probe,tmp,timeout=20)
            return {'parsgeometry/qmldir':qmldir,'parsgeometry/libparsgeometry.so':library.read_bytes()}

    def _payload(self, settings, include_native=False):
        originals=self._source()
        modified=patch_qml(originals['aurorae.qml'].decode('utf-8'),**settings).encode('utf-8')
        native=self._geometry_payload() if include_native and needs_geometry(settings) else {}
        return {**originals,'aurorae.qml':modified,**native},{n:digest(b) for n,b in originals.items()}

    def _verify_overlay(self):
        p=self._overlay_path()
        if not p.exists():return None
        if not p.is_dir():raise TitlebarError('An existing Aurorae override was not created by Pars Motion.')
        receipt=self._read_json(p/RECEIPT)
        if not isinstance(receipt,dict) or receipt.get('version')!=1 or not isinstance(receipt.get('files'),dict):
            raise TitlebarError('An existing Aurorae override is not managed; it will not be overwritten.')
        hashes=receipt['files']
        if not hashes or 'aurorae.qml' not in hashes or any(not overlay_name(name) for name in hashes):
            raise TitlebarError('Invalid Aurorae override receipt.')
        expected=set(hashes)|{RECEIPT}
        if expected & GEOMETRY_FILES:
            if not GEOMETRY_FILES <= expected:raise TitlebarError('Incomplete geometry module receipt.')
            expected.add('parsgeometry')
        actual=set()
        for entry in p.iterdir():
            self.safe(entry);actual.add(entry.name)
            if entry.name=='parsgeometry' and entry.is_dir():
                for child in entry.iterdir():
                    self.safe(child);actual.add('parsgeometry/'+child.name)
        if actual!=expected:
            raise TitlebarError('Aurorae override contains external files; restore manually.')
        for name,wanted in hashes.items():
            f=self.safe(p/name)
            if not f.is_file() or digest(f.read_bytes())!=wanted:
                raise TitlebarError('Aurorae override changed outside Pars Motion; restore manually.')
        return receipt

    def _syntax_check(self, payload):
        formatter=self._formatter()
        with tempfile.TemporaryDirectory(prefix='pars-reveal-qml-') as d:
            for name,data in payload.items():
                f=Path(d)/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
            # qmlformat parses the QML; this does not instantiate KWin's private context.
            self.command(formatter,Path(d)/'aurorae.qml',timeout=30)

    def status(self):
        out={'compatible':False,'installed':False,'configured':False,'active':False,
             'pending_login':False,'recoverable':False,'legacy':False,
             'backend':'aurorae-reveal','live_confirmation':'not-measured',
             'settings':REVEAL_DEFAULTS.copy(),'needs_update':False,'error':''}
        try:
            out['settings']=self.preferences()
            out['legacy']=self._legacy()
            if out['legacy']:
                out['recoverable']=True
                out['error']='Previous native Reveal must be disabled/restored first.'
                return out
            p=self._overlay_path()
            if p.exists():
                out['recoverable']=True
                r=self._verify_overlay()
                out.update(configured=True,installed=True,pending_login=True,needs_update=r.get('revision')!=MARKER,applied_settings={**r.get('settings', {}), 'collapse_header': r.get('settings', {}).get('collapse_header', False)})
            out['compatible']=self.compatible()
            if not out['compatible']:return out
            self._check_eligible()
            if not out['configured']:
                self._payload(out['settings']);self._formatter()
                out['installed']=True  # compatible local renderer; no native build
            elif {n:digest(b) for n,b in self._source().items()}!=r.get('source_files'):
                out['error']='The system Aurorae renderer has changed. Disable the override before upgrading/re-enabling.'
        except (RuntimeError,OSError,ValueError) as e:out['error']=str(e)
        return out

    def install(self):
        # Retain the CLI action name for compatibility; no filesystem installation.
        self._check_eligible()
        if self._overlay_path().exists():raise TitlebarError('Disable the existing override before checking a new one.')
        payload,_=self._payload(self.preferences(),include_native=True)
        self._syntax_check(payload)
        print('Aurorae compatibility and QML syntax check passed. No override installed.')
        return self.status()

    def configure(self,**settings):
        settings=reveal_settings(**settings)
        with self.lock():
            if self._legacy():raise TitlebarError('Disable previous native Reveal first.')
            if self._overlay_path().exists():
                return self._prepare_overlay(settings, replace=True)
            self._write_preferences(settings)
            return self.status()

    def _prepare_overlay(self,settings,replace=False):
        self._check_eligible();p=self._overlay_path()
        old=self._verify_overlay() if p.exists() else None
        if old is not None and not replace:
            raise TitlebarError('Existing Aurorae override; use configure to update it.')
        payload,source_files=self._payload(settings,include_native=True)
        if old is not None and old.get('source_files')!=source_files:
            raise TitlebarError('System Aurorae renderer changed. Disable the override before updating.')
        self._syntax_check(payload)
        p.parent.mkdir(parents=True,exist_ok=True)
        stage=Path(tempfile.mkdtemp(prefix='.pars-reveal-',dir=p.parent))
        backup=None;installed=False
        preferences=self.safe(self.settings_path)
        previous=preferences.read_bytes() if preferences.exists() else None
        try:
            for name,data in payload.items():
                f=stage/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
            (stage/RECEIPT).write_text(json.dumps({'version':1,'revision':MARKER,'source_files':source_files,'settings':settings,'files':{n:digest(b) for n,b in payload.items()}},indent=2))
            if old is not None:
                if self._verify_overlay()!=old:raise TitlebarError('Aurorae override changed during preparation.')
                backup=Path(tempfile.mkdtemp(prefix='aurorae-before-update-',dir=self.state))/'aurorae'
                os.rename(p,backup)
            elif p.exists() or p.is_symlink():
                raise TitlebarError('Aurorae override appeared during preparation.')
            os.rename(stage,p);installed=True
            self._write_preferences(settings)
        except BaseException:
            if installed:
                # Only remove the verified staged copy, not an external replacement.
                self._verify_overlay()
                os.rename(p,stage)
            if backup is not None and backup.exists() and not p.exists() and not p.is_symlink():
                os.rename(backup,p)
            if installed:
                if previous is None:preferences.unlink(missing_ok=True)
                else:atomic(preferences,previous)
            raise
        finally:
            if stage.exists():shutil.rmtree(stage)
        print('Aurorae override prepared for next login. Live animation not verified. No current theme changed.')
        return self.status()

    def enable(self,**settings):
        settings=reveal_settings(**settings)
        with self.lock():
            return self._prepare_overlay(settings)

    def disable(self):
        if self._legacy():
            super().disable()
        with self.lock():
            p=self._overlay_path()
            if p.exists():
                self._verify_overlay()
                # Move the entire verified override out of QStandardPaths first.
                backup=Path(tempfile.mkdtemp(prefix='aurorae-disabled-',dir=self.state))
                os.rename(p,backup/'aurorae')
                print('Managed override removed from the lookup path. Log out and in to restore stock Aurorae.')
            return self.status()
