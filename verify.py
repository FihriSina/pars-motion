#!/usr/bin/env python3
"""Strict test runner. Offscreen Qt, isolated test state, no live KDE patches."""
import argparse
from contextlib import contextmanager
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from pars_motion import patches
from pars_motion.engine import Engine, MotionError, sha

ROOT = Path(__file__).resolve().parent
QT_PROBE = r'''
import resource
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR, qVersion
from PyQt6.QtWidgets import QApplication, QPushButton
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
app = QApplication([])
assert app.platformName() == 'offscreen', app.platformName()
button = QPushButton('Pars Motion Qt probe')
button.resize(200, 50)
clicked = []
button.clicked.connect(lambda: clicked.append(True))
button.show()
app.processEvents()
QTest.mouseClick(button, Qt.MouseButton.LeftButton)
assert clicked == [True], 'QtTest click was not delivered'
assert not button.grab().isNull(), 'Qt widget rendering failed'
print(f'Qt probe OK: PyQt {PYQT_VERSION_STR}, Qt headers {QT_VERSION_STR}, runtime {qVersion()}, offscreen rendering and click')
'''


def classify_native_qml(base_ready, patched_ready, base_error, patched_error,
                        base_errors, patched_errors):
    """Only defer the identical single Plasma runtime-registration diagnostic."""
    if base_ready and patched_ready:
        return 'compiled'
    expected = 'module "org.kde.plasma.plasmoid" is not installed'
    if (base_error and patched_error and len(base_errors) == 1 and
            base_errors == patched_errors and base_errors[0][2] == expected):
        return 'deferred'
    return 'failed'


# Compile the controller and exact injected fragments. Compare pristine and patched
# native roots; Plasma-only registration is not a standalone Qt capability.
# Instantiate only a synthetic QtQuick fixture for the tray transform; never touch the live session.
PANEL_QML_PROBE = r'''
import resource
import sys
import time
from pathlib import Path
from verify import classify_native_qml
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
try:
    from PyQt6.QtCore import QUrl, qVersion
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtQml import QQmlEngine, QQmlComponent
except ImportError as error:
    print('Qt QML bindings unavailable:', error, file=sys.stderr)
    sys.exit(3)
app = QApplication([])
assert app.platformName() == 'offscreen', app.platformName()
engine = QQmlEngine()
def wait_for_compile(component):
    deadline = time.monotonic() + 12
    while component.isLoading() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.02)
# Verify that this compiler rejects the exact regression, rather than just
# accepting a file path or running a JavaScript-only simulation.
invalid = QQmlComponent(engine)
invalid.setData(b'import QtQuick\nItem { property real focus: 0 }', QUrl.fromLocalFile(sys.argv[1] + '.negative-control.qml'))
wait_for_compile(invalid)
if not invalid.isError() or not any('final' in e.description().lower() for e in invalid.errors()):
    print('QML compiler control check failed:', invalid.errorString(), file=sys.stderr)
    sys.exit(1)
# This separate negative control reproduces the versioned native-panel import.
versioned = QQmlComponent(engine)
versioned.setData(b'import QtQuick 2.15\nItem { HoverHandler { blocking: false } }', QUrl.fromLocalFile(sys.argv[1] + '.version-control.qml'))
wait_for_compile(versioned)
if not versioned.isError() or not any('blocking' in e.description().lower() for e in versioned.errors()):
    print('Versioned HoverHandler negative control failed:', versioned.errorString(), file=sys.stderr)
    sys.exit(1)
def compile_file(filename):
    component = QQmlComponent(engine)
    component.loadUrl(QUrl.fromLocalFile(filename))
    wait_for_compile(component)
    return component

def fail(filename, component):
    print('PANEL QML COMPILE FAILED:', filename, component.errorString() or str(component.status()), file=sys.stderr)
    sys.exit(1)

# Ensure missing imports cannot hide a syntax error in this Qt parser.
syntax = QQmlComponent(engine)
syntax.setData(b'import QtQuick\nimport org.kde.plasma.plasmoid 2.0\nItem { property int x: }', QUrl.fromLocalFile(sys.argv[1] + '.syntax-control.qml'))
wait_for_compile(syntax)
if not syntax.isError() or not any('expected' in e.description().lower() for e in syntax.errors()):
    fail('syntax negative control', syntax)

controller, integration, baseline, patched = sys.argv[1:]
task_ui = Path(controller).parent / "pars-motion-task-preflight"
for filename in (str(Path(controller).parent / "ParsMotionCustomIcon.qml"), str(Path(controller).parent / "ParsMotionBridge.qml"), str(Path(controller).parent / "ParsMotionLauncher.qml"), str(Path(controller).parent / "ParsMotionTray.qml"), controller, integration, str(task_ui / "ParsMotionTask.qml"), str(task_ui / "ParsMotionGear.qml"), str(task_ui / "ParsMotionState.qml"), str(task_ui / "ParsMotionControl.qml"), str(task_ui / "ParsMotionTerminal.qml")):
    component = compile_file(filename)
    if not component.isReady():
        fail(filename, component)
    print('QML compiled:', filename, flush=True)

# Exercise the shared bridge with a real QML component, including an anchor
# outside the icon's nominal slot and top/bottom panel directions.
bridge_fixture = QQmlComponent(engine)
bridge_fixture.setData(b"""import QtQuick
Item {
    width: 140; height: 100
    property bool passed: false
    ParsMotionBridge {
        id: shadow
        drawEnabled: true; amount: .65
        anchorMid: -8; anchorHalf: 5; anchorEdge: 42
        iconMid: 20; iconHalf: 13; iconEdge: 23
    }
    function near(a,b) { return Math.abs(a-b)<.01 }
    Component.onCompleted: {
        var p=shadow.corners()
        var bottom=shadow.visible && near(p[0][0]+shadow.x,7) && near(p[0][1]+shadow.y,23)
            && near(p[3][0]+shadow.x,-13) && near(p[3][1]+shadow.y,42)
            && shadow.x<=-13 && shadow.x+shadow.width>=33
        shadow.atTop=true; shadow.anchorEdge=2; shadow.iconEdge=18
        p=shadow.corners()
        var top=shadow.visible && near(p[0][1]+shadow.y,18) && near(p[2][1]+shadow.y,2)
        shadow.amount=0
        passed=bottom && top && !shadow.visible
    }
}""", QUrl.fromLocalFile(controller + '.bridge-probe.qml'))
wait_for_compile(bridge_fixture)
if not bridge_fixture.isReady():
    fail('bridge fixture', bridge_fixture)
bridge_object = bridge_fixture.create()
if bridge_object is None or not bridge_object.property('passed'):
    print('BLOCKED: real Qt bridge geometry fixture failed.', file=sys.stderr)
    sys.exit(1)
print('QML bridge geometry: fixed endpoints, top/bottom edge and idle visibility OK', flush=True)

# Instantiate the exact tray-transform component in a synthetic offscreen
# scene. This exercises Qt list append (or its restore-binding fallback), not
# just mock JavaScript. It never creates a native KDE panel or edits a file.
controller_source = Path(controller).read_text(encoding='utf-8')
start = controller_source.index('    Component {\n        id: trayTransformComponent')
end = controller_source.index('    Component {\n        id: hiderComponent', start)
fixture = r"""import QtQuick
Item {
    id: wave
    width: 120; height: 80
    property string testResult: "pending"
    property var effect: null
    function report(code, detail) {}
    Item { id: nativeDelegate; property bool effectivePressed: false }
    Item {
        id: nativeIcon
        x: 30; y: 20; width: 20; height: 20
        scale: nativeDelegate.effectivePressed ? .8 : 1
        transform: Translate { x: 2 }
    }
    function span() {
        return Math.abs(nativeIcon.mapToItem(wave,20,0).x-nativeIcon.mapToItem(wave,0,0).x)
    }
""" + controller_source[start:end] + r"""
    Component.onCompleted: {
        effect=trayTransformComponent.createObject(wave,{visualTarget:nativeIcon,delegateItem:nativeDelegate})
        if (!effect) {testResult="create failed";return}
        effect.magnification=1.5
        Qt.callLater(function() {
            if (Math.abs(span()-30)>.2) {testResult="live magnification failed: "+span();return}
            effect.magnification=1
            Qt.callLater(function() {
                if (Math.abs(span()-20)>.2) {testResult="idle scale failed: "+span();return}
                nativeDelegate.effectivePressed=true
                Qt.callLater(function() {
                    if (Math.abs(span()-16)>.2) {testResult="native press binding not restored: "+span();return}
                    testResult="passed"
                })
            })
        })
    }
}
"""
tray_probe = QQmlComponent(engine)
tray_probe.setData(fixture.encode('utf-8'), QUrl.fromLocalFile(controller + '.tray-transform-probe.qml'))
wait_for_compile(tray_probe)
if not tray_probe.isReady():
    fail('tray transform fixture', tray_probe)
tray_object = tray_probe.create()
if tray_object is None:
    fail('tray transform fixture creation', tray_probe)
deadline = time.monotonic() + 3
while tray_object.property('testResult') == 'pending' and time.monotonic() < deadline:
    app.processEvents()
    time.sleep(.01)
if tray_object.property('testResult') != 'passed':
    print('PANEL QML TRAY TRANSFORM FAILED:', tray_object.property('testResult'), file=sys.stderr)
    sys.exit(1)
print('QML tray transform smoke test passed: real scale, idle restore, native press binding.', flush=True)
tray_object.deleteLater()
app.processEvents()

# Compile and exercise the native-launcher morph component with a synthetic
# source item. It checks all supported style identifiers and reversible state.
launcher_fixture = QQmlComponent(engine)
launcher_source = b"""import QtQuick
Item {
    width: 64; height: 64
    Rectangle { id: nativeIcon; anchors.fill: parent; radius: 8; color: "#708090" }
    ParsMotionLauncher { id: morph; anchors.fill: parent; sourceItem: nativeIcon; active: true; duration: 20; closeDuration: 20 }
    ParsMotionLauncher { id: replica; anchors.fill: parent; externalOriginal: true; active: true; externalProgress: morph.progress }
    property string testResult: "pending"
    property int styleCount: 0
    Component.onCompleted: {
        var styles = ["pars-paw","pars-iris","pars-pixel","pars-fold","pars-nova","pars-cascade","pars-bloom","pars-eclipse","pars-flux","pars-prism","pars-helix","pars-compass","pars-lift","pars-linkage","pars-pulse","pars-portal","pars-signature","bilge-feneri","anadolu-rozeti","ozgur-kanat","acik-kaynak-agi","bilge-sayfalari","pardus-kalkani","anadolu-ufku","hilal","hilal-yildiz","ters-hilal","turk-bayragi"]
        styleCount=styles.length
        for (var i=0; i<styles.length; ++i) morph.style=styles[i]
        morph.opened=true
        openWait.start()
    }
    Timer {
        id: openWait; interval: 100
        onTriggered: {
            if (Math.abs(morph.progress-1)>.1) { testResult="open transition failed"; return }
            if (replica.progress!==morph.progress || replica.transitioning) { testResult="replica phase failed"; return }
            // The synthetic Rectangle is not a native Kirigami icon. The
            // ordinary source path must remain supported, not replaced with
            // a generic icon just to avoid a GPU texture.
            if (morph.nativeMirrorEligible || replica.nativeMirrorEligible) { testResult="native mirror eligibility failed"; return }
            morph.opened=false
            closeWait.start()
        }
    }
    Timer {
        id: closeWait; interval: 100
        onTriggered: {
            if (Math.abs(morph.progress)>.1) { testResult="close transition failed"; return }
            if (styleCount!==28) { testResult="style count failed"; return }
            morph.duration=0; morph.closeDuration=0; morph.opened=true
            if (morph.progress!==1) { testResult="reduced-motion open failed"; return }
            morph.opened=false
            if (morph.progress!==0 || replica.progress!==0) { testResult="reduced-motion close failed"; return }
            testResult="passed"
        }
    }
}
"""
launcher_fixture.setData(launcher_source, QUrl.fromLocalFile(controller + '.launcher-probe.qml'))
wait_for_compile(launcher_fixture)
if not launcher_fixture.isReady():
    fail('launcher morph fixture', launcher_fixture)
launcher_object=launcher_fixture.create()
if launcher_object is None:
    fail('launcher morph fixture creation', launcher_fixture)
deadline=time.monotonic()+3
while launcher_object.property('testResult')=='pending' and time.monotonic()<deadline:
    app.processEvents();time.sleep(.01)
if launcher_object.property('testResult')!='passed':
    print('PANEL QML LAUNCHER MORPH FAILED:',launcher_object.property('testResult'),file=sys.stderr)
    sys.exit(1)
print('QML launcher morph smoke test passed: 28 styles and reversible open/close.',flush=True)
launcher_object.deleteLater();app.processEvents()

# Actual Control Station component in an isolated offscreen Qt scene. The
# target widget itself is optional; this probe does not change its files.
control_fixture = QQmlComponent(engine)
control_fixture.setData(b"""import QtQuick
ParsMotionControl {
    id: nativeArt
    width: 48; height: 48
    ParsMotionControl {
        id: liveCopy
        x: 48; width: nativeArt.width; height: nativeArt.height
        waveReplica: true; mirrorSource: nativeArt
    }
    property bool mirrorOK: liveCopy.progress === nativeArt.progress
        && liveCopy.activeStyle === nativeArt.activeStyle
        && liveCopy.upperPose.x === nativeArt.upperPose.x
        && liveCopy.lowerPose.y === nativeArt.lowerPose.y
        && Qt.colorEqual(liveCopy.ink,nativeArt.ink)
        && Qt.colorEqual(liveCopy.mixedInk,nativeArt.mixedInk)
    property bool geometryOK: false
    Component.onCompleted: {
        var styles=["magnet","cascade","orbit","fold","aperture","signal","reference"]
        var ok=true
        for (var k=0;k<styles.length;++k) {
            for(var i=0;i<2;++i) {
                var a=geometry(styles[k],0,i), b=geometry(styles[k],1,i)
                var m=geometry(styles[k],.5,i)
                ok=ok && Math.abs(a.x+b.x-64)<.001 && a.scale===1 && b.scale===1
                   && m.width>0 && m.height>0 && isFinite(m.x) && isFinite(m.y)
            }
        }
        geometryOK=ok
    }
}""", QUrl.fromLocalFile(str(task_ui / 'ControlProbe.qml')))
wait_for_compile(control_fixture)
if not control_fixture.isReady():
    fail('Control Station fixture', control_fixture)
control_object=control_fixture.create()
if control_object is None or not control_object.property('geometryOK'):
    print('CONTROL STATION QML GEOMETRY FAILED',file=sys.stderr);sys.exit(1)
def wait_control(target):
    deadline=time.monotonic()+8
    while time.monotonic()<deadline:
        app.processEvents()
        if not control_object.property('mirrorOK'):
            print('CONTROL STATION LIVE MIRROR MISMATCH',file=sys.stderr);return False
        if abs(control_object.property('progress')-target)<.0001:return True
        time.sleep(.01)
    return False
control_object.setProperty('opened',True)
if not wait_control(1):
    print('CONTROL STATION QML OPEN FAILED',file=sys.stderr);sys.exit(1)
control_object.setProperty('opened',False)
app.processEvents();time.sleep(.04);app.processEvents()
control_object.setProperty('opened',True)
if not wait_control(1):
    print('CONTROL STATION QML REVERSE FAILED',file=sys.stderr);sys.exit(1)
control_object.setProperty('opened',False)
if not wait_control(0):
    print('CONTROL STATION QML CLOSE FAILED',file=sys.stderr);sys.exit(1)
print('QML Control Station smoke test: seven styles, live mirror, open, reverse, close.',flush=True)
control_object.deleteLater();app.processEvents()

terminal_fixture=QQmlComponent(engine)
terminal_fixture.setData(b"""import QtQuick
ParsMotionTerminal { width:48; height:48 }
""", QUrl.fromLocalFile(str(task_ui / 'TerminalProbe.qml')))
wait_for_compile(terminal_fixture)
if not terminal_fixture.isReady():fail('Konsole fixture',terminal_fixture)
terminal_object=terminal_fixture.create()
if terminal_object is None or not terminal_object.property('ready'):
    print('KONSOLE QML INSTANTIATION FAILED',file=sys.stderr);sys.exit(1)
for style in ('dock','trace','fold','relay','roll','focus'):
    terminal_object.setProperty('motionStyle',style)
    for progress in (0.,.125,.25,.5,.75,1.,.5,0.):
        terminal_object.setProperty('progress',progress);app.processEvents()
        if not terminal_object.property('ready') or abs(terminal_object.property('progress')-progress)>.001:
            print('KONSOLE QML GEOMETRY FAILED',style,progress,file=sys.stderr);sys.exit(1)
print('QML Konsole smoke test: six vector styles, open and reverse states.',flush=True)
terminal_object.deleteLater();app.processEvents()

base_component = compile_file(baseline)
patched_component = compile_file(patched)
def diagnostics(component):
    return [(e.line(), e.column(), e.description()) for e in component.errors()]
base_errors = diagnostics(base_component)
patched_errors = diagnostics(patched_component)
classification = classify_native_qml(base_component.isReady(), patched_component.isReady(),
                                     base_component.isError(), patched_component.isError(),
                                     base_errors, patched_errors)
if classification == 'compiled':
    print('PANEL QML COMPILE PASSED (real Qt ' + qVersion() + ', both native roots; tray fixture instantiated only).')
    sys.exit(0)
if classification == 'deferred':
    print('NATIVE ROOT DEFERRED: pristine and patched panels report the same Plasma-only import at line', base_errors[0][0])
    print('PANEL QML PREFLIGHT PASSED: controller and injected fragments compiled; syntax checked. Native root compilation and live rendering are NOT verified.')
    print('The transactional live Plasma journal/rollback check is still mandatory.')
    sys.exit(0)
if not base_component.isReady():
    print('Native baseline diagnostics:', base_component.errorString(), file=sys.stderr)
fail(patched, patched_component if not patched_component.isReady() else base_component)
'''


@contextmanager
def isolated_environment():
    """Do not use the desktop user's actual config, cache, runtime or bus."""
    saved = os.environ.copy()
    with tempfile.TemporaryDirectory(prefix='pars-motion-test-') as tmp:
        try:
            base = Path(tmp)
            for name, dirname in [('HOME', 'home'), ('XDG_CONFIG_HOME', 'config'),
                                  ('XDG_DATA_HOME', 'data'), ('XDG_CACHE_HOME', 'cache'),
                                  ('XDG_STATE_HOME', 'state'), ('XDG_RUNTIME_DIR', 'runtime')]:
                directory = base / dirname
                directory.mkdir(mode=0o700)
                os.environ[name] = str(directory)
            for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS',
                         'SESSION_MANAGER', 'QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH',
                         'QT_SCALE_FACTOR', 'QT_SCREEN_SCALE_FACTORS', 'QT_FONT_DPI',
                         'QT_QPA_PLATFORMTHEME'):
                os.environ.pop(name, None)
            os.environ['QT_QPA_PLATFORM'] = 'offscreen'
            os.environ['QT_STYLE_OVERRIDE'] = 'Fusion'
            yield
        finally:
            os.environ.clear()
            os.environ.update(saved)


def probe_qt():
    """Use a child process: Qt plugin/ABI failures may abort the interpreter."""
    try:
        with isolated_environment():
            result = subprocess.run([sys.executable, '-c', QT_PROBE],
                                    capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, f'Qt probe could not complete: {error}'
    detail = '\n'.join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, detail or f'Qt probe exited with code {result.returncode}'


def stage_panel_qml(engine, destination):
    """Make a private package copy from the real native panel and checked baseline.

    Read the user's manifest before isolating HOME; never edit the live package.
    Reject drift or unmanaged patches rather than preflight a different source.
    """
    key = 'system/' + patches.PANEL + 'main.qml'
    current = engine.read_target(key)
    if current is None:
        raise MotionError('Native panel main.qml is missing; cannot verify the real panel.')
    record = engine.load()['files'].get(key)
    if record:
        if sha(current) != record['installed_sha']:
            raise MotionError('Native panel changed outside Pars Motion; preflight refused.')
        baseline = engine.base_bytes(key, record)
    else:
        baseline = current
    if baseline is None or patches.MARK in baseline.decode('utf-8'):
        raise MotionError('No clean native panel baseline for QML verification.')
    updated = patches.panel_wave_patch(baseline.decode('utf-8'))
    package = engine.target(key).parents[2]
    copy = destination / 'org.kde.panel'
    shutil.copytree(package, copy, symlinks=False)
    ui = copy / 'contents' / 'ui'
    (ui / 'main.qml').write_text(updated, encoding='utf-8')
    original = baseline.decode('utf-8')
    pristine = ui / 'ParsMotionNativeBaseline.qml'
    pristine.write_text(original, encoding='utf-8')
    integration = ui / 'ParsMotionIntegrationProbe.qml'
    integration.write_text(panel_integration_source(original), encoding='utf-8')
    for name in ('ParsMotionPanelWave.qml', 'ParsMotionPrefs.qml', 'ParsMotionBridge.qml', 'ParsMotionLauncher.qml', 'ParsMotionTray.qml', 'ParsMotionControl.qml', 'ParsMotionCustomIcon.qml'):
        (ui / name).write_bytes(patches.qml(name))
    task_ui = ui / 'pars-motion-task-preflight'
    task_ui.mkdir(exist_ok=True)
    for name in ('ParsMotionTask.qml', 'ParsMotionState.qml', 'ParsMotionPrefs.qml', 'ParsMotionFolder.qml', 'ParsMotionGear.qml', 'ParsMotionBridge.qml', 'ParsMotionControl.qml', 'ParsMotionTerminal.qml', 'ParsMotionCustomIcon.qml'):
        (task_ui / name).write_bytes(patches.qml(name))
    return ui / 'ParsMotionPanelWave.qml', integration, pristine, ui / 'main.qml'


def panel_integration_source(original):
    """Use the real injection fragments and native QtQuick import, not fake QML types.

    Only the Plasma-specific attached property is substituted with a QtObject
    fixture. This checks the added declarations/bindings, not the native host.
    """
    imports = re.findall(r'^import QtQuick(?: [0-9.]+)?[ \t]*$', original, re.M)
    if len(imports) != 1:
        raise MotionError('Cannot determine the native QtQuick import for the integration probe.')
    root_fragment = patches.PANEL_WAVE_ROOT.replace('root.Plasmoid', 'root.testContainment')
    return (imports[0] + '\nItem {\n    id: root\n'
            '    property QtObject testContainment: QtObject {}\n'
            '    property rect screenGeometry: Qt.rect(0, 0, 640, 480)\n'
            + root_fragment + '    Item {\n        id: currentLayout\n'
            '        Component { Loader {\n' + patches.PANEL_WAVE_HOVER +
            '        } }\n    }\n}\n')


def probe_panel_qml():
    try:
        with tempfile.TemporaryDirectory(prefix='pars-panel-qml-') as directory:
            files = stage_panel_qml(Engine(), Path(directory))
            with isolated_environment():
                result = subprocess.run([sys.executable, '-c', PANEL_QML_PROBE,
                                         *(str(file) for file in files)],
                                        capture_output=True, text=True, timeout=90)
    except (MotionError, patches.PatchError, OSError, UnicodeError, subprocess.TimeoutExpired) as error:
        return 1, f'Panel QML probe could not complete: {error}'
    detail = '\n'.join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode, detail or f'Panel QML probe exited with code {result.returncode}'


def install_qt(packages=('python3-pyqt6',)):
    """Only invoked after explicit --install-deps; uses distribution packages."""
    apt = shutil.which('apt-get')
    if (not apt or sys.prefix != sys.base_prefix or
            Path(sys.executable).resolve() != Path('/usr/bin/python3').resolve()):
        print('Automatic dependency installation requires Pardus/Debian system Python.\n'
              'Use /usr/bin/python3, or install PyQt6 in your selected Python environment first.', file=sys.stderr)
        return False
    sudo = shutil.which('sudo') if os.geteuid() != 0 else None
    if os.geteuid() != 0 and not sudo:
        print('sudo is unavailable. Ask your administrator to install python3-pyqt6.', file=sys.stderr)
        return False
    prefix = [sudo] if sudo else []
    try:
        for command in ([apt, 'update'], [apt, 'install', *packages]):
            if subprocess.run(prefix + command).returncode != 0:
                print('Dependency installation failed. Tests remain blocked; nothing was marked passed.', file=sys.stderr)
                return False
    except (OSError, KeyboardInterrupt) as error:
        print(f'Dependency installation interrupted: {error}', file=sys.stderr)
        return False
    return True


def load_suite(scope):
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for file in sorted((ROOT / 'tests').glob('test_*.py')):
        is_gui = file.name == 'test_gui.py'
        if (scope == 'core' and is_gui) or (scope == 'gui' and not is_gui):
            continue
        suite.addTests(loader.discover(str(ROOT / 'tests'), pattern=file.name))
    return suite


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--core-only', action='store_true', help='Run only non-GUI tests; not a full verification.')
    scope.add_argument('--gui-only', action='store_true', help='Run all Qt GUI tests only; not a full verification.')
    parser.add_argument('--install-deps', action='store_true', help='If Qt probe fails, install python3-pyqt6 through apt (administrator approval required).')
    parser.add_argument('--probe-qt', action='store_true', help='Check actual Qt rendering and clicks without running the suite.')
    parser.add_argument('--panel-qml', action='store_true', help='Compile real controller and injected QML, compare native baseline, defer only the Plasma-registered import (run on target Plasma).')
    args = parser.parse_args(argv)
    if args.panel_qml and (args.core_only or args.gui_only or args.probe_qt):
        parser.error('--panel-qml requires the full verification scope')
    if args.core_only and (args.install_deps or args.probe_qt):
        parser.error('--core-only cannot be combined with Qt preparation/probe options')
    if args.gui_only and args.probe_qt:
        parser.error('--gui-only and --probe-qt are mutually exclusive')
    selected = 'core' if args.core_only else 'gui' if args.gui_only else 'full'
    print(f'Python: {sys.executable} ({sys.version.split()[0]})', flush=True)
    if selected != 'core':
        ready, detail = probe_qt()
        print(detail, flush=True)
        if not ready and args.install_deps:
            print('Preparing Qt dependencies via apt (no Pars Motion or Plasma modifications).', flush=True)
            if install_qt():
                ready, detail = probe_qt()
                print(detail, flush=True)
        if not ready:
            print('BLOCKED: real Qt GUI could not be started. No full-suite pass is reported.\n'
                  'Pardus/Debian: bash verify.sh --install-deps\n'
                  'Or install python3-pyqt6 for /usr/bin/python3 and rerun.', file=sys.stderr)
            return 2
        if args.probe_qt:
            print('QT PREFLIGHT PASSED; no application tests run.')
            return 0
    if args.panel_qml:
        code, detail = probe_panel_qml()
        print(detail, flush=True)
        if code == 3 and args.install_deps:
            print('Preparing Qt QML bindings via apt.', flush=True)
            if install_qt(('python3-pyqt6.qtqml',)):
                code, detail = probe_panel_qml()
                print(detail, flush=True)
        if code != 0:
            print('BLOCKED: Panel Wave QML preflight failed. Do not install or apply this update.', file=sys.stderr)
            return 2
    with isolated_environment():
        suite = load_suite(selected)
        count = suite.countTestCases()
        # Missing or undiscoverable tests must not lead to a false green result.
        minimum = {'core': 190, 'gui': 21, 'full': 211}[selected]
        if count < minimum:
            print(f'FAIL: only {count} tests discovered; expected at least {minimum}.', file=sys.stderr)
            return 1
        print(f'Scope: {selected}; {count} tests; skips forbidden.', flush=True)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(f'Summary: {result.testsRun}/{count} executed, {len(result.failures)} failures, '
          f'{len(result.errors)} errors, {len(result.skipped)} skipped, '
          f'{len(result.expectedFailures)} expected failures, {len(result.unexpectedSuccesses)} unexpected successes.', flush=True)
    if (result.testsRun != count or not result.wasSuccessful() or result.skipped or result.expectedFailures):
        print('FAIL: incomplete execution, failed or skipped tests.', file=sys.stderr)
        return 1
    if selected == 'full':
        print('FULL AUTOMATED SUITE PASSED (zero skips). Live Plasma integration is separate.')
    else:
        print(f'{selected.upper()} ONLY PASSED; full verification remains incomplete.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
