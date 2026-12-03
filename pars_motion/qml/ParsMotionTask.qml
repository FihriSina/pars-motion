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

    readonly property bool isDolphin: /(^|[^a-z0-9])dolphin([^a-z0-9]|$)/i.test(appKey)
    readonly property bool folder: inPanel && !!motionState && motionState.folderActive && isDolphin
    readonly property bool terminal: inPanel && !!motionState && motionState.terminalActive && /(^|[^a-z0-9])konsole([^a-z0-9]|$)/i.test(appKey)
    readonly property bool settings: inPanel && !!motionState && motionState.settingsActive && /(^|[^a-z0-9])systemsettings([^a-z0-9]|$)/i.test(appKey)
    readonly property bool hoverEffect: inPanel && !!motionState && motionState.hoverActive
    readonly property real folderProgress: folder ? motionState.folderProgress : 0
    readonly property real terminalProgress: terminal ? motionState.terminalProgress : 0
    readonly property real settingsProgress: settings ? motionState.settingsProgress : 0

    // New gears must not grow, shrink or move off-centre during their rotation.
    readonly property bool stableGear: settings && motionState.settingsStyle !== "classic"
    property real lift: hoverEffect && !stableGear && hovered ? -Math.min(height*.06, 2) : 0
    scale: hoverEffect && !stableGear ? (pressed ? .95 : hovered ? 1.10 : 1) : 1
    Behavior on scale { NumberAnimation { duration: art.motionState ? art.motionState.duration(170) : 0; easing.type: Easing.OutCubic } }
    Behavior on lift { NumberAnimation { duration: art.motionState ? art.motionState.duration(170) : 0; easing.type: Easing.OutCubic } }
    transform: Translate { y: art.lift }

    // A prepared Dolphin uses the full-size layered folder, not a badge.
    // Use a known folder icon while its Canvas initializes.
    readonly property bool folderDrawn: folder && folderLoader.status === Loader.Ready
                                         && !!folderLoader.item && folderLoader.item.ready
    Kirigami.Icon {
        id: originalIcon
        anchors.fill: parent
        enabled: true
        source: art.folder ? "folder" : (art.decoration || (art.isDolphin ? "system-file-manager" : ""))
        fallback: art.isDolphin ? "folder" : "unknown"
        active: art.highlighted
        visible: !art.folderDrawn && (!art.settings || settingsGear.status !== Loader.Ready || !settingsGear.item || !settingsGear.item.ready)
        scale: art.terminal ? 1.12 : 1
        transformOrigin: Item.Center
        transform: Translate {
            y: art.terminal ? Math.min(art.height * .035, 1.5)
                              - 1.2 * Math.sin(Math.PI * art.terminalProgress)
                            : 0
        }
    }

    // Match the Konsole overlay to its enlarged icon without wrapping other icons.
    Item {
        anchors.fill: parent
        visible: art.terminal
        scale: art.terminal ? 1.12 : 1
        transformOrigin: Item.Center
        transform: Translate {
            y: Math.min(art.height * .035, 1.5)
               - 1.2 * Math.sin(Math.PI * art.terminalProgress)
        }
        Rectangle {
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

    // Restore the original V6/V7 layered folder in both launcher and window states.
    Loader {
        id: folderLoader
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        active: art.folder
        sourceComponent: ParsMotionFolder {
            progress: art.folderProgress
            accent: art.motionState ? art.motionState.folderColor : Kirigami.Theme.highlightColor
        }
    }

    // A single centered gear: no offset secondary gear or displaced hub.
    Loader {
        id: settingsGear
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        active: art.settings
        sourceComponent: ParsMotionGear {
            gearStyle: art.motionState ? art.motionState.settingsStyle : "classic"
            progress: art.settingsProgress
            accent: art.motionState ? art.motionState.accent : Kirigami.Theme.highlightColor
        }
    }
}
