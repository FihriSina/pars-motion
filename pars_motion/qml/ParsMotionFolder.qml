// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
Item {
    id: art
    property real progress: 0
    property color accent: "#00BFAE"
    Item {
        anchors.fill: parent
        Canvas {
            id: badge
            anchors.fill: parent
            antialiasing: true
            onAvailableChanged: if (available) requestPaint()
            Component.onCompleted: requestPaint()
            Connections { target: art; function onAccentChanged() { badge.requestPaint() } }
            onPaint: {
                var c=getContext("2d"); if(!c)return
                c.clearRect(0,0,width,height); c.save(); c.scale(width/32,height/32)
                var p=Math.max(0,Math.min(1,art.progress))
                c.globalAlpha=.96
                c.fillStyle=Qt.darker(art.accent,1.35)
                c.beginPath();c.moveTo(2,10);c.lineTo(11,10);c.lineTo(14,13);c.lineTo(28,13);c.quadraticCurveTo(30,13,30,16);c.lineTo(30,27);c.quadraticCurveTo(30,30,27,30);c.lineTo(4,30);c.quadraticCurveTo(2,30,2,27);c.closePath();c.fill()
                c.globalAlpha=.15+.85*p
                c.fillStyle=art.accent
                c.beginPath();c.moveTo(2,14);c.lineTo(30,14);c.lineTo(27,29);c.lineTo(4,29);c.closePath();c.fill()
                c.globalAlpha=p
                c.fillStyle="#EAF4F1"
                c.save();c.translate(0,-5*p);c.fillRect(8,4,16,16);c.restore()
                c.restore()
            }
        }
    }
}
