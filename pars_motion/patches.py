"""Pure source transformations. No filesystem writes or privilege escalation."""
from __future__ import annotations
import re
from pathlib import Path
from collections.abc import Callable

MARK = 'PARS_MOTION_PATCH'
TASK = 'org.kde.plasma.taskmanager/contents/ui/'
TRAY = {'wifi': 'org.kde.plasma.networkmanagement', 'sound': 'org.kde.plasma.volume', 'bluetooth': 'org.kde.plasma.bluetooth', 'clipboard': 'org.kde.plasma.clipboard'}
CLOCK = 'org.kde.plasma.digitalclock/contents/ui/'
PANEL = 'org.kde.panel/contents/ui/'
CONTROL = 'KdeControlStation/contents/ui/'
FEATURES = ('folder', 'terminal', 'settings', 'hover', 'launcher', 'wifi', 'sound', 'bluetooth', 'clipboard', 'clock', 'control')
TASK_FEATURES = frozenset(FEATURES[:4])
PALETTES = {'auto':None,'teal':'#00BFAE','nord':'#81A1C1','green':'#A3BE8C','blue':'#38A9DB','grey':'#9CA3AF'}
WAVE_STYLES = ("follow", "fixed")
LAUNCHER_STYLES = (
    "pars-paw", "pars-iris", "pars-pixel", "pars-fold", "pars-nova", "pars-cascade",
    "pars-bloom", "pars-eclipse", "pars-flux", "pars-prism", "pars-helix", "pars-compass",
    "pars-lift", "pars-linkage", "pars-pulse", "pars-portal", "pars-signature",
    "bilge-feneri", "anadolu-rozeti", "ozgur-kanat", "acik-kaynak-agi",
    "bilge-sayfalari", "pardus-kalkani", "anadolu-ufku",
    "hilal", "hilal-yildiz", "ters-hilal", "turk-bayragi",
)
TERMINAL_STYLES = ("dock", "trace", "fold", "relay", "roll", "focus", "reference")
TERMINAL_DEFAULT = "dock"
TERMINAL_LABELS = dict(zip(TERMINAL_STYLES, ("Cursor Dock", "Command Trace", "Prompt Fold", "Code Relay", "Shell Roll", "Focus Lock", "Cursor Reveal")))
CONTROL_STYLES = ("magnet", "cascade", "orbit", "fold", "aperture", "signal", "reference")
CONTROL_DEFAULT = "magnet"
CONTROL_LABELS = dict(zip(CONTROL_STYLES, ("Magnetic Lock", "Precision Cascade", "Orbital Shift", "Kinetic Fold", "Twin Aperture", "Signal Relay", "Switch Slide")))
GEAR_STYLES = ("classic", "gear", "cogwheel", "settings")
QML = Path(__file__).parent/'qml'

class PatchError(RuntimeError):
    pass

def replace_once(text: str, old: str, new: str, name: str) -> str:
    if text.count(old) != 1:
        raise PatchError(f'{name}: expected exactly one matching source anchor; found {text.count(old)}.')
    return text.replace(old, new, 1)

def replace_pattern(text: str, pattern: str, replacement: str, name: str) -> str:
    regex = re.compile(pattern, re.MULTILINE)
    if len(regex.findall(text)) != 1:
        raise PatchError(f'{name}: incompatible source layout; no changes made.')
    return regex.sub(lambda _: replacement, text, count=1)

def task_patch(task: str, main: str, selected: set[str]) -> tuple[str,str]:
    if 'id: leftTapHandler' not in task or 'id: tasksModel' not in main:
        raise PatchError('Task manager model or input handler not found.')
    pattern = (r'^        Kirigami\.Icon \{\s*id: icon\s+anchors\.fill: parent\s+'
               r'active: task\.highlighted\s+enabled: true\s+source: model\.decoration\s*^        \}')
    new = '''        // PARS_MOTION_PATCH
        ParsMotionTask {
            id: icon
            anchors.fill: parent
            motionState: task.tasksRoot.parsMotionState
            appKey: String(task.model?.AppId ?? "") + " " + String(task.model?.LauncherUrlWithoutIcon ?? "")
            decoration: task.model?.decoration
            highlighted: task.highlighted
            inPanel: task.isIcon && !task.inPopup
            hovered: task.containsMouse
            pressed: leftTapHandler.pressed
            launcher: !!task.model?.IsLauncher
            starting: !!task.model?.IsStartup
            startupIndicator: busyIndicator
            nativeAudioBadge: task.audioStreamIcon ?? null
            audioMuted: !!task.muted
            indicatorEnabled: inPanel && task.tasksRoot.iconsOnly && !task.tasksRoot.vertical && hoverEffect && !task.tasksRoot.plasmoid.userConfiguring
            runningWindow: !!task.model?.IsWindow || !!task.model?.IsGroupParent
            activeWindow: !!task.model?.IsActive
            minimizedWindow: !!task.model?.IsMinimized
            attentionWindow: !!task.model?.IsDemandingAttention || !!task.smartLauncherItem?.urgent
            indicatorAtTop: task.tasksRoot.plasmoid.location === PlasmaCore.Types.TopEdge
            indicatorGap: Math.max(0, Math.min(4, indicatorAtTop ? parent.y : task.height-parent.y-height))
        }'''
    task = replace_pattern(task, pattern, new, 'Task.qml icon')
    # Replace only the visual task frame while the new indicator is active.
    # Opacity does not disable the frame's native DragHandler or change margins.
    task = replace_pattern(task, r'^    KSvg\.FrameSvgItem \{\s*\n        id: frame\s*$',
                           '    KSvg.FrameSvgItem {\n        id: frame\n        opacity: icon.waveCloneReady || (icon.indicatorEnabled && (icon.runningWindow || icon.starting || icon.attentionWindow)) ? 0 : 1 // PARS_MOTION_PATCH', 'Task.qml native frame')
    # Keep the original native activation path. Only a real accepted left click
    # (not a press, drag or canceled gesture) starts speculative artwork.
    task = replace_once(task, '        function leftClick(): void {\n',
                        '        function leftClick(): void {\n            icon.noteActivation() // PARS_MOTION_PATCH\n', 'Task.qml left click')
    # The native busy indicator belongs to the same icon as the overflow copy.
    # Hide it only once the overflow copy is actually presented.
    task = replace_pattern(task, r'^            active: model\.IsStartup\s*\n            sourceComponent: busyIndicator\s*$',
                           '            active: model.IsStartup && !icon.waveCloneReady\n            sourceComponent: busyIndicator', 'Task.qml startup indicator')
    options = '\n'.join(f'        {feature}Enabled: {str(feature in selected).lower()}' for feature in ('folder','terminal','settings','hover'))
    main = replace_once(main, '    id: tasks\n', '    id: tasks\n\n    // PARS_MOTION_PATCH\n    readonly property Item parsMotionState: ParsMotionState {\n        taskModel: tasks.tasksModel\n'+options+'\n    }\n', 'Task manager root')
    return task,main

PANEL_WAVE_ROOT = """    // PARS_MOTION_PATCH - generic panel widgets
    ParsMotionPanelWave {
        id: parsPanelWave
        anchors.fill: parent
        panelRoot: root
        panelLayout: currentLayout
        panelContainment: root.Plasmoid
        screenRect: root.screenGeometry
    }
"""
PANEL_WAVE_HOVER = """                // PARS_MOTION_PATCH - observe only; native mouse input is untouched.
                readonly property alias parsMotionHover: parsWidgetHover
                HoverHandler {
                    id: parsWidgetHover
                    target: null
                    enabled: parsPanelWave.safe
                    // Non-blocking by default; do not set Qt 6.3-only blocking in QtQuick 2.15.
                    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                    onHoveredChanged: parsPanelWave.wake()
                    onPointChanged: if (hovered) parsPanelWave.wake()
                }
"""

def panel_wave_patch(text: str) -> str:
    # Version-gated, single-anchor extension of the installed panel containment.
    if 'id: currentLayout' not in text or 'property bool isAppletContainer: true' not in text or 'required property Item applet' not in text:
        raise PatchError('Panel widget wave: incompatible Plasma panel layout.')
    marker = 'ContainmentItem {\n    id: root\n'
    text = replace_once(text, marker, marker + PANEL_WAVE_ROOT, 'Panel containment')
    anchor = '                property bool isAppletContainer: true\n'
    return replace_once(text, anchor, anchor + PANEL_WAVE_HOVER, 'Panel applet hover observer')

def compact_patch(text: str) -> str:
    text = replace_once(text, 'Kirigami.Icon {', 'Item {', 'Default compact root')
    text = replace_once(text, '    id: defaultCompactRepresentation', '''    id: defaultCompactRepresentation
    // PARS_MOTION_PATCH
    property string parsMode: ""
    property bool parsBtConnected: false
    property bool parsBtEnabled: true
    property bool parsPopupOpen: false
''', 'Default compact id')
    return replace_once(text, '    source: Plasmoid.icon || "plasma"\n    active: mouseArea.containsMouse', '''    Kirigami.Icon {
        anchors.fill: parent
        source: Plasmoid.icon || "plasma"
        active: mouseArea.containsMouse
        visible: !parsArt.useCustom || !parsArt.ready
    }
    ParsMotionTray {
        id: parsArt
        anchors.fill: parent
        mode: defaultCompactRepresentation.parsMode
        networkIcon: String(Plasmoid.icon)
        bluetoothConnected: defaultCompactRepresentation.parsBtConnected
        bluetoothEnabled: defaultCompactRepresentation.parsBtEnabled
        popupOpen: defaultCompactRepresentation.parsPopupOpen
    }''', 'Default compact artwork')

def tray_patch(text: str, mode: str) -> str:
    if mode == 'sound':
        return replace_once(text, '''        Kirigami.Icon {
            anchors.fill: parent
            source: plasmoid.icon
            active: parent.containsMouse
        }''', '''        // PARS_MOTION_PATCH
        Kirigami.Icon {
            anchors.fill: parent
            source: plasmoid.icon
            active: parent.containsMouse
            visible: !parsSound.useCustom || !parsSound.ready
        }
        ParsMotionTray {
            id: parsSound
            anchors.fill: parent
            mode: "sound"
            volume: PreferredDevice.sink ? main.volumePercent(PreferredDevice.sink.volume) : 0
            muted: !PreferredDevice.sink || PreferredDevice.sink.muted || main.isDummyOutput(PreferredDevice.sink)
        }''', 'Volume compact icon')
    if re.search(r'^\s*compactRepresentation\s*:', text, re.M):
        raise PatchError(f'{mode}: existing custom compact representation; refusing to override.')
    root, name, extra = {
        'wifi':('mainWindow','wifi',''),
        'bluetooth':('root','bt','        parsBtConnected: BluezQt.Manager.connectedDevices.length > 0\n        parsBtEnabled: BluezQt.Manager.bluetoothOperational\n'),
        'clipboard':('main','copy','        parsPopupOpen: main.expanded\n'),
    }[mode]
    marker=f'    id: {root}\n'
    return replace_once(text,marker,marker+f'\n    // PARS_MOTION_PATCH\n    compactRepresentation: ParsMotionCompact {{\n        plasmoidItem: {root}\n        parsMode: "{name}"\n{extra}    }}\n',mode)

def clock_patch(text: str, use_google: bool) -> str:
    if not re.search(r"^import org\.kde\.kirigami(?: [0-9.]+)? as Kirigami\s*$",text,re.M):
        text="import org.kde.kirigami as Kirigami\n"+text
    text=replace_once(text,'    id: main\n','    id: main\n    ParsMotionPrefs { id: parsClockPrefs }\n','Clock root')
    if use_google:
        start=text.index('        id: fontHelper\n') if '        id: fontHelper\n' in text else -1
        if start < 0: raise PatchError('Clock font helper not found.')
        end=text.find('\n    }',start)
        if end<0: raise PatchError('Clock font helper incomplete.')
        helper=text[start:end]
        for prop,val in [('family','"Google Sans"'),('weight','Font.Normal'),('italic','false'),('pixelSize','main.pointToPixel(11)')]:
            match=re.findall(rf'^        font\.{prop}: (.*)$',helper,re.M)
            if len(match)!=1:raise PatchError('Clock '+prop+': incompatible source layout.')
            helper=replace_pattern(helper,rf'^        font\.{prop}: .*$',f'        font.{prop}: parsClockPrefs.featureEnabled("clockfont") ? ({val}) : ({match[0]})','Clock '+prop)
        text=text[:start]+helper+text[end:]
    marker='                id: timeLabel\n'
    if text.count(marker)!=1: raise PatchError('Clock time label not found.')
    start=text.index(marker)
    end=text.find('\n            }',start)
    if end<0: raise PatchError('Clock time label incomplete.')
    overlay='''

                // PARS_MOTION_PATCH
                ParsMotionClock {
                    id: parsClockRoll
                    anchors.fill: parent
                    value: timeLabel.text
                    clockFont: parsClockPrefs.featureEnabled("clockfont") ? fontHelper.font : timeLabel.font
                    motionEnabled: parsClockPrefs.featureEnabled("clock")
                    ink: parsClockPrefs.colorFor("clock", Kirigami.Theme.textColor)
                    horizontalPanel: Plasmoid.formFactor === PlasmaCore.Types.Horizontal
                }
                Binding {
                    target: timeLabel
                    property: "color"
                    value: "transparent"
                    when: parsClockRoll.visible
                }'''
    return text[:end]+overlay+text[end:]

def control_patch(text: str) -> str:
    # Keep the third-party widget's actual mouse area and configured custom icon.
    old='''        Kirigami.Icon {
            Layout.fillWidth: true
            Layout.fillHeight: true
            source: useCustomButtonImage ? Plasmoid.configuration.customButtonImage : Plasmoid.configuration.icon
            smooth: true'''
    new='''        // PARS_MOTION_PATCH
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Kirigami.Icon {
                anchors.fill: parent
                source: compactRep.useCustomButtonImage ? Plasmoid.configuration.customButtonImage : Plasmoid.configuration.icon
                visible: (compactRep.useCustomButtonImage && !parsControlArt.customArtworkReady) || !parsControlArt.motionEnabled
            }
            ParsMotionControl {
                id: parsControlArt
                anchors.fill: parent
                opened: root.expanded
                visible: (!compactRep.useCustomButtonImage || customArtworkReady) && motionEnabled
            }'''
    return replace_once(text,old,new,'Control Station compact representation')

def qml(name: str) -> bytes:
    return (QML/name).read_bytes()

def build(selected: set[str], read: Callable[[str],str], compact: Callable[[],str], use_google: bool, *, panel_wave: bool=False) -> dict[str,bytes]:
    """Build only selected modules from trusted local baseline files."""
    out: dict[str,bytes]={}
    def put(key,text): out[key]=text.encode('utf-8')
    def add(prefix,names):
        for name in names: out[prefix+name]=qml(name)
    if selected & TASK_FEATURES:
        p='system/'+TASK
        task,main=task_patch(read(p+'Task.qml'),read(p+'main.qml'),selected)
        put(p+'Task.qml',task);put(p+'main.qml',main)
        add(p,['ParsMotionState.qml','ParsMotionTask.qml','ParsMotionPrefs.qml','ParsMotionFolder.qml','ParsMotionGear.qml','ParsMotionTerminal.qml','ParsMotionBridge.qml','ParsMotionCustomIcon.qml'])
    if panel_wave and (selected & {"hover", "launcher"}):
        p="system/"+PANEL
        put(p+"main.qml",panel_wave_patch(read(p+"main.qml")))
        add(p,["ParsMotionPanelWave.qml","ParsMotionPrefs.qml","ParsMotionBridge.qml","ParsMotionLauncher.qml","ParsMotionTray.qml","ParsMotionControl.qml","ParsMotionCustomIcon.qml"])
    for mode,plugin in TRAY.items():
        if mode not in selected: continue
        p='system/'+plugin+'/contents/ui/'
        put(p+'main.qml',tray_patch(read(p+'main.qml'),mode))
        add(p,['ParsMotionTray.qml','ParsMotionPrefs.qml','ParsMotionCustomIcon.qml'])
        if mode!='sound':put(p+'ParsMotionCompact.qml',compact_patch(compact()))
    if 'clock' in selected:
        p='system/'+CLOCK
        put(p+'DigitalClock.qml',clock_patch(read(p+'DigitalClock.qml'),use_google))
        add(p,['ParsMotionClock.qml','ParsMotionPrefs.qml'])
    if 'control' in selected:
        p='user/'+CONTROL
        put(p+'CompactRepresentation.qml',control_patch(read(p+'CompactRepresentation.qml')))
        add(p,['ParsMotionControl.qml','ParsMotionPrefs.qml','ParsMotionCustomIcon.qml'])
    return out

def allowed_keys() -> set[str]:
    """Hard allowlist, independent of manifests and caller input."""
    keys={'system/'+TASK+x for x in ['Task.qml','main.qml','ParsMotionState.qml','ParsMotionTask.qml','ParsMotionPrefs.qml','ParsMotionFolder.qml','ParsMotionGear.qml','ParsMotionTerminal.qml','ParsMotionBridge.qml','ParsMotionCustomIcon.qml']}
    for mode,p in TRAY.items():
        keys.update('system/'+p+'/contents/ui/'+x for x in ['main.qml','ParsMotionTray.qml','ParsMotionPrefs.qml','ParsMotionCompact.qml','ParsMotionCustomIcon.qml'])
    keys.update('system/'+CLOCK+x for x in ['DigitalClock.qml','ParsMotionClock.qml','ParsMotionPrefs.qml'])
    keys.update('user/'+CONTROL+x for x in ['CompactRepresentation.qml','ParsMotionControl.qml','ParsMotionPrefs.qml','ParsMotionCustomIcon.qml'])
    from .control_glass import managed_keys
    keys.update(managed_keys())
    keys.update('system/'+PANEL+x for x in ('main.qml','ParsMotionPanelWave.qml','ParsMotionPrefs.qml','ParsMotionBridge.qml','ParsMotionLauncher.qml','ParsMotionTray.qml','ParsMotionControl.qml','ParsMotionCustomIcon.qml'))
    return keys
