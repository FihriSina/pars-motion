// SPDX-License-Identifier: GPL-3.0-or-later
// One panel-wide coordinator: live task artwork plus captured native widgets.
// The standalone task controller remains the fallback when a group cannot be presented.
import QtQuick
import QtQuick.Window
import org.kde.plasma.core as PlasmaCore

Item {
    id: wave
    required property Item panelRoot
    required property Item panelLayout
    required property QtObject panelContainment
    required property rect screenRect
    readonly property string inactiveReason: !panelRoot || !panelContainment || !panelLayout ? "panel unavailable"
        : !panelRoot.visible ? "panel hidden" : !panelRoot.isHorizontal ? "vertical panel"
        : panelContainment.userConfiguring || (panelContainment.corona && panelContainment.corona.editMode) ? "panel edit mode"
        : panelRoot.dragAndDropping || panelRoot.appletRequestsInhibitDnD ? "dragging"
        : !prefs.featureEnabled("hover") ? "effect disabled"
        : prefs.duration(140) <= 0 ? "reduced motion"
        : GraphicsInfo.api === GraphicsInfo.Software ? "software renderer"
        : ""
    readonly property bool safe: inactiveReason === ""
    readonly property bool above: !panelContainment || panelContainment.location !== PlasmaCore.Types.TopEdge
    // Each native container also has its own passive observer. Reading its
    // handler directly avoids depending solely on an ancestor's hover state.
    readonly property bool widgetHoverActive: !!panelLayout && panelLayout.children.some(function(c) {
        if (!c || c.isAppletContainer !== true) return false
        if (c.parsMotionHover && c.parsMotionHover.hovered) return true
        var state=c.applet ? c.applet.parsMotionState : null
        return !!state && typeof state.panelPointerPosition === "function" && !!state.panelPointerPosition()
    })
    property var trayObservers: []
    property string trayFocus: ""
    property var failedItems: []
    property var claimedStates: []
    property double startedAt: 0
    property double clickHoldUntil: 0
    property double modelGapAt: 0
    property string lastReport: ""
    property double lastReportAt: 0
    property var replicas: []
    property var group: null
    property var surface: null
    property rect extent: Qt.rect(0,0,1,1)
    property bool showing: false
    property bool presented: false
    property bool firstFrameSeen: false
    property bool blockedUntilExit: false
    property int generation: 0
    property real strength: 0
    // QQuickItem.focus is FINAL; this is a horizontal coordinate, not keyboard focus.
    property real waveFocusX: 0
    property double lastTick: 0
    property double shownAt: 0
    property double nextGrab: 0
    property double lastHover: 0
    ParsMotionPrefs { id: prefs }
    HoverHandler {
        id: pointer
        parent: wave.panelLayout || wave
        target: null
        enabled: wave.safe
        blocking: false
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    }
    function report(code, detail) {
        // Only structural diagnostics; never log applet content or clipboard data.
        var msg=code+" "+detail, now=Date.now()
        if (msg===lastReport && now-lastReportAt<2000) return
        lastReport=msg; lastReportAt=now
        console.info("PARS_MOTION_PANEL_WAVE_"+code, detail)
    }
    function trayTargets() {
        var out=[], children=panelLayout ? panelLayout.children : []
        for (var i=0;i<children.length;++i) {
            var c=children[i], app=c && c.applet
            if (!c || !c.visible || !app || !app.plasmoid || String(app.plasmoid.pluginName)!=="org.kde.plasma.systemtray") continue
            var tray=app.internalSystray, grid=tray ? tray.visibleLayout : null
            if (!grid || !grid.visible) continue
            for (var j=0;j<grid.count;++j) {
                var cell=grid.itemAtIndex(j)
                if (cell && cell.visible && cell.item && cell.item.visible) out.push(cell.item)
            }
            var siblings=grid.parent ? grid.parent.children : []
            for (var k=0;k<siblings.length;++k) {
                var arrow=siblings[k]
                if (arrow!==grid && arrow.visible && typeof arrow.iconSize==="number") out.push(arrow)
            }
        }
        return out
    }
    function syncTrayObservers() {
        var targets=trayTargets(), next=[]
        for (var i=0;i<targets.length;++i) {
            var item=targets[i], existing=trayObservers.find(function(o){return o.item===item})
            if (existing) next.push(existing)
            else {
                var handler=null
                try { handler=trayHoverComponent.createObject(item) } catch(e) { report("TRAY_OBSERVER_FALLBACK","native mouse tracking") }
                next.push({item:item,handler:handler})
            }
        }
        for (var j=0;j<trayObservers.length;++j) {
            var old=trayObservers[j]
            if (next.indexOf(old)<0 && old.handler) old.handler.destroy()
        }
        trayObservers=next
    }
    function nativeMousePosition(item, depth) {
        if (!item || !item.visible) return null
        if (item.containsMouse === true && typeof item.mouseX === "number" && typeof item.mouseY === "number"
                && isFinite(item.mouseX) && isFinite(item.mouseY)
                && item.mouseX>=0 && item.mouseX<=item.width && item.mouseY>=0 && item.mouseY<=item.height)
            return item.mapToGlobal(item.mouseX,item.mouseY)
        if (depth>0) {
            var children=item.children || []
            for (var i=children.length-1;i>=0;--i) {
                var p=nativeMousePosition(children[i],depth-1)
                if (p) return p
            }
        }
        return null
    }
    function trayPointerPosition() {
        for (var i=0;i<trayObservers.length;++i) {
            var o=trayObservers[i], item=o.item, h=o.handler
            if (!item || !item.visible) continue
            if (h && h.hovered) {
                var pt=h.point.position
                if (isFinite(pt.x) && isFinite(pt.y) && pt.x>=0 && pt.x<=item.width && pt.y>=0 && pt.y<=item.height)
                    return item.mapToGlobal(pt.x,pt.y)
            }
            var p=nativeMousePosition(item,4)
            if (p) return p
        }
        // ToolTipArea may know it contains the pointer even if a nested
        // representation consumes the move. Use its centre only as last resort.
        for (var j=0;j<trayObservers.length;++j) {
            var a=trayObservers[j].item
            if (a && a.visible && a.containsMouse===true) return a.mapToGlobal(a.width/2,a.height/2)
        }
        return null
    }
    function pointerPosition() {
        var trayPoint=trayPointerPosition()
        if (trayPoint) return trayPoint
        // Prefer the closest native container observer when a nested handler
        // prevents the layout-wide handler from receiving the pointer.
        var children=panelLayout ? panelLayout.children : []
        for (var i=0;i<children.length;++i) {
            var c=children[i], h=c ? c.parsMotionHover : null
            if (h && h.hovered && c.visible) {
                var pos=h.point.position
                if (isFinite(pos.x) && isFinite(pos.y)) {
                    var p=c.mapToGlobal(pos.x,pos.y)
                    if (isFinite(p.x) && isFinite(p.y)) return p
                }
            }
        }
        if (pointer.hovered && panelLayout) {
            var pt=pointer.point.position
            if (isFinite(pt.x) && isFinite(pt.y)) return panelLayout.mapToGlobal(pt.x,pt.y)
        }
        // Native task delegates keep their passive hover even when this
        // coordinator owns their artwork. Nested handlers may obscure the root.
        for (var j=0;j<children.length;++j) {
            var c2=children[j], state=c2 && c2.applet ? c2.applet.parsMotionState : null
            if (state && typeof state.panelPointerPosition === "function") {
                var pos2=state.panelPointerPosition()
                if (pos2) return pos2
            }
        }
        return null
    }
    function excluded(item) { return failedItems.indexOf(item)>=0 }
    function markCaptureFailure(slot, reason) {
        if (slot && slot.nativeItem && !excluded(slot.nativeItem)) {
            failedItems=failedItems.filter(function(v){return !!v}).concat([slot.nativeItem])
            report("CAPTURE_SKIPPED", slot.plugin+": "+reason)
        }
        // Do not disable the whole panel for one incompatible native artwork.
        stop("")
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
            var artwork=cell.item.iconContainer
            // Plasma applet icons are nested in their compact representation.
            // Prefer that live subtree, but retain the whole cell as fallback.
            var compact=cell.item.applet ? cell.item.applet.compactRepresentationItem : null
            if (compact && compact.visible && !excluded(compact)) {
                var parentItem=compact
                while (parentItem && parentItem!==artwork) parentItem=parentItem.parent
                if (parentItem===artwork) artwork=compact
            }
            var r=(!excluded(artwork) ? nativeRect(artwork) : null) || (!excluded(cell.item.iconContainer) ? nativeRect(cell.item.iconContainer) : null) || cellRect
            if (r && cellRect) {
                r.hit=cellRect; r.pitch=Math.max(1,cellRect.w); r.plugin="systemtray["+i+"]"; r.trayEntry=true
                out.push(r)
            }
        }
        // The native ExpanderArrow is a sibling of the visible grid in mainLayout.
        var siblings=grid.parent ? grid.parent.children : []
        for (var j=0;j<siblings.length;++j) {
            var arrow=siblings[j]
            if (arrow !== grid && arrow.visible && typeof arrow.iconSize === "number") {
                var a=nativeRect(arrow)
                if (a) { a.plugin="systemtray-arrow"; out.push(a) }
            }
        }
        return out.length ? out : null
    }
    function nativeArtwork(applet) {
        var compact=applet.compactRepresentationItem
        if (compact && compact.visible && !excluded(compact)) {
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
            a.plugin=plugin
            if (isTaskManager(plugin)) {
                var state=app.parsMotionState
                var arts=state && typeof state.panelTaskArts === "function" ? state.panelTaskArts() : []
                // Task and tray entries now share a single sorted coordinate system.
                // Use native task hit geometry, not the enlarged visual bounds.
                var tasks=[]
                for (var t=0;t<arts.length;++t) {
                    var art=arts[t], r=nativeRect(art), hit=nativeRect(art.nativeTask)
                    if (!r || !hit || excluded(art)) continue
                    r.hit=hit; r.pitch=Math.max(1,hit.w); r.extra=art.terminal?1.12:1
                    r.taskState=state; r.taskKey=art.appKey; r.plugin="task["+t+"]"
                    tasks.push(r)
                }
                // Never partially claim an incompatible task row: leave it to
                // the existing independent task animation instead.
                if (tasks.length && tasks.length===arts.length) candidates=candidates.concat(tasks)
                else {
                    var boundary=nativeRect(c) || a
                    candidates.push({obstacle:true,x:boundary.x,w:boundary.w,cx:boundary.cx})
                }
            } else if (plugin === "org.kde.plasma.systemtray") {
                var tray=trayItems(app)
                if (tray) candidates=candidates.concat(tray)
                else candidates.push(a) // multi-row or unavailable tray: whole compact widget
            } else {
                var artwork=nativeArtwork(app) || a
                artwork.hit=a; artwork.pitch=Math.max(1,Math.min(a.w,a.h*1.35)); artwork.plugin=plugin
                candidates.push(artwork)
            }
        }
        candidates.sort(function(a,b) { return a.cx-b.cx })
        var left=screen.x, result=[], items=[]
        for (var k=0;k<candidates.length;++k) {
            var v=candidates[k]
            if (v.obstacle || excluded(v.item)) {
                if (items.length) result.push({items:items,left:left,right:Math.min(screen.x+screen.width,v.x)})
                items=[]; left=Math.max(left,v.x+v.w)
            } else if (v.x>=screen.x-2 && v.x+v.w<=screen.x+screen.width+2
                       && v.y>=screen.y-2 && v.y+v.h<=screen.y+screen.height+2) items.push(v)
        }
        if (items.length) result.push({items:items,left:left,right:screen.x+screen.width})
        return result.filter(function(g) { return g.items.length>0 && g.items.length<=48 })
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
        return !!a && !!b && a.items.length===b.items.length && a.items.every(function(v,i) {
            var other=b.items[i]
            if (v.item===other.item && v.item) return true
            // Launcher -> startup -> window: reuse the live copy by identity
            // and position rather than restarting the entire panel surface.
            return !!v.taskState && v.taskState===other.taskState
                && v.taskState.sameWaveKey(v.taskKey,other.taskKey)
                && Math.abs(v.cx-other.cx)<=Math.max(v.pitch,other.pitch)*.65
        })
    }
    function claimTasks(g) {
        var states=[]
        for (var i=0;i<g.items.length;++i) {
            var state=g.items[i].taskState
            if (state && states.indexOf(state)<0) states.push(state)
        }
        if (states.some(function(state){return state.panelWaveOwner && state.panelWaveOwner!==wave})) return false
        claimedStates=states
        for (var j=0;j<states.length;++j) states[j].panelWaveOwner=wave
        return true
    }
    function releaseTasks() {
        var states=claimedStates
        claimedStates=[]
        for (var i=0;i<states.length;++i) {
            if (states[i] && states[i].panelWaveOwner===wave) states[i].panelWaveOwner=null
        }
    }
    function hasTask(art) {
        return replicas.some(function(s){return s && s.taskCopy && s.nativeItem===art})
    }
    function noteTaskPress(art,down) {
        if (!hasTask(art) || !showing) return
        clickHoldUntil=Date.now()+(down?1500:450)
    }
    function noteTaskActivation(art) {
        if (!hasTask(art) || !showing) return false
        clickHoldUntil=Date.now()+1200
        return true
    }
    function weight(d) {
        d=Math.abs(d)
        return d>=3 ? 0 : (1+Math.cos(Math.PI*d/3))/2
    }
    function positions(items, waveFocusX, amount, left, right) {
        // Solve magnification and neighbour spacing without changing native geometry.
        // Uniform scaling and exact idle geometry, including wide clocks/widgets.
        var n=items.length, scales=[], centers=[], half=[]
        amount=Math.max(0,Math.min(1,amount))
        for (var pass=0;pass<14;++pass) {
            scales=[]; centers=[]; half=[]
            for (var i=0;i<n;++i) {
                var a=items[i]
                var distance=Math.max(0,Math.abs(a.cx-waveFocusX)-Math.max(0,(a.w-a.pitch)/2))
                var sc=1+.7*amount*weight(distance/a.pitch)
                scales.push(sc); half.push(a.w*(a.extra || 1)*sc/2)
                if (!i) centers.push(a.cx)
                else {
                    var b=items[i-1], natural=a.cx-b.cx
                    var needed=natural+Math.max(0,half[i]+half[i-1]+2-Math.max(natural,(a.w*(a.extra || 1)+b.w*(b.extra || 1))/2+2))
                    centers.push(centers[i-1]+needed)
                }
            }
            if (!n || centers[n-1]+half[n-1]-centers[0]+half[0]<=right-left+.001) break
            amount=pass>=11 ? 0 : amount*.75
        }
        if (!n || amount<=0) return items.map(function(a) {return {scale:1,cx:a.cx}})
        var k=0
        while (k+1<n && items[k+1].cx<waveFocusX) ++k
        var j=Math.min(n-1,k+1), f=j===k?0:Math.max(0,Math.min(1,(waveFocusX-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift=(items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift=Math.max(left+half[0]-centers[0],Math.min(right-half[n-1]-centers[n-1],shift))
        return items.map(function(a,i) {return {scale:scales[i],cx:centers[i]+shift}})
    }
    function surfaceBounds(g, screen) {
        // The native task wave already uses screen bounds, not the task slot.
        // Reserve a bounded visual margin outside this group too. In a dense
        // panel the visual replicas may extend toward an adjacent group; their
        // input stays transparent and the native geometry is never moved.
        var first=g.items[0], last=g.items[g.items.length-1]
        var maxPitch=Math.max.apply(null,g.items.map(function(a){return a.pitch}))
        var margin=Math.max(8,maxPitch*3.2)
        return {left:Math.max(screen.x,Math.floor(first.x-margin)),
                right:Math.min(screen.x+screen.width,Math.ceil(last.x+last.w+margin))}
    }
    function stop(reason) {
        // Restore the native sources first, even when the compositor rejects the overlay.
        generation++
        var old=replicas || []
        for (var i=0;i<old.length;++i) {
            var slot=old[i]
            if (!slot) continue
            if (slot.hider) { slot.hider.sourceItem=null; slot.hider.destroy(); slot.hider=null }
            if (slot.taskCopy && slot.nativeItem) slot.nativeItem.panelWavePresented=false
            slot.visible=false; slot.destroy()
        }
        replicas=[]; showing=false; presented=false; firstFrameSeen=false; group=null; strength=0; lastTick=0; lastHover=0
        startedAt=0; clickHoldUntil=0; modelGapAt=0
        releaseTasks()
        if (reason) {
            blockedUntilExit=true
            console.warn("PARS_MOTION_PANEL_WAVE_FALLBACK", reason)
        }
    }
    onSafeChanged: {
        report("STATE",safe?"enabled":inactiveReason)
        if (!safe && group) stop("")
        if (safe) blockedUntilExit=false
    }
    onWidgetHoverActiveChanged: if (widgetHoverActive && safe) report("POINTER","native applet observer active")
    onAboveChanged: if (group) stop("")
    function start(g, screen, x, now) {
        group=g; waveFocusX=x; strength=0; lastTick=now; lastHover=now; nextGrab=0; startedAt=now
        if (!claimTasks(g)) {stop("another panel owns task artwork");return}
        var top=Infinity,bottom=-Infinity
        for (var i=0;i<g.items.length;++i) {
            var a=g.items[i]
            var pad=a.h*(a.extra || 1)*.7+18
            top=Math.min(top,a.y-(above?pad:8))
            bottom=Math.max(bottom,a.y+a.h+(above?8:pad))
        }
        var bounds=surfaceBounds(g,screen), left=bounds.left, right=bounds.right
        top=Math.max(screen.y,Math.floor(top)); bottom=Math.min(screen.y+screen.height,Math.ceil(bottom))
        if (right-left<2 || bottom-top<2) { stop("invalid surface bounds"); return }
        extent=Qt.rect(left,top,right-left,bottom-top)
        if (!surface) surface=surfaceComponent.createObject(wave)
        report("HIT",g.items.map(function(a){return a.plugin || "widget"}).join(",")+" count="+g.items.length)
        if (!surface || !(surface.flags & Qt.WindowTransparentForInput)) { stop("input-transparent surface unavailable"); return }
        surface.x=left; surface.y=top
        var made=[]
        for (var j=0;j<g.items.length;++j) {
            var v=g.items[j]
            var copy=replicaComponent.createObject(surface.host,{nativeItem:v.item, plugin:v.plugin || "widget", x:v.x-left, nativeX:v.x-left, y:v.y-top, width:v.w, height:v.h})
            if (!copy) { replicas=made; stop("replica creation failed"); return }
            made.push(copy)
            replicas=made.slice() // ensure exception cleanup owns every created replica
            if (v.taskState) {
                copy.taskCopy=v.taskState.makePanelCopy(copy,v.item)
                if (!copy.taskCopy) {replicas=made;stop("live task replica unavailable");return}
            }
        }
        replicas=made
    }
    function capture(slot, now) {
        if (!slot || slot.taskCopy || !slot.nativeItem || slot.pending) return
        var token=generation, targetItem=slot.nativeItem
        slot.pending=true; slot.requestedAt=now
        // Small in-memory item image only. No desktop/window grabs, files, clipboard data or input injection.
        var tw=Math.max(2,Math.min(1024,Math.ceil(targetItem.width*1.7))), th=Math.max(2,Math.min(256,Math.ceil(targetItem.height*1.7)))
        var ok=targetItem.grabToImage(function(result) {
            if (token!==generation || !slot || slot.nativeItem!==targetItem) return
            slot.pending=false
            if (!result || !result.url || !String(result.url)) { markCaptureFailure(slot,"item capture failed"); return }
            slot.result=result; slot.imageUrl=result.url; slot.capturedAt=Date.now()
        },Qt.size(tw,th))
        if (!ok) { slot.pending=false; markCaptureFailure(slot,"native widget cannot be captured") }
    }
    function finishPresentation() {
        if (!safe || !showing || presented || !surface || !surface.visible) return
        if (Math.abs(surface.x-extent.x)>2 || Math.abs(surface.y-extent.y)>2) return
        if (!replicas.length || !replicas.every(function(s){return s && s.ready && s.nativeItem})) return
        // This runs only after the first overlay frame. ShaderEffectSource is created
        // in the *native* window, with no output; hideSource leaves input intact.
        for (var i=0;i<replicas.length;++i) {
            var s=replicas[i]
            if (s.taskCopy) s.nativeItem.panelWavePresented=true
            else {
                s.hider=hiderComponent.createObject(wave,{sourceItem:s.nativeItem})
                if (!s.hider) { markCaptureFailure(s,"native hide guard unavailable"); return }
            }
        }
        presented=true
        console.warn("PARS_MOTION_PANEL_WAVE_PRESENTED",replicas.length,"tasks="+replicas.filter(function(s){return !!s.taskCopy}).length,"tray="+replicas.filter(function(s){return s.plugin.indexOf("systemtray[")===0}).length)
    }
    function tick() {
        if (!safe) { stop(""); return }
        var now=Date.now(), screen=screenRect
        if (!screen || screen.width<2 || screen.height<2) {
            report("BLOCKED","invalid screen geometry"); if (group) stop(""); return
        }
        var p=pointerPosition()
        if (!p && !group) { trayFocus=""; blockedUntilExit=false; return }
        var all=groups(screen), hit=p?hitGroup(all,p.x,p.y):null
        var focusedTray=hit && hit.items.find(function(v) {
            var r=v.hit || v
            return v.trayEntry && p.x>=r.x && p.x<=r.x+r.w && p.y>=r.y-2 && p.y<=r.y+r.h+2
        })
        var nextTrayFocus=focusedTray ? focusedTray.plugin : ""
        if (trayFocus!==nextTrayFocus) {
            trayFocus=nextTrayFocus
            if (trayFocus) report("TRAY_FOCUS",trayFocus)
        }
        if (blockedUntilExit) { if (!hit) blockedUntilExit=false; return }
        if (hit && group && !sameGroup(hit,group) && now>=clickHoldUntil) {
            report("RESET","group changed"); stop("")
        }
        if (!group) {
            if (!hit) {
                if (p && widgetHoverActive && !all.length) report("BLOCKED","no eligible visible widgets")
                return
            }
            start(hit,screen,p.x,now)
            if (!group) return
        }
        var updated=all.find(function(g){return sameGroup(g,group)})
        if (!updated) {
            // A task-model replacement can remove a delegate for a few frames.
            // Preserve the previous frame for a bounded gap during a native click.
            if (presented && now<clickHoldUntil) {
                if (!modelGapAt) modelGapAt=now
                if (now-modelGapAt<180) return
            }
            report("RESET","native group membership changed"); stop(""); return
        }
        modelGapAt=0
        if (Math.abs(updated.left-group.left)>12 || Math.abs(updated.right-group.right)>12) {
            report("RESET","group boundaries changed");stop("");return
        }
        group=updated
        if (hit && sameGroup(hit,group)) lastHover=now
        var active=(hit && sameGroup(hit,group)) || (presented && (now-lastHover<110 || now<clickHoldUntil))
        if (!active && !showing && now-lastHover>350) { stop(""); return }
        // If native geometry changes substantially (panel slide, widget resize), restore first.
        for (var i=0;i<replicas.length;++i) {
            var s=replicas[i], a=group.items[i]
            if (!s || !a.item || a.x<extent.x-2 || a.x+a.w>extent.x+extent.width+2
                    || a.y<extent.y-2 || a.y+a.h>extent.y+extent.height+2) {
                report("RESET","native geometry outside surface"); stop(""); return
            }
            if (s.taskCopy && a.taskState) {
                if (s.nativeItem!==a.item) {
                    if (s.nativeItem) s.nativeItem.panelWavePresented=false
                    s.nativeItem=a.item
                    if (presented) a.item.panelWavePresented=true
                }
                a.taskState.syncPanelCopy(s.taskCopy,a.item)
            }
            if (!s.nativeItem) {report("RESET","native item disappeared");stop("");return}
            // Small native width jitter (e.g. clock/tray layout) does not
            // repeatedly destroy the whole prepared surface.
            s.width=a.w; s.height=a.h; s.nativeX=a.x-extent.x
            if ((s.pending && now-s.requestedAt>700) || s.failed) { markCaptureFailure(s,"widget image unavailable"); return }
        }
        var pending=replicas.filter(function(s){return s.pending}).length
        if (!showing) {
            // Bound concurrent GPU readbacks during initial preparation.
            for (var j=0;j<replicas.length && pending<3;++j) {
                var r=replicas[j]
                if (!r.taskCopy && !r.pending && !r.result) {capture(r,now);pending++;if (!group)return}
            }
            if (replicas.every(function(s){return s.ready})) {
                shownAt=now; firstFrameSeen=false
                surface.x=extent.x; surface.y=extent.y
                report("PREPARED","copies="+replicas.length)
                showing=true
            }
            else if (now-startedAt>1800) {
                var missing=replicas.find(function(s){return !s.ready})
                if (missing && !missing.taskCopy) markCaptureFailure(missing,"initial capture timed out")
                else stop("live task artwork did not become ready")
            }
            return
        }
        if (!presented) {
            if (firstFrameSeen) finishPresentation()
            if (!presented && now-shownAt>750) stop("overflow surface not presented; requested "+extent.x+","+extent.y+" actual "+surface.x+","+surface.y)
            return
        }
        if (!surface.visible || Math.abs(surface.x-extent.x)>2 || Math.abs(surface.y-extent.y)>2) {stop("overflow surface moved or hidden");return}
        var dt=Math.min(50,Math.max(1,now-lastTick)); lastTick=now
        var easing=1-Math.exp(-dt/Math.max(12,prefs.duration(140)/3.3))
        if (active && hit && sameGroup(hit,group)) waveFocusX+=(p.x-waveFocusX)*easing
        strength+=((active?1:0)-strength)*easing
        if (!active && strength<.012) {stop("");return}
        var placements=positions(group.items,waveFocusX,strength,Math.max(extent.x,group.left),Math.min(extent.x+extent.width,group.right))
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
                var priority=(now-q.capturedAt)*(Math.abs(item.cx-waveFocusX)<item.pitch/2?3:1)
                if (!q.taskCopy && !q.pending && priority>age) {best=q;age=priority}
            }
            if (best && age>100) { nextGrab=now+35;capture(best,now) }
        }
    }
    Timer {
        interval: (pointer.hovered || wave.widgetHoverActive || !!wave.group || wave.trayObservers.some(function(o){return o.handler && o.handler.hovered})) ? 16 : 100
        repeat:true
        running: wave.safe
        onTriggered: { try { wave.tick() } catch (e) { wave.stop(String(e)) } }
    }
    Timer {
        interval: 200; repeat: true; running: wave.safe; triggeredOnStart: true
        onTriggered: { try { wave.syncTrayObservers() } catch(e) { wave.report("TRAY_OBSERVER_FALLBACK","observer sync failed") } }
    }
    Component {
        id: trayHoverComponent
        HoverHandler {
            target: null
            enabled: wave.safe
            blocking: false
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        }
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
            property real nativeX: 0
            property string plugin: "widget"
            property var hider: null
            property Item taskCopy: null
            property var result: null
            property url imageUrl: ""
            property bool pending:false
            property double requestedAt:0
            property double capturedAt:0
            readonly property bool ready: taskCopy ? taskCopy.artworkReady : picture.status===Image.Ready
            readonly property bool failed: !taskCopy && picture.status===Image.Error
            transformOrigin: wave.above?Item.Bottom:Item.Top
            Image {
                id: picture
                anchors.fill: parent
                visible: !copy.taskCopy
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
            onFrameSwapped: if (visible) { try { wave.firstFrameSeen=true; wave.finishPresentation() } catch(e) { wave.stop(String(e)) } }
        }
    }
    Component.onCompleted: {
        console.warn("PARS_MOTION_PANEL_WAVE_READY v6")
        report("STATE",safe?"enabled":inactiveReason)
    }
    Component.onDestruction: {
        if (group) stop("")
        for (var i=0;i<trayObservers.length;++i) if (trayObservers[i].handler) trayObservers[i].handler.destroy()
    }
}
