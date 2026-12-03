// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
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
    // One passive pointer observer per native task list; no overlay takes clicks.
    // The list is the real KDE GridLayout, not a replacement launcher.
    property Item waveRoot: null
    readonly property Item waveContainer: waveRoot ? waveRoot.taskList : null
    readonly property bool waveEligible: hoverActive && !!waveRoot && !!waveContainer
                                         && waveRoot.iconsOnly && !waveRoot.vertical
                                         && waveContainer.rows === 1 && duration(140) > 0
    readonly property bool waveTracking: waveEligible && !waveRoot.dragSource
                                         && !(waveRoot.groupDialog && waveRoot.groupDialog.visible)
                                         && (!waveRoot.plasmoid || !waveRoot.plasmoid.userConfiguring)
    // Native containsMouse is a fallback for themes/input paths that do not
    // deliver a continuous hover position to the GridLayout's observer.
    property Item waveFallbackTask: null
    readonly property bool waveFallbackActive: !!waveFallbackTask && waveFallbackTask.parent === waveContainer
                                              && waveFallbackTask.containsMouse
    readonly property bool waveActive: waveTracking && (wavePointer.hovered || waveFallbackActive)
    readonly property real waveX: wavePointer.hovered ? wavePointer.point.position.x
        : waveFallbackActive ? waveFallbackTask.x + waveFallbackTask.width / 2 : 0
    function noteNativeHover(task, inside) {
        if (inside && task && task.parent === waveContainer) waveFallbackTask = task
        else if (waveFallbackTask === task) waveFallbackTask = null
    }
    function registerWaveRoot(root) {
        if (root && root.iconsOnly && waveRoot !== root) waveRoot = root
    }
    HoverHandler {
        id: wavePointer
        parent: motion.waveContainer || motion
        target: null
        enabled: motion.waveTracking
        blocking: false
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    }
    // Cosine falloff: the nearest icon grows most, and three icon pitches
    // are enough to settle smoothly into the unchanged native dock.
    function waveWeight(distance) {
        var d = Math.abs(distance)
        return d >= 3 ? 0 : (1 + Math.cos(Math.PI * d / 3)) / 2
    }
    function wavePush(distance) {
        return Math.abs(distance) >= 3 ? 0 : Math.sin(Math.PI * distance / 3) * waveWeight(distance)
    }
    // Fixed native hitboxes. Reserve room for a 70% zoom when it fits; never
    // cross into an adjacent task or draw beyond the task's actual panel bounds.
    // Keep idle icons readable (up to 24 logical pixels minimum where space permits).
    function waveGeometry(cw, ch, aw, ah, cx, cy, extra, weight, push) {
        if (cw <= 0 || ch <= 0 || aw <= 0 || ah <= 0)
            return {scale: 1, dx: 0, dy: 0}
        var pad = Math.min(3, Math.min(cw, ch) * 0.10)
        var ew = aw * extra, eh = ah * extra + (extra > 1 ? 4 : 0)
        var cap = Math.min((cw - 2 * pad) / ew, (ch - 2 * pad) / eh)
        var rest = Math.min(1, cap, Math.max(Math.min(1, 24 / Math.min(aw, ah)), cap / 1.7))
        var peak = Math.min(cap, rest * 1.7)
        var scale = rest + (peak - rest) * Math.max(0, Math.min(1, weight))
        var slack = Math.max(0, cw - 2 * pad - ew * scale)
        var centerX = cw / 2 + slack * 0.40 * Math.max(-1, Math.min(1, push))
        var centerY = ch - pad - eh * scale / 2
        return {scale: scale, dx: centerX - cx, dy: centerY - cy}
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
    property real folderProgress: folderOpen ? 1 : 0
    property real terminalProgress: terminalOpen ? 1 : 0
    property real settingsProgress: settingsOpen ? 1 : 0
    Behavior on folderProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration(motion.folderOpen ? 480 : 380); easing.type: Easing.InOutCubic } }
    Behavior on terminalProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration(motion.terminalOpen ? 420 : 360); easing.type: Easing.InOutCubic } }
    Behavior on settingsProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration(motion.settingsStyle === "classic" ? (motion.settingsOpen ? 480 : 380) : 1250); easing.type: Easing.InOutCubic } }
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
