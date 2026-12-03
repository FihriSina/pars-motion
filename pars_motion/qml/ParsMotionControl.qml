// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami
Item {
    id: art
    property bool opened: false
    property bool ready: true
    readonly property bool motionEnabled: prefs.featureEnabled("control")
    property real progress: opened ? 1 : 0
    ParsMotionPrefs {id:prefs}
    readonly property color ink: prefs.colorFor("control", prefs.accent)
    Behavior on progress {NumberAnimation{duration:prefs.duration(400);easing.type:Easing.InOutCubic}}
    Item {
        anchors.centerIn:parent
        width:Math.min(parent.width,parent.height)*.82;height:width
        Repeater {
            model:2
            delegate:Rectangle {
                required property int index
                width:parent.width*.84;height:parent.height*.31;radius:height/2
                x:parent.width*.08;y:parent.height*(index===0?.12:.57)
                color:Qt.rgba(art.ink.r,art.ink.g,art.ink.b,.16+.28*art.progress)
                border.width:Math.max(1,width*.045)
                border.color:Qt.tint(Kirigami.Theme.textColor,Qt.rgba(art.ink.r,art.ink.g,art.ink.b,art.progress))
                Rectangle {
                    width:parent.height*.75;height:width;radius:width/2;y:(parent.height-height)/2
                    x:(parent.height-height)/2+(parent.width-parent.height)*(index===0?art.progress:1-art.progress)
                    color:Qt.tint(Kirigami.Theme.textColor,Qt.rgba(art.ink.r,art.ink.g,art.ink.b,art.progress))
                }
            }
        }
    }
}
