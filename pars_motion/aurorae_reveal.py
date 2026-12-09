"""Experimental Aurorae visual-only reveal. Never change decoration geometry or kwinrc.

The stock SVG renderer is copied from the installed KWin package, not bundled.
KWin 6.3.6 resolves this renderer using QStandardPaths::GenericDataLocation.
A user-local override is staged only by explicit opt-in, and is removed on opt-out.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from .titlebar import TitlebarManager as LegacyManager, TitlebarError, PLUGIN, DEFAULTS, validated

AURORAE = 'org.kde.kwin.aurorae'
SYSTEM_SOURCE = Path('/usr/share/kwin/aurorae')
MARKER = '// Pars Motion: visual-only Aurorae reveal v1'
RECEIPT = '.pars-motion-reveal.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise TitlebarError('Unrecognized Aurorae source anchor: '+anchor.strip().splitlines()[0])
    return text.replace(anchor, replacement, 1)


def patch_qml(source, **settings):
    """Change only the visual controls. Keep the native hit rectangle and all borders."""
    settings = validated(**settings)
    if MARKER in source or 'parsReveal' in source:
        raise TitlebarError('Aurorae source is already modified.')
    # The actual KWin 6.3.6 SVG source must have these unmodified border bindings.
    for anchor in ('borders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTop);});',
                   'maximizedBorders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTopMaximized);});',
                   'decoration.installTitleItem(titleRect);', 'property bool animate: false',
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
    code = '''
    %s
    readonly property bool parsRevealOnlyMaximized: %s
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
    property bool parsRevealShown: true
    property real parsRevealProgress: (!parsRevealEligible || parsRevealShown) ? 1.0 : 0.0
    readonly property real parsRevealOffset: -Math.min(12, titleRect.height * 0.5) * (1.0 - parsRevealProgress)
    Behavior on parsRevealProgress {
        enabled: root.animate
        NumberAnimation { duration: %d; easing.type: Easing.InOutCubic }
    }
    function parsRevealRefresh() {
        if (!parsRevealTimer || !parsRevealHover) return;
        if (!parsRevealEligible || parsRevealHover.hovered || decoration.client.applicationMenuActive) {
            parsRevealTimer.stop();
            parsRevealShown = true;
        } else {
            parsRevealTimer.restart();
        }
    }
    onParsRevealEligibleChanged: parsRevealRefresh()
    Connections {
        target: decoration.client
        function onApplicationMenuActiveChanged() { root.parsRevealRefresh(); }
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
    // This zone never moves when the buttons animate; no resize feedback loop.
    Item {
        id: parsRevealZone
        z: 100
        x: 0
        y: decoration.client.maximized ? 0 : root.padding.top
        width: root.width
        height: Math.max(0, titleRect.height)
        HoverHandler {
            id: parsRevealHover
            blocking: false
            onHoveredChanged: root.parsRevealRefresh()
        }
    }
''' % (MARKER,max_only,regexes,settings['duration'],settings['delay'])
    result = once(source, '    property bool animate: false\n', '    property bool animate: false\n'+code)
    result = once(result, '        root.animate = true;\n', '        root.animate = true;\n        root.parsRevealRefresh();\n')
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

    def _payload(self, settings):
        originals=self._source()
        modified=patch_qml(originals['aurorae.qml'].decode('utf-8'),**settings).encode('utf-8')
        return {**originals,'aurorae.qml':modified},{n:digest(b) for n,b in originals.items()}

    def _verify_overlay(self):
        p=self._overlay_path()
        if not p.exists():return None
        if not p.is_dir():raise TitlebarError('An existing Aurorae override was not created by Pars Motion.')
        receipt=self._read_json(p/RECEIPT)
        if not isinstance(receipt,dict) or receipt.get('version')!=1 or not isinstance(receipt.get('files'),dict):
            raise TitlebarError('An existing Aurorae override is not managed; it will not be overwritten.')
        hashes=receipt['files']
        if not hashes or 'aurorae.qml' not in hashes or any(not isinstance(name,str) or (not name.endswith('.qml') and name!='qmldir') or Path(name).name!=name for name in hashes):
            raise TitlebarError('Invalid Aurorae override receipt.')
        if {x.name for x in p.iterdir()} != set(hashes)|{RECEIPT}:
            raise TitlebarError('Aurorae override contains external files; restore manually.')
        for name,wanted in hashes.items():
            f=self.safe(p/name)
            if not f.is_file() or digest(f.read_bytes())!=wanted:
                raise TitlebarError('Aurorae override changed outside Pars Motion; restore manually.')
        return receipt

    def _syntax_check(self, payload):
        formatter=self._formatter()
        with tempfile.TemporaryDirectory(prefix='pars-reveal-qml-') as d:
            for name,data in payload.items(): (Path(d)/name).write_bytes(data)
            # qmlformat parses the QML; this does not instantiate KWin's private context.
            self.command(formatter,Path(d)/'aurorae.qml',timeout=30)

    def status(self):
        out={'compatible':False,'installed':False,'configured':False,'active':False,
             'pending_login':False,'recoverable':False,'legacy':False,
             'backend':'aurorae-visual-only','live_confirmation':'not-measured',
             'settings':DEFAULTS.copy(),'error':''}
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
                out.update(configured=True,installed=True,pending_login=True,applied_settings=r.get('settings'))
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
        payload,_=self._payload(self.preferences())
        self._syntax_check(payload)
        print('Aurorae compatibility and QML syntax check passed. No override installed.')
        return self.status()

    def configure(self,**settings):
        settings=validated(**settings)
        with self.lock():
            if self._overlay_path().exists():raise TitlebarError('Disable the overlay before changing settings; then enable again and log in.')
            if self._legacy():raise TitlebarError('Disable previous native Reveal first.')
            self._write_preferences(settings)
            return self.status()

    def enable(self,**settings):
        settings=validated(**settings)
        with self.lock():
            self._check_eligible();p=self._overlay_path()
            if p.exists():raise TitlebarError('Existing Aurorae override; disable first. Nothing overwritten.')
            payload,source_files=self._payload(settings)
            self._syntax_check(payload)
            p.parent.mkdir(parents=True,exist_ok=True)
            stage=Path(tempfile.mkdtemp(prefix='.pars-reveal-',dir=p.parent))
            try:
                for name,data in payload.items():(stage/name).write_bytes(data)
                (stage/RECEIPT).write_text(json.dumps({'version':1,'source_files':source_files,'settings':settings,'files':{n:digest(b) for n,b in payload.items()}},indent=2))
                self._write_preferences(settings)
                # Refuse externally created overrides, including empty directories.
                if p.exists() or p.is_symlink():raise TitlebarError('Aurorae override appeared during preparation.')
                os.rename(stage,p)
            finally:
                if stage.exists():shutil.rmtree(stage)
            print('Aurorae override prepared for next login. Live animation not verified. No current theme changed.')
            return self.status()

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
