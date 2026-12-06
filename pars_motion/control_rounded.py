"""V17 per-popup rounded frame: one matched native mask and native shadow.

The working V16 modular profile is retained as a separate fallback. Build and
load the small client-side QML module before publishing any live widget files.
No KWin plugin, renderer hook, system theme change, or background process.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
from .patches import PatchError

REVISION = 'V17'
MARKER = 'PARS_MOTION_CONTROL_GLASS_V17'
NATIVE_MARKER = 'PARS_MOTION_ROUNDED_V17'
RADIUS = 34
PADDING = 18
ASSET = 'lib/ParsRoundedFrameV17.svg'
BRIDGE = 'lib/ParsRoundedFrameBridge.qml'
MODULE = 'lib/ParsRoundedFrame/qmldir'
BINARY = 'lib/ParsRoundedFrame/libparsroundedframe.so'
FILES = (ASSET, BRIDGE, MODULE, BINARY)
SOURCE = Path(__file__).parent / 'rounded_native'


def build_assets():
    from .control_glass import rounded_frame_svg
    if not shutil.which('cmake') or not shutil.which('ldd'):
        raise PatchError('Rounded Glass V17: cmake and ldd required; V16 retained.')
    with tempfile.TemporaryDirectory(prefix='pars-rounded-frame-') as temp:
        build = Path(temp)/'build'
        for command in (['cmake','-S',str(SOURCE),'-B',str(build),'-DCMAKE_BUILD_TYPE=Release'],
                        ['cmake','--build',str(build),'--parallel','2']):
            try:
                r=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
            except (OSError,subprocess.TimeoutExpired) as e:
                raise PatchError('Rounded Glass V17: native helper build could not finish: '+str(e)) from e
            print(r.stdout,flush=True)
            if r.returncode:
                raise PatchError('Rounded Glass V17: build failed. Need Qt6 Quick/QML development files and KF6WindowSystem development files. Existing skin retained.')
        binary=build/'libparsroundedframe.so'
        if not binary.is_file() or binary.is_symlink() or not 0<binary.stat().st_size<=4*1024*1024:
            raise PatchError('Rounded Glass V17: unexpected helper binary.')
        content=binary.read_bytes()
        # QStringLiteral marker may be emitted as UTF-16LE; no unverified prebuilt library.
        if not content.startswith(b'\x7fELF') or not any(x in content for x in (NATIVE_MARKER.encode(),NATIVE_MARKER.encode('utf-16le'))):
            raise PatchError('Rounded Glass V17: invalid ELF or revision.')
        check=subprocess.run(['ldd',str(binary)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=20)
        if check.returncode or 'not found' in check.stdout:
            raise PatchError('Rounded Glass V17: native linkage check failed: '+check.stdout)
        return {ASSET:rounded_frame_svg(radius=RADIUS,padding=PADDING,marker=MARKER),
                BRIDGE:(SOURCE/'FrameBridge.qml').read_bytes(), MODULE:(SOURCE/'qmldir').read_bytes(), BINARY:content}


FULL = r'''
    // V17: frame silhouette and native KWindowShadow are changed together.
    // The loader isolates an unavailable helper; the ordinary V16 frame is
    // the fallback. No experimental compositor refraction is requested.
    readonly property string parsRoundedPath: {
        var url = Qt.resolvedUrl("lib/ParsRoundedFrameV17.svg").toString();
        return url.indexOf("file:///") === 0 ? decodeURIComponent(url.slice(7)) : "";
    }
    readonly property Item parsRoundedFrame: parsGlassMaskSvg(parsGlassNativeFrame, parsRoundedPath)
    Loader {
        id: parsRoundedLoader
        visible: false
        width: 0; height: 0
        property Item parsRepresentation: fullRep
        property Item parsOwner: root
        property Item parsFrame: fullRep.parsRoundedFrame
        active: fullRep.parsGlassOpen && root.enableTransparency && fullRep.parsRoundedFrame !== null && !!fullRep.parsRoundedPath
        source: "lib/ParsRoundedFrameBridge.qml"
        onStatusChanged: if (status === Loader.Error) console.warn("PARS_MOTION_ROUNDED_V17 fallback: helper load failed")
    }
    readonly property bool parsRoundedReady: parsRoundedLoader.item !== null && parsRoundedLoader.item.applied
        && parsRoundedFrame !== null && parsRoundedFrame.imagePath === parsRoundedPath
    // One ordinary antialiased Rectangle, using the same radius as the native
    // blur mask and shadow. It never receives input. Native opacity is changed
    // only after the matching frame and shadow have both passed readback.
    Rectangle {
        id: parsRoundedSurface
        parent: fullRep.parsRoundedReady && fullRep.parsGlassPopup ? fullRep.parsGlassPopup.contentItem : fullRep
        anchors.fill: parent
        z: -0.5
        visible: fullRep.parsRoundedReady && fullRep.parsGlassOpen
        enabled: false
        antialiasing: true
        radius: 34
        readonly property real surfaceAlpha: Math.pow(fullRep.parsGlassOpacity, 1.8)
        color: Qt.rgba(root.themeBgColor.r, root.themeBgColor.g, root.themeBgColor.b, surfaceAlpha)
        border.width: root.showBorders && fullRep.parsGlassOpacity > 0 ? 1 : 0
        border.color: root.isDarkTheme ? Qt.rgba(1, 1, 1, 0.32 * Math.sqrt(fullRep.parsGlassOpacity)) : Qt.rgba(0.25, 0.35, 0.45, 0.23 * Math.sqrt(fullRep.parsGlassOpacity))
    }
'''


def transform(name, source):
    from . import control_glass as g
    out=g.transform_modular(name,source)
    if name=='FullRepresentation.qml':
        # Restore just the native frame accessor, not the old V10 mask/title.
        selector=g.FRAME_SELECTOR
        accessor=selector[selector.index('    function parsGlassMaskSvg('):selector.index('    function parsGlassProbeFrame(')]
        out=g._cupertino_replace(out,'    function parsGlassProbeFrame(',accessor+'    function parsGlassProbeFrame(')
        out=g._cupertino_replace(out,'root, "");','root, parsRoundedPath);')
        out=g._cupertino_replace(out,'value: fullRep.parsGlassLayerOpacity','value: fullRep.parsRoundedReady ? 0 : fullRep.parsGlassLayerOpacity')
        out=g._cupertino_replace(out,'    readonly property bool parsGlassOpen:',FULL+'\n    readonly property bool parsGlassOpen:')
        out=out.replace('// V11: retain the theme-owned frame, mask, margins and shadows.', '// V17: scoped matching frame and shadow; theme-owned fallback.')
    return out.replace(g.MODULAR_MARKER,MARKER).replace('LAYOUT V16','LAYOUT V17').replace('FRAME_READBACK V16','FRAME_READBACK V17').replace('FRAME_MATCH V16','FRAME_MATCH V17').replace('FRAME_UNMATCHED V16','FRAME_UNMATCHED V17')


def mark(data):
    from . import control_modular as modular
    return data.replace(modular.MARKER.encode(),MARKER.encode())
