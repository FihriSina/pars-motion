// SPDX-License-Identifier: GPL-3.0-or-later
// Generic panel widgets: keep the proven task-manager overflow controller intact.
import QtQuick
import QtQuick.Window
import org.kde.plasma.core as PlasmaCore

Item {
    id: wave
    required property Item panelRoot
    required property Item panelLayout
    readonly property bool safe: !!panelRoot && !!panelRoot.plasmoid && !!panelLayout && panelRoot.visible
        && panelRoot.isHorizontal && !panelRoot.plasmoid.userConfiguring
        && !panelRoot.dragAndDropping && !panelRoot.appletRequestsInhibitDnD
        && !(panelRoot.plasmoid.corona && panelRoot.plasmoid.corona.editMode)
        && prefs.featureEnabled("hover") && prefs.duration(140) > 0
        && GraphicsInfo.api !== GraphicsInfo.Software
    readonly property bool above: !panelRoot || !panelRoot.plasmoid || panelRoot.plasmoid.location !== PlasmaCore.Types.TopEdge
    property var replicas: []
    property var group: null
    property var surface: null
    property rect extent: Qt.rect(0,0,1,1)
    property bool showing: false
    property bool presented: false
    property bool blockedUntilExit: false
    property int generation: 0
    property real strength: 0
    property real focus: 0
    property double lastTick: 0
    property double shownAt: 0
    property double nextGrab: 0
    property double lastHover: 0
    ParsMotionPrefs { id: prefs }
    HoverHandler {
        id: pointer
        parent: wave.panelRoot || wave
        target: null
        enabled: wave.safe
        blocking: false
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    }
    function nativeRect(item) {
        if (!item || !item.visible || item.width < 2 || item.height < 2) return null
        var p=item.mapToGlobal(0,0)
        if (!isFinite(p.x) || !isFinite(p.y)) return null
        return {item:item, x:p.x, y:p.y, w:item.width, h:item.height,
                cx:p.x+item.width/2, pitch:Math.max(1,Math.min(item.width,item.height*1.35)), extra:1}
    }
    function isTaskManager(plugin) {
        return plugin === "org.kde.plasma.icontasks" || plugin === "org.kde.plasma.taskmanager"
    }
    function trayItems(applet) {
        // Plasma 6.3.6 exposes the actual internal containment and its visible GridView.
        // Never traverse a hidden or expanded popup, nor infer entries by icon name.
        var tray=applet.internalSystray
        var grid=tray ? tray.visibleLayout : null
        if (!grid || !grid.visible || !tray.oneRowOrColumn) return null
        var out=[]
        for (var i=0;i<grid.count;++i) {
            var cell=grid.itemAtIndex(i)
            if (!cell || !cell.visible || !cell.item) continue
            var cellRect=nativeRect(cell.item)
            var r=nativeRect(cell.item.iconContainer) || cellRect
            if (r && cellRect) {
                r.hit=cellRect; r.pitch=Math.max(1,cellRect.w)
                out.push(r)
            }
        }
        // The native ExpanderArrow is a sibling of the visible grid in mainLayout.
        var siblings=grid.parent ? grid.parent.children : []
        for (var j=0;j<siblings.length;++j) {
            var arrow=siblings[j]
            if (arrow !== grid && arrow.visible && typeof arrow.iconSize === "number") {
                var a=nativeRect(arrow)
                if (a) out.push(a)
            }
        }
        return out.length ? out : null
    }
    function nativeArtwork(applet) {
        var compact=applet.compactRepresentationItem
        if (compact && compact.visible) {
            var p=compact
            while (p && p!==applet) p=p.parent
            if (p===applet) return nativeRect(compact) || nativeRect(applet)
        }
        return nativeRect(applet)
    }
    function groups(screen) {
        var candidates=[]
        var children=panelLayout.children
        for (var i=0;i<children.length;++i) {
            var c=children[i]
            if (!c || c.isAppletContainer !== true || !c.visible || !c.applet || !c.applet.plasmoid) continue
            var app=c.applet, plugin=String(app.plasmoid.pluginName || "")
            if (!plugin || plugin === "org.kde.plasma.panelspacer") continue
            var a=nativeRect(app)
            if (!a) continue
            if (isTaskManager(plugin)) {
                // Native task animation owns this interval. Do not duplicate its art.
                var boundary=nativeRect(c) || a
                // Use the task delegate artwork bounds only when the native
                // task wave is idle. Leave its layout and input untouched.
                var state=app.parsMotionState
                if (state && state.waveArts && !state.waveShowing) {
                    var artRects=state.waveArts.map(function(art) {return art && art.inPanel ? nativeRect(art) : null}).filter(function(r){return !!r})
                    if (artRects.length) {
                        var artLeft=Math.min.apply(null,artRects.map(function(r){return r.x}))
                        var artRight=Math.max.apply(null,artRects.map(function(r){return r.x+r.w}))
                        // Reserve the terminal's native 1.12-scale overlay too.
                        var pad=Math.max(2,boundary.h*.065)
                        var l=Math.max(boundary.x,artLeft-pad), rr=Math.min(boundary.x+boundary.w,artRight+pad)
                        if (rr>l) boundary={x:l,w:rr-l,cx:(l+rr)/2}
                    }
                }
                candidates.push({obstacle:true, x:boundary.x, w:boundary.w, cx:boundary.cx})
            } else if (plugin === "org.kde.plasma.systemtray") {
                var tray=trayItems(app)
                if (tray) candidates=candidates.concat(tray)
                else candidates.push(a) // multi-row or unavailable tray: whole compact widget
            } else {
                var artwork=nativeArtwork(app) || a
                artwork.hit=a; artwork.pitch=Math.max(1,Math.min(a.w,a.h*1.35))
                candidates.push(artwork)
            }
        }
        candidates.sort(function(a,b) { return a.cx-b.cx })
        var left=screen.x, result=[], items=[]
        for (var k=0;k<candidates.length;++k) {
            var v=candidates[k]
            if (v.obstacle) {
                if (items.length) result.push({items:items,left:left,right:Math.min(screen.x+screen.width,v.x)})
                items=[]; left=Math.max(left,v.x+v.w)
            } else if (v.x>=screen.x-2 && v.x+v.w<=screen.x+screen.width+2
                       && v.y>=screen.y-2 && v.y+v.h<=screen.y+screen.height+2) items.push(v)
        }
        if (items.length) result.push({items:items,left:left,right:screen.x+screen.width})
        return result.filter(function(g) { return g.right>g.left && g.items.length<=24 })
    }
    function hitGroup(all, x, y) {
        for (var i=0;i<all.length;++i) {
            var g=all[i]
            for (var j=0;j<g.items.length;++j) {
                var a=g.items[j].hit || g.items[j]
                if (x>=a.x-1 && x<=a.x+a.w+1 && y>=a.y-2 && y<=a.y+a.h+2) return g
            }
        }
        return null
    }
    function sameGroup(a,b) {
        return !!a && !!b && a.items.length===b.items.length && a.items.every(function(v,i) { return v.item===b.items[i].item })
    }
    function weight(d) {
        d=Math.abs(d)
        return d>=3 ? 0 : (1+Math.cos(Math.PI*d/3))/2
    }
    function positions(items, focus, amount, left, right) {
        // Solve magnification and neighbour spacing without changing native geometry.
        // Uniform scaling and exact idle geometry, including wide clocks/widgets.
        var n=items.length, scales=[], centers=[], half=[]
        amount=Math.max(0,Math.min(1,amount))
        for (var pass=0;pass<14;++pass) {
            scales=[]; centers=[]; half=[]
            for (var i=0;i<n;++i) {
                var a=items[i]
                var distance=Math.max(0,Math.abs(a.cx-focus)-Math.max(0,(a.w-a.pitch)/2))
                var sc=1+.7*amount*weight(distance/a.pitch)
                scales.push(sc); half.push(a.w*sc/2)
                if (!i) centers.push(a.cx)
                else {
                    var b=items[i-1], natural=a.cx-b.cx
                    var needed=natural+Math.max(0,half[i]+half[i-1]+2-Math.max(natural,(a.w+b.w)/2+2))
                    centers.push(centers[i-1]+needed)
                }
            }
            if (!n || centers[n-1]+half[n-1]-centers[0]+half[0]<=right-left+.001) break
            amount=pass>=11 ? 0 : amount*.75
        }
        if (!n || amount<=0) return items.map(function(a) {return {scale:1,cx:a.cx}})
        var k=0
        while (k+1<n && items[k+1].cx<focus) ++k
        var j=Math.min(n-1,k+1), f=j===k?0:Math.max(0,Math.min(1,(focus-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift=(items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift=Math.max(left+half[0]-centers[0],Math.min(right-half[n-1]-centers[n-1],shift))
        return items.map(function(a,i) {return {scale:scales[i],cx:centers[i]+shift}})
    }
    function stop(reason) {
        // Restore the native sources first, even when the compositor rejects the overlay.
        generation++
        var old=replicas || []
        for (var i=0;i<old.length;++i) {
            var slot=old[i]
            if (!slot) continue
            if (slot.hider) { slot.hider.sourceItem=null; slot.hider.destroy(); slot.hider=null }
            slot.visible=false; slot.destroy()
        }
        replicas=[]; showing=false; presented=false; group=null; strength=0; lastTick=0; lastHover=0
        if (reason) {
            blockedUntilExit=true
            console.warn("PARS_MOTION_PANEL_WAVE_FALLBACK", reason)
        }
    }
    onSafeChanged: if (!safe && group) stop("")
    onAboveChanged: if (group) stop("")
    function start(g, screen, x, now) {
        group=g; focus=x; strength=0; lastTick=now; lastHover=now; nextGrab=0
        var top=Infinity,bottom=-Infinity
        for (var i=0;i<g.items.length;++i) {
            var a=g.items[i]
            top=Math.min(top,a.y-(above?a.h*.7+4:4))
            bottom=Math.max(bottom,a.y+a.h+(above?4:a.h*.7+4))
        }
        var left=Math.max(screen.x,Math.floor(g.left)), right=Math.min(screen.x+screen.width,Math.ceil(g.right))
        top=Math.max(screen.y,Math.floor(top)); bottom=Math.min(screen.y+screen.height,Math.ceil(bottom))
        if (right-left<2 || bottom-top<2) { stop("invalid surface bounds"); return }
        extent=Qt.rect(left,top,right-left,bottom-top)
        if (!surface) surface=surfaceComponent.createObject(wave)
        if (!surface || !(surface.flags & Qt.WindowTransparentForInput)) { stop("input-transparent surface unavailable"); return }
        surface.x=left; surface.y=top
        var made=[]
        for (var j=0;j<g.items.length;++j) {
            var v=g.items[j]
            var copy=replicaComponent.createObject(surface.host,{nativeItem:v.item, x:v.x-left, y:v.y-top, width:v.w, height:v.h})
            if (!copy) { replicas=made; stop("replica creation failed"); return }
            made.push(copy)
        }
        replicas=made
    }
    function capture(slot, now) {
        if (!slot || !slot.nativeItem || slot.pending) return
        var token=generation, targetItem=slot.nativeItem
        slot.pending=true; slot.requestedAt=now
        // Small in-memory item image only. No desktop/window grabs, files, clipboard data or input injection.
        var tw=Math.max(2,Math.min(1024,Math.ceil(targetItem.width*1.7))), th=Math.max(2,Math.min(256,Math.ceil(targetItem.height*1.7)))
        var ok=targetItem.grabToImage(function(result) {
            if (token!==generation || !slot || slot.nativeItem!==targetItem) return
            slot.pending=false
            if (!result || !result.url || !String(result.url)) { stop("item capture failed"); return }
            slot.result=result; slot.imageUrl=result.url; slot.capturedAt=Date.now()
        },Qt.size(tw,th))
        if (!ok) { slot.pending=false; stop("native widget cannot be captured") }
    }
    function finishPresentation() {
        if (!safe || !showing || presented || !surface || !surface.visible) return
        if (Math.abs(surface.x-extent.x)>2 || Math.abs(surface.y-extent.y)>2) return
        if (!replicas.length || !replicas.every(function(s){return s && s.ready && s.nativeItem})) return
        // This runs only after the first overlay frame. ShaderEffectSource is created
        // in the *native* window, with no output; hideSource leaves input intact.
        for (var i=0;i<replicas.length;++i) {
            var s=replicas[i]
            s.hider=hiderComponent.createObject(wave,{sourceItem:s.nativeItem})
            if (!s.hider) { stop("native hide guard unavailable"); return }
        }
        presented=true
        console.info("PARS_MOTION_PANEL_WAVE_PRESENTED",replicas.length)
    }
    function tick() {
        if (!safe) { stop(""); return }
        var now=Date.now(), screen=panelRoot.plasmoid.screenGeometry
        if (!screen || screen.width<2 || screen.height<2) { stop(""); return }
        var p=pointer.hovered?panelRoot.mapToGlobal(pointer.point.position.x,pointer.point.position.y):null
        var all=groups(screen), hit=p?hitGroup(all,p.x,p.y):null
        if (blockedUntilExit) { if (!hit) blockedUntilExit=false; return }
        if (hit && group && !sameGroup(hit,group)) stop("")
        if (!group) {
            if (!hit) return
            start(hit,screen,p.x,now)
            if (!group) return
        }
        var updated=all.find(function(g){return sameGroup(g,group)})
        if (!updated) { stop(""); return }
        if (Math.abs(updated.left-group.left)>3 || Math.abs(updated.right-group.right)>3) {stop("");return}
        group=updated
        if (hit && sameGroup(hit,group)) lastHover=now
        var active=(hit && sameGroup(hit,group)) || (presented && now-lastHover<110)
        if (!active && !showing) { stop(""); return }
        // If native geometry changes substantially (panel slide, widget resize), restore first.
        for (var i=0;i<replicas.length;++i) {
            var s=replicas[i], a=group.items[i]
            if (!s || !s.nativeItem || Math.abs(a.w-s.width)>1 || Math.abs(a.h-s.height)>1
                    || a.y<extent.y || a.y+a.h>extent.y+extent.height) { stop(""); return }
            if ((s.pending && now-s.requestedAt>700) || s.failed) { stop("widget image unavailable"); return }
        }
        var pending=replicas.filter(function(s){return s.pending}).length
        if (!showing) {
            // Bound concurrent GPU readbacks during initial preparation.
            for (var j=0;j<replicas.length && pending<3;++j) {
                var r=replicas[j]
                if (!r.pending && !r.result) {capture(r,now);pending++;if (!group)return}
            }
            if (replicas.every(function(s){return s.ready})) { shownAt=now;showing=true }
            return
        }
        if (!presented) {
            if (now-shownAt>750) stop("overflow surface not presented")
            return
        }
        if (!surface.visible || Math.abs(surface.x-extent.x)>2 || Math.abs(surface.y-extent.y)>2) {stop("overflow surface moved or hidden");return}
        var dt=Math.min(50,Math.max(1,now-lastTick)); lastTick=now
        var easing=1-Math.exp(-dt/Math.max(12,prefs.duration(140)/3.3))
        if (active && hit) focus+=(p.x-focus)*easing
        strength+=((active?1:0)-strength)*easing
        if (!active && strength<.012) {stop("");return}
        var placements=positions(group.items,focus,strength,group.left,group.right)
        for (var k=0;k<replicas.length;++k) {
            var slot=replicas[k], v=group.items[k]
            slot.x=placements[k].cx-extent.x-v.w/2; slot.y=v.y-extent.y; slot.scale=placements[k].scale
        }
        // Geometry runs at frame cadence; content updates are throttled to avoid continuous GPU readbacks.
        // Prefer the hovered widget, with fair refreshes for its neighbours.
        if (pending<2 && now>=nextGrab) {
            var best=null, age=-Infinity
            for (var l=0;l<replicas.length;++l) {
                var q=replicas[l], item=group.items[l]
                var priority=(now-q.capturedAt)*(Math.abs(item.cx-focus)<item.pitch/2?3:1)
                if (!q.pending && priority>age) {best=q;age=priority}
            }
            if (best && age>100) { nextGrab=now+35;capture(best,now) }
        }
    }
    Timer {
        interval:16; repeat:true
        running: wave.safe && (pointer.hovered || !!wave.group)
        onTriggered: { try { wave.tick() } catch (e) { wave.stop(String(e)) } }
    }
    Component {
        id: hiderComponent
        ShaderEffectSource { visible:false; width:1; height:1; live:false; hideSource:true }
    }
    Component {
        id: replicaComponent
        Item {
            id: copy
            property Item nativeItem: null
            property var hider: null
            property var result: null
            property url imageUrl: ""
            property bool pending:false
            property double requestedAt:0
            property double capturedAt:0
            readonly property bool ready: picture.status===Image.Ready
            readonly property bool failed: picture.status===Image.Error
            transformOrigin: wave.above?Item.Bottom:Item.Top
            Image {
                id: picture
                anchors.fill: parent
                source: copy.imageUrl
                asynchronous:false
                retainWhileLoading:true
                fillMode: Image.PreserveAspectFit
                smooth:true
            }
        }
    }
    Component {
        id: surfaceComponent
        PlasmaCore.Dialog {
            id: dialog
            type: PlasmaCore.Dialog.Tooltip
            location: PlasmaCore.Types.Floating
            backgroundHints: PlasmaCore.Dialog.NoBackground
            flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
            color:"transparent"
            hideOnWindowDeactivate:false
            visible:wave.showing
            width:wave.extent.width
            height:wave.extent.height
            property alias host: content
            mainItem: Item { id:content; width:wave.extent.width; height:wave.extent.height }
            onFrameSwapped: if (visible) { try { wave.finishPresentation() } catch(e) { wave.stop(String(e)) } }
        }
    }
    Component.onCompleted: console.info("PARS_MOTION_PANEL_WAVE_READY")
    Component.onDestruction: if (group) stop("")
}
