// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Window
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.taskmanager as TaskManager

Item {
    id: motion
    property var taskModel: null
    property bool folderEnabled: true
    property bool terminalEnabled: true
    property bool settingsEnabled: true
    property bool hoverEnabled: true
    readonly property bool folderActive: folderEnabled && prefs.featureEnabled("folder")
    readonly property bool terminalActive: terminalEnabled && prefs.featureEnabled("terminal")
    readonly property bool settingsActive: settingsEnabled && prefs.featureEnabled("settings")
    readonly property bool hoverActive: hoverEnabled && prefs.featureEnabled("hover")
    // A separate, transparent Plasma surface is necessary: Wayland clips
    // ordinary QML children at the panel window boundary.
    property Item waveRoot: null
    readonly property Item waveContainer: waveRoot ? waveRoot.taskList : null
    readonly property bool waveEligible: hoverActive && !!waveRoot && !!waveContainer
                                         && waveRoot.iconsOnly && !waveRoot.vertical
                                         && waveContainer.rows === 1 && duration(140) > 0
    readonly property bool waveTracking: waveEligible && !waveRoot.dragSource
                                         && !(waveRoot.groupDialog && waveRoot.groupDialog.visible)
                                         && (!waveRoot.plasmoid || !waveRoot.plasmoid.userConfiguring)
    property Item waveFallbackTask: null
    readonly property bool waveFallbackActive: !!waveFallbackTask && waveFallbackTask.parent === waveContainer
                                              && waveFallbackTask.containsMouse
    readonly property bool waveActive: waveTracking && (wavePointer.hovered || waveFallbackActive)
    readonly property real waveX: wavePointer.hovered ? wavePointer.point.position.x
        : waveFallbackActive ? waveFallbackTask.x + waveFallbackTask.width / 2 : 0
    property var waveArts: []
    property var waveLayout: []
    property var waveWindow: null
    property rect waveRect: Qt.rect(0,0,1,1)
    property bool waveShowing: false
    property bool waveAbove: true
    property real waveStrength: 0
    property real waveFocus: 0
    property double waveTime: 0
    property bool waveFailed: false
    property double waveShownAt: 0
    // Native pointer grabs and startup delegates can briefly interrupt hover.
    // Preserve the existing focus/strength, never reinitialize on a click.
    property Item wavePressedArt: null
    property double wavePressUntil: 0
    property double waveClickUntil: 0
    function noteWavePress(art, down) {
        if (down && waveTracking && waveShowing && placementFor(art)) {
            wavePressedArt = art
            wavePressUntil = Date.now() + 1500
        } else if (!down && wavePressedArt === art) {
            wavePressedArt = null
            wavePressUntil = 0
            waveClickUntil = Date.now() + 220
        }
    }
    function noteActivation(art) {
        if (!waveTracking || !waveShowing || !placementFor(art)) return
        waveClickUntil = Date.now() + 220
        // Begin the custom motion at the accepted click. Actual task-model
        // startup/window state takes over; a failed launch returns to idle.
        if (!art.launcher || !initialized) return
        if (art.folder && !folderOpen) { folderLaunchPending = true; folderLaunchTimeout.restart() }
        if (art.terminal && !terminalOpen) { terminalLaunchPending = true; terminalLaunchTimeout.restart() }
        if (art.settings && !settingsOpen) { settingsLaunchPending = true; settingsLaunchTimeout.restart() }
    }
    function noteNativeHover(task, inside) {
        if (inside && task && task.parent === waveContainer) waveFallbackTask = task
        else if (waveFallbackTask === task) waveFallbackTask = null
    }
    function registerWaveRoot(root) {
        if (root && root.iconsOnly && waveRoot !== root) waveRoot = root
    }
    function registerWaveArt(art) {
        if (waveArts.indexOf(art) < 0) waveArts = waveArts.concat([art])
    }
    function unregisterWaveArt(art) {
        waveArts = waveArts.filter(function(a) { return a && a !== art })
        if (wavePressedArt === art) {
            wavePressedArt = null; wavePressUntil = 0
            waveClickUntil = Date.now() + 220
        }
    }
    function cancelWave() {
        waveShowing = false; waveLayout = []; waveStrength = 0; waveTime = 0; waveShownAt = 0
        wavePressedArt = null; wavePressUntil = 0; waveClickUntil = 0
    }
    onWaveTrackingChanged: if (!waveTracking) cancelWave()
    HoverHandler {
        id: wavePointer
        parent: motion.waveContainer || motion
        target: null
        enabled: motion.waveTracking
        blocking: false
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    }
    function waveWeight(distance) {
        var d = Math.abs(distance)
        return d >= 3 ? 0 : (1 + Math.cos(Math.PI * d / 3)) / 2
    }
    // Pure geometry. Preserve every idle center and size; enlarge the gap only
    // when the painted widths need it. The pointer anchors the moving group.
    function wavePositions(items, focus, strength, left, right) {
        if (!items.length) return []
        var n = items.length, scales = [], centers = [], half = []
        var amount = Math.max(0, Math.min(1, strength))
        for (var pass = 0; pass < 13; ++pass) {
            scales = []; centers = []; half = []
            for (var i = 0; i < n; ++i) {
                var a = items[i]
                var sc = 1 + .7 * amount * waveWeight((a.cx-focus)/Math.max(1,a.pitch))
                scales.push(sc); half.push(a.w*a.extra*sc/2)
                if (i === 0) centers.push(a.cx)
                else {
                    var b = items[i-1], natural = a.cx-b.cx
                    var needed = natural + Math.max(0, half[i]+half[i-1]+2-Math.max(natural, (a.w*a.extra+b.w*b.extra)/2+2))
                    centers.push(centers[i-1]+needed)
                }
            }
            if (centers[n-1]+half[n-1]-centers[0]+half[0] <= right-left+.001) break
            if (pass === 11) amount = 0
            else amount *= .75
        }
        // Zero strength must never move an existing native icon.
        if (amount <= 0) return items.map(function(a) { return {scale:1,cx:a.cx} })
        var k = 0
        while (k+1 < n && items[k+1].cx < focus) ++k
        var j = Math.min(n-1,k+1), f = j === k ? 0 : Math.max(0,Math.min(1,(focus-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift = (items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift = Math.max(left+half[0]-centers[0], Math.min(right-half[n-1]-centers[n-1], shift))
        return items.map(function(a,i) { return {scale:scales[i],cx:centers[i]+shift} })
    }
    function placementFor(art) {
        for (var i=0;i<waveLayout.length;++i) if (waveLayout[i].art === art) return waveLayout[i]
        return null
    }
    function updateWave() {
        if (!waveTracking || waveFailed) { cancelWave(); return }
        var items = [], screen = waveRoot.plasmoid && waveRoot.plasmoid.containment ? waveRoot.plasmoid.containment.screenGeometry : null
        if (!screen || screen.width < 1 || screen.height < 1) { cancelWave(); return }
        for (var i=0;i<waveArts.length;++i) {
            var a=waveArts[i]
            if (!a || !a.inPanel || !a.visible || !a.nativeTask || a.nativeTask.parent !== waveContainer || a.width <= 0 || a.height <= 0) continue
            if (a.nativeTask.contextMenu && a.nativeTask.contextMenu.status === PlasmaExtras.Menu.Open) { cancelWave(); return }
            var pos=a.mapToGlobal(0,0)
            if (!isFinite(pos.x) || !isFinite(pos.y)) continue
            items.push({art:a, cx:pos.x+a.width/2, y:pos.y, w:a.width, h:a.height, pitch:a.nativeTask.width, extra:a.terminal?1.12:1})
        }
        if (!items.length) { cancelWave(); return }
        items.sort(function(a,b) { return a.cx-b.cx })
        var target = waveContainer.mapToGlobal(waveX,0).x
        var near=false
        for (var z=0;z<items.length;++z) if (Math.abs(target-items[z].cx)<items[z].pitch) near=true
        var now=Date.now()
        var pointerActive = waveActive && near
        // Never override a known live pointer position. Bridge only temporary
        // hover loss during a native click, then ease back normally.
        var clickBridge = waveShowing && !waveActive && (now < wavePressUntil || now < waveClickUntil)
        var active = pointerActive || clickBridge
        if (!active && waveStrength <= .012) { cancelWave(); return }
        var dt=waveTime ? Math.min(50,Math.max(1,now-waveTime)) : 16
        waveTime=now
        var ease=1-Math.exp(-dt/42)
        if (pointerActive) {
            if (waveStrength <= .012) waveFocus=target
            else waveFocus+=(target-waveFocus)*ease
        }
        waveStrength+=((active?1:0)-waveStrength)*ease
        waveAbove=waveRoot.plasmoid.location !== PlasmaCore.Types.TopEdge
        // Fixed window extent throughout a normal hover: avoid moving/resizing
        // the Wayland surface for each animation frame. Use actual screen bounds.
        var left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity,maxPitch=1
        for (var t=0;t<items.length;++t) {
            var v=items[t], ext=v.h*v.extra*.7+8
            left=Math.min(left,v.cx-v.w*v.extra/2); right=Math.max(right,v.cx+v.w*v.extra/2)
            top=Math.min(top,v.y-(waveAbove?ext:8)); bottom=Math.max(bottom,v.y+v.h+(waveAbove?8:ext))
            maxPitch=Math.max(maxPitch,v.pitch)
        }
        left=Math.max(screen.x,Math.floor(left-maxPitch*2.5)); right=Math.min(screen.x+screen.width,Math.ceil(right+maxPitch*2.5))
        top=Math.max(screen.y,Math.floor(top)); bottom=Math.min(screen.y+screen.height,Math.ceil(bottom))
        if (right-left<1 || bottom-top<1) { cancelWave(); return }
        var rect=Qt.rect(left,top,right-left,bottom-top)
        var changed=rect.x!==waveRect.x || rect.y!==waveRect.y || rect.width!==waveRect.width || rect.height!==waveRect.height
        // A launcher becoming a startup/window can change the native bounds.
        // Update the existing surface instead of hiding and reopening it.
        if (changed) waveRect=rect
        var placements=wavePositions(items,waveFocus,waveStrength,left+1,right-1)
        waveLayout=items.map(function(a,i) { return {art:a.art,x:placements[i].cx-left-a.w/2,y:a.y-top,scale:placements[i].scale} })
        if (!waveWindow) {
            try { waveWindow=waveDialogComponent.createObject(motion) }
            catch (e) { console.warn("PARS_MOTION Dock Wave overlay:",e); waveFailed=true; cancelWave(); return }
            if (!waveWindow) { waveFailed=true; cancelWave(); return }
            console.info("PARS_MOTION_WAVE_SURFACE_CREATED")
        }
        if (!waveShowing || changed) {
            if (!(waveWindow.flags & Qt.WindowTransparentForInput)) {
                console.warn("PARS_MOTION Dock Wave: transparent input flag unavailable")
                waveFailed=true; cancelWave(); return
            }
            waveWindow.x=left; waveWindow.y=top
            waveShownAt=now
            waveShowing=true
        } else if (now-waveShownAt>750 && (!waveWindow.presented || !waveWindow.visible || Math.abs(waveWindow.x-left)>2 || Math.abs(waveWindow.y-top)>2)) {
            console.warn("PARS_MOTION Dock Wave: overflow surface unavailable; native icons restored")
            waveFailed=true; cancelWave()
        }
    }
    Timer {
        interval: 16; repeat: true
        running: motion.waveTracking && !motion.waveFailed && (motion.waveActive || motion.waveShowing || motion.waveStrength > .012)
        onTriggered: {
            try { motion.updateWave() }
            catch (e) {
                console.warn("PARS_MOTION Dock Wave:",e)
                motion.waveFailed=true; motion.cancelWave()
            }
        }
    }
    Component {
        id: waveDialogComponent
        PlasmaCore.Dialog {
            id: waveDialog
            // Qt's Wayland backend installs an empty input region for
            // WindowTransparentForInput. The original panel handles all clicks.
            type: PlasmaCore.Dialog.Tooltip
            location: PlasmaCore.Types.Floating
            backgroundHints: PlasmaCore.Dialog.NoBackground
            flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
            color: "transparent"
            hideOnWindowDeactivate: false
            property bool presented: false
            onVisibleChanged: if (!visible) presented=false
            onFrameSwapped: if (visible && !presented) presented=true
            visible: motion.waveShowing
            width: motion.waveRect.width
            height: motion.waveRect.height
            mainItem: Item {
                width: motion.waveRect.width
                height: motion.waveRect.height
                Repeater {
                    model: motion.waveArts
                    delegate: Loader {
                        id: clone
                        required property var modelData
                        property bool overflowCopy: true
                        readonly property var placement: motion.placementFor(modelData)
                        active: !!modelData && !!placement && motion.waveShowing
                        sourceComponent: modelData ? modelData.waveArtwork : null
                        width: modelData ? modelData.width : 0
                        height: modelData ? modelData.height : 0
                        x: placement ? placement.x : 0
                        y: placement ? placement.y : 0
                        scale: placement ? placement.scale : 1
                        transformOrigin: motion.waveAbove ? Item.Bottom : Item.Top
                        visible: active && status === Loader.Ready
                        Binding {
                            target: clone.modelData || null
                            property: "waveCloneReady"
                            value: clone.visible && waveDialog.visible && waveDialog.presented
                            when: !!clone.modelData
                            restoreMode: Binding.RestoreBindingOrValue
                        }
                    }
                }
            }
        }
    }
    property bool initialized: false
    property bool folderOpen: false
    property bool terminalOpen: false
    property bool settingsOpen: false
    readonly property color accent: prefs.accent
    readonly property color folderColor: prefs.folderColor
    function duration(ms) { return prefs.duration(ms) }
    readonly property string settingsStyle: prefs.gearStyle
    ParsMotionPrefs { id: prefs; readPalette: motion.folderEnabled; readGear: motion.settingsEnabled }
    property bool folderLaunchPending: false
    property bool terminalLaunchPending: false
    property bool settingsLaunchPending: false
    Timer { id: folderLaunchTimeout; interval: 1800; onTriggered: motion.folderLaunchPending = false }
    Timer { id: terminalLaunchTimeout; interval: 1800; onTriggered: motion.terminalLaunchPending = false }
    Timer { id: settingsLaunchTimeout; interval: 1800; onTriggered: motion.settingsLaunchPending = false }
    property real folderProgress: folderOpen || folderLaunchPending ? 1 : 0
    property real terminalProgress: terminalOpen || terminalLaunchPending ? 1 : 0
    property real settingsProgress: settingsOpen || settingsLaunchPending ? 1 : 0
    Behavior on folderProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration((motion.folderOpen || motion.folderLaunchPending) ? 480 : 380); easing.type: Easing.InOutCubic } }
    Behavior on terminalProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration((motion.terminalOpen || motion.terminalLaunchPending) ? 420 : 360); easing.type: Easing.InOutCubic } }
    Behavior on settingsProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration(motion.settingsStyle === "classic" ? ((motion.settingsOpen || motion.settingsLaunchPending) ? 480 : 380) : 1250); easing.type: Easing.InOutCubic } }
    function scan() {
        var m = taskModel
        if (!m) return
        var f = false, t = false, s = false
        try {
            for (var i = 0; i < m.count; i++) {
                var idx = m.makeModelIndex(i)
                var key = String(m.data(idx, TaskManager.AbstractTasksModel.AppId)) + " " + String(m.data(idx, TaskManager.AbstractTasksModel.LauncherUrlWithoutIcon))
                var opened = m.data(idx, TaskManager.AbstractTasksModel.IsWindow) || m.data(idx, TaskManager.AbstractTasksModel.IsGroupParent) || m.data(idx, TaskManager.AbstractTasksModel.IsStartup)
                if (!opened) continue
                if (/(^|[^a-z0-9])dolphin([^a-z0-9]|$)/i.test(key)) f = true
                if (/(^|[^a-z0-9])konsole([^a-z0-9]|$)/i.test(key)) t = true
                if (/(^|[^a-z0-9])systemsettings([^a-z0-9]|$)/i.test(key)) s = true
            }
        } catch (e) {
            console.warn("PARS_MOTION task model:", e)
            return
        }
        folderOpen = f; terminalOpen = t; settingsOpen = s
        // Set confirmed state before clearing anticipation: progress target
        // remains 1 throughout startup -> real window handoff.
        if (f) { folderLaunchPending = false; folderLaunchTimeout.stop() }
        if (t) { terminalLaunchPending = false; terminalLaunchTimeout.stop() }
        if (s) { settingsLaunchPending = false; settingsLaunchTimeout.stop() }
        initialized = true
    }
    Timer { id: scanTimer; interval: 40; repeat: false; onTriggered: motion.scan() }
    Connections {
        target: motion.taskModel
        ignoreUnknownSignals: true
        function onCountChanged() { scanTimer.restart() }
        function onDataChanged() { scanTimer.restart() }
        function onRowsInserted() { scanTimer.restart() }
        function onRowsRemoved() { scanTimer.restart() }
        function onRowsMoved() { scanTimer.restart() }
        function onModelReset() { scanTimer.restart() }
        function onLayoutChanged() { scanTimer.restart() }
    }
    onTaskModelChanged: if (scanTimer) scanTimer.restart()
    Component.onCompleted: scanTimer.start()
}
