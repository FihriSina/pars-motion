// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
Item {
    id: art
    property real progress: 0
    property color accent: "#00BFAE"
    property bool ready: false
    Item {
        width: 64; height: 64
        anchors.centerIn: parent
        scale: Math.min(art.width, art.height) / 64
        Canvas {
            id: back
            anchors.fill: parent
            onAvailableChanged: if (available) requestPaint()
            Component.onCompleted: requestPaint()
            Connections { target: art; function onAccentChanged() { back.requestPaint() } }
            onPaint: {
                var c = getContext("2d"); if (!c) return
                c.clearRect(0,0,width,height)
                c.fillStyle = Qt.darker(art.accent,1.35)
                c.beginPath(); c.moveTo(5,17); c.arc(11,17,6,Math.PI,1.5*Math.PI)
                c.lineTo(28,11); c.lineTo(35,17); c.lineTo(53,17); c.arc(53,23,6,-Math.PI/2,0)
                c.lineTo(59,52); c.lineTo(5,52); c.closePath(); c.fill()
                c.fillStyle=Qt.lighter(art.accent,1.7)
                c.beginPath(); c.moveTo(10,16); c.lineTo(29,16); c.lineTo(34,21); c.lineTo(10,21); c.closePath(); c.fill()
                if (!art.ready) { art.ready=true; console.info("PARS_MOTION_READY folder") }
            }
        }
        Rectangle {
            x:13; y:27-19*art.progress; width:38; height:35; radius:4
            color: Qt.rgba(.85+art.accent.r*.15,.85+art.accent.g*.15,.85+art.accent.b*.15,1)
            opacity: Math.min(1,art.progress*3)
            Repeater {
                model:[22,17,20]
                delegate: Rectangle {
                    required property int index
                    required property var modelData
                    x:8; y:8+index*7; width:modelData; height:2; radius:1
                    color:Qt.darker(art.accent,1.4); opacity:.65
                }
            }
        }
        Rectangle {
            x:4; y:22; width:56; height:34; radius:6; color:art.accent
            transform: Scale { origin.x:28; origin.y:34; yScale:1-art.progress*.35 }
            Rectangle { x:6; y:4; width:44; height:1.5; radius:.75; color:"white"; opacity:.28 }
        }
    }
}
