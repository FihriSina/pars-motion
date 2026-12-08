// SPDX-License-Identifier: GPL-3.0-or-later
// One panel-wide coordinator: live task artwork, live tray transforms and captured widgets.
// The standalone task controller remains the fallback when a group cannot be presented.
import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore

Item {
    id: wave
    z: 1000
    required property Item panelRoot
    required property Item panelLayout
    required property QtObject panelContainment
    required property rect screenRect
    readonly property string inactiveReason: !panelRoot || !panelContainment || !panelLayout ? "panel unavailable"
        : !panelRoot.visible ? "panel hidden" : !panelRoot.isHorizontal ? "vertical panel"
        : panelContainment.userConfiguring || (panelContainment.corona && panelContainment.corona.editMode) ? "panel edit mode"
        : panelRoot.dragAndDropping || panelRoot.appletRequestsInhibitDnD ? "dragging"
        : !prefs.featureEnabled("hover") ? "effect disabled"
        : prefs.duration(170) <= 0 ? "reduced motion"
        : GraphicsInfo.api === GraphicsInfo.Software ? "software renderer"
        : ""
    readonly property bool safe: inactiveReason === ""
    readonly property bool launcherEnabled: prefs.featureEnabled("launcher")
    readonly property bool launcherSafe: launcherEnabled && !!panelRoot && !!panelLayout && !!panelContainment
        && panelRoot.visible && panelRoot.isHorizontal && !panelContainment.userConfiguring
        && !(panelContainment.corona && panelContainment.corona.editMode)
        && !panelRoot.dragAndDropping && !panelRoot.appletRequestsInhibitDnD
        && GraphicsInfo.api !== GraphicsInfo.Software
    onLauncherSafeChanged: if (!launcherSafe) resetLauncher()
    readonly property bool above: !panelContainment || panelContainment.location !== PlasmaCore.Types.TopEdge
    // Size for the actual 1.7x maximum zoom, rather than a second
    // oversampling pass. Slow hardware uses native DPR without extra zoom samples.
    readonly property real captureScale: Math.max(1, Math.min(3, Screen.devicePixelRatio * 1.7))
    property bool slowFrames: false
    property int lateFrames: 0
    property int healthyFrames: 0
    property double lastFrameAt: 0
    property double retryAfter: 0
    property bool captureInFlight: false
    property double captureDeadline: 0
    property int captureSerial: 0
    property int orphanedReadbacks: 0
    property bool wakePending: false
    property bool ticking: false
    property bool frameDemand: false
    property double launcherMotionUntil: 0
    property double lastRunAt: 0
    property double lastWakeAt: 0
    property double lastTrayObserverSync: 0
    property double lastTrayObserverDeepSync: 0
    property var cachedGroups: []
    property double groupScanAt: 0
    property var cachedTrayItems: []
    property double trayScanAt: 0
    property double lastCopySync: 0
    property double lastLauncherScan: 0
    property double lastLauncherGeometry: 0
    property bool trayPlacementPending: false
    property double lastLayoutAt: 0
    property real lastLayoutFocus: -1
    property real lastLayoutStrength: -1
    // Reuse the solver's arrays and result records across render frames.
    // This workspace is private to the single panel coordinator and is only
    // mutated synchronously by positions()/applyPlacements().
    property var placementWorkspace: ({result:[],scales:[],centers:[],half:[],weights:[],widths:[],gaps:[],minimums:[]})
    property var recentStarts: []
    readonly property int frameInterval: 16
    // Each native container also has its own passive observer. Reading its
    // handler directly avoids depending solely on an ancestor's hover state.
    readonly property bool widgetHoverActive: !!panelLayout && panelLayout.children.some(function(c) {
        if (!c || c.isAppletContainer !== true) return false
        if (c.parsMotionHover && c.parsMotionHover.hovered) return true
        var state=c.applet ? c.applet.parsMotionState : null
        if (!state) return false
        // Prefer a cheap boolean hover signal. Geometry conversion and task-list
        // filtering stay in pointerPosition(), only when an actual point is needed.
        if (typeof state.panelPointerActive === "boolean") return state.panelPointerActive
        return typeof state.panelPointerPosition === "function" && !!state.panelPointerPosition()
    })
    property var trayObservers: []
    // Preserve 16 ms motion and native hover signals; idle checks are only
    // recovery paths for nested/third-party applets with no useful signal.
    readonly property bool inputActive: pointer.hovered || widgetHoverActive
        || trayObservers.some(function(o){return o.handler && o.handler.hovered})
    readonly property bool waveBusy: inputActive || !!group || trayLocalAmount>.012
    // Render-clock motion only when a change is in progress. A stationary
    // hover keeps its topology and capture recovery poll without forcing frames.
    function wavePollDelay(busy) { return busy ? 64 : 500 }
    function motionNeedsFrame(now, moved) {
        if (!safe || blockedUntilExit || now<retryAfter) return false
        if (lastWakeAt && now>=lastWakeAt && now-lastWakeAt<140) return true
        if (group && (!presented || strength<.999 || moved)) return true
        return trayLocalAmount>.012 && (trayLocalAmount<.999 || moved)
    }
    readonly property bool launcherMotionHot: launcherArt.transitioning
    function launcherWorkDeferred(now) {
        return launcherMotionHot || now<launcherMotionUntil
    }
    onInputActiveChanged: if (safe) wake()
    function launcherPollDelay(busy, opened, progress, available) {
        if (!available) return 1000
        if (busy || (progress>.001 && progress<.999)) return 50
        return opened ? 150 : 250
    }
    // Topology is checked frequently, but the recursive MouseArea walk is
    // deliberately less frequent unless the visible delegate list changes.
    function observerPollDelay(busy) { return busy ? 750 : 2500 }
    // Keep the render clock at native refresh cadence while reducing expensive
    // full-panel geometry discovery during pointer motion. Click/model recovery
    // remains fast; stable geometry is already scanned less often.
    function geometryScanInterval(now, steady, slow) {
        if (now<clickHoldUntil) return 32
        if (slow) return steady ? 400 : 160
        return steady ? 256 : 128
    }
    property Item launcherTargetApplet: null
    property Item launcherCompactItem: null
    property bool launcherWaveCaptureReported: false
    property string trayFocus: ""
    property var trayEventPoint: null
    property Item trayEventDelegate: null
    property Item trayEventSource: null
    property double trayEventAt: 0
    property real trayLocalAmount: 0
    property real trayLocalX: 0
    property real trayLocalY: 0
    property double trayLocalTime: 0
    property bool trayLiveReported: false
    property var claimedStates: []
    property double startedAt: 0
    property double clickHoldUntil: 0
    property double modelGapAt: 0
    // Per-code throttling prevents interleaved pointer/focus events from
    // defeating duplicate suppression and flooding the user journal.
    property var reportThrottle: ({})
    // Low-overhead active-wave profiling. Aggregated counters are emitted only
    // every 10 seconds; no per-frame journal writes or extra timers are used.
    property var perfStats: ({windowAt:0,ticks:0,tickMs:0,pointerSamples:0,pointerMs:0,
        groupScans:0,groupMs:0,placements:0,placementMs:0,placementSolveMs:0,placementApplyMs:0,
        placementWrites:0,placementXWrites:0,placementYWrites:0,placementScaleWrites:0,
        placementSubpixelSkips:0,placementItems:0,trayTransformWrites:0,
        taskSyncCalls:0,taskSyncMs:0,taskSyncWrites:0})
    property var replicas: []
    property var group: null
    property var surface: null
    property rect extent: Qt.rect(0,0,1,1)
    property bool showing: false
    property bool presented: false
    property bool firstFrameSeen: false
    property bool presentationDirty: true
    property bool blockedUntilExit: false
    property int generation: 0
    property real strength: 0
    // QQuickItem.focus is FINAL; this is a horizontal coordinate, not keyboard focus.
    property real waveFocusX: 0
    property double lastTick: 0
    property double shownAt: 0
    property double nextGrab: 0
    property double lastHover: 0
    ParsMotionPrefs { id: prefs; readWaveStyle: true; readLauncherStyle: true; deferAppearanceRead: wave.launcherMotionHot || (wave.frameDemand && !!wave.group && wave.strength<.999) }
    HoverHandler {
        id: pointer
        parent: wave.panelLayout || wave
        target: null
        enabled: wave.safe
        blocking: false
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onHoveredChanged: wave.wake()
        onPointChanged: if (hovered) wave.wake()
    }
    // Schedule immediately on the first native hover, including panel reveal.
    // Coalesce multiple input sources in the same event loop.
    function wake() {
        if (!safe) return
        if (!frameDemand) {
            // Resume from rest, not from the deliberately slower idle poll.
            var resumedAt=Date.now()
            lastFrameAt=0
            if (group) lastTick=resumedAt
            if (trayLocalAmount>.012) trayLocalTime=resumedAt
        }
        frameDemand=true
        // FrameAnimation already consumes the newest native pointer state on
        // the next render tick. Avoid allocating a Qt.callLater callback for
        // every MouseArea/HoverHandler event while the render clock is active.
        if (frameClock.running) return
        if (wakePending) return
        wakePending=true
        Qt.callLater(function() {
            wakePending=false
            if (!safe) return
            try {
                var now=Date.now(), gap=now-lastWakeAt
                // Native MouseArea signals may fire much faster than a frame.
                // Coalesce their expensive discovery with the next timer tick.
                if (lastWakeAt && gap>=0 && gap<16) return
                lastWakeAt=now
                if (!group && !launcherWorkDeferred(now)) {
                    if (launcherSafe) syncLauncher(false)
                    if (!pointerPosition()) refreshTrayObservers(false)
                }
                // One owner for active motion: never advance a second time
                // from the native pointer event in the same rendered frame.
                if (!frameClock.running) runTick(false)
            } catch(e) { stop(String(e)) }
        })
    }
    function runTick(fromFrame) {
        var now=Date.now(), gap=now-lastRunAt
        // The old 8 ms gate dropped every other frame on 144/165 Hz displays.
        // Only coalesce non-frame callbacks; FrameAnimation is the sole driver
        // while active. Keep the reentrancy guard for callbacks from Qt.
        if (ticking || (!fromFrame && lastRunAt && gap>=0 && gap<8)) return
        lastRunAt=now
        ticking=true
        var profiling=typeof waveBusy!=="undefined" && waveBusy, tickStarted=Date.now()
        var oldFocus=waveFocusX, oldTrayX=trayLocalX, oldTrayY=trayLocalY
        try {
            tick(!!fromFrame)
            if (profiling) {
                perfStats.ticks++
                perfStats.tickMs+=Math.max(0,Date.now()-tickStarted)
            }
            if (typeof flushPerformanceStats === "function" && typeof perfStats !== "undefined") flushPerformanceStats(Date.now())
            var moved=Math.abs(waveFocusX-oldFocus)>.025 || Math.abs(trayLocalX-oldTrayX)>.025 || Math.abs(trayLocalY-oldTrayY)>.025
            frameDemand=motionNeedsFrame(now,moved)
            if (!frameDemand) lastFrameAt=0
        } catch(e) { stop(String(e)); frameDemand=false }
        finally { ticking=false }
    }
    function report(code, detail) {
        // Only structural diagnostics; never log applet content or clipboard data.
        // Pointer/focus are high-frequency state signals, not errors. Throttle
        // each code independently so interleaved events cannot bypass the gate.
        var now=Date.now()
        var interval=code==="TRAY_FOCUS" ? 3000 : code==="POINTER" ? 10000 : 2000
        var previous=reportThrottle[code]
        if (typeof previous==="number" && now>=previous && now-previous<interval) return
        reportThrottle[code]=now
        console.info("PARS_MOTION_PANEL_WAVE_"+code, detail)
    }
    function diagnosticError(error) {
        // Preserve the QML exception and a short stack for target-only failures.
        // Bound the log payload; never inspect applet text or user content.
        try {
            var detail=error && error.stack ? String(error.stack).split("\n").slice(0,4).join(" <- ") : String(error)
            return detail.length>800 ? detail.slice(0,800) : detail
        } catch(ignored) { return "QML exception details unavailable" }
    }
    function flushPerformanceStats(now) {
        var stats=perfStats
        if (!stats.windowAt) {stats.windowAt=now;return}
        var elapsed=now-stats.windowAt
        if (elapsed<10000) return
        if (stats.ticks>0) {
            report("PERF", "window_ms="+elapsed
                +" ticks="+stats.ticks+" tick_ms="+stats.tickMs
                +" pointer_n="+stats.pointerSamples+" pointer_ms="+stats.pointerMs
                +" group_scans="+stats.groupScans+" group_ms="+stats.groupMs
                +" placements="+stats.placements+" placement_ms="+stats.placementMs
                +" placement_solve_ms="+stats.placementSolveMs+" placement_apply_ms="+stats.placementApplyMs
                +" placement_writes="+stats.placementWrites
                +" placement_x_writes="+stats.placementXWrites+" placement_y_writes="+stats.placementYWrites
                +" placement_scale_writes="+stats.placementScaleWrites+" placement_subpixel_skips="+stats.placementSubpixelSkips
                +" placement_items="+stats.placementItems+" tray_transform_writes="+stats.trayTransformWrites
                +" task_syncs="+stats.taskSyncCalls+" task_sync_ms="+stats.taskSyncMs
                +" task_sync_writes="+stats.taskSyncWrites)
        }
        stats.windowAt=now;stats.ticks=0;stats.tickMs=0
        stats.pointerSamples=0;stats.pointerMs=0;stats.groupScans=0;stats.groupMs=0
        stats.placements=0;stats.placementMs=0;stats.placementSolveMs=0;stats.placementApplyMs=0
        stats.placementWrites=0;stats.placementXWrites=0;stats.placementYWrites=0;stats.placementScaleWrites=0
        stats.placementSubpixelSkips=0;stats.placementItems=0;stats.trayTransformWrites=0
        stats.taskSyncCalls=0;stats.taskSyncMs=0;stats.taskSyncWrites=0
    }
    function trayTargets() {
        var out=[], children=panelLayout ? panelLayout.children : []
        for (var i=0;i<children.length;++i) {
            var c=children[i], app=c && c.applet
            if (!c || !c.visible || !app || !app.plasmoid || String(app.plasmoid.pluginName)!=="org.kde.plasma.systemtray") continue
            var tray=app.internalSystray, grid=tray ? tray.visibleLayout : null
            if (!grid || !grid.visible) continue
            for (var j=0;j<grid.count;++j) {
                var cell=grid.itemAtIndex(j), delegateItem=cell ? (cell.item || cell) : null
                if (cell && cell.visible && delegateItem && delegateItem.visible) out.push(delegateItem)
            }
            var siblings=grid.parent ? grid.parent.children : []
            for (var k=0;k<siblings.length;++k) {
                var arrow=siblings[k]
                if (arrow!==grid && arrow.visible && typeof arrow.iconSize==="number") out.push(arrow)
            }
        }
        return out
    }
    function trayNativeMouseAreas(item, depth, out) {
        if (!item || depth<0 || !item.visible) return
        if (typeof item.mouseX === "number" && typeof item.mouseY === "number"
                && typeof item.containsMouse === "boolean" && item.hoverEnabled === true) out.push(item)
        var children=item.children || []
        for (var i=0;i<children.length;++i) trayNativeMouseAreas(children[i],depth-1,out)
    }
    function noteTrayEvent(delegateItem, mouseSource, mouse) {
        if (!safe || !delegateItem || !delegateItem.visible || !mouseSource || !mouseSource.containsMouse) return
        var x=mouse && isFinite(mouse.x) ? mouse.x : mouseSource.mouseX
        var y=mouse && isFinite(mouse.y) ? mouse.y : mouseSource.mouseY
        var p=mouseSource.mapToGlobal(x,y), r=nativeRect(delegateItem)
        if (!r || !pointInRect(p,r)) return
        trayEventPoint=p; trayEventDelegate=delegateItem; trayEventSource=mouseSource; trayEventAt=Date.now(); wake()
    }
    function forgetTrayEvent(mouseSource) {
        if (trayEventSource===mouseSource) {
            trayEventPoint=null; trayEventDelegate=null; trayEventSource=null; trayEventAt=0
            wake()
        }
    }
    function trayObserverNeedsScan(targets, observers, force, now, lastDeepSync) {
        if (force || !lastDeepSync || now<lastDeepSync || now-lastDeepSync>=3000) return true
        if (!targets || !observers || targets.length!==observers.length) return true
        for (var i=0;i<targets.length;++i) if (targets[i]!==observers[i].item) return true
        return false
    }
    function refreshTrayObservers(force) {
        if (!safe) return
        var now=Date.now(), gap=now-lastTrayObserverSync
        // Coalesce pointer bursts. Delegate-list changes still trigger an
        // immediate topology update; nested MouseArea walks are separately throttled.
        if (!force && lastTrayObserverSync && gap>=0 && gap<120) return
        lastTrayObserverSync=now
        syncTrayObservers(!!force)
    }
    function destroyQmlObject(object) {
        // QML parent ownership may have destroyed a dynamic child already.
        // Treat that lifecycle race as a completed cleanup, not a failed sync.
        try {
            if (!object) return false
            object.destroy()
            return true
        } catch(e) { return false }
    }
    function releaseTrayObserver(observer) {
        if (!observer) return
        destroyQmlObject(observer.handler)
        observer.handler=null
        var bridges=observer.bridges || []
        for (var i=0;i<bridges.length;++i) destroyQmlObject(bridges[i])
        observer.bridges=[]
        observer.areas=[]
        destroyQmlObject(observer.effect)
        observer.effect=null
    }
    function syncTrayObservers(force) {
        var targets=trayTargets(), next=[], now=Date.now()
        if (!trayObserverNeedsScan(targets,trayObservers,!!force,now,lastTrayObserverDeepSync)) return
        for (var i=0;i<targets.length;++i) {
            var item=targets[i], existing=trayObservers.find(function(o){return o.item===item})
            if (!existing) {
                var handler=null
                try { handler=trayHoverComponent.createObject(item) } catch(e) { report("TRAY_OBSERVER_FALLBACK","native mouse tracking: "+diagnosticError(e)) }
                existing={item:item,handler:handler,bridges:[],effect:null,areas:[]}
            }
            // The real Plasma delegate's MouseArea has its own signal path,
            // independent of any ancestor HoverHandler or the overflow window.
            var areas=[]; trayNativeMouseAreas(item,5,areas)
            var bridges=[]
            for (var a=0;a<areas.length;++a) {
                var area=areas[a], bridge=existing.bridges.find(function(b){return b && b.mouseSource===area})
                if (!bridge) try { bridge=trayMouseBridgeComponent.createObject(wave,{delegateItem:item,mouseSource:area}) } catch(e) { report("TRAY_OBSERVER_FALLBACK","mouse signal bridge unavailable: "+diagnosticError(e)) }
                if (bridge) bridges.push(bridge)
            }
            for (var b=0;b<existing.bridges.length;++b) {
                var previous=existing.bridges[b]
                if (previous && bridges.indexOf(previous)<0) destroyQmlObject(previous)
            }
            existing.bridges=bridges; existing.areas=areas
            next.push(existing)
        }
        for (var j=0;j<trayObservers.length;++j) {
            var old=trayObservers[j]
            if (next.indexOf(old)>=0) continue
            // A removed delegate may already have destroyed its child handler.
            // Cleanup is isolated so one stale QObject cannot abort the full sync.
            releaseTrayObserver(old)
            if (trayEventDelegate===old.item) forgetTrayEvent(trayEventSource)
        }
        // Do not invalidate hover bindings for the same observer list.
        if (next.length!==trayObservers.length || next.some(function(o,i){return o!==trayObservers[i]})) {
            trayObservers=next
            // A changed native delegate topology invalidates both geometry
            // caches so the next render tick discovers the new layout at once.
            trayScanAt=0; cachedTrayItems=[]
            groupScanAt=0; cachedGroups=[]
        }
        // Commit the deep-scan timestamp only after a complete successful pass.
        lastTrayObserverDeepSync=now
    }
    function pointInRect(p,r) {
        return !!p && !!r && isFinite(p.x) && isFinite(p.y)
            && p.x>=r.x-1 && p.x<=r.x+r.w+1 && p.y>=r.y-2 && p.y<=r.y+r.h+2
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
        // Use the most recent native delegate event first, but only while its
        // MouseArea still contains the pointer and it lies in the native cell.
        if (trayEventPoint && trayEventSource && trayEventSource.containsMouse
                && Date.now()-trayEventAt<350 && pointInRect(trayEventPoint,nativeRect(trayEventDelegate))) return trayEventPoint
        // Prefer actual native MouseArea coordinates over passive ancestor data.
        for (var i=0;i<trayObservers.length;++i) {
            var o=trayObservers[i], item=o.item
            if (!item || !item.visible) continue
            var areas=o.areas || []
            for (var a=0;a<areas.length;++a) {
                var area=areas[a]
                if (!area || !area.containsMouse) continue
                var p=nativeMousePosition(area,0)
                if (pointInRect(p,nativeRect(item))) return p
            }
        }
        for (var j=0;j<trayObservers.length;++j) {
            var ob=trayObservers[j], cell=ob.item, h=ob.handler
            if (!cell || !cell.visible) continue
            if (h && h.hovered) {
                var pt=h.point.position
                if (isFinite(pt.x) && isFinite(pt.y) && pt.x>=0 && pt.x<=cell.width && pt.y>=0 && pt.y<=cell.height)
                    return cell.mapToGlobal(pt.x,pt.y)
            }
            if (cell.containsMouse===true) return cell.mapToGlobal(cell.width/2,cell.height/2)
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
            if (state && typeof state.panelPointerPosition === "function"
                    && (typeof state.panelPointerActive !== "boolean" || state.panelPointerActive)) {
                var pos2=state.panelPointerPosition()
                if (pos2) return pos2
            }
        }
        return null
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
        // Read the actual visible GridView. The delegate stays fixed while its
        // iconContainer receives a separate live transform. Geometry comes
        // from the *untransformed cell*, never from its moving artwork.
        var tray=applet.internalSystray
        var grid=tray ? tray.visibleLayout : null
        if (!grid || !grid.visible) return null
        var out=[]
        for (var i=0;i<grid.count;++i) {
            var cell=grid.itemAtIndex(i), delegateItem=cell ? (cell.item || cell) : null
            if (!cell || !cell.visible || !delegateItem || !delegateItem.visible) continue
            var cellRect=nativeRect(delegateItem), artwork=delegateItem.iconContainer
            if (!cellRect || !artwork || !artwork.visible || artwork.width<2 || artwork.height<2) continue
            var size=typeof grid.itemSize==="number" && grid.itemSize>1 ? grid.itemSize : Math.min(artwork.width,artwork.height)
            size=Math.max(2,Math.min(size,cellRect.w,cellRect.h))
            // Use the input-transparent overflow surface for single-row
            // icons, even when the cell leaves too little vertical headroom.
            var overflow=!!tray.oneRowOrColumn
            out.push({item:artwork, x:cellRect.cx-size/2, y:cellRect.y+(cellRect.h-size)/2,
                w:size,h:size,cx:cellRect.cx,pitch:Math.max(1,cellRect.w),extra:1,hit:cellRect,
                plugin:"systemtray["+i+"]",trayEntry:true,nativeTray:!overflow,trayDelegate:delegateItem})
        }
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
    function allLiveTrayItems() {
        var result=[], children=panelLayout ? panelLayout.children : []
        for (var i=0;i<children.length;++i) {
            var c=children[i], app=c && c.applet
            if (!c || !c.visible || !app || !app.plasmoid || String(app.plasmoid.pluginName)!=="org.kde.plasma.systemtray") continue
            var items=trayItems(app) || []
            result=result.concat(items.filter(function(v){return v.trayEntry}))
        }
        return result
    }
    function liveTrayGeometry(now, force) {
        if (force || !trayScanAt || now-trayScanAt>=120) {
            cachedTrayItems=allLiveTrayItems(); trayScanAt=now
        }
        return cachedTrayItems
    }
    function resetTrayTransforms() {
        for (var i=0;i<trayObservers.length;++i) {
            var effect=trayObservers[i].effect
            if (effect) {effect.magnification=1;effect.shiftX=0;effect.shiftY=0}
        }
        trayLocalAmount=0; trayLocalTime=0; trayLiveReported=false
    }
    function applyTrayTransform(v, factor, deltaX) {
        var o=trayObservers.find(function(ob){return ob.item===v.trayDelegate})
        if (!o && v.trayDelegate && v.trayDelegate.visible) {
            refreshTrayObservers(false); o=trayObservers.find(function(ob){return ob.item===v.trayDelegate})
        }
        if (!o || !v.item || !v.item.visible) return false
        if (o.effect && o.effect.visualTarget!==v.item) {destroyQmlObject(o.effect);o.effect=null}
        if (!o.effect && factor>1.005) {
            o.effect=trayTransformComponent.createObject(wave,{visualTarget:v.item,delegateItem:v.trayDelegate})
            if (!o.effect) return false
        }
        if (!o.effect) return true
        // Centre the native icon inside the panel window. It cannot draw
        // outside that window on Wayland, so cap the zoom by available height.
        var limit=Math.max(1,Math.min(1.7,v.hit.h/Math.max(1,v.h)))
        var scale=Math.max(1,Math.min(limit,factor))
        var profiling=typeof perfStats!=="undefined" && typeof waveBusy!=="undefined" && waveBusy
        if (o.effect.magnification!==scale) {
            o.effect.magnification=scale
            if (profiling) perfStats.trayTransformWrites++
        }
        // Preserve idle positions; cap displacement at a fraction of a cell
        // to avoid pushing native tray icons beyond their panel's edge.
        var shiftX=Math.max(-v.pitch*.45,Math.min(v.pitch*.45,deltaX))
        if (o.effect.shiftX!==shiftX) {
            o.effect.shiftX=shiftX
            if (profiling) perfStats.trayTransformWrites++
        }
        var lift=Math.max(0,Math.min((v.hit.h-v.h*scale)/2,(scale-1)*v.h*.22))
        var shiftY=above ? -lift : lift
        if (o.effect.shiftY!==shiftY) {
            o.effect.shiftY=shiftY
            if (profiling) perfStats.trayTransformWrites++
        }
        if (factor>1.10 && limit<=1.03) report("TRAY_SIZE_LIMIT",v.plugin+" cell="+v.hit.h+" icon="+v.h)
        if (!trayLiveReported && scale>1.03) {
            trayLiveReported=true;report("TRAY_LIVE",v.plugin+" scale="+scale.toFixed(2)+" mode="+(o.effect.attachedScale?"transform":"binding"))
        }
        return true
    }
    function updateLocalTray(p, now) {
        // This independent native path is also active while an overflow
        // surface is preparing or rejected. No grabToImage is needed.
        if (presented && group && group.items.some(function(v){return v.trayEntry})) return
        if (!p && !trayLocalAmount) return
        var items=liveTrayGeometry(now,false)
        var hit=p && items.find(function(v){return v.item && pointInRect(p,v.hit)})
        if (!hit && !trayLocalAmount) return
        if (!items.length) {resetTrayTransforms();return}
        if (!trayLocalTime) {trayLocalTime=now-16;if (hit) {trayLocalX=p.x;trayLocalY=p.y}}
        var dt=Math.min(50,Math.max(1,now-trayLocalTime));trayLocalTime=now
        var ease=1-Math.exp(-dt/Math.max(12,prefs.duration(170)/3.3))
        if (hit) {trayLocalX+=(p.x-trayLocalX)*ease;trayLocalY+=(p.y-trayLocalY)*ease}
        trayLocalAmount+=((hit?1:0)-trayLocalAmount)*ease
        if (hit && trayLocalAmount>.999) trayLocalAmount=1
        if (hit && Math.abs(p.x-trayLocalX)<.05) trayLocalX=p.x
        if (hit && Math.abs(p.y-trayLocalY)<.05) trayLocalY=p.y
        if (!hit && trayLocalAmount<.012) {resetTrayTransforms();return}
        if (hit && trayFocus!==hit.plugin) {trayFocus=hit.plugin;report("TRAY_FOCUS",trayFocus)}
        for (var i=0;i<items.length;++i) {
            var v=items[i]; if (!v.nativeTray) continue
            var dy=(v.hit.y+v.hit.h/2-trayLocalY)/Math.max(1,v.hit.h)
            var dx=(v.cx-trayLocalX)/Math.max(1,v.pitch)
            var f=1+.7*trayLocalAmount*weight(Math.sqrt(dx*dx+dy*dy))
            applyTrayTransform(v,f,0)
        }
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
    function isApplicationLauncher(plugin) {
        return plugin === "org.kde.plasma.kickoff" || plugin === "org.kde.plasma.kicker"
            || plugin === "org.kde.plasma.kickerdash"
    }
    function customTrayArtwork(item, depth) {
        if (!item || !item.visible) return null
        if (typeof item.useCustom === "boolean" && item.useCustom && item.ready
                && typeof item.wifiSignal === "number" && typeof item.mode === "string") return item
        if (depth>0) for (var i=0;i<item.children.length;++i) {
            var found=customTrayArtwork(item.children[i],depth-1)
            if (found) return found
        }
        return null
    }
    function controlArtwork(item, depth) {
        if (!item || !item.visible) return null
        if (item.isParsMotionControl === true && !item.waveReplica && item.motionEnabled && item.ready) return item
        if (depth>0) {
            var children=item.children || []
            for (var i=0;i<children.length;++i) {
                var found=controlArtwork(children[i],depth-1)
                if (found) return found
            }
        }
        return null
    }
    function liveIcon(item, depth) {
        if (!item || !item.visible) return null
        // A Kirigami.Icon exposes the original themed QIcon or URL. Never
        // substitute a generic icon for a complex/unknown artwork.
        if (typeof item.paintedWidth === "number" && typeof item.paintedHeight === "number"
                && item.paintedWidth>1 && item.paintedHeight>1 && item.source) return item
        if (depth>0) {
            var match=null
            for (var i=0;i<item.children.length;++i) {
                var candidate=liveIcon(item.children[i],depth-1)
                if (candidate) {if (match) return null; match=candidate}
            }
            return match
        }
        return null
    }
    function launcherArtworkRect(item, depth) {
        // The compact representation may itself be Kirigami.Icon, or contain
        // one (including the Image fallback used by custom launcher artwork).
        // Search only the captured compact subtree, never its popup.
        if (!item || !item.visible) return null
        var w=item.paintedWidth, h=item.paintedHeight, best=null
        if (typeof w==="number" && typeof h==="number" && w>0 && h>0) {
            var p=item.mapToGlobal((item.width-w)/2,(item.height-h)/2)
            best={x:p.x,y:p.y,w:w,h:h}
        }
        if (depth>0) {
            var children=item.children || []
            for (var i=0;i<children.length;++i) {
                var a=launcherArtworkRect(children[i],depth-1)
                if (a && (!best || a.w*a.h>best.w*best.h)) best=a
            }
        }
        return best
    }
    function launcherShadowRect(artwork) {
        var box=launcherArtworkRect(artwork.item,4)
        if (box && box.x>=artwork.x-1 && box.y>=artwork.y-1
                && box.x+box.w<=artwork.x+artwork.w+1 && box.y+box.h<=artwork.y+artwork.h+1)
            return Qt.rect(box.x-artwork.x,box.y-artwork.y,box.w,box.h)
        // A custom launcher may expose no painted-size property. Use a
        // centred, inset square and overlap the shadow with its inner edge.
        var size=Math.min(artwork.w,artwork.h)*.82
        return Qt.rect((artwork.w-size)/2,(artwork.h-size)/2,size,size)
    }
    function launcherArtworkItem(item, depth) {
        if (!item || (!item.visible && item!==launcherArt.sourceItem)) return null
        var best=(typeof item.paintedWidth === "number" && typeof item.paintedHeight === "number"
            && item.paintedWidth>1 && item.paintedHeight>1) ? item : null
        var area=best ? best.paintedWidth*best.paintedHeight : 0
        if (depth>0) {
            var children=item.children || []
            for (var i=0;i<children.length;++i) {
                var candidate=launcherArtworkItem(children[i],depth-1)
                if (candidate) {
                    var candidateArea=candidate.paintedWidth*candidate.paintedHeight
                    if (candidateArea>area) {best=candidate;area=candidateArea}
                }
            }
        }
        return best
    }
    function launcherApplet() {
        var children=panelLayout ? panelLayout.children : []
        for (var i=0;i<children.length;++i) {
            var c=children[i], app=c && c.applet
            if (!c || c.isAppletContainer!==true || !c.visible || !app || !app.plasmoid) continue
            if (isApplicationLauncher(String(app.plasmoid.pluginName || ""))) return app
        }
        return null
    }
    function launcherGeometry(item) {
        if (!item || item.width<2 || item.height<2) return null
        var p=item.mapToGlobal(0,0)
        if (!isFinite(p.x) || !isFinite(p.y)) return null
        return {x:p.x,y:p.y,w:item.width,h:item.height}
    }
    function resetLauncher() {
        if (typeof launcherArt === "undefined" || !launcherArt) return
        if (launcherArt.sourceItem || launcherArt.active || launcherArt.opened) report("LAUNCHER_RESET","native icon restored")
        launcherArt.active=false; launcherArt.suppressed=false; launcherArt.opened=false; launcherArt.sourceItem=null
        launcherTargetApplet=null; launcherCompactItem=null; launcherWaveCaptureReported=false; lastLauncherGeometry=0; launcherMotionUntil=0
    }
    function launcherExpanded(app) {
        try {
            if (app.plasmoid && typeof app.plasmoid.expanded === "boolean") return app.plasmoid.expanded
            if (typeof app.expanded === "boolean") return app.expanded
        } catch(e) {}
        return false
    }
    // Native popup signals may arrive on both the applet and its plasmoid.
    // Retarget immediately from the cached native state, without walking the
    // panel, recomputing artwork bounds or re-creating any visual copies.
    function syncLauncherExpansion() {
        if (!launcherSafe || !launcherTargetApplet || !launcherCompactItem || !launcherArt.sourceItem) return false
        if (launcherTargetApplet.compactRepresentationItem!==launcherCompactItem) return false
        var expanded=launcherExpanded(launcherTargetApplet)
        if (expanded===launcherArt.opened) return false
        launcherMotionUntil=Date.now()+100
        launcherArt.opened=expanded
        report("LAUNCHER_OPEN",expanded?"open":"closed")
        return true
    }
    function syncLauncher(force) {
        if (!launcherSafe) {resetLauncher();return}
        var now=Date.now()
        // Native expansion and geometry signals still update immediately.
        // Missing launchers are probed at a bounded rate, not on every tick.
        if (!force && !launcherTargetApplet && lastLauncherGeometry
                && now>=lastLauncherGeometry && now-lastLauncherGeometry<1000) return
        if (!force && launcherTargetApplet && launcherCompactItem && launcherArt.sourceItem
                && launcherTargetApplet.compactRepresentationItem===launcherCompactItem) {
            // Native expansion is immediate; polling is only a backup.
            // Preserve the current geometry across the critical animation.
            if (syncLauncherExpansion() || launcherWorkDeferred(now)) return
            var interval=pointer.hovered || widgetHoverActive ? 100
                : launcherArt.opened || launcherArt.progress>.001 ? 350 : 250
            if (now-lastLauncherGeometry<interval) return
        }
        lastLauncherGeometry=now
        var app=launcherApplet(), compact=app ? app.compactRepresentationItem : null
        if (!app || !compact) {resetLauncher();lastLauncherGeometry=now;return}
        var changed=launcherTargetApplet!==app || launcherCompactItem!==compact || !launcherArt.sourceItem
        var expanded=launcherExpanded(app)
        var artwork=changed ? (launcherArtworkItem(compact,5) || compact) : launcherArt.sourceItem
        var rect=launcherGeometry(artwork)
        if (!rect) {resetLauncher();lastLauncherGeometry=now;return}
        var point=mapFromGlobal(Qt.point(rect.x,rect.y))
        var geometryChanged=launcherArt.x!==point.x || launcherArt.y!==point.y
            || launcherArt.width!==rect.w || launcherArt.height!==rect.h
        launcherArt.x=point.x; launcherArt.y=point.y
        launcherArt.width=rect.w; launcherArt.height=rect.h
        var nextArtworkRect
        if (force || changed || geometryChanged || expanded!==launcherArt.opened || now-lastLauncherScan>=(expanded || launcherArt.progress>.001 ? 180 : 800)) {
            lastLauncherScan=now
            var painted=launcherArtworkRect(artwork,4)
            if (painted && painted.w>1 && painted.h>1) {
                var paintedPoint=mapFromGlobal(Qt.point(painted.x,painted.y))
                var paintX=paintedPoint.x-point.x, paintY=paintedPoint.y-point.y
                var left=Math.max(0,paintX), top=Math.max(0,paintY)
                var right=Math.min(rect.w,paintX+painted.w), bottom=Math.min(rect.h,paintY+painted.h)
                if (right-left>1 && bottom-top>1)
                    nextArtworkRect=Qt.rect(left,top,right-left,bottom-top)
            }
            if (!nextArtworkRect || nextArtworkRect.width<2 || nextArtworkRect.height<2) {
                // Some custom launcher icons do not expose paintedWidth/Height.
                // Use a centred square rather than stretching into the full applet.
                var side=Math.min(rect.w,rect.h)
                nextArtworkRect=Qt.rect((rect.w-side)/2,(rect.h-side)/2,side,side)
            }
            if (Math.abs(launcherArt.artworkRect.x-nextArtworkRect.x)>.25
                    || Math.abs(launcherArt.artworkRect.y-nextArtworkRect.y)>.25
                    || Math.abs(launcherArt.artworkRect.width-nextArtworkRect.width)>.25
                    || Math.abs(launcherArt.artworkRect.height-nextArtworkRect.height)>.25)
                launcherArt.artworkRect=nextArtworkRect
        } else { nextArtworkRect=launcherArt.artworkRect }
        if (changed) {
            launcherArt.sourceItem=artwork
            launcherTargetApplet=app; launcherCompactItem=compact
            report("LAUNCHER_SOURCE",String(app.plasmoid.pluginName || "kickoff"))
            report("LAUNCHER_BOUNDS",Math.round(rect.w)+"x"+Math.round(rect.h)+" paint="+Math.round(nextArtworkRect.width)+"x"+Math.round(nextArtworkRect.height))
        }
        launcherArt.active=true
        syncLauncherExpansion()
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
                    if (!r || !hit) continue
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
                if (tray && app.internalSystray.oneRowOrColumn) {
                    for (var tr=0;tr<tray.length;++tr) {
                        var entry=tray[tr]
                        if (!entry.nativeTray) {
                            entry.customTray=customTrayArtwork(entry.item,7)
                            if (!entry.customTray) entry.iconSource=liveIcon(entry.item,7)
                        }
                    }
                    candidates=candidates.concat(tray)
                }
                else if (tray) candidates.push({obstacle:true,x:a.x,w:a.w,cx:a.cx}) // live local multi-row path
                else candidates.push(a) // unavailable tray structure: whole compact widget
            } else if (isApplicationLauncher(plugin) && launcherSafe && launcherArt.active && launcherArt.sourceItem) {
                // Reproduce the live native icon and morph in the overflow surface.
                // A single static capture is only needed for unknown icon sources.
                var launcherPoint=launcherArt.mapToGlobal(0,0)
                var liveLauncher={item:launcherArt.sourceItem,x:launcherPoint.x,y:launcherPoint.y,
                    w:launcherArt.width,h:launcherArt.height,
                    cx:launcherPoint.x+launcherArt.width/2,
                    pitch:Math.max(1,Math.min(a.w,a.h*1.35)),extra:1,
                    hit:a,plugin:plugin,launcherMorph:true,
                    launcherPaint:launcherArt.artworkRect, iconSource:liveIcon(launcherArt.sourceItem,4)}
                if (!launcherWaveCaptureReported) {
                    launcherWaveCaptureReported=true
                    report("LAUNCHER_WAVE_LIVE","native source and live morph join Dock Wave")
                }
                candidates.push(liveLauncher)
            } else {
                var artwork=nativeArtwork(app) || a
                // Only the optional Control Station gets a live vector replica.
                // Keep its native applet as the hit target, even when magnified.
                if (plugin.toLowerCase()==="kdecontrolstation") {
                    var control=controlArtwork(artwork.item,6)
                    var controlRect=control ? nativeRect(control) : null
                    if (controlRect) { artwork=controlRect; artwork.controlSource=control }
                }
                artwork.hit=a; artwork.pitch=Math.max(1,Math.min(a.w,a.h*1.35)); artwork.plugin=plugin
                if (isApplicationLauncher(plugin)) {artwork.launcherPaint=launcherShadowRect(artwork); artwork.iconSource=liveIcon(artwork.item,4)}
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
        if (a && a===b) return true
        return !!a && !!b && a.items.length===b.items.length && a.items.every(function(v,i) {
            var other=b.items[i]
            if (v.item===other.item && v.item && !!v.nativeTray===!!other.nativeTray && !!v.launcherMorph===!!other.launcherMorph && v.iconSource===other.iconSource && v.customTray===other.customTray && v.controlSource===other.controlSource) return true
            // Launcher -> startup -> window: reuse the live copy by identity
            // and position rather than restarting the entire panel surface.
            return !!v.taskState && v.taskState===other.taskState
                && v.taskState.sameWaveKey(v.taskKey,other.taskKey)
                && Math.abs(v.cx-other.cx)<=Math.max(v.pitch,other.pitch)*.65
        })
    }
    function sameLayout(a,b) {
        if (a && a===b) return true
        if (!a || !b || a.left!==b.left || a.right!==b.right || a.items.length!==b.items.length) return false
        for (var i=0;i<a.items.length;++i) {
            var v=a.items[i], u=b.items[i]
            if (v.x!==u.x || v.y!==u.y || v.w!==u.w || v.h!==u.h || v.cx!==u.cx
                    || v.pitch!==u.pitch || v.extra!==u.extra || !!v.nativeTray!==!!u.nativeTray) return false
            if (v.nativeTray && (!v.hit || !u.hit || v.hit.h!==u.hit.h || v.item!==u.item)) return false
        }
        return true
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
        groupScanAt=0
    }
    function noteTaskActivation(art) {
        if (!hasTask(art) || !showing) return false
        clickHoldUntil=Date.now()+1200
        groupScanAt=0
        return true
    }
    function weight(d) {
        d=Math.abs(d)
        return d>=3 ? 0 : (1+Math.cos(Math.PI*d/3))/2
    }
    function positions(items, waveFocusX, amount, left, right, workspace) {
        // Solve magnification and neighbour spacing without changing native geometry.
        // The live coordinator supplies reusable arrays/records so a render frame
        // does not allocate a fresh result object for every panel item.
        var n=items.length
        var result=workspace ? workspace.result : []
        var scales=workspace ? workspace.scales : []
        var centers=workspace ? workspace.centers : []
        var half=workspace ? workspace.half : []
        var weights=workspace ? workspace.weights : []
        var widths=workspace ? workspace.widths : []
        result.length=n;scales.length=n;centers.length=n;half.length=n
        amount=Math.max(0,Math.min(1,amount))
        if (!n || amount<=0) {
            for (var idle=0;idle<n;++idle) {
                var idleResult=result[idle]
                if (!idleResult) result[idle]={scale:1,cx:items[idle].cx}
                else {idleResult.scale=1;idleResult.cx=items[idle].cx}
            }
            return result
        }
        var previousWidth=0, previousCenter=0
        for (var i=0;i<n;++i) {
            var a=items[i], painted=a.w*(a.extra || 1)
            var w=weight(Math.max(0,Math.abs(a.cx-waveFocusX)-Math.max(0,(a.w-a.pitch)/2))/a.pitch)
            var sc=1+.7*amount*w
            scales[i]=sc;half[i]=painted*sc/2
            if (!i) centers[i]=a.cx
            else {
                var natural=a.cx-previousCenter
                var needed=natural+Math.max(0,half[i]+half[i-1]+2-Math.max(natural,(painted+previousWidth)/2+2))
                centers[i]=centers[i-1]+needed
            }
            previousWidth=painted;previousCenter=a.cx
        }
        // Usual one-pass fit. Crowded panels reuse the already calculated
        // weights and widths instead of allocating arrays and evaluating cosine twice.
        if (centers[n-1]+half[n-1]-centers[0]+half[0]>right-left+.001) {
            var gaps=workspace ? workspace.gaps : []
            var minimums=workspace ? workspace.minimums : []
            gaps.length=n;minimums.length=n;weights.length=n;widths.length=n
            // Only crowded layouts need retry metadata. Keep the common path
            // free of two extra array writes per item; reuse the arrays if needed.
            for (var i=0;i<n;++i) {
                var crowdedItem=items[i]
                weights[i]=weight(Math.max(0,Math.abs(crowdedItem.cx-waveFocusX)-Math.max(0,(crowdedItem.w-crowdedItem.pitch)/2))/crowdedItem.pitch)
                widths[i]=crowdedItem.w*(crowdedItem.extra || 1)
                if (i) {
                    gaps[i]=crowdedItem.cx-items[i-1].cx
                    minimums[i]=Math.max(gaps[i],(widths[i]+widths[i-1])/2+2)
                }
            }
            for (var pass=1;pass<14;++pass) {
                amount*=.75
                if (amount<=0 || pass>=12) {
                    for (var idle=0;idle<n;++idle) {
                        var idleResult=result[idle]
                        if (!idleResult) result[idle]={scale:1,cx:items[idle].cx}
                        else {idleResult.scale=1;idleResult.cx=items[idle].cx}
                    }
                    return result
                }
                for (var i=0;i<n;++i) {
                    var sc=1+.7*amount*weights[i]
                    scales[i]=sc;half[i]=widths[i]*sc/2
                    centers[i]=i ? centers[i-1]+(gaps[i]+Math.max(0,half[i]+half[i-1]+2-minimums[i])) : items[i].cx
                }
                if (centers[n-1]+half[n-1]-centers[0]+half[0]<=right-left+.001) break
            }
        }
        var k=0
        while (k+1<n && items[k+1].cx<waveFocusX) ++k
        var j=Math.min(n-1,k+1), f=j===k?0:Math.max(0,Math.min(1,(waveFocusX-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift=(items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift=Math.max(left+half[0]-centers[0],Math.min(right-half[n-1]-centers[n-1],shift))
        for (var out=0;out<n;++out) {
            var entry=result[out], cx=centers[out]+shift
            if (!entry) result[out]={scale:scales[out],cx:cx}
            else {entry.scale=scales[out];entry.cx=cx}
        }
        return result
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
        cachedGroups=[]; groupScanAt=0; cachedTrayItems=[]; trayScanAt=0; lastCopySync=0; lastFrameAt=0
        trayPlacementPending=false; lastLayoutAt=0; lastLayoutFocus=-1; lastLayoutStrength=-1
        var old=replicas || []
        for (var i=0;i<old.length;++i) {
            var slot=old[i]
            if (!slot) continue
            if (slot.hider) { slot.hider.sourceItem=null; slot.hider.destroy(); slot.hider=null }
            if (slot.taskCopy && slot.nativeItem) slot.nativeItem.panelWavePresented=false
            slot.imageUrl=""; slot.result=null; slot.visible=false; slot.destroy()
        }
        launcherArt.suppressed=false
        replicas=[]; showing=false; presented=false; firstFrameSeen=false; presentationDirty=true; group=null; strength=0; lastTick=0; lastHover=0
        startedAt=0; clickHoldUntil=0; modelGapAt=0
        releaseTasks()
        resetTrayTransforms()
        if (typeof surfaceIdle !== "undefined" && surface && !surfaceIdle.running) surfaceIdle.restart()
        if (reason) {
            blockedUntilExit=true
            console.warn("PARS_MOTION_PANEL_WAVE_FALLBACK", reason)
        }
    }
    onSafeChanged: {
        report("STATE",safe?"enabled":inactiveReason)
        if (!safe) {if (group) stop(""); else resetTrayTransforms()}
        if (safe) { blockedUntilExit=false; recentStarts=[]; wake() }
    }
    onWidgetHoverActiveChanged: if (widgetHoverActive && safe) { report("POINTER","native applet observer active"); wake() }
    onAboveChanged: if (group) stop("")
    function suspendTaskFallback(g) {
        var states=[]
        if (g) for (var i=0;i<g.items.length;++i) {
            var state=g.items[i].taskState
            if (state && states.indexOf(state)<0) states.push(state)
        }
        for (var j=0;j<states.length;++j)
            if (typeof states[j].suspendForPanelOverload === "function") states[j].suspendForPanelOverload()
    }
    function start(g, screen, x, now) {
        // Model churn (or a changing panel layout) must not continuously
        // allocate and destroy transparent overflow windows on hover.
        recentStarts=recentStarts.filter(function(t){return now-t<1200})
        if (recentStarts.length>=3) {
            slowFrames=true; retryAfter=now+3000
            suspendTaskFallback(g)
            stop("repeated overlay rebuild; native panel restored"); return
        }
        recentStarts=recentStarts.concat([now])
        group=g; waveFocusX=x; strength=.22; lastTick=now; lastHover=now; nextGrab=0; startedAt=now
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
        if (typeof surfaceIdle !== "undefined") surfaceIdle.stop()
        if (!surface) surface=surfaceComponent.createObject(wave)
        report("HIT",g.items.map(function(a){return a.plugin || "widget"}).join(",")+" count="+g.items.length)
        if (!surface || !(surface.flags & Qt.WindowTransparentForInput)) { stop("input-transparent surface unavailable"); return }
        surface.x=left; surface.y=top
        var made=[]
        for (var j=0;j<g.items.length;++j) {
            var v=g.items[j]
            var copy=replicaComponent.createObject(surface.host,{nativeItem:v.item, nativeTray:!!v.nativeTray, launcherMorph:!!v.launcherMorph, iconSource:v.iconSource || null, customTray:v.customTray || null, controlSource:v.controlSource || null, plugin:v.plugin || "widget", launcherPaint:v.launcherPaint || Qt.rect(0,0,0,0), x:v.x-left, nativeX:v.x-left, y:v.y-top, width:v.w, height:v.h})
            if (!copy) { replicas=made; stop("replica creation failed"); return }
            made.push(copy)
            replicas=made.slice() // ensure exception cleanup owns every created replica
            if (v.taskState) {
                copy.taskCopy=v.taskState.makePanelCopy(copy,v.item)
                if (!copy.taskCopy) {replicas=made;stop("live task replica unavailable");return}
            }
        }
        replicas=made
        // Do not make live icons wait for slow/unsupported widget readbacks.
        applyPlacements()
        shownAt=now; firstFrameSeen=false; presentationDirty=true; showing=true
        report("PREPARED","live-first copies="+replicas.length)
        if (replicas.some(function(r){return !!r.controlSource}))
            report("CONTROL_WAVE_LIVE","vector replica; no image readback")
    }
    function capture(slot, now) {
        if (!slot || slot.taskCopy || slot.nativeTray || slot.controlSource || slot.liveArtwork || !slot.nativeItem || slot.pending || captureInFlight || slot.skipped) return
        var token=generation, serial=++captureSerial, targetItem=slot.nativeItem
        slot.pending=true; slot.requestedAt=now; captureInFlight=true; captureDeadline=now+700
        // Bound GPU readbacks across generations; allow only one orphan recovery.
        var factor=captureScale
        var tw=Math.max(2,Math.min(768,Math.ceil(targetItem.width*factor)))
        var th=Math.max(2,Math.min(384,Math.ceil(targetItem.height*factor)))
        var ok=false
        try {
            ok=targetItem.grabToImage(function(result) {
                if (serial!==captureSerial) { orphanedReadbacks=Math.max(0,orphanedReadbacks-1); return }
                captureInFlight=false; captureDeadline=0
                if (token!==generation || !slot || slot.nativeItem!==targetItem || slot.skipped) return
                slot.pending=false
                if (!result || !result.url || !String(result.url)) { skipCapture(slot,"item capture failed"); return }
                slot.result=result; slot.imageUrl=result.url; slot.capturedAt=Date.now()
            },Qt.size(tw,th))
        } catch(e) { ok=false }
        if (!ok) { captureInFlight=false; captureDeadline=0; slot.pending=false; skipCapture(slot,"native widget cannot be captured") }
    }
    function skipCapture(slot, reason) {
        if (!slot) return
        slot.pending=false; slot.skipped=true
        report("CAPTURE_SKIPPED",slot.plugin+": "+reason)
        // Leave an unsupported widget native, without poisoning other icons
        // or future reveals. A previous good copy remains valid for this hover.
    }
    function restoreSlot(s) {
        if (!s || !s.replaced) return
        if (s.taskCopy && s.nativeItem) s.nativeItem.panelWavePresented=false
        if (s.hider) {s.hider.sourceItem=null;s.hider.destroy();s.hider=null}
        if (s.launcherMorph) launcherArt.suppressed=false
        s.replaced=false
    }
    function finishPresentation() {
        if (!safe || !showing || !surface || !surface.visible) return
        if (presented && !presentationDirty) return
        if (Math.abs(surface.x-extent.x)>2 || Math.abs(surface.y-extent.y)>2) return
        presentationDirty=false
        for (var i=0;i<replicas.length;++i) {
            var s=replicas[i]
            if (!s || !s.ready || !s.nativeItem || s.replaced || s.skipped) continue
            if (s.taskCopy) s.nativeItem.panelWavePresented=true
            else if (!s.nativeTray) {
                s.hider=hiderComponent.createObject(wave,{sourceItem:s.nativeItem})
                if (!s.hider) { s.skipped=true; s.visible=false; continue }
                if (s.launcherMorph) launcherArt.suppressed=true
            }
            s.replaced=true
        }
        if (!presented) {
            presented=true; lastFrameAt=0
            console.warn("PARS_MOTION_PANEL_WAVE_PRESENTED",replicas.length)
        }
    }
    function placementValueChanged(current, next, epsilon) {
        if (current===next) return false
        if (!isFinite(current) || !isFinite(next)) return true
        return Math.abs(current-next)>epsilon
    }
    function applyPlacements() {
        if (!group) return
        var profiling=typeof perfStats!=="undefined" && typeof waveBusy!=="undefined" && waveBusy
        var solveStarted=profiling ? Date.now() : 0
        var placements=positions(group.items,waveFocusX,strength,Math.max(extent.x,group.left),Math.min(extent.x+extent.width,group.right),placementWorkspace)
        if (profiling) perfStats.placementSolveMs+=Math.max(0,Date.now()-solveStarted)
        var applyStarted=profiling ? Date.now() : 0
        var writes=0,xWrites=0,yWrites=0,scaleWrites=0,subpixelSkips=0
        var retryTray=false
        for (var k=0;k<replicas.length;++k) {
            var slot=replicas[k], v=group.items[k]
            var x=placements[k].cx-extent.x-v.w/2, y=v.y-extent.y, scale=placements[k].scale
            // At 115% desktop scaling, both thresholds are far below 0.02
            // physical pixels. Avoid notifying QML for visually irrelevant drift.
            if (slot.x!==x) {
                if (placementValueChanged(slot.x,x,1/64)) {slot.x=x;writes++;xWrites++}
                else subpixelSkips++
            }
            if (slot.y!==y) {slot.y=y;writes++;yWrites++}
            if (slot.scale!==scale) {
                if (placementValueChanged(slot.scale,scale,1/4096)) {slot.scale=scale;writes++;scaleWrites++}
                else subpixelSkips++
            }
            if (v.nativeTray) { if (!applyTrayTransform(v,placements[k].scale,placements[k].cx-v.cx)) retryTray=true }
        }
        if (profiling) {
            perfStats.placementApplyMs+=Math.max(0,Date.now()-applyStarted)
            perfStats.placementWrites+=writes
            perfStats.placementXWrites+=xWrites
            perfStats.placementYWrites+=yWrites
            perfStats.placementScaleWrites+=scaleWrites
            perfStats.placementSubpixelSkips+=subpixelSkips
            perfStats.placementItems+=replicas.length
        }
        trayPlacementPending=retryTray
    }
    function observeFrame(now) {
        // Timer delays are measured only while a wave is actually presented.
        // An isolated late frame is normal; sustained overload is not.
        var gap=lastFrameAt ? now-lastFrameAt : 0
        lastFrameAt=now
        if (!gap) return true
        if (gap>=300) {
            slowFrames=true; retryAfter=now+3000; lateFrames=0; healthyFrames=0
            report("FRAME_DELAY","gap_ms="+Math.round(gap)+" action=native_restore")
            suspendTaskFallback(group)
            stop("major frame delay; native panel restored"); return false
        }
        if (gap>Math.max(45,frameInterval*1.8)) {
            lateFrames++; healthyFrames=0
        } else {
            lateFrames=Math.max(0,lateFrames-1); healthyFrames++
        }
        if (!slowFrames && lateFrames>=3) {
            slowFrames=true; lateFrames=0; healthyFrames=0
            report("FRAME_HEALTH","slow=true gap_ms="+Math.round(gap)+" late_frames="+lateFrames)
        } else if (slowFrames && lateFrames>=4) {
            report("FRAME_HEALTH","sustained_delay gap_ms="+Math.round(gap)+" action=native_restore")
            retryAfter=now+3000; lateFrames=0; healthyFrames=0
            suspendTaskFallback(group)
            stop("sustained frame delay; native panel restored")
            return false
        } else if (slowFrames && healthyFrames>=120) {
            // Recover after a sustained healthy period, without changing motion cadence.
            report("FRAME_HEALTH","recovered after 120 healthy frames")
            slowFrames=false; lateFrames=0; healthyFrames=0
        }
        return true
    }
    function tick(fromFrame) {
        if (!safe) { if (group) stop(""); else resetTrayTransforms(); return }
        var now=Date.now(), screen=screenRect
        if (!screen || screen.width<2 || screen.height<2) {
            report("BLOCKED","invalid screen geometry"); if (group) stop(""); return
        }
        var pointerStarted=Date.now()
        var p=pointerPosition()
        if (typeof perfStats !== "undefined" && typeof waveBusy!=="undefined" && waveBusy) {
            perfStats.pointerSamples++
            perfStats.pointerMs+=Math.max(0,Date.now()-pointerStarted)
        }
        if (now>=retryAfter) updateLocalTray(p,now)
        if (!p && !group) {
            trayFocus=""; blockedUntilExit=false; lastFrameAt=0; recentStarts=[]
            // Do not retain stale geometry after a genuinely idle pointer.
            if (groupScanAt) {groupScanAt=0;cachedGroups=[]}
            if (now>=retryAfter && slowFrames) {slowFrames=false;lateFrames=0;healthyFrames=0}
            return
        }
        if (now<retryAfter) return
        // Idle/settled maintenance intentionally runs more slowly. Never
        // classify those deliberate gaps as slow GPU frames or trigger fallback.
        if (presented) {
            if (fromFrame!==false) { if (!observeFrame(now)) return }
            else lastFrameAt=0
        }
        // Native geometry is comparatively slow to discover. Keep the
        // animation at frame cadence but re-scan only when needed.
        // A settled hover still checks topology; movement or native clicks
        // return immediately to the original discovery cadence.
        var steady=presented && !!p && strength===1 && Math.abs(p.x-waveFocusX)<.05 && !trayPlacementPending
        var scanInterval=geometryScanInterval(now,steady,slowFrames)
        // Let a popup/morph finish without competing with a full subtree scan.
        // Actual task clicks, missing groups and invalid geometry retain the
        // existing fast recovery path.
        if (group && !modelGapAt && now>=clickHoldUntil && launcherWorkDeferred(now)) scanInterval=Math.max(scanInterval,120)
        var scan=!groupScanAt || modelGapAt>0 || now-groupScanAt>=scanInterval
        if (scan) {
            var groupStarted=Date.now()
            cachedGroups=groups(screen);groupScanAt=now
            if (typeof perfStats !== "undefined" && typeof waveBusy!=="undefined" && waveBusy) {
                perfStats.groupScans++
                perfStats.groupMs+=Math.max(0,Date.now()-groupStarted)
            }
        }
        var all=cachedGroups, hit=p?hitGroup(all,p.x,p.y):null
        var focusedTray=hit && hit.items.find(function(v) {
            var r=v.hit || v
            return v.trayEntry && p.x>=r.x && p.x<=r.x+r.w && p.y>=r.y-2 && p.y<=r.y+r.h+2
        })
        // Multi-row tray entries use the local path and may not be in a
        // shared overflow group. Keep their focus diagnostic stable too.
        if (!focusedTray && p) focusedTray=liveTrayGeometry(now,false).find(function(v){return v.item && pointInRect(p,v.hit)})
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
        // Between discovery scans the immutable group record is already current.
        var updated=scan ? all.find(function(g){return sameGroup(g,group)}) : group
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
        var layoutChanged=!sameLayout(updated,group)
        if (group!==updated) group=updated
        var hitCurrent=hit && sameGroup(hit,group)
        if (hitCurrent) lastHover=now
        var active=hitCurrent || (presented && (now-lastHover<110 || now<clickHoldUntil))
        if (!active && !showing && now-lastHover>180) { stop(""); return }
        // If native geometry changes substantially (panel slide, widget resize), restore first.
        var syncCopies=scan || !lastCopySync || now-lastCopySync>=96
        if (syncCopies) lastCopySync=now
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
                    if (s.replaced) a.item.panelWavePresented=true
                }
                if (syncCopies) a.taskState.syncPanelCopy(s.taskCopy,a.item)
            }
            if (!s.nativeItem) {
                var detail="native item disappeared plugin="+s.plugin+" index="+i
                report("RESET",detail)
                // Do not rebuild the overlay repeatedly while the pointer
                // remains over a delegate that Plasma is destroying/replacing.
                // Restore native artwork and retry only after pointer exit.
                stop(detail); return
            }
            // Small native width jitter (e.g. clock/tray layout) does not
            // repeatedly destroy the whole prepared surface.
            if (s.width!==a.w || s.height!==a.h) {s.width=a.w; s.height=a.h}
            if (s.nativeX!==a.x-extent.x) s.nativeX=a.x-extent.x
            if (a.launcherPaint && (s.launcherPaint.x!==a.launcherPaint.x || s.launcherPaint.y!==a.launcherPaint.y
                    || s.launcherPaint.width!==a.launcherPaint.width || s.launcherPaint.height!==a.launcherPaint.height))
                s.launcherPaint=a.launcherPaint
            if (!s.ready && s.replaced) restoreSlot(s)
            if (!s.ready && s.liveArtwork && !s.controlSource && now-startedAt>450) {
                // Unknown icon-provider sources fall back to a single capture.
                s.iconSource=null; s.customTray=null
            }
            if (s.pending && now-s.requestedAt>700) skipCapture(s,"widget image timeout")
            if (s.failed && !s.skipped) skipCapture(s,"widget image unavailable")
        }
        if (!presented) {
            if (firstFrameSeen) finishPresentation()
            if (!presented && now-shownAt>750) {stop("overflow surface not presented; requested "+extent.x+","+extent.y+" actual "+surface.x+","+surface.y);return}
        }
        // A single stuck readback must not disable every subsequent hover.
        if (captureInFlight && now>=captureDeadline) {
            for (var ci=0;ci<replicas.length;++ci) if (replicas[ci].pending) skipCapture(replicas[ci],"readback timeout")
            // One bounded recovery is allowed; at most two actual requests
            // can be outstanding, even if a graphics driver never calls back.
            if (orphanedReadbacks===0 && now>=captureDeadline+1000) {
                orphanedReadbacks=1; captureSerial++; captureInFlight=false; captureDeadline=0
            }
        }
        if (presented && (!surface.visible || Math.abs(surface.x-extent.x)>2 || Math.abs(surface.y-extent.y)>2)) {stop("overflow surface moved or hidden");return}
        var dt=Math.min(50,Math.max(1,now-lastTick)); lastTick=now
        var easing=1-Math.exp(-dt/Math.max(12,prefs.duration(170)/3.3))
        if (active && hitCurrent) {
            waveFocusX+=(p.x-waveFocusX)*easing
            if (Math.abs(p.x-waveFocusX)<.05) waveFocusX=p.x
        }
        strength+=((active?1:0)-strength)*easing
        if (!active && strength<.012) {stop("");return}
        if (active && strength>.999) strength=1
        // Keep the same geometry and easing, but stop solving and writing
        // transforms once a stationary wave has settled.
        if (layoutChanged || (scan && trayPlacementPending) || !lastLayoutAt || Math.abs(lastLayoutFocus-waveFocusX)>.025
                || Math.abs(lastLayoutStrength-strength)>.0005) {
            lastLayoutAt=now; lastLayoutFocus=waveFocusX; lastLayoutStrength=strength
            var placementStarted=Date.now()
            applyPlacements()
            if (typeof perfStats !== "undefined" && typeof waveBusy!=="undefined" && waveBusy) {
                perfStats.placements++
                perfStats.placementMs+=Math.max(0,Date.now()-placementStarted)
            }
        }
        // Geometry runs at frame cadence; content updates are throttled to avoid continuous GPU readbacks.
        // Prefer the hovered widget, with fair refreshes for its neighbours.
        if (!captureInFlight && active && now>=nextGrab && !launcherWorkDeferred(now)) {
            var best=null, score=0
            for (var l=0;l<replicas.length;++l) {
                var q=replicas[l], item=group.items[l]
                if (q.taskCopy || q.nativeTray || q.controlSource || q.liveArtwork || q.pending || q.skipped || (q.launcherMorph && q.result)) continue
                var near=Math.abs(item.cx-waveFocusX)<item.pitch*1.5
                // Complex fallback artwork refreshes slowly; live launchers and
                // tray icons never enter this readback queue.
                var minAge=isApplicationLauncher(item.plugin) ? 4000 : near ? (slowFrames?1600:900) : (slowFrames?4000:2400)
                var priority=q.result ? (now-q.capturedAt)/minAge : (near?10000:1000)-Math.abs(item.cx-waveFocusX)/10000
                if (priority>=1 && priority>score) {best=q;score=priority}
            }
            if (best) {
                nextGrab=now+(slowFrames?150:60);capture(best,now)
            } else {
                // No useful capture due: don't rank every replica at 60 Hz.
                nextGrab=now+(steady?160:64)
            }
        }
    }
    ParsMotionLauncher {
        id: launcherArt
        z: 1000
        style: prefs.launcherStyle
        customIconUrl: prefs.artworkFor("launcher")
        accent: prefs.colorFor("launcher", prefs.accent)
        customColor: prefs.colorFor("launcher", "") !== ""
        duration: prefs.duration(520)
        closeDuration: prefs.duration(420)
    }
    Connections {
        target: wave.launcherTargetApplet ? wave.launcherTargetApplet.plasmoid : null
        ignoreUnknownSignals: true
        function onExpandedChanged() { wave.syncLauncherExpansion() }
    }
    Connections {
        target: wave.launcherTargetApplet
        ignoreUnknownSignals: true
        function onExpandedChanged() { wave.syncLauncherExpansion() }
    }
    Connections {
        target: launcherArt.sourceItem
        ignoreUnknownSignals: true
        function onXChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onYChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onWidthChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onHeightChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onPaintedWidthChanged() { Qt.callLater(wave.syncLauncher, false) }
        function onPaintedHeightChanged() { Qt.callLater(wave.syncLauncher, false) }
    }
    Connections {
        target: wave.launcherCompactItem
        ignoreUnknownSignals: true
        function onXChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onYChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onWidthChanged() { Qt.callLater(wave.syncLauncher, true) }
        function onHeightChanged() { Qt.callLater(wave.syncLauncher, true) }
    }
    Connections {
        target: wave.panelRoot
        function onVisibleChanged() { if (wave.panelRoot.visible) { wave.wake(); if (wave.launcherSafe) wave.syncLauncher(true) } }
    }
    Connections {
        target: wave.panelLayout
        ignoreUnknownSignals: true
        function onChildrenChanged() {
            // Child topology changes are authoritative invalidation signals;
            // do not wait for the slower moving-pointer discovery interval.
            wave.groupScanAt=0; wave.cachedGroups=[]
            wave.trayScanAt=0; wave.cachedTrayItems=[]
            if (wave.launcherSafe) Qt.callLater(wave.syncLauncher, true)
            if (wave.safe) Qt.callLater(wave.refreshTrayObservers, false)
        }
    }
    Timer {
        id: surfaceIdle
        interval: 1800; repeat: false
        onTriggered: if (!wave.group && wave.surface) { var old=wave.surface; wave.surface=null; old.destroy() }
    }
    Timer {
        interval: wave.launcherPollDelay(wave.inputActive, launcherArt.opened, launcherArt.progress, !!wave.launcherTargetApplet)
        repeat: true; running: wave.launcherSafe; triggeredOnStart: true
        onTriggered: { try { wave.syncLauncher() } catch(e) { wave.report("LAUNCHER_FALLBACK",String(e)) } }
    }
    // FrameAnimation is a Qt 6.4+ render-clock callback. Do not use a fixed
    // 16 ms timer to drive imperative animation on faster displays.
    FrameAnimation {
        id: frameClock
        running: wave.safe && wave.waveBusy && wave.frameDemand
        onTriggered: wave.runTick(true)
    }
    Timer {
        interval: wave.wavePollDelay(wave.waveBusy)
        repeat:true
        running: wave.safe && !frameClock.running
        onTriggered: wave.runTick(false)
    }
    Timer {
        interval: wave.observerPollDelay(wave.waveBusy)
        repeat: true; running: wave.safe; triggeredOnStart: true
        onTriggered: { try { wave.refreshTrayObservers(false) } catch(e) { wave.report("TRAY_OBSERVER_FALLBACK",wave.diagnosticError(e)) } }
    }
    Component {
        id: trayHoverComponent
        HoverHandler {
            target: null
            enabled: wave.safe
            blocking: false
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onHoveredChanged: wave.wake()
            onPointChanged: if (hovered) wave.wake()
        }
    }
    Component {
        id: trayMouseBridgeComponent
        Connections {
            property Item delegateItem: null
            property Item mouseSource: null
            target: mouseSource
            ignoreUnknownSignals: true
            function onPositionChanged(mouse) { wave.noteTrayEvent(delegateItem,mouseSource,mouse) }
            function onEntered() { wave.noteTrayEvent(delegateItem,mouseSource,null) }
            function onExited() { wave.forgetTrayEvent(mouseSource) }
        }
    }
    Component {
        id: trayTransformComponent
        Item {
            id: liveEffect
            property Item visualTarget: null
            property Item delegateItem: null
            property real magnification: 1
            property real shiftX: 0
            property real shiftY: 0
            property bool attachedScale: false
            property bool attachedShift: false
            property bool initialized: false
            // Additional native transforms compose with Plasma's own press
            // scale, and never overwrite the iconContainer layout bindings.
            Scale {
                id: liveScale
                origin.x: liveEffect.visualTarget ? liveEffect.visualTarget.width/2 : 0
                origin.y: liveEffect.visualTarget ? liveEffect.visualTarget.height/2 : 0
                xScale: liveEffect.magnification
                yScale: liveEffect.magnification
            }
            Translate { id: liveShift; x: liveEffect.shiftX; y: liveEffect.shiftY }
            // Compatibility fallback for an implementation that rejects list
            // append; release the binding at idle and restore the KDE binding.
            Binding {
                target: liveEffect.visualTarget
                property: "scale"
                when: liveEffect.initialized && !!liveEffect.visualTarget && !liveEffect.attachedScale && liveEffect.magnification>1.001
                value: liveEffect.magnification * (liveEffect.delegateItem && liveEffect.delegateItem.effectivePressed===true ? .8 : 1)
                restoreMode: Binding.RestoreBindingOrValue
            }
            Component.onCompleted: {
                if (visualTarget) {
                    try {
                        visualTarget.transform.push(liveScale)
                        for (var i=0;i<visualTarget.transform.length;++i) if (visualTarget.transform[i]===liveScale) attachedScale=true
                    } catch(e) {wave.report("TRAY_TRANSFORM_FALLBACK","scale binding")}
                    if (attachedScale) try {
                        visualTarget.transform.push(liveShift)
                        for (var j=0;j<visualTarget.transform.length;++j) if (visualTarget.transform[j]===liveShift) attachedShift=true
                    } catch(e) {wave.report("TRAY_TRANSFORM_FALLBACK","scale only")}
                }
                initialized=true
            }
            Component.onDestruction: {magnification=1;shiftX=0;shiftY=0}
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
            property bool nativeTray: false
            property bool launcherMorph: false
            // The same phase drives the native and overflow artwork. Until
            // the replica glyph is painted, leave its original fully visible.
            readonly property bool launcherGlyphReady: launcherMorph && !!launcherCopy.item && launcherCopy.item.glyphReady
            readonly property real launcherOriginalOpacity: launcherGlyphReady ? launcherArt.pose.originalOpacity : 1
            readonly property real launcherOriginalScale: launcherGlyphReady ? launcherArt.pose.originalScale : 1
            readonly property real launcherOriginalRotation: launcherGlyphReady ? launcherArt.pose.originalRotation : 0
            property Item iconSource: null
            property Item customTray: null
            property Item controlSource: null
            property bool replaced: false
            property bool skipped: false
            readonly property bool liveArtwork: !!iconSource || !!customTray || !!controlSource
            property real nativeX: 0
            property string plugin: "widget"
            property rect launcherPaint: Qt.rect(0,0,0,0)
            readonly property bool launcherBridge: launcherPaint.width>0 && prefs.waveStyle==="fixed" && !nativeTray && !taskCopy
            readonly property real launcherAmount: Math.max(Math.max(0,Math.min(1,(scale-1)/.7)),Math.min(.8,Math.abs(nativeX-x)/Math.max(1,width*.65)))
            readonly property real launcherLift: launcherBridge ? 8*launcherAmount : 0
            property var hider: null
            property Item taskCopy: null
            property var result: null
            property url imageUrl: ""
            property bool pending:false
            property double requestedAt:0
            property double capturedAt:0
            readonly property bool ready: nativeTray || (taskCopy ? taskCopy.artworkReady
                : controlSource ? !!controlCopy.item && controlSource.visible && controlSource.motionEnabled && controlCopy.item.ready
                : customTray ? !!trayCopy.item && trayCopy.item.ready
                : iconSource ? !!iconCopy.item && iconCopy.item.valid : picture.status===Image.Ready)
            onReadyChanged: if (ready) wave.presentationDirty=true
            readonly property bool failed: !nativeTray && !taskCopy && !liveArtwork && picture.status===Image.Error
            visible: !skipped || replaced
            opacity: ready ? 1 : 0
            transformOrigin: wave.above?Item.Bottom:Item.Top
            // Kickoff is a panel applet, not a running task. It gets a
            // virtual fixed anchor, never a fabricated running indicator.
            ParsMotionBridge {
                drawEnabled: copy.launcherBridge && copy.ready
                amount: copy.launcherAmount
                atTop: !wave.above
                anchorMid: copy.width/2+(copy.nativeX-copy.x)/Math.max(1,copy.scale)
                anchorHalf: Math.min(12,copy.width*.58)/(2*Math.max(1,copy.scale))
                anchorEdge: atTop ? 2/Math.max(1,copy.scale) : copy.height-2/Math.max(1,copy.scale)
                iconMid: copy.launcherPaint.x+copy.launcherPaint.width/2
                iconHalf: Math.max(1,copy.launcherPaint.width*.48)
                iconEdge: atTop ? copy.launcherPaint.y+Math.max(1.5,copy.launcherPaint.height*.12)+copy.launcherLift
                    : copy.launcherPaint.y+copy.launcherPaint.height-Math.max(1.5,copy.launcherPaint.height*.12)-copy.launcherLift
            }
            Image {
                id: picture
                anchors.fill: parent
                visible: !copy.taskCopy && !copy.nativeTray && !copy.liveArtwork
                opacity: copy.launcherOriginalOpacity
                scale: copy.launcherOriginalScale
                rotation: copy.launcherOriginalRotation
                source: copy.imageUrl
                asynchronous:true
                cache:false
                retainWhileLoading:true
                fillMode: Image.PreserveAspectFit
                smooth:true
                mipmap:true
                transform: Translate { y: wave.above ? -copy.launcherLift : copy.launcherLift }
            }
            Loader {
                id: iconCopy
                anchors.fill: parent
                active: !!copy.iconSource
                sourceComponent: Item {
                    readonly property bool valid: icon.valid
                    opacity: copy.launcherOriginalOpacity
                    Kirigami.Icon {
                        id: icon
                        // Ask the icon engine for a larger raster, then fit it
                        // into the native logical bounds before wave scaling.
                        anchors.centerIn: parent
                        width: 2*Math.min(parent.width, copy.iconSource ? copy.iconSource.paintedWidth : parent.width)
                        height: 2*Math.min(parent.height, copy.iconSource ? copy.iconSource.paintedHeight : parent.height)
                        scale: .5 * copy.launcherOriginalScale
                        rotation: copy.launcherOriginalRotation
                        source: copy.iconSource ? copy.iconSource.source : ""
                        active: !!copy.iconSource && copy.iconSource.active === true
                        selected: !!copy.iconSource && copy.iconSource.selected === true
                        smooth: true
                        roundToIconSize: false
                        isMask: !!copy.iconSource && copy.iconSource.isMask === true
                        color: copy.iconSource && copy.iconSource.isMask === true ? copy.iconSource.color : "transparent"
                    }
                    transform: Translate { y: wave.above ? -copy.launcherLift : copy.launcherLift }
                }
            }
            Loader {
                id: controlCopy
                anchors.fill: parent
                active: !!copy.controlSource
                sourceComponent: ParsMotionControl {
                    waveReplica: true
                    mirrorSource: copy.controlSource
                }
            }
            Loader {
                id: trayCopy
                anchors.fill: parent
                active: !!copy.customTray
                sourceComponent: ParsMotionTray {
                    waveReplica: true
                    mirrorSource: copy.customTray
                    mode: mirrorSource ? mirrorSource.mode : ""
                    networkIcon: mirrorSource ? mirrorSource.networkIcon : ""
                    wifiSignal: mirrorSource ? mirrorSource.wifiSignal : -1
                    wifiLevel: mirrorSource ? mirrorSource.wifiLevel : 0
                    soundLevel: mirrorSource ? mirrorSource.soundLevel : 0
                    muteProgress: mirrorSource ? mirrorSource.muteProgress : 0
                    btProgress: mirrorSource ? mirrorSource.btProgress : 0
                    btPower: mirrorSource ? mirrorSource.btPower : 0
                    copyProgress: mirrorSource ? mirrorSource.copyProgress : 0
                }
            }
            Loader {
                id: launcherCopy
                anchors.fill: parent
                active: copy.launcherMorph
                sourceComponent: ParsMotionLauncher {
                    active: true; externalOriginal: true
                    externalProgress: launcherArt.progress
                    opened: launcherArt.opened
                    style: launcherArt.style; accent: launcherArt.accent
                    customIconUrl: launcherArt.customIconUrl
                    customColor: launcherArt.customColor
                    artworkRect: copy.launcherPaint
                    transform: Translate { y: wave.above ? -copy.launcherLift : copy.launcherLift }
                }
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
            onFrameSwapped: if (visible) { try { if (!wave.firstFrameSeen || wave.presentationDirty) { wave.firstFrameSeen=true; wave.finishPresentation() } } catch(e) { wave.stop(String(e)) } }
        }
    }
    Component.onCompleted: {
        console.warn("PARS_MOTION_PANEL_WAVE_READY v17")
        report("PERFORMANCE_ENGINE","v0.1.92 frame-clock motion; isolated launcher retarget and deferred captures")
        report("STATE",safe?"enabled":inactiveReason)
    }
    Component.onDestruction: {
        if (group) stop("")
        resetLauncher()
        resetTrayTransforms()
        for (var i=0;i<trayObservers.length;++i) releaseTrayObserver(trayObservers[i])
    }
}
