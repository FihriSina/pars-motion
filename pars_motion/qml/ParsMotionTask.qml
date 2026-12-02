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

    readonly property bool folder: inPanel && !!motionState && motionState.folderActive && /(^|[^a-z0-9])dolphin([^a-z0-9]|$)/i.test(appKey)
    readonly property bool terminal: inPanel && !!motionState && motionState.terminalActive && /(^|[^a-z0-9])konsole([^a-z0-9]|$)/i.test(appKey)
    readonly property bool settings: inPanel && !!motionState && motionState.settingsActive && /(^|[^a-z0-9])systemsettings([^a-z0-9]|$)/i.test(appKey)
    readonly property bool hoverEffect: inPanel && !!motionState && motionState.hoverActive
    readonly property real folderProgress: folder ? motionState.folderProgress : 0
    readonly property real terminalProgress: terminal ? motionState.terminalProgress : 0
    readonly property real settingsProgress: settings ? motionState.settingsProgress : 0

    property real lift: hoverEffect && hovered ? -Math.min(height*.06, 2) : 0
    scale: hoverEffect ? (pressed ? .95 : hovered ? 1.10 : 1) : 1
    Behavior on scale { NumberAnimation { duration: art.motionState ? art.motionState.duration(170) : 0; easing.type: Easing.OutCubic } }
    Behavior on lift { NumberAnimation { duration: art.motionState ? art.motionState.duration(170) : 0; easing.type: Easing.OutCubic } }
    transform: Translate { y: art.lift }

    // Always retain the real application icon from the active icon theme.
    // Pars Motion adds motion and small accents; it never replaces the app icon.
    Kirigami.Icon {
        id: originalIcon
        anchors.fill: parent
        source: art.decoration
        active: art.highlighted
        scale: 1 + (art.folder ? .035 * Math.sin(Math.PI * art.folderProgress) : 0)
               + (art.settings ? .025 * Math.sin(Math.PI * art.settingsProgress) : 0)
        rotation: art.settings ? 55 * art.settingsProgress : 0
        transform: Translate {
            y: art.folder ? -2.5 * Math.sin(Math.PI * art.folderProgress) :
               art.terminal ? -3 * Math.sin(Math.PI * art.terminalProgress) : 0
        }
    }

    // Small folder/document accent in the corner; the Tela Dolphin icon stays visible.
    Loader {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        width: Math.min(parent.width, parent.height) * .43
        height: width
        active: art.folder
        sourceComponent: ParsMotionFolder {
            progress: art.folderProgress
            accent: art.motionState ? art.motionState.folderColor : Kirigami.Theme.highlightColor
        }
    }

    // Soft accent ring on the original System Settings icon.
    Loader {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        width: Math.min(parent.width, parent.height) * .20
        height: width
        active: art.settings
        sourceComponent: ParsMotionGear {
            progress: art.settingsProgress
            accent: art.motionState ? art.motionState.accent : Kirigami.Theme.highlightColor
        }
    }

    // Terminal cursor is an overlay; the original Konsole icon is untouched.
    Rectangle {
        visible: art.terminal
        x: parent.width * (.69 + .10 * art.terminalProgress)
        y: parent.height * .66
        width: Math.max(2, parent.width * .075)
        height: Math.max(4, parent.height * .17)
        radius: 1.5
        color: art.motionState ? art.motionState.accent : Kirigami.Theme.highlightColor
        opacity: art.terminalProgress
        scale: .45 + .55 * art.terminalProgress
    }
}
