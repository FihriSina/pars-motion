// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
Item {
    id: gear
    property real progress: 0
    property color accent: "#00BFAE"
    property bool ready: false
    Item {
        id: square
        anchors.centerIn: parent
        width: Math.min(gear.width,gear.height); height: width
        Canvas {
            id:ring
            anchors.fill:parent
            antialiasing:true
            rotation:gear.progress*55
            onWidthChanged:requestPaint()
            onHeightChanged:requestPaint()
            onAvailableChanged:if(available)requestPaint()
            Component.onCompleted:requestPaint()
            Connections {
                target:gear
                function onProgressChanged(){ring.requestPaint()}
                function onAccentChanged(){ring.requestPaint()}
            }
            onPaint:{
                if(width<=0||height<=0)return
                var c=getContext("2d");if(!c)return
                c.clearRect(0,0,width,height);c.save();c.scale(width/96,height/96)
                var pts=[],fs=[0,.15,.25,.72,.84],rs=[30,30,40,40,30]
                for(var i=0;i<8;i++)for(var j=0;j<5;j++){
                    var a=(i+fs[j])*Math.PI/4-Math.PI/2
                    pts.push([48+Math.cos(a)*rs[j],48+Math.sin(a)*rs[j]])
                }
                function mix(a,b){return [a[0]*.75+b[0]*.25,a[1]*.75+b[1]*.25]}
                c.beginPath()
                for(var k=0;k<pts.length;k++){
                    var p=pts[k],b=mix(p,pts[(k+pts.length-1)%pts.length]),d=mix(p,pts[(k+1)%pts.length])
                    if(k===0)c.moveTo(b[0],b[1]);else c.lineTo(b[0],b[1])
                    c.quadraticCurveTo(p[0],p[1],d[0],d[1])
                }
                c.closePath();c.moveTo(65,48);c.arc(48,48,17,0,2*Math.PI,true);c.closePath()
                c.fillRule=Qt.OddEvenFill
                var silver=c.createLinearGradient(12,8,36,88)
                silver.addColorStop(0,"#F4F6F8");silver.addColorStop(.45,"#B4BEC6");silver.addColorStop(1,"#798590")
                c.fillStyle=silver;c.fill()
                var active=c.createLinearGradient(12,8,36,88)
                active.addColorStop(0,gear.accent);active.addColorStop(1,Qt.rgba(gear.accent.r,gear.accent.g,gear.accent.b,.55))
                c.globalAlpha=gear.progress;c.fillStyle=active;c.fill();c.globalAlpha=1
                c.beginPath();c.arc(48,48,24,0,2*Math.PI);c.strokeStyle=Qt.rgba(1,1,1,.23);c.lineWidth=1.8;c.stroke()
                c.beginPath();c.arc(48,48,19,0,2*Math.PI);c.strokeStyle=Qt.rgba(0,0,0,.15);c.lineWidth=1.5;c.stroke()
                c.restore()
                if(!gear.ready){gear.ready=true;console.info("PARS_MOTION_READY settings")}
            }
        }
        Rectangle {
            anchors.centerIn:parent; width:parent.width*20/96; height:width; radius:width/2; color:"#64717D"; antialiasing:true
            Rectangle{anchors.fill:parent;radius:width/2;color:gear.accent;opacity:gear.progress;antialiasing:true}
            Rectangle{anchors.centerIn:parent;width:parent.width*.4;height:width;radius:width/2;color:"#222A32";antialiasing:true}
        }
    }
}
