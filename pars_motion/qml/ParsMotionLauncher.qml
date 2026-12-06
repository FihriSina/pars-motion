// SPDX-License-Identifier: GPL-3.0-or-later
// A visual-only morph layered over the native Kickoff/Kicker compact icon.
// ShaderEffectSource keeps the user's selected icon theme and custom artwork.
import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami

Item {
    id: root
    property Item sourceItem: null
    property bool active: false
    property bool opened: false
    // The overflow owns a separate live renderer, driven by the same timeline.
    property bool externalOriginal: false
    property bool suppressed: false
    property real externalProgress: -1
    readonly property int samples: 2
    property string style: "pars-paw"
    property color accent: "#62b8a9"
    property bool customColor: false
    property color gold: "#d5b46b"
    property color cream: "#eee3c5"
    property color sage: "#6e9a8d"
    property int duration: 520
    property int closeDuration: 420
    // Actual icon paint bounds inside the compact applet item. The native
    // compact item can be taller/wider than the glyph itself.
    property rect artworkRect: Qt.rect(0, 0, 0, 0)
    property real glyphInset: 0.96
    readonly property real renderDpr: Math.max(1, Math.min(3, Screen.devicePixelRatio))
    property bool initialized: false
    property real localProgress: 0
    readonly property real progress: externalProgress >= 0 ? externalProgress : localProgress
    readonly property bool transitioning: externalProgress < 0 && motion.running
    readonly property var pose: launcherPose(style, progress)
    property bool builtinGlyphReady: false
    readonly property bool glyphReady: userGlyph.ready || builtinGlyphReady
    property string customIconUrl: ""
    readonly property real originalOpacity: glyphReady ? pose.originalOpacity : 1
    readonly property real originalScale: glyphReady ? pose.originalScale : 1
    readonly property real originalRotation: glyphReady ? pose.originalRotation : 0
    readonly property bool cacheableOriginal: !!sourceItem && typeof sourceItem.source !== "undefined"
        && typeof sourceItem.paintedWidth === "number" && typeof sourceItem.paintedHeight === "number"
    readonly property bool nativeMirrorEligible: !externalOriginal && cacheableOriginal
        && typeof sourceItem.valid === "boolean" && typeof sourceItem.isMask === "boolean"
        && typeof sourceItem.roundToIconSize === "boolean"
        && sourceItem.paintedWidth>1 && sourceItem.paintedHeight>1 && !!sourceItem.source
    readonly property bool nativeMirrorReady: nativeMirrorEligible && nativeMirror.valid
    readonly property bool replacingNative: visible && !externalOriginal && !!sourceItem && progress > .001 && glyphReady
    // Prewarm the static glyph while the native launcher is still visible.
    // The overlay never handles input; at phase zero it does not hide the source.
    visible: active && !suppressed && (externalOriginal || !!sourceItem)
    clip: false

    function retarget() {
        if (!initialized) return
        if (externalProgress >= 0) { if (motion.running) motion.stop(); return }
        var target = active && opened ? 1 : 0
        if (!active) { motion.stop(); localProgress=0; return }
        if (motion.running && motion.to === target) return
        motion.stop()
        var remaining=Math.abs(target-localProgress)
        var ms=target ? duration : closeDuration
        if (ms <= 0 || remaining < .0001) { localProgress=target; return }
        motion.from=localProgress; motion.to=target
        motion.duration=Math.max(1,Math.round(ms*remaining)); motion.start()
    }
    NumberAnimation {
        id: motion
        target: root; property: "localProgress"
        easing.type: Easing.Linear
    }
    onOpenedChanged: retarget()
    onActiveChanged: retarget()
    // Replica phase is a binding, not a second animation; do not execute
    // retarget for every external animation frame.
    onExternalProgressChanged: if (initialized && (externalProgress<0 || motion.running)) retarget()
    onDurationChanged: if (initialized && duration <= 0 && opened) { motion.stop(); retarget() }
    onCloseDurationChanged: if (initialized && closeDuration <= 0 && !opened) { motion.stop(); retarget() }

    // BEGIN LAUNCHER GEOMETRY (also exercised by the Node parity tests).
    function smoothPhase(t) {
        t=Math.max(0,Math.min(1,t)); return t*t*(3-2*t)
    }
    function launcherPose(style, phase) {
        var t=Math.max(0,Math.min(1,phase)), e=smoothPhase(t)
        var mix=smoothPhase((t-.08)/.84)
        var pulse=Math.sin(Math.PI*e)
        var tilt=style==="pars-iris" ? 72 : style==="pars-compass" ? -48 : style==="pars-prism" ? 14 : style==="ters-hilal" ? -14 : style==="turk-bayragi" ? 0 : 11
        return {originalOpacity:1-mix, glyphOpacity:mix, originalScale:1-.14*e,
                originalRotation:-9*e, glyphScale:.78+.22*e+.055*pulse*pulse,
                glyphRotation:tilt*(1-e)}
    }
    function crescentPoints(cx, cy, r, inner, offset, reverse) {
        var x=(r*r-inner*inner+offset*offset)/(2*offset)
        var a=Math.acos(x/r), b=Math.acos((x-offset)/inner), points=[]
        var sign=reverse ? -1 : 1
        for (var i=0;i<=64;i++) {
            var angle=-a-(2*Math.PI-2*a)*i/64
            points.push([cx+sign*r*Math.cos(angle),cy+r*Math.sin(angle)])
        }
        for (var j=1;j<=48;j++) {
            var angle2=b+(2*Math.PI-2*b)*j/48
            points.push([cx+sign*(offset+inner*Math.cos(angle2)),cy+inner*Math.sin(angle2)])
        }
        return points
    }
    function starPoints(cx, cy, r) {
        var points=[]
        for (var i=0;i<10;i++) {
            var a=Math.PI+i*Math.PI/5, radius=i%2 ? r*.3819660112501051 : r
            points.push([cx+radius*Math.cos(a),cy+radius*Math.sin(a)])
        }
        return points
    }
    function emblemGeometry(style) {
        if (style==="hilal") return {crescent:crescentPoints(50,50,37,29,15,false),star:[],flag:[]}
        if (style==="ters-hilal") return {crescent:crescentPoints(50,50,37,29,15,true),star:[],flag:[]}
        if (style==="hilal-yildiz") return {crescent:crescentPoints(39,50,31,25,10,false),star:starPoints(73,50,13),flag:[]}
        if (style==="turk-bayragi") {
            var h=88/1.5, x=6, y=50-h/2
            return {crescent:crescentPoints(x+.5*h,50,.25*h,.2*h,h/16,false),
                    star:starPoints(x+.9375*h,50,.125*h),flag:[x,y,88,h]}
        }
        return null
    }
    // END LAUNCHER GEOMETRY
    function invalidateGlyph() {
        // Hidden/suppressed Canvas items may not deliver a paint until shown.
        // Mark that cache dirty so a changed style/color is never lost.
        if (!visible || userGlyph.ready) builtinGlyphReady=false
        if (!userGlyph.ready) artwork.requestPaint()
    }
    onStyleChanged: invalidateGlyph()
    onAccentChanged: invalidateGlyph()
    onCustomColorChanged: invalidateGlyph()
    onGoldChanged: invalidateGlyph()
    onCreamChanged: invalidateGlyph()
    onSageChanged: invalidateGlyph()
    onGlyphInsetChanged: invalidateGlyph()
    // Changing only the glyph's x/y must not regenerate its Canvas texture.
    // Actual width/height changes are handled by onCanvasSizeChanged.

    Item {
        id: morphLayer
        anchors.fill: parent

        ShaderEffectSource {
            id: original
            anchors.fill: parent
            // Keep the association stable during the transition and its
            // native/overflow handoff. No hide or live capture while idle.
            sourceItem: root.active && !root.externalOriginal ? root.sourceItem : null
            hideSource: root.replacingNative
            visible: root.replacingNative && root.originalOpacity > .001 && !root.nativeMirrorReady
            // Static themed icons reuse one GPU snapshot per transition, with
            // updates only for real source/size changes. Complex custom artwork
            // retains live capture while visible; neither draws when settled.
            live: visible && !root.cacheableOriginal
            onSourceItemChanged: if (sourceItem && visible) scheduleUpdate()
            onVisibleChanged: if (visible) scheduleUpdate()
            onTextureSizeChanged: if (sourceItem && visible) scheduleUpdate()
            recursive: false
            smooth: true
            mipmap: true
            textureSize: Qt.size(Math.max(1, Math.ceil(root.width * root.renderDpr * 1.7)),
                                 Math.max(1, Math.ceil(root.height * root.renderDpr * 1.7)))
            opacity: root.originalOpacity
            scale: root.originalScale
            rotation: root.originalRotation
        }

        // Same native icon engine as the live wave copy. It resolves the
        // user's QIcon or source URL before a click, with no extra live FBO.
        // Unknown or invalid artwork continues through ShaderEffectSource.
        Item {
            anchors.fill: parent
            // Keep the icon item eligible for loading at phase zero; a zero
            // opacity layer never duplicates the native icon on screen.
            visible: root.nativeMirrorEligible && root.active && !root.suppressed
            opacity: root.nativeMirrorReady && root.replacingNative ? root.originalOpacity : 0
            scale: root.originalScale
            rotation: root.originalRotation
            Kirigami.Icon {
                id: nativeMirror
                anchors.centerIn: parent
                width: root.nativeMirrorEligible ? 2*Math.min(root.width,root.sourceItem.paintedWidth) : 1
                height: root.nativeMirrorEligible ? 2*Math.min(root.height,root.sourceItem.paintedHeight) : 1
                scale: .5
                source: root.nativeMirrorEligible ? root.sourceItem.source : ""
                active: root.nativeMirrorEligible && root.sourceItem.active === true
                selected: root.nativeMirrorEligible && root.sourceItem.selected === true
                isMask: root.nativeMirrorEligible && root.sourceItem.isMask === true
                color: root.nativeMirrorEligible && root.sourceItem.isMask === true ? root.sourceItem.color : "transparent"
                smooth: true
                roundToIconSize: false
            }
        }
        Connections {
            target: root.cacheableOriginal ? root.sourceItem : null
            ignoreUnknownSignals: true
            function onSourceChanged() { if (original.visible) original.scheduleUpdate() }
            function onActiveChanged() { if (original.visible) original.scheduleUpdate() }
            function onSelectedChanged() { if (original.visible) original.scheduleUpdate() }
            function onColorChanged() { if (original.visible) original.scheduleUpdate() }
            function onPaintedWidthChanged() { if (original.visible) original.scheduleUpdate() }
            function onPaintedHeightChanged() { if (original.visible) original.scheduleUpdate() }
        }
        Item {
            id: glyphBox
            x: root.artworkRect.width > 0 ? root.artworkRect.x : 0
            y: root.artworkRect.height > 0 ? root.artworkRect.y : 0
            width: root.artworkRect.width > 0 ? root.artworkRect.width : root.width
            height: root.artworkRect.height > 0 ? root.artworkRect.height : root.height
        ParsMotionCustomIcon {
            id: userGlyph
            anchors.centerIn: parent
            width: Math.min(parent.width,parent.height)*root.glyphInset; height: width
            artworkUrl: root.customIconUrl
            opacity: root.pose.glyphOpacity
            scale: root.pose.glyphScale
            rotation: root.pose.glyphRotation
        }
        Canvas {
            id: artwork
            visible: !userGlyph.ready
            anchors.centerIn: parent
            // Supersample the entire physical item and its matching canvas.
            // Inverse scale preserves the logical glyph bounds without cropping.
            width: Math.max(1, Math.ceil(parent.width * root.samples))
            height: Math.max(1, Math.ceil(parent.height * root.samples))
            canvasSize: Qt.size(Math.max(1, Math.ceil(width)),
                                Math.max(1, Math.ceil(height)))
            renderTarget: Canvas.Image
            opacity: root.pose.glyphOpacity
            scale: root.pose.glyphScale / root.samples
            rotation: root.pose.glyphRotation
            antialiasing: true
            smooth: true
            onAvailableChanged: if (available) requestPaint()
            onVisibleChanged: if (visible && !root.builtinGlyphReady) requestPaint()
            onCanvasSizeChanged: { root.builtinGlyphReady=false; requestPaint() }
            onPainted: root.builtinGlyphReady=true
            onPaint: {
                var ctx = getContext("2d")
                if (!ctx) return
                ctx.clearRect(0, 0, canvasSize.width, canvasSize.height)
                ctx.save()
                // Glyphs are designed on a square 100x100 viewBox. Fit that
                // square uniformly into the painted icon bounds so non-square
                // applet containers cannot stretch or crop the artwork.
                var side = Math.max(1, Math.min(canvasSize.width, canvasSize.height) * root.glyphInset)
                ctx.translate((canvasSize.width - side) / 2, (canvasSize.height - side) / 2)
                ctx.scale(side / 100, side / 100)
                ctx.lineCap = "round"
                ctx.lineJoin = "round"
                root.paintGlyph(ctx)
                ctx.restore()
            }
        }
        }
    }

    function path(ctx, points, color, width, close, fillColor) {
        ctx.beginPath()
        ctx.moveTo(points[0][0], points[0][1])
        for (var i=1; i<points.length; ++i) ctx.lineTo(points[i][0], points[i][1])
        if (close) ctx.closePath()
        if (fillColor) { ctx.fillStyle=fillColor; ctx.fill() }
        if (color) { ctx.strokeStyle=color; ctx.lineWidth=width || 3; ctx.stroke() }
    }
    function circle(ctx,x,y,r,color,stroke,width) {
        ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2,false)
        if (color) { ctx.fillStyle=color; ctx.fill() }
        if (stroke) { ctx.strokeStyle=stroke; ctx.lineWidth=width || 2; ctx.stroke() }
    }
    function line(ctx,points,color,width) { path(ctx,points,color,width,false,null) }
    function roundedRect(ctx,x,y,w,h,r,fillColor,strokeColor,strokeWidth) {
        var rr=Math.min(r,w/2,h/2)
        ctx.beginPath(); ctx.moveTo(x+rr,y); ctx.lineTo(x+w-rr,y)
        ctx.quadraticCurveTo(x+w,y,x+w,y+rr); ctx.lineTo(x+w,y+h-rr)
        ctx.quadraticCurveTo(x+w,y+h,x+w-rr,y+h); ctx.lineTo(x+rr,y+h)
        ctx.quadraticCurveTo(x,y+h,x,y+h-rr); ctx.lineTo(x,y+rr)
        ctx.quadraticCurveTo(x,y,x+rr,y); ctx.closePath()
        if (fillColor) { ctx.fillStyle=fillColor; ctx.fill() }
        if (strokeColor) { ctx.strokeStyle=strokeColor; ctx.lineWidth=strokeWidth || 2; ctx.stroke() }
    }
    function petal(ctx,angle,color) {
        ctx.save(); ctx.translate(50,50); ctx.rotate(angle)
        ctx.beginPath(); ctx.moveTo(0,2); ctx.quadraticCurveTo(-19,-8,-8,-31)
        ctx.quadraticCurveTo(0,-40,8,-31); ctx.quadraticCurveTo(19,-8,0,2)
        ctx.fillStyle=color; ctx.fill(); ctx.restore()
    }
    function paintGlyph(ctx) {
        var g=String(style)
        var a=String(accent)
        var c=String(cream)
        var goldColor=String(gold)
        var s=String(sage)
        if (g === "pars-paw") {
            circle(ctx,28,30,9,c); circle(ctx,45,22,9,c); circle(ctx,63,22,9,c); circle(ctx,80,31,8,c)
            ctx.beginPath(); ctx.moveTo(50,42); ctx.bezierCurveTo(34,35,27,53,22,65)
            ctx.bezierCurveTo(16,81,35,86,50,75); ctx.bezierCurveTo(65,86,84,81,78,65)
            ctx.bezierCurveTo(73,53,66,35,50,42); ctx.closePath(); ctx.fillStyle=customColor ? a : goldColor; ctx.fill()
        } else if (g === "pars-iris") {
            for (var i=0;i<8;++i) petal(ctx,i*Math.PI/4,i%2===0?goldColor:c)
            circle(ctx,50,50,9,customColor ? a : s); circle(ctx,50,50,3,c)
        } else if (g === "pars-pixel") {
            for (var y=0;y<3;++y) for (var x=0;x<3;++x) {
                roundedRect(ctx,19+x*21,19+y*21,17,17,4,(x===2 && y===2)?a:((x+y)%2?goldColor:c),null,0)
            }
        } else if (g === "pars-fold") {
            path(ctx,[[50,12],[84,34],[50,49]],null,0,true,goldColor)
            path(ctx,[[50,12],[16,34],[50,49]],null,0,true,c)
            path(ctx,[[16,34],[50,49],[50,88]],null,0,true,s)
            path(ctx,[[84,34],[50,49],[50,88]],null,0,true,a)
        } else if (g === "pars-nova") {
            path(ctx,[[50,8],[59,41],[92,50],[59,59],[50,92],[41,59],[8,50],[41,41]],null,0,true,goldColor)
            circle(ctx,50,50,7,a)
        } else if (g === "pars-cascade") {
            for (var k=0;k<3;++k) {
                roundedRect(ctx,18+k*3,15+k*13,64-k*6,43,8,[s,goldColor,c][k],null,0)
            }
            for (var n=0;n<3;++n) circle(ctx,34+n*16,70,4,n===1?a:"#303943")
        } else if (g === "pars-bloom") {
            for (var b=0;b<4;++b) petal(ctx,b*Math.PI/2,c)
            circle(ctx,50,50,9,goldColor); circle(ctx,50,50,3,a)
        } else if (g === "pars-eclipse") {
            circle(ctx,47,50,34,goldColor)
            circle(ctx,63,39,30,"#303943")
            ctx.beginPath(); ctx.arc(50,50,37,-1.05,1.05,false); ctx.strokeStyle=a; ctx.lineWidth=4; ctx.stroke()
        } else if (g === "pars-flux") {
            ctx.beginPath(); ctx.moveTo(50,50); ctx.bezierCurveTo(30,19,12,31,15,50)
            ctx.bezierCurveTo(18,75,39,75,50,50); ctx.bezierCurveTo(62,25,83,25,86,50)
            ctx.bezierCurveTo(89,69,70,81,50,50); ctx.strokeStyle=c; ctx.lineWidth=8; ctx.stroke()
            ctx.beginPath(); ctx.moveTo(50,50); ctx.bezierCurveTo(62,25,83,25,86,50)
            ctx.strokeStyle=a; ctx.lineWidth=4; ctx.stroke()
        } else if (g === "pars-prism") {
            path(ctx,[[50,10],[87,34],[50,89],[13,34]],null,0,true,c)
            path(ctx,[[50,10],[87,34],[50,47]],null,0,true,goldColor)
            path(ctx,[[13,34],[50,47],[50,89]],null,0,true,s)
            path(ctx,[[87,34],[50,47],[50,89]],null,0,true,a)
        } else if (g === "pars-helix") {
            ctx.beginPath(); ctx.moveTo(28,12); ctx.bezierCurveTo(28,38,72,38,72,50); ctx.bezierCurveTo(72,64,28,64,28,88)
            ctx.strokeStyle=c; ctx.lineWidth=6; ctx.stroke()
            ctx.beginPath(); ctx.moveTo(72,12); ctx.bezierCurveTo(72,38,28,38,28,50); ctx.bezierCurveTo(28,64,72,64,72,88)
            ctx.strokeStyle=a; ctx.lineWidth=6; ctx.stroke()
            for (var h=0;h<7;++h) line(ctx,[[34,17+h*11],[66,17+h*11]],goldColor,2)
        } else if (g === "pars-compass") {
            circle(ctx,50,50,37,null,c,3); circle(ctx,50,50,27,null,goldColor,1.5)
            path(ctx,[[50,14],[62,54],[50,46]],null,0,true,a)
            path(ctx,[[50,86],[38,46],[50,54]],null,0,true,c)
            circle(ctx,50,50,4,goldColor)
        } else if (g === "pars-lift") {
            path(ctx,[[50,13],[86,34],[50,55],[14,34]],null,0,true,c)
            path(ctx,[[14,47],[50,68],[86,47],[86,61],[50,83],[14,61]],null,0,true,goldColor)
            path(ctx,[[34,37],[50,27],[66,37],[50,47]],null,0,true,a)
        } else if (g === "pars-linkage") {
            roundedRect(ctx,13,28,48,43,19,null,c,8)
            roundedRect(ctx,39,28,48,43,19,null,a,8)
            line(ctx,[[40,50],[60,50]],goldColor,7)
        } else if (g === "pars-pulse") {
            path(ctx,[[9,51],[27,51],[38,29],[49,72],[61,22],[72,51],[91,51]],a,5,false,null)
            circle(ctx,50,50,40,null,c,1.5)
        } else if (g === "pars-portal") {
            ctx.beginPath(); ctx.moveTo(25,82); ctx.lineTo(25,43); ctx.quadraticCurveTo(25,14,50,14)
            ctx.quadraticCurveTo(75,14,75,43); ctx.lineTo(75,82); ctx.strokeStyle=c; ctx.lineWidth=5; ctx.stroke()
            line(ctx,[[50,72],[50,37],[38,49]],a,5); line(ctx,[[50,37],[62,49]],a,5)
            circle(ctx,50,85,3,goldColor)
        } else if (g === "pars-signature") {
            ctx.beginPath(); ctx.moveTo(28,83); ctx.lineTo(28,18); ctx.lineTo(54,18)
            ctx.bezierCurveTo(83,18,83,58,54,58); ctx.lineTo(30,58)
            ctx.strokeStyle=c; ctx.lineWidth=9; ctx.stroke()
            line(ctx,[[45,78],[77,68]],a,7)
        } else if (g === "bilge-feneri") {
            circle(ctx,50,48,19,null,goldColor,4)
            path(ctx,[[39,61],[43,73],[57,73],[61,61]],null,0,true,c)
            line(ctx,[[43,80],[57,80]],c,3)
            for (var f=0;f<8;++f) { var an=f*Math.PI/4; line(ctx,[[50+Math.cos(an)*29,48+Math.sin(an)*29],[50+Math.cos(an)*38,48+Math.sin(an)*38]],a,3) }
        } else if (g === "anadolu-rozeti") {
            for (var r=0;r<8;++r) { var ang=r*Math.PI/4; circle(ctx,50+Math.cos(ang)*23,50+Math.sin(ang)*23,9,r%2?goldColor:c) }
            circle(ctx,50,50,12,s); circle(ctx,50,50,5,a)
        } else if (g === "ozgur-kanat") {
            path(ctx,[[48,48],[34,25],[13,19],[21,43],[12,52],[37,65],[48,55]],null,0,true,goldColor)
            path(ctx,[[52,48],[66,25],[87,19],[79,43],[88,52],[63,65],[52,55]],null,0,true,c)
            line(ctx,[[46,47],[22,28]],s,2); line(ctx,[[43,53],[23,51]],s,2)
            line(ctx,[[54,47],[78,28]],a,2); line(ctx,[[57,53],[77,51]],a,2)
        } else if (g === "acik-kaynak-agi") {
            var nodes=[[50,50],[20,20],[80,20],[15,78],[85,78],[50,10],[50,90]]
            for (var j=1;j<nodes.length;++j) line(ctx,[nodes[0],nodes[j]],goldColor,2)
            for (var q=0;q<nodes.length;++q) circle(ctx,nodes[q][0],nodes[q][1],q===0?10:6,q===0?a:c,goldColor,1)
        } else if (g === "bilge-sayfalari") {
            path(ctx,[[50,32],[50,82],[13,72],[13,21],[50,32]],null,0,true,c)
            path(ctx,[[50,32],[50,82],[87,72],[87,21],[50,32]],null,0,true,goldColor)
            line(ctx,[[22,36],[42,42]],s,2); line(ctx,[[22,49],[42,55]],s,2)
            line(ctx,[[58,42],[78,36]],a,2); line(ctx,[[58,55],[78,49]],a,2)
            line(ctx,[[50,32],[50,82]],"#303943",2)
        } else if (g === "pardus-kalkani") {
            path(ctx,[[50,10],[83,23],[80,52],[68,72],[50,90],[32,72],[20,52],[17,23]],null,0,true,c)
            path(ctx,[[50,17],[75,27],[73,51],[63,68],[50,81],[37,68],[27,51],[25,27]],null,0,true,goldColor)
            line(ctx,[[34,49],[46,61],[68,38]],a,5)
        } else if (g === "anadolu-ufku") {
            circle(ctx,50,37,19,goldColor)
            path(ctx,[[8,73],[31,45],[46,62],[63,38],[92,73]],null,0,true,c)
            path(ctx,[[8,79],[33,61],[48,75],[71,53],[92,79]],null,0,true,s)
            path(ctx,[[8,83],[92,83],[92,90],[8,90]],null,0,true,a)
        } else if (g === "hilal" || g === "hilal-yildiz" || g === "ters-hilal" || g === "turk-bayragi") {
            var emblem=emblemGeometry(g)
            var ink=g==="turk-bayragi" ? "#FFFFFF" : customColor ? a : "#F5F7FA"
            if (emblem.flag.length) {
                ctx.fillStyle="#E30A17"; ctx.fillRect(emblem.flag[0],emblem.flag[1],emblem.flag[2],emblem.flag[3])
            }
            path(ctx,emblem.crescent,null,0,true,ink)
            if (emblem.star.length) path(ctx,emblem.star,null,0,true,ink)
        } else {
            circle(ctx,50,50,28,null,c,4); circle(ctx,50,50,8,a)
        }
    }

    Component.onCompleted: { initialized=true; retarget(); console.info("PARS_MOTION_LAUNCHER_READY v3", style) }
}
