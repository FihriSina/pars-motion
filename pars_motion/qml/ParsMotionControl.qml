// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami
Item {
    id: art
    readonly property bool isParsMotionControl: true
    property bool waveReplica: false
    property Item mirrorSource: null
    property bool opened: false
    property bool ready: true
    readonly property bool motionEnabled: waveReplica ? !!mirrorSource && mirrorSource.motionEnabled : prefs.featureEnabled("control")
    property real progress: waveReplica && mirrorSource ? mirrorSource.progress : 0
    property string activeStyle: waveReplica && mirrorSource ? mirrorSource.activeStyle : "magnet"
    property bool initialized: false
    // The click transition is driven by Qt Quick's render-synchronised frame
    // clock, not the generic animation timer. It runs only while opening or
    // closing and follows the current display refresh cadence.
    property real motionFrom: 0
    property real motionTo: 0
    property real motionDurationMs: 0
    readonly property real unit: Math.max(0, Math.min(width, height) / 64)
    readonly property string customIconUrl: waveReplica && mirrorSource ? mirrorSource.customIconUrl : prefs.artworkFor("control")
    readonly property bool customArtworkReady: customArt.ready
    ParsMotionCustomIcon {
        id: customArt
        anchors.centerIn: parent; width: Math.min(parent.width,parent.height)*.94; height: width
        artworkUrl: art.motionEnabled ? art.customIconUrl : ""
        scale: 1+.045*Math.sin(Math.PI*art.progress)
    }
    Rectangle {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        width: Math.min(parent.width,parent.height)*.52; height: width; radius: width*.24
        visible: customArt.ready; color: "#d0253039"
    }
    readonly property bool explicitColor: waveReplica && mirrorSource ? mirrorSource.explicitColor : prefs.parsedColors["control"] !== undefined
    readonly property color ink: waveReplica && mirrorSource ? mirrorSource.ink : prefs.colorFor("control", prefs.accent)
    readonly property color neutralInk: waveReplica && mirrorSource ? mirrorSource.neutralInk : Kirigami.Theme.textColor
    readonly property color mixedInk: waveReplica && mirrorSource ? mirrorSource.mixedInk : explicitColor ? ink : Qt.rgba(neutralInk.r+(ink.r-neutralInk.r)*progress, neutralInk.g+(ink.g-neutralInk.g)*progress, neutralInk.b+(ink.b-neutralInk.b)*progress, 1)
    readonly property color railInk: waveReplica && mirrorSource ? mirrorSource.railInk : Qt.rgba(ink.r,ink.g,ink.b,.16+.28*progress)
    readonly property color detailInk: explicitColor ? ink : "#d0ad72"
    readonly property var upperPose: waveReplica && mirrorSource ? mirrorSource.upperPose : geometry(activeStyle,progress,0)
    readonly property var lowerPose: waveReplica && mirrorSource ? mirrorSource.lowerPose : geometry(activeStyle,progress,1)
    ParsMotionPrefs { id: prefs; polling: !art.waveReplica; readControlStyle: true; deferAppearanceRead: motionClock.running }
    // The timeline runs only in response to a real expanded-state change.
    // Reverse from the current phase, without resetting the icon or its click area.
    function baseDuration(style) {
        switch (style) {
        case "cascade": return 520
        case "orbit": return 580
        case "fold": return 560
        case "aperture": return 620
        case "signal": return 600
        case "reference": return 400
        default: return 460
        }
    }
    function syncMotion(animate) {
        if (!initialized || waveReplica) return
        var target = opened ? 1 : 0
        var continuing = motionClock.running
        motionClock.running = false
        if (!continuing || !animate || !visible || !motionEnabled) activeStyle = prefs.controlStyle
        var duration = Math.round(prefs.duration(baseDuration(activeStyle))*Math.abs(target-progress))
        if (!animate || !visible || !motionEnabled || duration <= 0) {
            progress = target
            activeStyle = prefs.controlStyle
            return
        }
        // Retarget from the exact last presented phase. elapsedTime resets
        // when FrameAnimation starts, so rapid open/close reversals remain
        // continuous without restarting the icon from an endpoint.
        motionFrom = progress
        motionTo = target
        motionDurationMs = duration
        motionClock.running = true
    }
    onOpenedChanged: syncMotion(true)
    onVisibleChanged: syncMotion(false)
    onMotionEnabledChanged: syncMotion(false)
    Component.onCompleted: { initialized=true; syncMotion(false) }
    Connections {
        target: prefs
        enabled: !art.waveReplica
        function onControlStyleChanged() { if (!motionClock.running) art.activeStyle=prefs.controlStyle }
    }
    FrameAnimation {
        id: motionClock
        running: false
        onTriggered: {
            var duration = art.motionDurationMs
            if (!isFinite(duration) || duration <= 0) {
                motionClock.running = false
                art.progress = art.motionTo
                art.activeStyle = prefs.controlStyle
                return
            }
            var phase = Math.max(0, Math.min(1, elapsedTime * 1000 / duration))
            art.progress = art.motionFrom + (art.motionTo - art.motionFrom) * phase
            if (phase >= 1) {
                var elapsedMs = elapsedTime * 1000
                console.info("PARS_MOTION_CONTROL_MOTION frames=" + currentFrame
                    + " elapsed_ms=" + Math.round(elapsedMs)
                    + " smooth_frame_ms=" + (smoothFrameTime * 1000).toFixed(2))
                motionClock.running = false
                art.progress = art.motionTo
                art.activeStyle = prefs.controlStyle
            }
        }
    }
    // BEGIN CONTROL GEOMETRY (shared equations with the approved HTML prototype)
    function clamp(x) { return Math.max(0,Math.min(1,x)) }
    function cubic(x) { return x<.5 ? 4*x*x*x : 1-Math.pow(-2*x+2,3)/2 }
    function smooth(x) { x=clamp(x); return x*x*(3-2*x) }
    function sub(p,a,b) { return clamp((p-a)/(b-a)) }
    function geometry(style,p,i) {
        p=clamp(p)
        var W=44.0832,H=16.2688,C=32,Y=i===0?20.1952:43.8112
        var dir=i===0?1:-1,t=cubic(p),tilt=0,width=W,height=H,dy=0,scale=1,trace=0,lead=0,tick=0
        // Exact resting endpoints, even with floating-point sin(pi).
        var pulse=(p===0 || p===1)?0:Math.sin(Math.PI*p)
        if (style==="cascade") t=i===0?smooth(sub(p,0,.73)):smooth(sub(p,.27,1))
        if (style==="magnet") {
            var q=sub(p,0,.73); t=1-Math.pow(1-q,3)
            if(p>.73) { var f=sub(p,.73,1); t=1+.10*Math.sin(Math.PI*f)*Math.pow(1-f,1.1) }
            scale=1-.12*Math.pow(Math.sin(Math.PI*sub(p,0,.40)),2)+.09*Math.sin(Math.PI*sub(p,.63,1))
            height=H*(1-.11*pulse);tick=.7*Math.sin(Math.PI*sub(p,.70,1))
        }
        if(style==="orbit") {t=smooth(p);dy=(i===0?-1:1)*5*Math.sin(Math.PI*t);scale=1-.055*pulse}
        if(style==="fold") {t=smooth(sub(p,.12,.88));tilt=(i===0?-1:1)*15*Math.pow(pulse,1.05);scale=1-.04*pulse}
        if(style==="aperture") {width=W-15*pulse;t=smooth(sub(p,.24,.76));height=H*(1-.12*pulse);dy=(i===0?1:-1)*1.8*pulse;scale=1-.11*pulse}
        if(style==="signal") {var phase=sub(p,i===0?0:.16,i===0?.82:1);t=smooth(sub(phase,.23,.93));lead=smooth(sub(phase,0,.67));trace=.9*Math.sin(Math.PI*phase);tick=.72*Math.sin(Math.PI*sub(phase,.04,.85))}
        if (p===0 || p===1) {t=p;dy=0;scale=1;trace=0;tick=0}
        var gap=(width-height)/2,D=(W-H)/2,start=C-dir*D,head=start+dir*2*D*lead
        return {x:C+dir*gap*(2*t-1),y:Y+dy,tilt:tilt,width:width,height:height,scale:scale,trace:trace,lead:lead,tick:tick,dir:dir,t:t,head:head,start:start}
    }
    // END CONTROL GEOMETRY
    Item {
        anchors.centerIn: parent
        width: art.unit*64; height: width
        scale: customArt.ready ? .52 : 1
        anchors.horizontalCenterOffset: customArt.ready ? art.width*.24 : 0
        anchors.verticalCenterOffset: customArt.ready ? art.height*.24 : 0
        // Fixed two rows of native vector rectangles; no Canvas, layer, shader,
        // repeating animation timer or per-frame executable calls.
        Repeater {
            model: 2
            delegate: Item {
                id: row
                required property int index
                readonly property real cy: index===0?20.1952:43.8112
                readonly property var pose: index===0 ? art.upperPose : art.lowerPose
                anchors.fill: parent
                transform: Rotation { origin.x:32*art.unit; origin.y:row.cy*art.unit; angle:row.pose.tilt }
                Rectangle {
                    x:(32-row.pose.width/2)*art.unit; y:(row.cy-row.pose.height/2)*art.unit
                    width:row.pose.width*art.unit; height:row.pose.height*art.unit; radius:height/2
                    color:art.railInk; border.width:Math.min(height/2,Math.max(1,1.98*art.unit)); border.color:art.mixedInk
                    antialiasing:true
                }
                Rectangle {
                    visible:row.pose.trace>0.001 && width>0
                    x:Math.min(row.pose.start,row.pose.head)*art.unit; y:(row.cy-1.15)*art.unit
                    width:Math.abs(row.pose.head-row.pose.start)*art.unit; height:2.3*art.unit; radius:height/2
                    color:art.ink; opacity:row.pose.trace; antialiasing:true
                }
                Rectangle {
                    // A fixed vector circle changes only its scene-graph transform.
                    width:12.2016*art.unit; height:width; radius:width/2
                    scale:row.pose.scale
                    x:row.pose.x*art.unit-width/2; y:row.pose.y*art.unit-height/2
                    color:art.mixedInk; antialiasing:true
                }
                Rectangle {
                    visible:row.pose.tick>0.001
                    width:2.3*art.unit; height:width; radius:width/2
                    x:(art.activeStyle==="signal"?row.pose.head:32+row.pose.dir*13.9072)*art.unit-width/2
                    y:row.cy*art.unit-height/2
                    color:art.detailInk; opacity:row.pose.tick; antialiasing:true
                }
            }
        }
    }
}
