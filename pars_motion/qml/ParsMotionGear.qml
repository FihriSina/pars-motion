// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
Item {
    id: gear
    property real progress: 0
    property color accent: "#00BFAE"
    property bool ready: false
    Canvas {
        id: glyph
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        antialiasing: true
        scale: 1 + .025 * Math.sin(Math.PI * gear.progress)
        rotation: 55 * gear.progress
        transformOrigin: Item.Center
        onAvailableChanged: if (available) requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Component.onCompleted: requestPaint()
        Connections { target: gear; function onAccentChanged() { glyph.requestPaint() } }
        Connections { target: gear; function onProgressChanged() { glyph.requestPaint() } }
        onPaint: {
            var c = getContext("2d"); if (!c || width <= 0 || height <= 0) return
            c.clearRect(0, 0, width, height)
            c.save(); c.scale(width / 32, height / 32)
            // Shared mathematical centre for teeth, bore, hub and rotation.
            c.translate(16, 16)
            var pts = []
            var fractions = [0, .18, .27, .73, .82]
            var radii = [10.5, 10.5, 14.2, 14.2, 10.5]
            for (var i = 0; i < 8; i++) for (var j = 0; j < 5; j++) {
                var a = (i + fractions[j]) * Math.PI / 4 - Math.PI / 2
                pts.push([Math.cos(a) * radii[j], Math.sin(a) * radii[j]])
            }
            function mix(a, b) { return [a[0]*.76+b[0]*.24, a[1]*.76+b[1]*.24] }
            c.beginPath()
            for (var k = 0; k < pts.length; k++) {
                var p = pts[k], before = mix(p, pts[(k+pts.length-1)%pts.length]), after = mix(p, pts[(k+1)%pts.length])
                if (k === 0) c.moveTo(before[0], before[1]); else c.lineTo(before[0], before[1])
                c.quadraticCurveTo(p[0], p[1], after[0], after[1])
            }
            c.closePath()
            c.moveTo(5.9, 0); c.arc(0, 0, 5.9, 0, Math.PI*2, true); c.closePath()
            c.fillRule = Qt.OddEvenFill
            var gradient = c.createLinearGradient(0, -14.2, 0, 14.2)
            gradient.addColorStop(0, "#CBD4D9"); gradient.addColorStop(1, "#8E9DA7")
            c.fillStyle = gradient; c.fill()
            c.strokeStyle = Qt.rgba(1, 1, 1, .22); c.lineWidth = .45; c.stroke()
            c.beginPath(); c.arc(0, 0, 4.05, 0, Math.PI*2); c.fillStyle = "#87959E"; c.fill()
            c.fillStyle = gear.accent; c.globalAlpha = .55 * gear.progress; c.fill()
            c.globalAlpha = 1
            c.beginPath(); c.arc(0, 0, 1.9, 0, Math.PI*2); c.fillStyle = "#26343D"; c.fill()
            c.restore()
            if (!gear.ready) { gear.ready = true; console.info("PARS_MOTION_READY settings") }
        }
    }
}
