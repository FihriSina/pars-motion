"""Scoped visual skin for the installed KDE Control Station, not a replacement applet.

The widget's models, layout, actions and page navigation remain upstream code.
Only known visual anchors are changed; unknown source shapes fail before writes.
Plasma's existing popup frame supplies compositor blur when the theme enables it.
V2 adjusts only that popup frame opacity, leaving its blur mask and input intact.
"""
from __future__ import annotations
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .patches import CONTROL, PatchError

FILES = ('FullRepresentation.qml', 'lib/Card.qml', 'lib/CardButton.qml',
         'lib/Icon.qml', 'lib/Slider.qml')
KEYS = tuple('user/' + CONTROL + name for name in FILES)
MARKER = 'PARS_MOTION_CONTROL_GLASS_V2'
MARKER_PREFIX = 'PARS_MOTION_CONTROL_GLASS_V'


def _once(text, pattern, replacement, name):
    regex = re.compile(pattern, re.M)
    matches = list(regex.finditer(text))
    if len(matches) != 1:
        raise PatchError(f'Control Station glass: incompatible source anchor {name} ({len(matches)} matches).')
    return regex.sub(replacement, text, count=1)


def _object(text, kind, ident, transform):
    # Match the native component's own indentation and complete id-bearing object.
    # Fail closed rather than guessing a brace in a JS handler or arbitrary QML.
    p = (r'^([ \t]*)' + re.escape(kind) + r'\s*\{[ \t]*\n'
         r'[ \t]*id:\s*' + re.escape(ident) + r';?[ \t]*\n'
         r'[\s\S]*?^\1\}[ \t]*(?=\n|$)')
    return _once(text, p, lambda m: transform(m.group(0)), ident)


def _line(text, prop, value, name):
    return _once(text, r'^([ \t]*)' + re.escape(prop) + r':[ \t]*[^\n]*$',
                 lambda m: m[1] + prop + ': ' + value, name)


def _binding(text, prop, next_prop, value, name):
    # Multiline bindings use a strictly identified following property.
    p = (r'^([ \t]*)' + re.escape(prop) + r':[ \t]*[\s\S]*?'
         r'(?=^\1' + re.escape(next_prop) + r':)')
    return _once(text, p, lambda m: m[1] + prop + ': ' + value + '\n', name)


# Pure selector: the Plasma 6.3.6 AppletPopup is a PlasmaWindow, whose
# DialogBackground is a direct sibling of mainItem. Its mask is independent
# of its QQuickItem opacity. Never search other windows or arbitrary rectangles.
FRAME_SELECTOR = r'''
    function parsGlassFindNativeFrame(win, item) {
        if (!win || !/(^|::)AppletPopup\(/.test(String(win)) || !win.contentItem || !win.mainItem || !win.contentItem.children)
            return null;
        var ancestor = item;
        // Allow a native wrapper around the full representation, but not the panel.
        for (var depth = 0; ancestor && ancestor !== win.mainItem && depth < 16; ++depth)
            ancestor = ancestor.parent;
        if (ancestor !== win.mainItem)
            return null;
        var kids = win.contentItem.children;
        var found = null;
        for (var i = 0; i < kids.length; ++i) {
            var child = kids[i];
            if (child !== win.mainItem && /(^|::)DialogBackground\(/.test(String(child))) {
                if (found !== null) return null;
                found = child;
            }
        }
        return found;
    }
'''


def _full(text):
    # The native mask, margins, focus, placement and shadows remain intact.
    # The frame's class is private in libplasma; fail closed if it differs.
    # No visibility toggles, window opacity changes, capture or global theme edits.
    if not re.search(r'^import QtQuick\.Window(?:[ \t]|$)', text, re.M):
        text = 'import QtQuick.Window 2.15\n' + text
    if not re.search(r'^import QtQml(?:[ \t]|$)', text, re.M):
        text = 'import QtQml 2.15\n' + text
    return _once(text, r'^([ \t]*)id:\s*fullRep[ \t]*$', lambda m: m[0] + '''

    // PARS_MOTION_CONTROL_GLASS_V2: reveal the native compositor-blurred backdrop.
    // Only the matched popup background item becomes translucent; controls stay opaque.
''' + FRAME_SELECTOR + '''
    readonly property Item parsGlassNativeFrame: parsGlassFindNativeFrame(fullRep.Window.window, fullRep)
    Binding {
        target: fullRep.parsGlassNativeFrame
        property: "opacity"
        value: root.enableTransparency ? Math.max(0.30, Math.min(0.74, root.transparencyLevel / 100)) : 0.42
        when: fullRep.parsGlassNativeFrame !== null && fullRep.expanded
        restoreMode: Binding.RestoreBindingOrValue
    }
    onParsGlassNativeFrameChanged: {
        if (parsGlassNativeFrame !== null)
            console.info("PARS_MOTION_CONTROL_GLASS_FRAME_MATCH V2")
    }
    // No redundant inner frame: the native rounded outline remains.
''', 'full representation')


def _card(text):
    # Preserve the existing alias customBgColor, filled/flat states, sizing,
    # shadowWidget geometry, overflow mouse area and editable layout.
    if not re.search(r'property\s+bool\s+filled\s*:', text):
        raise PatchError('Control Station glass: incompatible source filled property.')
    def bg(block):
        block = _binding(block, 'color', 'border.color',
            '!filled ? "transparent" : Qt.rgba(root.themeBgColor.r, root.themeBgColor.g, root.themeBgColor.b, root.enableTransparency ? Math.max(0.08, Math.min(0.30, root.transparencyLevel / 200)) : 0.16)', 'card fill')
        block = _line(block, 'border.color',
            'root.isDarkTheme ? Qt.rgba(1, 1, 1, 0.15) : Qt.rgba(0, 0, 0, 0.11)', 'card rim')
        block = _line(block, 'radius',
            'Math.max(0, Math.min(width, height) * 0.50)', 'card radius')
        # A single inexpensive rounded gradient: no layer, shader, capture or blur.
        end = block.rfind('\n') + 1
        return block[:end] + '''        // PARS_MOTION_CONTROL_GLASS_V2: subtle glass reflection.
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            visible: filled
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, root.isDarkTheme ? 0.075 : 0.13) }
                GradientStop { position: 0.46; color: Qt.rgba(1, 1, 1, 0.025) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.0) }
            }
        }
''' + block[end:]
    text = _object(text, 'Rectangle', 'cardBg', bg)
    def shadow(block):
        # Keep the geometry reference; remove expensive per-card FBO and shadow
        # rendering. Plasma still draws the single native window shadow.
        block = _once(block, r'^([ \t]*)visible:\s*shadow\s*$',
                      lambda m: m[1] + 'visible: false // PARS_MOTION_CONTROL_GLASS_V2', 'shadow visibility')
        return _once(block, r'^([ \t]*)layer\.enabled:\s*true\s*$',
                     lambda m: m[1] + 'layer.enabled: false', 'shadow layer')
    text = _object(text, 'Item', 'shadowContainer', shadow)
    # The arrow hit area and native actions stay identical; only match its rim.
    text = _object(text, 'Rectangle', 'contentOverflowIndicator', lambda b:
        _line(b, 'radius', 'cardBg.radius', 'overflow radius'))
    return text


def _button(text):
    # Use a slightly lighter type hierarchy without changing text, wrap, titles,
    # margins, icon sizing or layout. The source may use an inline conditional.
    text = _object(text, 'PlasmaComponents.Label', 'heading', lambda b:
        _once(b, r'^([ \t]*)font\.weight:\s*Font\.Bold\s*$',
              lambda m: m[1] + 'font.weight: Font.DemiBold // PARS_MOTION_CONTROL_GLASS_V2', 'heading weight'))
    return _object(text, 'PlasmaComponents.Label', 'title', lambda b:
        _once(b, r'^([ \t]*)font\.weight:\s*([^\n]*Font\.Bold[^\n]*)$',
              lambda m: m[1] + 'font.weight: ' + m[2].replace('Font.Bold','Font.DemiBold'), 'title weight'))


def _icon(text):
    # anchors.fill also occurs in the icon child; match only the rectangle's indent.
    def scoped(block):
        # The native inner icon has its own indent. Restrict to the same indentation as id.
        id_line = re.search(r'^([ \t]*)id:\s*rect\s*$', block, re.M)
        if not id_line: raise PatchError('Control Station glass: incompatible source toggle id.')
        block = _line(block, 'radius', 'Math.max(0, Math.min(width, height) / 2)', 'toggle radius')
        indent = id_line[1]
        if re.search(r'^'+re.escape(indent)+r'(?:border\.|Behavior on color)', block, re.M):
            raise PatchError('Control Station glass: unknown toggle surface styling.')
        return _once(block, r'^' + re.escape(indent) + r'anchors\.fill:\s*parent[ \t]*$', lambda m: m[0] + '''
        // PARS_MOTION_CONTROL_GLASS_V2: preserve selected/custom color.
        border.width: 1
        border.color: root.isDarkTheme ? Qt.rgba(1, 1, 1, 0.15) : Qt.rgba(0, 0, 0, 0.09)
        Behavior on color {
            enabled: root.animations && Kirigami.Units.veryShortDuration > 0
            ColorAnimation { duration: Math.min(160, Kirigami.Units.veryShortDuration); easing.type: Easing.InOutQuad }
        }''', 'toggle surface')
    return _object(text, 'Rectangle', 'rect', scoped)


def _slider(text):
    # Modify only the custom slider visuals. If the user selected Plasma sliders,
    # their existing sourceComponent selection is untouched. No input changes.
    size = 'thinSlider ? 5 : mediumSizeSlider ? 7 : 10' if re.search(r'property\s+bool\s+mediumSizeSlider\b', text) else 'thinSlider ? 5 : 9'
    text = _once(text, r'(^[ \t]*)implicitHeight:[ \t]*[^\n]*thinSlider[^\n]*\n(?=\1width:\s*slider\.availableWidth)',
                 lambda m: m[1] + 'implicitHeight: Math.max(16, Math.round(20 * root.scale)) // PARS_MOTION_CONTROL_GLASS_V2\n', 'slider track implicit height')
    # Match track width/height and border together so the handle or level cannot be accidentally changed.
    text = _once(text, r'(^[ \t]*)width:\s*slider\.availableWidth\s*\n\1height:\s*parent\.height\s*\n\1radius:\s*height\s*/\s*2\s*$',
                 lambda m: m[1] + 'width: slider.availableWidth\n' + m[1] + 'height: Math.max(1, Math.min(slider.availableHeight, Math.max(4, Math.round((' + size + ') * root.scale))))\n' + m[1] + 'radius: height / 2', 'slider track')
    def fill(block):
        block = _line(block, 'width', 'Math.max(0, Math.min(parent.width, slider.position * parent.width))', 'slider fill width')
        block = _line(block, 'height', 'parent.height', 'slider fill height')
        return _once(block, r'^([ \t]*)anchors\.verticalCenter:\s*parent\.verticalCenter\s*$', lambda m:m[0] + '\n' + m[1] + 'anchors.left: slider.mirrored ? undefined : parent.left\n' + m[1] + 'anchors.right: slider.mirrored ? parent.right : undefined', 'slider RTL')
    text = _object(text, 'Rectangle', 'levelIndicator', fill)
    # handle: Rectangle differs from standalone Rectangle, use a strict prefix.
    def handle(block):
        block = _binding(block, 'implicitWidth', 'implicitHeight', 'Math.max(14, Math.round(18 * root.scale))', 'slider handle width')
        block = _binding(block, 'implicitHeight', 'radius', 'implicitWidth', 'slider handle height')
        block = _line(block, 'radius', 'height / 2', 'slider handle radius')
        block = _line(block, 'color', 'slider.pressed ? "#e8eef2" : "#f8fafc"', 'slider handle color')
        return _line(block, 'border.color', 'Qt.rgba(0, 0, 0, 0.18)', 'slider handle rim')
    return _object(text, 'handle: Rectangle', 'handle', handle)


TRANSFORMS = dict(zip(FILES, (_full, _card, _button, _icon, _slider)))


def check_root(source):
    # All added bindings must refer to declared upstream root properties.
    required = ('scale','isDarkTheme','themeBgColor','enableTransparency','transparencyLevel','animations')
    if not re.search(r'^\s*id:\s*root\s*$',source,re.M) or any(not re.search(r'\bproperty\s+\w+\s+'+name+r'\s*:',source) for name in required):
        raise PatchError('Control Station glass: incompatible source root properties.')


def transform(name, source):
    if name not in TRANSFORMS:
        raise PatchError('Unexpected Control Station source: ' + name)
    if MARKER_PREFIX in source or 'PARS_MOTION_PATCH' in source:
        raise PatchError('Unmanaged Control Station skin found; refusing to overwrite.')
    updated = TRANSFORMS[name](source)
    if MARKER not in updated or updated == source:
        raise PatchError('Control Station glass transformation did not complete: ' + name)
    return updated


# Compile the actual installed source and its staged counterpart, using the
# real Qt engine. No component is instantiated; no widget commands are invoked.
# The only deferred case is the same runtime-registered Plasma import error
# with identical dependency diagnostics on both trees (as in panel preflight).
PROBE = r'''
import sys, time
from pathlib import Path
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QApplication
from PyQt6.QtQml import QQmlEngine, QQmlComponent
app = QApplication([])
assert app.platformName() == 'offscreen'
engine = QQmlEngine()
invalid = QQmlComponent(engine)
invalid.setData(b'import QtQuick\nItem { property real focus: 0 }', QUrl.fromLocalFile('/tmp/pars-glass-negative.qml'))
assert invalid.isError(), 'Compiler negative control failed'

def compile_file(path):
    obj = QQmlComponent(engine, QUrl.fromLocalFile(str(path)))
    deadline = time.monotonic() + 10
    while obj.isLoading() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.02)
    return obj.isReady(), obj.isError(), [(Path(e.url().toLocalFile()).name, e.description()) for e in obj.errors()]

expected = 'module "org.kde.plasma.plasmoid" is not installed'
for name in sys.argv[3:]:
    base = compile_file(Path(sys.argv[1]) / name)
    patched = compile_file(Path(sys.argv[2]) / name)
    if base[0] and patched[0]:
        print('Compiled:', name, flush=True); continue
    if (base[1] and patched[1] and base[2] == patched[2] and base[2]
        and any(d == expected for _, d in base[2])
        and all(d == expected or (d.startswith('Type ') and d.endswith(' unavailable')) for _, d in base[2])):
        print('Deferred identical Plasma-runtime import:', name, flush=True); continue
    print('Control Station preflight failed:', name, '\nBaseline:', base, '\nPatched:', patched, file=sys.stderr)
    sys.exit(1)
'''


def preflight(ui, desired):
    # Refuse links, special files and unbounded copies. Stage only the real local
    # package (including relative resources), not an assumed upstream version.
    ui = Path(ui)
    package = ui.parent.parent
    total = 0
    count = 0
    for p in package.rglob('*'):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise PatchError('Control Station preflight refuses linked/special package files: ' + str(p))
        if p.is_file():
            total += p.stat().st_size; count += 1
        if total > 64 * 1024 * 1024 or count > 2500:
            raise PatchError('Control Station package exceeds safe staging limits.')
    with tempfile.TemporaryDirectory(prefix='pars-control-glass-') as directory:
        staged = Path(directory) / 'package'
        shutil.copytree(package, staged)
        target_ui = staged / ui.relative_to(package)
        for name, content in desired.items():
            (target_ui / name).write_bytes(content)
        env = os.environ.copy()
        env.update(QT_QPA_PLATFORM='offscreen', QML_DISABLE_DISK_CACHE='1')
        # Keep the offscreen Qt engine away from user configuration and caches.
        env.update(XDG_CONFIG_HOME=str(Path(directory)/'config'), XDG_CACHE_HOME=str(Path(directory)/'cache'))
        try:
            result = subprocess.run([sys.executable, '-c', PROBE, str(ui), str(target_ui), *FILES],
                                    env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=120, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise PatchError('Control Station Qt preflight could not finish: ' + str(e)) from e
        print(result.stdout or '', flush=True)
        if result.returncode:
            raise PatchError('Control Station real Qt/QML preflight failed. No live files changed.')
