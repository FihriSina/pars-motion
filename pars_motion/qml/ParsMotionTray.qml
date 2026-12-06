// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.plasma.plasma5support as Plasma5Support

Item {
    id: art
    // Mirror a visible native custom icon without polling nmcli a second time.
    property Item mirrorSource: null
    property string mode: ""
    property bool waveReplica: false
    property string networkIcon: ""
    property real volume: 0
    property bool muted: false
    property bool bluetoothConnected: false
    property bool bluetoothEnabled: true
    property bool popupOpen: false
    property bool initialized: false
    property bool ready: false
    property real wifiSignal: -1
    readonly property bool wifiAvailable: /^network-wireless-\d+(-symbolic)?$/.test(networkIcon)
    readonly property string featureKey: mode === "bt" ? "bluetooth" : mode === "copy" ? "clipboard" : mode
    readonly property bool useCustom: waveReplica && mirrorSource ? mirrorSource.useCustom : prefs.featureEnabled(featureKey) && (mode !== "wifi" || (wifiAvailable && wifiSignal >= 0))
    property real wifiLevel: Math.max(0,Math.min(4,Math.ceil(wifiSignal/25)))
    property real soundLevel: muted ? 0 : Math.min(3,Math.ceil(Math.max(0,volume)/34))
    property real muteProgress: muted || volume <= 0 ? 1 : 0
    property real btProgress: bluetoothConnected && bluetoothEnabled ? 1 : 0
    property real btPower: bluetoothEnabled ? 1 : 0
    property real copyProgress: mode === "copy" && popupOpen ? 1 : 0
    readonly property real artScale: mode === "wifi" ? 1.14 : mode === "sound" ? 1.10 : mode === "bt" ? 1.12 : mode === "copy" ? 1.24 : 1
    ParsMotionPrefs { id:prefs; polling: !art.waveReplica }
    readonly property string customIconUrl: waveReplica && mirrorSource ? mirrorSource.customIconUrl : prefs.artworkFor(featureKey)
    ParsMotionCustomIcon {
        id: customArt
        anchors.centerIn: parent; width: Math.min(parent.width,parent.height)*.94; height: width
        artworkUrl: art.useCustom ? art.customIconUrl : ""
        opacity: art.ready ? 1 : 0
    }
    Rectangle {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        width: Math.min(parent.width,parent.height)*.52; height: width; radius: width*.24
        visible: customArt.ready && art.useCustom && art.ready; color: "#d0253039"
    }
    readonly property color iconInk: waveReplica && mirrorSource ? mirrorSource.iconInk : prefs.colorFor(featureKey, prefs.accent)
    Behavior on wifiLevel { enabled: !art.waveReplica; NumberAnimation {duration:prefs.duration(340);easing.type:Easing.InOutCubic} }
    Behavior on soundLevel { enabled: !art.waveReplica; NumberAnimation {duration:prefs.duration(300);easing.type:Easing.OutCubic} }
    Behavior on muteProgress { enabled: !art.waveReplica; NumberAnimation {duration:prefs.duration(280)} }
    Behavior on btProgress { enabled: !art.waveReplica; NumberAnimation {duration:prefs.duration(420);easing.type:Easing.InOutCubic} }
    Behavior on btPower { enabled: !art.waveReplica; NumberAnimation {duration:prefs.duration(300)} }
    Behavior on copyProgress { enabled: !art.waveReplica; NumberAnimation {duration:prefs.duration(art.popupOpen ? 340 : 300);easing.type:Easing.InOutCubic} }
    onWifiLevelChanged: canvas.requestPaint()
    onSoundLevelChanged: canvas.requestPaint()
    onMuteProgressChanged: canvas.requestPaint()
    onBtProgressChanged: canvas.requestPaint()
    onBtPowerChanged: canvas.requestPaint()
    onCopyProgressChanged: canvas.requestPaint()
    onUseCustomChanged: canvas.requestPaint()
    onIconInkChanged: canvas.requestPaint()
    readonly property string wifiCommand: "nmcli -t -f IN-USE,SIGNAL device wifi list --rescan no"
    function readWifi(){
        if(!waveReplica && visible && mode === "wifi" && wifiAvailable && prefs.featureEnabled("wifi") && !wifiReader.connectedSources.includes(wifiCommand))
            wifiReader.connectSource(wifiCommand)
    }
    onWifiAvailableChanged: {
        if(!wifiAvailable && !waveReplica)wifiSignal=-1
        else if(initialized)readWifi()
    }
    // Native icon changes wake the signal read immediately; periodic reads
    // merely refine the numeric level while the connected icon is visible.
    onNetworkIconChanged: if (initialized) readWifi()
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
    Timer {interval:5000;repeat:true;running:!art.waveReplica&&art.visible&&art.mode==="wifi"&&art.wifiAvailable&&prefs.featureEnabled("wifi");triggeredOnStart:true;onTriggered:art.readWifi()}
    // Follow the clipboard applet popup state, not clipboard data or history events.
    Component.onCompleted:initialized=true
    Canvas {
        id:canvas;anchors.centerIn:parent;width:Math.min(parent.width,parent.height)*(art.waveReplica?2:1);height:width;scale:(art.waveReplica?.5:1)*(customArt.ready?.52:1); smooth:true
        anchors.horizontalCenterOffset: customArt.ready ? parent.width*.24 : 0
        anchors.verticalCenterOffset: customArt.ready ? parent.height*.24 : 0
        visible:art.useCustom;antialiasing:true
        onWidthChanged:requestPaint()
        onHeightChanged:requestPaint()
        onVisibleChanged:requestPaint()
        onAvailableChanged:if(available)requestPaint()
        Component.onCompleted:requestPaint()
        onPaint:{
            if(!visible||width<=0||height<=0)return
            var c=getContext("2d");if(!c)return
            c.clearRect(0,0,width,height);c.save();c.scale(width/64,height/64);c.translate(32,32);c.scale(art.artScale,art.artScale);c.translate(-32,-32)
            c.lineCap="round";c.lineJoin="round";c.lineWidth=4.8
            var ink=art.iconInk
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
                // PARS_CLIPBOARD_V4: unfold the document stack while history is open.
                var p=clamp(art.copyProgress)
                c.globalAlpha=1
                c.fillStyle="#647480";c.strokeStyle="#A7B4BE";c.lineWidth=1.2
                rounded(11-4*p,10+2*p,30,36,6);c.fill();c.stroke()
                c.fillStyle=Qt.tint("#AAB7C0",Qt.rgba(ink.r,ink.g,ink.b,.14+.14*p))
                rounded(16-p,13+2*p,31,37,6);c.fill();c.stroke()
                var fx=20+4*p,fy=16-3*p
                c.fillStyle=Qt.tint("#D3DBE1",Qt.rgba(ink.r,ink.g,ink.b,.10+.55*p))
                rounded(fx,fy,31,37,6);c.fill();c.stroke()
                c.fillStyle="#EFF4F7";c.globalAlpha=.88
                rounded(fx+9,fy-4,13,7,2.8);c.fill()
                c.globalAlpha=.70+.18*(1-p)
                c.strokeStyle="#536673";c.lineWidth=2.35
                path([[fx+7,fy+12],[fx+24,fy+12]]);c.stroke();path([[fx+7,fy+19],[fx+24,fy+19]]);c.stroke();path([[fx+7,fy+26],[fx+18,fy+26]]);c.stroke()
                c.globalAlpha=.22+.68*p
                c.fillStyle=ink
                rounded(fx+4,fy+10,3.8,19,1.9);c.fill()
            }
            c.restore()
            if(!art.ready){art.ready=true;console.info("PARS_MOTION_READY",art.mode)}
        }
    }
}
