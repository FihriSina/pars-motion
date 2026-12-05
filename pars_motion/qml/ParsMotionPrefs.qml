// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as Plasma5Support

Item {
    id: prefs
    property bool polling: true
    property bool readPalette: false
    property bool readGear: false
    property bool readWaveStyle: false
    property bool readLauncherStyle: false
    property bool readControlStyle: false
    property bool readTerminalStyle: false
    // Only the Control Station opts in; defer nonessential reads during motion.
    property bool deferAppearanceRead: false
    property string waveStyle: "follow"
    property string launcherStyle: "pars-paw"
    property string controlStyle: "magnet"
    property string terminalStyle: "dock"
    readonly property string waveStyleCommand: "kreadconfig6 --file pars-motion-wave.rc --group DockWave --key Indicator --default follow"
    readonly property string launcherStyleCommand: "kreadconfig6 --file pars-motion-launcher.rc --group Launcher --key Style --default pars-paw"
    readonly property string controlStyleCommand: "kreadconfig6 --file pars-motion-control.rc --group Control --key Style --default magnet"
    readonly property string terminalStyleCommand: "kreadconfig6 --file pars-motion-terminal.rc --group Terminal --key Style --default dock"
    property string gearStyle: "classic"
    readonly property string gearCommand: "kreadconfig6 --file pars-motion-gear.rc --group Settings --key Style --default classic"
    property string runtimeFeatures: "all"
    readonly property string runtimeCommand: "kreadconfig6 --file pars-motion-live.rc --group Runtime --key Enabled --default all"
    // Parse only when the serialized preference changes, not on every binding.
    readonly property var runtimeFeatureList: runtimeFeatures.split(",")
    function featureEnabled(key) {
        return runtimeFeatures === "all" || runtimeFeatureList.indexOf(key) >= 0
    }
    property string palette: "auto"
    property string colorOverrides: ""
    property double lastAppearanceRead: 0
    readonly property string colorsCommand: "kreadconfig6 --file pars-motion-colors.rc --group Colors --key Values --default none"
    readonly property var parsedColors: parseColors(colorOverrides)
    function parseColors(serialized) {
        var colors=Object.create(null), entries=serialized.split(";")
        for (var i=0;i<entries.length;++i) {
            var parts=entries[i].split(":")
            // Preserve the former first-valid-value rule and strict HEX check.
            if (parts.length===2 && colors[parts[0]]===undefined && /^#[0-9a-fA-F]{6}$/.test(parts[1])) colors[parts[0]]=parts[1]
        }
        return colors
    }
    // Artwork rides along with the existing Colors read; no additional
    // process, timer, or file read per icon or animation frame.
    readonly property var parsedArtwork: parseArtwork(colorOverrides)
    function parseArtwork(serialized) {
        var result=Object.create(null), entries=serialized.split(";")
        for (var i=0;i<entries.length;++i) {
            var token=entries[i], split=token.indexOf(":")
            if (split<5 || token.substring(0,4)!=="art-") continue
            var key=token.substring(4,split), uri=token.substring(split+1)
            if (["folder","terminal","settings","launcher","wifi","sound","bluetooth","clipboard","control"].indexOf(key)<0) continue
            if (result[key]===undefined && /^file:\/\/\/[^?#;]*\/pars-motion-artwork\/[a-f0-9]{64}\.png$/.test(uri)) result[key]=uri
        }
        return result
    }
    function artworkFor(key) { return parsedArtwork[key] || "" }
    function colorFor(key, fallback) {
        var value=parsedColors[key]
        return value===undefined ? fallback : value
    }
    property color systemAccent: Kirigami.Theme.highlightColor
    property color customAccent: "transparent"
    property bool customValid: false
    readonly property color accent: customValid ? customAccent : systemAccent
    readonly property string accentCommand: "kreadconfig6 --file kdeglobals --group General --key AccentColor"
    readonly property string customAccentCommand: "kreadconfig6 --file pars-motionrc --group Appearance --key AccentColor --default auto"
    readonly property string paletteCommand: "kreadconfig6 --file pars-motionrc --group Folder --key Palette --default auto"
    function duration(ms) {
        // Respect the user's global reduced-motion / animation-speed setting.
        return Math.max(0, Math.round(ms * Kirigami.Units.longDuration / 200))
    }
    function chooseColor(c, mode) {
        var colors = {teal:"#00BFAE", nord:"#81A1C1", green:"#A3BE8C", blue:"#38A9DB", grey:"#9CA3AF"}
        if (["teal","nord","green","blue","grey"].indexOf(mode) >= 0)
            return colors[mode]
        var h = c.hsvHue * 360, s = c.hsvSaturation
        if (s < 0.18 || h < 0) return colors.grey
        if (h >= 65 && h < 155) return colors.green
        if (h >= 155 && h < 190) return colors.teal
        if (h >= 190 && h < 260) return s < 0.52 ? colors.nord : colors.blue
        return colors.grey
    }
    property color folderColor: colorFor("folder", chooseColor(accent, palette))
    Behavior on folderColor { ColorAnimation { duration: prefs.duration(320); easing.type: Easing.InOutCubic } }
    function refresh() {
        if (!reader.connectedSources.includes(runtimeCommand)) reader.connectSource(runtimeCommand)
        if (deferAppearanceRead) return
        // Runtime toggles retain the original 2.5 s response; expensive color
        // and style reads are coalesced at 5 s instead of every timer tick.
        var now=Date.now()
        if (lastAppearanceRead && now-lastAppearanceRead<4900) return
        lastAppearanceRead=now
        if (readWaveStyle && !reader.connectedSources.includes(waveStyleCommand)) reader.connectSource(waveStyleCommand)
        if (readLauncherStyle && !reader.connectedSources.includes(launcherStyleCommand)) reader.connectSource(launcherStyleCommand)
        if (readControlStyle && prefs.visible && !reader.connectedSources.includes(controlStyleCommand)) reader.connectSource(controlStyleCommand)
        if (readTerminalStyle && prefs.visible && !reader.connectedSources.includes(terminalStyleCommand)) reader.connectSource(terminalStyleCommand)
        if (!prefs.visible) return
        if (!reader.connectedSources.includes(accentCommand)) reader.connectSource(accentCommand)
        if (!reader.connectedSources.includes(customAccentCommand)) reader.connectSource(customAccentCommand)
        if (!reader.connectedSources.includes(colorsCommand)) reader.connectSource(colorsCommand)
        if (readPalette && !reader.connectedSources.includes(paletteCommand)) reader.connectSource(paletteCommand)
        if (readGear && !reader.connectedSources.includes(gearCommand)) reader.connectSource(gearCommand)
    }
    Plasma5Support.DataSource {
        id: reader
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var output = String(data.stdout || "").trim()
            if (sourceName === prefs.runtimeCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0)
                    prefs.runtimeFeatures = output || "all"
            } else if (sourceName === prefs.waveStyleCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0)
                    prefs.waveStyle = output === "fixed" ? "fixed" : "follow"
            } else if (sourceName === prefs.launcherStyleCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0)
                    prefs.launcherStyle = output || "pars-paw"
            } else if (sourceName === prefs.controlStyleCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0)
                    prefs.controlStyle = ["magnet","cascade","orbit","fold","aperture","signal","reference"].indexOf(output) >= 0 ? output : "magnet"
            } else if (sourceName === prefs.terminalStyleCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0)
                    prefs.terminalStyle = ["dock","trace","fold","relay","roll","focus","reference"].indexOf(output) >= 0 ? output : "dock"
            } else if (sourceName === prefs.gearCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0)
                    prefs.gearStyle = ["classic","gear","cogwheel","settings"].indexOf(output) >= 0 ? output : "classic"
            } else if (sourceName === prefs.colorsCommand) {
                if (data.exitCode === undefined || Number(data.exitCode) === 0) prefs.colorOverrides=output
            } else if (sourceName === prefs.paletteCommand) {
                prefs.palette = output.toLowerCase()
            } else if (sourceName === prefs.accentCommand) {
                var rgb = output.split(",")
                if (/^#[0-9a-fA-F]{6}$/.test(output)) {
                    prefs.systemAccent = output
                } else if (rgb.length >= 3 && rgb.slice(0,3).every(function(v) {return /^\d+$/.test(v.trim()) && Number(v) <= 255}) && !(rgb.length === 4 && Number(rgb[3]) === 0)) {
                    prefs.systemAccent = Qt.rgba(Number(rgb[0])/255, Number(rgb[1])/255, Number(rgb[2])/255, 1)
                }
            } else if (sourceName === prefs.customAccentCommand) {
                if (/^#[0-9a-fA-F]{6}$/.test(output)) {
                    prefs.customAccent = output; prefs.customValid = true
                } else {
                    prefs.customValid = false
                }
            }
            disconnectSource(sourceName)
        }
    }
    Timer { interval: 2500; running: prefs.polling; repeat: true; triggeredOnStart: true; onTriggered: prefs.refresh() }
}
