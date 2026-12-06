// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
Item {
    id: gear
    property real progress: 0
    property string gearStyle: "classic"
    readonly property real turnAngle: gearStyle === "cogwheel" ? 180 : gearStyle === "classic" ? 55 : 90
    property color accent: "#00BFAE"
    property bool customColor: false
    property bool ready: false
    Canvas {
        id: glyph
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        antialiasing: true
        scale: gear.gearStyle === "classic" ? 1 + .025 * Math.sin(Math.PI * gear.progress) : 1
        rotation: gear.turnAngle * gear.progress
        transformOrigin: Item.Center
        onAvailableChanged: if (available) requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Component.onCompleted: requestPaint()
        Connections { target: gear; function onAccentChanged() { glyph.requestPaint() } function onCustomColorChanged() { glyph.requestPaint() } }
        Connections {
            target: gear
            function onGearStyleChanged() { glyph.requestPaint() }
        }
        // The three V2 preview designs use the same 536-unit square and (256,256) pivot.
        // Paint once, then rotate the square texture; no axis-dependent scaling.
        function circle(c, x, y, r, color) {
            c.beginPath(); c.arc(x, y, r, 0, Math.PI*2); c.fillStyle = color; c.fill()
        }
        function teeth(c, x, y, w, h, r, color) {
            c.fillStyle = color
            for (var i=0; i<8; i++) {
                c.save(); c.translate(256,256); c.rotate(i*Math.PI/4); c.translate(-256,-256)
                c.beginPath()
                if (r === 0) c.rect(x,y,w,h)
                else {
                    c.moveTo(x+r,y); c.lineTo(x+w-r,y); c.quadraticCurveTo(x+w,y,x+w,y+r)
                    c.lineTo(x+w,y+h-r); c.quadraticCurveTo(x+w,y+h,x+w-r,y+h)
                    c.lineTo(x+r,y+h); c.quadraticCurveTo(x,y+h,x,y+h-r)
                    c.lineTo(x,y+r); c.quadraticCurveTo(x,y,x+r,y); c.closePath()
                }
                c.fill(); c.restore()
            }
        }
        function splitColor(c,x1,x2,left,right) {
            var g = c.createLinearGradient(x1,0,x2,0)
            g.addColorStop(0,left); g.addColorStop(.49999,left)
            g.addColorStop(.5,right); g.addColorStop(1,right)
            return g
        }
        function drawVariant(c) {
            c.scale(width/536,height/536); c.translate(12,12)
            if (gear.gearStyle === "gear") {
                circle(c,256,256,232,"#545c79")
                circle(c,256,256,128,gear.customColor ? gear.accent : "#62adf5")
                teeth(c,225,93,62,164,0,gear.customColor ? gear.accent : "#62adf5")
                circle(c,256,256,67.5,"#0f9de0"); circle(c,256,256,25.5,"#545c79")
            } else if (gear.gearStyle === "cogwheel") {
                c.beginPath()
                c.moveTo(201,0); c.lineTo(241,46); c.lineTo(271,46); c.lineTo(311,0)
                c.quadraticCurveTo(359,10,398,36); c.lineTo(394,96); c.lineTo(416,118); c.lineTo(476,114)
                c.quadraticCurveTo(502,154,512,201); c.lineTo(466,241); c.lineTo(466,271); c.lineTo(512,311)
                c.quadraticCurveTo(502,359,476,398); c.lineTo(416,394); c.lineTo(394,416); c.lineTo(398,476)
                c.quadraticCurveTo(359,502,311,512); c.lineTo(271,466); c.lineTo(241,466); c.lineTo(201,512)
                c.quadraticCurveTo(154,502,114,476); c.lineTo(118,416); c.lineTo(96,394); c.lineTo(36,398)
                c.quadraticCurveTo(10,359,0,311); c.lineTo(46,271); c.lineTo(46,241); c.lineTo(0,201)
                c.quadraticCurveTo(10,154,36,114); c.lineTo(96,118); c.lineTo(118,96); c.lineTo(114,36)
                c.quadraticCurveTo(154,10,201,0); c.closePath()
                c.moveTo(345,256); c.arc(256,256,89,0,Math.PI*2,true); c.closePath()
                c.fillRule = Qt.OddEvenFill
                c.fillStyle = splitColor(c,0,512,"#6f94b9","#55779c"); c.fill()
                c.beginPath(); c.arc(256,256,150,0,Math.PI*2); c.closePath()
                c.moveTo(345,256); c.arc(256,256,89,0,Math.PI*2,true); c.closePath()
                c.fillStyle = gear.customColor ? gear.accent : splitColor(c,106,406,"#99bed8","#82a8c8"); c.fill()
            } else {
                circle(c,256,256,194,"#cccccc")
                teeth(c,208,0,96,260,18,"#cccccc")
                circle(c,256,256,139,gear.customColor ? gear.accent : "#888888"); circle(c,256,256,93.5,"#737373")
                circle(c,256,256,51.5,"#ffffff")
            }
        }
        onPaint: {
            var c = getContext("2d"); if (!c || width <= 0 || height <= 0) return
            c.clearRect(0, 0, width, height)
            c.save()
            if (gear.gearStyle !== "classic") {
                drawVariant(c); c.restore()
                if (!gear.ready) { gear.ready = true; console.info("PARS_MOTION_READY settings") }
                return
            }
            c.scale(width / 32, height / 32)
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
            c.beginPath(); c.arc(0, 0, 1.9, 0, Math.PI*2); c.fillStyle = "#26343D"; c.fill()
            c.restore()
            if (!gear.ready) { gear.ready = true; console.info("PARS_MOTION_READY settings") }
        }
    }
    // Identical concentric hub geometry; animate opacity as a scene-graph
    // property instead of repainting the entire 40-point rotor per frame.
    Item {
        anchors.centerIn: parent
        width: glyph.width; height: glyph.height
        scale: glyph.scale
        rotation: glyph.rotation
        visible: gear.ready && gear.gearStyle === "classic" && gear.progress>0
        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 8.1/32; height: width; radius: width/2
            color: gear.accent; opacity: .55*gear.progress
            antialiasing: true
        }
        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 3.8/32; height: width; radius: width/2
            color: "#26343D"; antialiasing: true
        }
    }
}
