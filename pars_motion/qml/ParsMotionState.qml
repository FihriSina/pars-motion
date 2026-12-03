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
