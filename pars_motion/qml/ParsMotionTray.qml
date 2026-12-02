// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.plasma.plasma5support as Plasma5Support

Item {
    id: art
    property string mode: ""
    property string networkIcon: ""
    property real volume: 0
    property bool muted: false
    property bool bluetoothConnected: false
    property bool bluetoothEnabled: true
    property var copyModel: null
    property bool initialized: false
    property bool ready: false
    property real wifiSignal: -1
    readonly property bool wifiAvailable: /^network-wireless-\d+(-symbolic)?$/.test(networkIcon)
    readonly property bool useCustom: mode !== "wifi" || (wifiAvailable && wifiSignal >= 0)
    property real wifiLevel: Math.max(0,Math.min(4,Math.ceil(wifiSignal/25)))
    property real soundLevel: muted ? 0 : Math.min(3,Math.ceil(Math.max(0,volume)/34))
    property real muteProgress: muted || volume <= 0 ? 1 : 0
    property real btProgress: bluetoothConnected && bluetoothEnabled ? 1 : 0
    property real btPower: bluetoothEnabled ? 1 : 0
    property real copyProgress: 0
    ParsMotionPrefs { id:prefs }
    Behavior on wifiLevel { NumberAnimation {duration:prefs.duration(340);easing.type:Easing.InOutCubic} }
    Behavior on soundLevel { NumberAnimation {duration:prefs.duration(300);easing.type:Easing.OutCubic} }
    Behavior on muteProgress { NumberAnimation {duration:prefs.duration(280)} }
    Behavior on btProgress { NumberAnimation {duration:prefs.duration(420);easing.type:Easing.InOutCubic} }
    Behavior on btPower { NumberAnimation {duration:prefs.duration(300)} }
    onWifiLevelChanged: canvas.requestPaint()
    onSoundLevelChanged: canvas.requestPaint()
    onMuteProgressChanged: canvas.requestPaint()
    onBtProgressChanged: canvas.requestPaint()
    onBtPowerChanged: canvas.requestPaint()
    onCopyProgressChanged: canvas.requestPaint()
    onUseCustomChanged: canvas.requestPaint()
    Connections { target:prefs; function onAccentChanged(){ canvas.requestPaint() } }
    readonly property string wifiCommand: "nmcli -t -f IN-USE,SIGNAL device wifi list --rescan no"
    function readWifi(){
        if(mode === "wifi" && wifiAvailable && !wifiReader.connectedSources.includes(wifiCommand))
            wifiReader.connectSource(wifiCommand)
    }
    onWifiAvailableChanged: {
        if(!wifiAvailable)wifiSignal=-1
        else if(initialized)readWifi()
    }
    Plasma5Support.DataSource {
        id:wifiReader; engine:"executable";connectedSources:[]
        onNewData:function(sourceName,data){
            var best=-1
            String(data.stdout||"").split("\n").forEach(function(line){
                var m=/^\*:(\d+)$/.exec(line.trim())
                if(m)best=Math.max(best,Math.min(100,Number(m[1])))
            })
            art.wifiSignal=art.wifiAvailable?best:-1
            disconnectSource(sourceName)
        }
    }
    Timer {interval:2500;repeat:true;running:art.visible&&art.mode==="wifi";triggeredOnStart:true;onTriggered:art.readWifi()}
    // Observe top-row changes only. Never read or store clipboard contents.
    // KDE 6.3.6 emits currentTextChanged for other history changes too.
    function queueCopy() {
        if (mode === "copy" && initialized)
            copyDelay.restart()
    }
    Connections {
        target: art.mode === "copy" ? art.copyModel : null
        function onRowsInserted(parent, first, last) {
            if (first === 0) art.queueCopy()
        }
        function onRowsMoved(sourceParent, sourceStart, sourceEnd, destinationParent, destinationRow) {
            if (destinationRow === 0 || sourceStart === 0) art.queueCopy()
        }
        function onDataChanged(topLeft, bottomRight, roles) {
            if (topLeft.row === 0) art.queueCopy()
        }
    }
    Timer {
        id: copyDelay
        interval: 50
        onTriggered: {
            if (art.initialized && art.copyModel && art.copyModel.count > 0 && art.visible)
                copyAnimation.restart()
        }
    }
    SequentialAnimation {
        id: copyAnimation
        NumberAnimation { target: art; property: "copyProgress"; to: 1; duration: prefs.duration(280); easing.type: Easing.InOutCubic }
        PauseAnimation { duration: prefs.duration(520) }
        NumberAnimation { target: art; property: "copyProgress"; to: 0; duration: prefs.duration(380); easing.type: Easing.InOutCubic }
    }
    Component.onCompleted:initialized=true
    Canvas {
        id:canvas;anchors.centerIn:parent;width:Math.min(parent.width,parent.height);height:width
        visible:art.useCustom;antialiasing:true
        onWidthChanged:requestPaint()
        onHeightChanged:requestPaint()
        onVisibleChanged:requestPaint()
        onAvailableChanged:if(available)requestPaint()
        Component.onCompleted:requestPaint()
        onPaint:{
            if(!visible||width<=0||height<=0)return
            var c=getContext("2d");if(!c)return
            c.clearRect(0,0,width,height);c.save();c.scale(width/64,height/64)
            c.lineCap="round";c.lineJoin="round";c.lineWidth=4.8
            var ink=prefs.accent
            function clamp(v){return Math.max(0,Math.min(1,v))}
            function path(points){c.beginPath();c.moveTo(points[0][0],points[0][1]);for(var i=1;i<points.length;i++)c.lineTo(points[i][0],points[i][1])}
            function rounded(x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.lineTo(x+w-r,y);c.quadraticCurveTo(x+w,y,x+w,y+r);c.lineTo(x+w,y+h-r);c.quadraticCurveTo(x+w,y+h,x+w-r,y+h);c.lineTo(x+r,y+h);c.quadraticCurveTo(x,y+h,x,y+h-r);c.lineTo(x,y+r);c.quadraticCurveTo(x,y,x+r,y);c.closePath()}
            if(art.mode==="wifi"){
                c.strokeStyle=ink;c.fillStyle=ink
                c.globalAlpha=.16+.84*clamp(art.wifiLevel)
                c.beginPath();c.arc(32,52,3.6,0,2*Math.PI);c.fill()
                for(var j=0;j<3;j++){
                    var half=[9,17,25][j],y=[42,33,24][j]
                    c.globalAlpha=.16+.84*clamp(art.wifiLevel-j-1)
                    c.beginPath();c.moveTo(32-half,y);c.quadraticCurveTo(32,y-half*.9,32+half,y);c.stroke()
                }
            }else if(art.mode==="sound"){
                c.globalAlpha=1-art.muteProgress*.5;c.fillStyle="#AEBAC4"
                c.beginPath();c.moveTo(8,24);c.lineTo(17,24);c.lineTo(28,14);c.quadraticCurveTo(31,12,31,16);c.lineTo(31,48);c.quadraticCurveTo(31,52,28,50);c.lineTo(17,40);c.lineTo(8,40);c.quadraticCurveTo(5,40,5,37);c.lineTo(5,27);c.quadraticCurveTo(5,24,8,24);c.closePath();c.fill()
                c.strokeStyle=ink
                for(var s=0;s<3;s++){
                    c.globalAlpha=(1-art.muteProgress)*(.16+.84*clamp(art.soundLevel-s))
                    var x=[38,44,50][s],top=[25,19,13][s],control=[44,55,66][s]
                    c.beginPath();c.moveTo(x,top);c.quadraticCurveTo(control,32,x,64-top);c.stroke()
                }
                c.globalAlpha=art.muteProgress;c.strokeStyle="#AEBAC4";c.lineWidth=3.6
                path([[40,26],[52,38]]);c.stroke();path([[52,26],[40,38]]);c.stroke()
            }else if(art.mode==="bt"){
                c.globalAlpha=.3+.7*art.btPower;c.strokeStyle="#B7C3CC";c.lineWidth=4
                var bt=[[19,19],[44,43],[32,55],[32,9],[44,21],[19,45]]
                path(bt);c.stroke();c.globalAlpha=art.btProgress;c.strokeStyle=ink;path(bt);c.stroke()
                c.fillStyle=ink;c.beginPath();c.arc(12,32,2.6*art.btProgress,0,2*Math.PI);c.fill()
                c.beginPath();c.arc(52,32,2.6*art.btProgress,0,2*Math.PI);c.fill()
            }else if(art.mode==="copy"){
                // PARS_CLIPBOARD_V2: converge symmetrically on the icon centre.
                var p=clamp(art.copyProgress)
                c.globalAlpha=1
                c.fillStyle="#647480";c.strokeStyle="#A7B4BE";c.lineWidth=1.4
                rounded(10+4*p,8+3*p,34,40,7);c.fill();c.stroke()
                c.save();c.translate(-4*p,-3*p)
                c.fillStyle=Qt.tint("#BDC8D0",Qt.rgba(ink.r,ink.g,ink.b,p))
                rounded(20,16,34,40,7);c.fill()
                c.strokeStyle="#536673";c.lineWidth=2.6;c.globalAlpha=1-p
                path([[28,28],[46,28]]);c.stroke();path([[28,35],[46,35]]);c.stroke();path([[28,42],[39,42]]);c.stroke()
                // Reveal a check along its two segments, without reading copied data.
                var reveal=clamp((p-.20)/.80)
                if(reveal>0){
                    c.globalAlpha=reveal
                    c.strokeStyle=(ink.r*.2126+ink.g*.7152+ink.b*.0722)>.42 ? "#294C4C" : "#F4F6F8"
                    c.lineWidth=3.3
                    var a=Math.min(1,reveal*3),b=clamp((reveal-1/3)*1.5)
                    c.beginPath();c.moveTo(28,35);c.lineTo(28+6*a,35+6*a)
                    if(b>0)c.lineTo(34+12*b,41-12*b)
                    c.stroke()
                }
                c.restore()
            }
            c.restore()
            if(!art.ready){art.ready=true;console.info("PARS_MOTION_READY",art.mode)}
        }
    }
}
