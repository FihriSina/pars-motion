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
    property bool indicatorEnabled: false
    property bool runningWindow: false
    property bool activeWindow: false
    property bool minimizedWindow: false
    property bool attentionWindow: false
    property bool indicatorAtTop: false
    property real indicatorGap: 0
    property bool panelWavePresented: false
    property Item nativeAudioBadge: null
    property bool audioMuted: false
    property real replicaAudioOpacity: 0
    property real nativeOffsetX: 0
    readonly property bool fixedIndicator: indicatorEnabled && !!motionState && motionState.waveStyle === "fixed"
    readonly property bool hasIndicator: runningWindow || starting || attentionWindow
    // A pinned launcher still moves even without a running-window marker.
    // Displacement alone also produces a bridge when a neighbour pushes it.
    property real replicaZoom: Math.max(1,scale)
    readonly property real bridgeAmount: Math.max(shadowStrength,Math.min(.8,Math.abs(nativeOffsetX)*replicaZoom/Math.max(1,width*.65)))
    readonly property real fixedLift: overflowReplica && fixedIndicator ? 8 * bridgeAmount : 0
    property real shadowStrength: overflowReplica ? Math.max(0, Math.min(1, (scale-1)/.7)) : 0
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
    readonly property string customIconUrl: !motionState ? "" : folder ? motionState.artworkFor("folder") : terminal ? motionState.artworkFor("terminal") : settings ? motionState.artworkFor("settings") : ""
    readonly property real customPhase: folder ? folderProgress : terminal ? terminalProgress : settingsProgress

    // Native task and native click region never change size.
    readonly property Item nativeTask: !overflowReplica && parent && parent.parent && parent.parent.tasksRoot
                                      ? parent.parent : null
    property var registeredState: null
    readonly property bool waveCloneReady: !overflowReplica && (panelWavePresented || (!!registeredState
                                          && registeredState.presentedSlotFor(art)))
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
    // Hide the native badge visually only after a replacement frame exists.
    // Its original TapHandler, state machine and mute hit region remain intact.
    ShaderEffectSource {
        visible: false
        width: 1; height: 1
        live: false
        hideSource: true
        sourceItem: art.waveCloneReady ? art.nativeAudioBadge : null
    }
    // A stationary marker is outside the artwork Loader, so it stays visible
    // even when the native icon is replaced by the overflow artwork.
    Loader {
        anchors.fill: parent
        active: !art.overflowReplica && art.fixedIndicator && art.hasIndicator
        sourceComponent: markerComponent
    }
    Component {
        id: markerComponent
        Item {
            Rectangle {
                id: runningMarker
                visible: art.indicatorEnabled && art.hasIndicator
                anchors.horizontalCenter: parent.horizontalCenter
                y: art.indicatorAtTop ? -art.indicatorGap/(1+.7*art.shadowStrength) : parent.height-height+art.indicatorGap/(1+.7*art.shadowStrength)
                width: Math.min(parent.width*.58, art.activeWindow ? 20 : 12)
                height: Math.min(3,Math.max(2,parent.height*.065))
                radius: height/2
                color: art.attentionWindow ? "#f5bc67" : art.activeWindow
                       ? (art.motionState ? art.motionState.accent : Kirigami.Theme.highlightColor)
                       : "#b8c7d2"
                opacity: art.minimizedWindow ? .48 : art.activeWindow || art.attentionWindow ? 1 : .78
                border.width: .5
                border.color: "#45000000"
            }
        }
    }
    readonly property Component waveArtwork: Component {
        Item {
            id: painting
            readonly property bool folderDrawn: art.folder && folderLoader.status === Loader.Ready
                                                 && !!folderLoader.item && folderLoader.item.ready
            // Soft ambient/contact shadow, behind the icon and scaled with it.
            // Canvas is repainted only for size changes, not for every wave frame.
            Loader {
                anchors.fill: parent
                active: art.overflowReplica && !art.fixedIndicator
                sourceComponent: Canvas {
                    id: dockShadow
                    anchors.fill: parent
                    visible: art.overflowReplica && art.shadowStrength > .01
                    opacity: .78 * art.shadowStrength
                    onPaint: {
                        var ctx=getContext("2d")
                        if (!ctx) return
                        ctx.clearRect(0,0,width,height)
                        if (width < 2 || height < 2) return
                        ctx.save()
                        ctx.translate(width*.5,height*.67)
                        ctx.scale(width*.51,height*.34)
                        var g=ctx.createRadialGradient(0,0,0,0,0,1)
                        g.addColorStop(0,"#ad000000")
                        g.addColorStop(.55,"#63000000")
                        g.addColorStop(1,"transparent")
                        ctx.fillStyle=g
                        ctx.fillRect(-1,-1,2,2)
                        ctx.restore()
                    }
                    onAvailableChanged: if (available) requestPaint()
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    onVisibleChanged: if (visible) requestPaint()
                }
            }
            // Kirigami rounds icons to a painted size that can be smaller
            // than the allocated item. Custom folder/gear art has its own
            // transparent margins. Join the painted geometry, not the slot.
            ParsMotionBridge {
                id: bridgeShadow
                readonly property bool customGear: art.settings && settingsGear.status === Loader.Ready && !!settingsGear.item && settingsGear.item.ready
                readonly property bool customTerminal: art.terminal && terminalLoader.status === Loader.Ready && !!terminalLoader.item && terminalLoader.item.ready
                readonly property real square: Math.min(iconContent.width,iconContent.height)
                readonly property real paintedW: customArt.ready ? customArt.paintedWidth*customArt.scale : painting.folderDrawn ? square*56/64 : customGear ? square*.89 : customTerminal ? square*50/64
                    : (originalIcon.paintedWidth>0 ? originalIcon.paintedWidth : square)*(art.terminal?1.12:1)
                readonly property real paintedH: customArt.ready ? customArt.paintedHeight*customArt.scale : painting.folderDrawn ? square : customGear ? square*.89 : customTerminal ? square*42/64
                    : (originalIcon.paintedHeight>0 ? originalIcon.paintedHeight : square)*(art.terminal?1.12:1)
                readonly property real terminalOffset: !customArt.ready && art.terminal && !customTerminal ? Math.min(art.height*.035,1.5)-1.2*Math.sin(Math.PI*art.terminalProgress) : 0
                readonly property real edgeDistance: customArt.ready ? paintedH/2 : painting.folderDrawn ? square*(art.indicatorAtTop ? .328125 : .375) : paintedH/2
                // Extend a short distance under the artwork, including its
                // transparent pixels. The icon covers the overlapping tip.
                readonly property real underlap: Math.max(1.5,paintedH*.12)
                readonly property real markerHeight: Math.min(3,Math.max(2,art.height*.065))
                anchorMid: art.width/2+art.nativeOffsetX
                anchorHalf: Math.min(art.width*.58,art.activeWindow?20:12)/(2*art.replicaZoom)
                anchorEdge: art.indicatorAtTop ? (markerHeight-art.indicatorGap)/art.replicaZoom
                    : art.height+(art.indicatorGap-markerHeight)/art.replicaZoom
                iconMid: iconContent.x+iconContent.width/2
                iconHalf: Math.max(1,paintedW*.48)
                iconEdge: iconContent.y+iconContent.height/2+(art.indicatorAtTop?-1:1)*(edgeDistance-underlap)
                    +(art.indicatorAtTop?art.fixedLift:-art.fixedLift)+terminalOffset
                atTop: art.indicatorAtTop
                amount: art.bridgeAmount
                drawEnabled: art.overflowReplica && art.fixedIndicator
            }
            // Only reserve a tiny, identical strip in all task icons; the
            // marker is part of this same artwork and travels with the icon.
            Item {
                id: iconContent
                anchors.fill: parent
                transform: Translate { y: art.indicatorAtTop ? art.fixedLift : -art.fixedLift }
                anchors.topMargin: art.indicatorEnabled && art.indicatorAtTop ? Math.max(0,4-art.indicatorGap) : 0
                anchors.bottomMargin: art.indicatorEnabled && !art.indicatorAtTop ? Math.max(0,4-art.indicatorGap) : 0
                ParsMotionCustomIcon {
                    id: customArt
                    anchors.centerIn: parent
                    width: Math.min(parent.width,parent.height)*.94; height: width
                    artworkUrl: art.customIconUrl
                    scale: 1 + .045*Math.sin(Math.PI*art.customPhase)
                    rotation: art.settings ? 12*art.customPhase : 0
                }
                // Keep the complete selected animation as a small status glyph;
                // native input, badges and marker remain outside this artwork.
                Item {
                    id: motionGlyph
                    width: parent.width*(customArt.ready?.48:1)
                    height: parent.height*(customArt.ready?.48:1)
                    x: parent.width-width; y: parent.height-height
                    Rectangle { anchors.fill: parent; radius: Math.min(width,height)*.22; visible: customArt.ready; color: "#d0253039" }
                Kirigami.Icon {
                    id: originalIcon
                    anchors.fill: parent
                    enabled: true
                    source: art.folder ? "folder" : (art.decoration || (art.isDolphin ? "system-file-manager" : ""))
                    fallback: art.isDolphin ? "folder" : "unknown"
                    active: art.highlighted
                    visible: !painting.folderDrawn && (!art.settings || settingsGear.status !== Loader.Ready || !settingsGear.item || !settingsGear.item.ready) && (!terminalLoader.item || !terminalLoader.item.ready)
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
                    visible: art.terminal && (!art.motionState || art.motionState.terminalStyle === "reference")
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
                        color: art.motionState ? art.motionState.terminalColor : Kirigami.Theme.highlightColor
                        opacity: art.terminalProgress
                        scale: .45 + .55 * art.terminalProgress
                    }
                }

                Loader {
                    id: terminalLoader
                    anchors.centerIn: parent
                    width: Math.min(parent.width,parent.height)
                    height: width
                    active: art.terminal && !!art.motionState && art.motionState.terminalStyle !== "reference"
                    sourceComponent: ParsMotionTerminal {
                        progress: art.terminalProgress
                        accent: art.motionState.terminalColor
                        motionStyle: art.motionState.terminalStyle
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
                        accent: art.motionState ? art.motionState.settingsColor : Kirigami.Theme.highlightColor
                        customColor: art.motionState ? art.motionState.settingsCustomColor : false
                    }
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
            Loader {
                anchors.fill: parent
                active: !art.fixedIndicator && art.indicatorEnabled && (art.runningWindow || art.starting || art.attentionWindow)
                sourceComponent: markerComponent
            }
            // The native audio state supplies opacity (including KDE's delay)
            // and mute state. The replacement is visual only, never a second button.
            Item {
                visible: art.overflowReplica && art.replicaAudioOpacity > .01
                opacity: art.replicaAudioOpacity
                width: Math.max(9, Math.min(20, Math.min(parent.width,parent.height)*.38))
                height: width
                x: parent.width-width*.83
                y: -height*.06 + (art.indicatorAtTop ? art.fixedLift : -art.fixedLift)
                Rectangle { anchors.fill: parent; radius: width/2; color: "#c8263038"; border.color: "#55ffffff"; border.width: .5 }
                Kirigami.Icon {
                    anchors.fill: parent
                    anchors.margins: Math.max(1,parent.width*.10)
                    source: art.audioMuted ? "audio-volume-muted-symbolic" : "audio-volume-high-symbolic"
                }
            }
        }
    }
}
