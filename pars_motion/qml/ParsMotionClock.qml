// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami
Item {
    id: clock
    property string value: ""
    property font clockFont
    property color ink: Kirigami.Theme.textColor
    property bool horizontalPanel: true
    property bool motionEnabled: true
    // Fall back to the original clock for other formats or insufficient space.
    visible: motionEnabled && horizontalPanel && /^\d{1,2}:\d{2}$/.test(value) && width >= fullMeasure.advanceWidth-1 && height >= metrics.height
    FontMetrics {id:metrics;font:clock.clockFont}
    TextMetrics {id:fullMeasure;font:clock.clockFont;text:clock.value.replace(/\d/g,"0")}
    Row {
        id:digits;anchors.centerIn:parent;spacing:0;height:clock.height
        Repeater {
            model:clock.value.length
            delegate:Item {
                id:slot;required property int index
                property string incoming:clock.value.charAt(index)
                property string shown:""
                property string previous:""
                property real progress:1
                property bool initialized:false
                width:measure.advanceWidth;height:digits.height;clip:true
                TextMetrics {id:measure;font:clock.clockFont;text:slot.incoming===":"?":":"0"}
                Component.onCompleted:{shown=incoming;initialized=true}
                onIncomingChanged:{
                    if(!initialized)return
                    roll.stop();previous=shown;shown=incoming
                    if(previous!==shown&&shown!==":"){progress=0;roll.start()}else progress=1
                }
                NumberAnimation{id:roll;target:slot;property:"progress";from:0;to:1;duration:Math.max(0,Math.round(330*Kirigami.Units.longDuration/200));easing.type:Easing.OutCubic}
                Text{width:slot.width;height:slot.height;text:slot.previous;font:clock.clockFont;color:clock.ink;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;y:-height*slot.progress;opacity:1-slot.progress}
                Text{width:slot.width;height:slot.height;text:slot.shown;font:clock.clockFont;color:clock.ink;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter;y:height*(1-slot.progress);opacity:slot.progress}
            }
        }
    }
}
