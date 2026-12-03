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
    property bool launcher: false
    property bool starting: false
    property Component startupIndicator: null
    // Overflow replicas own their artwork; a native delegate can disappear
    // without destroying the magnified copy.
    property bool overflowReplica: false
    readonly property bool artworkReady: nativeArtwork.status === Loader.Ready

    readonly property bool isDolphin: /(^|[^a-z0-9])dolphin([^a-z0-9]|$)/i.test(appKey)
    readonly property bool folder: inPanel && !!motionState && motionState.folderActive && isDolphin
    readonly property bool terminal: inPanel && !!motionState && motionState.terminalActive && /(^|[^a-z0-9])konsole([^a-z0-9]|$)/i.test(appKey)
    readonly property bool settings: inPanel && !!motionState && motionState.settingsActive && /(^|[^a-z0-9])systemsettings([^a-z0-9]|$)/i.test(appKey)
    readonly property bool hoverEffect: inPanel && !!motionState && motionState.hoverActive
    readonly property real folderProgress: folder ? motionState.folderProgress : 0
    readonly property real terminalProgress: terminal ? motionState.terminalProgress : 0
    readonly property real settingsProgress: settings ? motionState.settingsProgress : 0

    // Native task and native click region never change size.
    readonly property Item nativeTask: !overflowReplica && parent && parent.parent && parent.parent.tasksRoot
                                      ? parent.parent : null
    property var registeredState: null
    readonly property bool waveCloneReady: !overflowReplica && !!registeredState
                                          && registeredState.presentedSlotFor(art)
    function attachWaveRoot() {
        if (registeredState && (registeredState !== motionState || !inPanel || !nativeTask)) {
            registeredState.unregisterWaveArt(art)
            registeredState = null
        }
        if (inPanel && nativeTask && motionState) {
            motionState.registerWaveRoot(nativeTask.tasksRoot)
            motionState.registerWaveArt(art)
            registeredState = motionState
            motionState.noteNativeHover(nativeTask, hovered)
        }
    }
    onNativeTaskChanged: attachWaveRoot()
    onMotionStateChanged: attachWaveRoot()
    onInPanelChanged: attachWaveRoot()
    onHoveredChanged: if (inPanel && nativeTask && motionState) motionState.noteNativeHover(nativeTask, hovered)
    onPressedChanged: if (registeredState) registeredState.noteWavePress(art, pressed)
    function noteActivation() {
        // A visual effect must never prevent the native launcher action.
        try { if (registeredState) registeredState.noteActivation(art) }
        catch (e) { console.warn("PARS_MOTION Dock Wave activation:", e) }
    }
    Component.onCompleted: attachWaveRoot()
    Component.onDestruction: if (registeredState) registeredState.unregisterWaveArt(art)

    // The same live artwork is instantiated in the native panel and in the
    // click-through overflow window. No screenshots, distorted axes or idle zoom.
    Loader {
        id: nativeArtwork
        anchors.fill: parent
        sourceComponent: art.waveArtwork
        property bool overflowCopy: art.overflowReplica
        opacity: art.waveCloneReady ? 0 : 1
    }
    readonly property Component waveArtwork: Component {
        Item {
            id: painting
            readonly property bool folderDrawn: art.folder && folderLoader.status === Loader.Ready
                                                 && !!folderLoader.item && folderLoader.item.ready
            Kirigami.Icon {
                id: originalIcon
                anchors.fill: parent
                enabled: true
                source: art.folder ? "folder" : (art.decoration || (art.isDolphin ? "system-file-manager" : ""))
                fallback: art.isDolphin ? "folder" : "unknown"
                active: art.highlighted
                visible: !painting.folderDrawn && (!art.settings || settingsGear.status !== Loader.Ready || !settingsGear.item || !settingsGear.item.ready)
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
            // For ordinary applications the native startup indicator travels
            // with the magnified icon. Custom opening art itself is feedback.
            // If custom art is not ready, retain the native loading feedback.
            Loader {
                anchors.centerIn: parent
                width: Math.min(parent.width, parent.height)
                height: width
                active: !!painting.parent && painting.parent.overflowCopy && art.starting
                        && !(painting.folderDrawn || art.terminal || (art.settings
                            && settingsGear.status === Loader.Ready && settingsGear.item && settingsGear.item.ready))
                sourceComponent: art.startupIndicator
            }
        }
    }
}
