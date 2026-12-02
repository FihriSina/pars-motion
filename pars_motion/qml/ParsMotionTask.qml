// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami
Item {
    id: art
    property var motionState
    property string appKey: ""
    property var decoration
    property bool highlighted: false
    property bool inPanel: true
    property bool hovered: false
    property bool pressed: false
    readonly property bool folder: inPanel && !!motionState && motionState.folderEnabled && /(^|[^a-z0-9])dolphin([^a-z0-9]|$)/i.test(appKey)
    readonly property bool terminal: inPanel && !!motionState && motionState.terminalEnabled && /(^|[^a-z0-9])konsole([^a-z0-9]|$)/i.test(appKey)
    readonly property bool settings: inPanel && !!motionState && motionState.settingsEnabled && /(^|[^a-z0-9])systemsettings([^a-z0-9]|$)/i.test(appKey)
    readonly property bool hoverEffect: inPanel && !!motionState && motionState.hoverEnabled
    readonly property real terminalPhase: terminal ? motionState.terminalProgress : 0
    property real lift: hoverEffect && hovered ? -Math.min(height*.06,2) : 0
    scale: hoverEffect ? (pressed ? .95 : hovered ? 1.10 : 1) : 1
    Behavior on scale { NumberAnimation { duration:art.motionState ? art.motionState.duration(170) : 0; easing.type:Easing.OutCubic } }
    Behavior on lift { NumberAnimation { duration:art.motionState ? art.motionState.duration(170) : 0; easing.type:Easing.OutCubic } }
    transform: Translate { y: art.lift }
    Kirigami.Icon {
        anchors.fill:parent
        source:art.decoration
        active:art.highlighted
        visible: !(folderLoader.item && folderLoader.item.ready) && !(gearLoader.item && gearLoader.item.ready)
        scale: 1+.06*Math.sin(Math.PI*art.terminalPhase)
        transform: Translate {y:-4*Math.sin(Math.PI*art.terminalPhase)}
    }
    Loader {
        id:folderLoader; anchors.fill:parent; active:art.folder
        sourceComponent: ParsMotionFolder { progress:art.motionState.folderProgress; accent:art.motionState.folderColor }
    }
    Loader {
        id:gearLoader; anchors.fill:parent; active:art.settings
        sourceComponent: ParsMotionGear { progress:art.motionState.settingsProgress; accent:art.motionState.accent }
    }
    Rectangle {
        visible:art.terminal; x:parent.width*(.59+.15*art.terminalPhase); y:parent.height*.60
        width:Math.max(2,parent.width*.08);height:Math.max(4,parent.height*.19);radius:1.5
        color:art.motionState ? art.motionState.accent : Kirigami.Theme.highlightColor
        opacity:art.terminalPhase;scale:.45+.55*art.terminalPhase
    }
}
