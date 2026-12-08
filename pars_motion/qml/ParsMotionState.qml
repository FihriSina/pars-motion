// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Window
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.taskmanager as TaskManager

Item {
    id: motion
    property var taskModel: null
    property bool folderEnabled: true
    property bool terminalEnabled: true
    property bool settingsEnabled: true
    property bool hoverEnabled: true
    readonly property bool folderActive: folderEnabled && prefs.featureEnabled("folder")
    readonly property bool terminalActive: terminalEnabled && prefs.featureEnabled("terminal")
    readonly property bool settingsActive: settingsEnabled && prefs.featureEnabled("settings")
    readonly property bool hoverActive: hoverEnabled && prefs.featureEnabled("hover")
    // A separate, transparent Plasma surface is necessary: Wayland clips
    // ordinary QML children at the panel window boundary.
    property Item waveRoot: null
    // Only one compositor surface may own a task row at a time. The panel
    // coordinator claims it while preparing a combined group, releases on failure.
    property var panelWaveOwner: null
    property bool panelWaveSuspended: false
    function suspendForPanelOverload() {
        panelWaveSuspended=true
        panelWaveResume.restart()
    }
    Timer {
        id: panelWaveResume
        interval: 3000
        repeat: true
        onTriggered: {
            // Do not recreate the independent task overflow while the same
            // overloaded hover is still active. Resume after pointer exit.
            if (!wavePointer.hovered && !motion.waveFallbackActive) {
                stop(); motion.panelWaveSuspended=false
            }
        }
    }
    readonly property Item waveContainer: waveRoot ? waveRoot.taskList : null
    readonly property bool waveSafe: hoverActive && !!waveRoot && !!waveContainer
                                         && waveRoot.iconsOnly && !waveRoot.vertical && duration(170) > 0
                                         && !waveRoot.dragSource
                                         && !(waveRoot.groupDialog && waveRoot.groupDialog.visible)
                                         && (!waveRoot.plasmoid || !waveRoot.plasmoid.userConfiguring)
    readonly property bool waveEligible: waveSafe && waveContainer.rows === 1
    // A cheap activity signal for the panel-wide coordinator. Do not build a
    // filtered task-art list or map geometry just to answer a boolean query.
    function panelPointerIsActive() {
        return waveEligible && (wavePointer.hovered || waveFallbackActive
            || waveArts.some(function(v) { return v && v.hovered }))
    }
    readonly property bool panelPointerActive: panelPointerIsActive()
    // A momentary rows change during launcher replacement is not an actual
    // drag or menu. Keep the existing surface until the bounded click hold ends.
    readonly property bool waveTracking: !panelWaveOwner && waveSafe && !panelWaveSuspended && (waveEligible || (waveShowing
                                         && (wavePressUntil > 0 || waveClickUntil > 0 || waveActivationUntil > 0)))
    property Item waveFallbackTask: null
    readonly property bool waveFallbackActive: !!waveFallbackTask && waveFallbackTask.parent === waveContainer
                                              && waveFallbackTask.containsMouse
    readonly property bool waveActive: waveTracking && (wavePointer.hovered || waveFallbackActive)
    readonly property real waveX: wavePointer.hovered ? wavePointer.point.position.x
        : waveFallbackActive ? waveFallbackTask.x + waveFallbackTask.width / 2 : 0
    property var waveArts: []
    property var waveLayout: []
    property var waveSlots: []
    property double waveActivationUntil: 0
    property double waveFocusHoldUntil: 0
    property var waveWindow: null
    property rect waveRect: Qt.rect(0,0,1,1)
    property bool waveShowing: false
    property bool waveAbove: true
    property real waveStrength: 0
    property real waveFocus: 0
    property double waveTime: 0
    property bool waveFailed: false
    property bool fallbackFrameDemand: true
    readonly property bool fallbackWaveBusy: waveTracking && !waveFailed && (waveActive || waveShowing || waveStrength>.012)
    onWaveXChanged: {
        if (!fallbackFrameDemand && waveShowing) waveTime=Date.now()
        fallbackFrameDemand=true
        if (panelWaveOwner && typeof panelWaveOwner.wake === "function") panelWaveOwner.wake()
    }
    onWaveActiveChanged: fallbackFrameDemand=true
    property double waveShownAt: 0
    // Native pointer grabs and startup delegates can briefly interrupt hover.
    // Preserve the existing focus/strength, never reinitialize on a click.
    property Item wavePressedArt: null
    property double wavePressUntil: 0
    property double waveClickUntil: 0
    function noteWavePress(art, down) {
        if (panelWaveOwner) { panelWaveOwner.noteTaskPress(art, down); return }
        if (down && waveTracking && waveShowing && placementFor(art)) {
            wavePressedArt = art
            wavePressUntil = Date.now() + 1500
            waveFocusHoldUntil = wavePressUntil
        } else if (!down && wavePressedArt === art) {
            wavePressedArt = null
            wavePressUntil = 0
            waveClickUntil = Date.now() + 450
            waveFocusHoldUntil = Date.now() + 100
        }
    }
    function noteActivation(art) {
        if (panelWaveOwner) {
            if (!panelWaveOwner.noteTaskActivation(art)) return
        } else if (!waveTracking || !waveShowing || !(placementFor(art) || presentedSlotFor(art))) return
        waveClickUntil = Date.now() + 450
        waveFocusHoldUntil = Date.now() + 100
        waveActivationUntil = Date.now() + 1200
        // Begin the custom motion at the accepted click. Actual task-model
        // startup/window state takes over; a failed launch returns to idle.
        if (!art.launcher || !initialized) return
        if (art.folder && !folderOpen) { folderLaunchPending = true; folderLaunchTimeout.restart() }
        if (art.terminal && !terminalOpen) { terminalLaunchPending = true; terminalLaunchTimeout.restart() }
        if (art.settings && !settingsOpen) { settingsLaunchPending = true; settingsLaunchTimeout.restart() }
    }
    function noteNativeHover(task, inside) {
        if (inside && task && task.parent === waveContainer) waveFallbackTask = task
        else if (waveFallbackTask === task) waveFallbackTask = null
    }
    function registerWaveRoot(root) {
        if (root && root.iconsOnly && waveRoot !== root) waveRoot = root
    }
    function registerWaveArt(art) {
        if (waveArts.indexOf(art) < 0) waveArts = waveArts.concat([art])
    }
    function unregisterWaveArt(art) {
        waveArts = waveArts.filter(function(a) { return a && a !== art })
        if (wavePressedArt === art) {
            wavePressedArt = null; wavePressUntil = 0
            waveClickUntil = Date.now() + 450
            waveFocusHoldUntil = Date.now() + 100
        }
    }
    function cancelWave() {
        waveShowing = false; waveLayout = []; waveStrength = 0; waveTime = 0; waveShownAt = 0
        wavePressedArt = null; wavePressUntil = 0; waveClickUntil = 0
        waveActivationUntil = 0; waveFocusHoldUntil = 0
        clearWaveSlots()
        if (typeof waveWindowIdle !== "undefined" && waveWindow && !waveWindowIdle.running) waveWindowIdle.restart()
    }
    Timer {
        id: waveWindowIdle
        interval: 1800; repeat: false
        onTriggered: if (!motion.waveShowing && motion.waveWindow) {var old=motion.waveWindow;motion.waveWindow=null;old.destroy()}
    }
    onWaveTrackingChanged: { if (!waveTracking) cancelWave(); else fallbackFrameDemand=true }
    HoverHandler {
        id: wavePointer
        parent: motion.waveContainer || motion
        target: null
        enabled: motion.waveSafe
        blocking: false
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    }
    // Expose real delegate geometry and live artwork to the panel controller.
    // Do not export popup delegates, multi-row managers or native menu/drag states.
    function panelTaskArts() {
        if (!waveEligible) return []
        var result=waveArts.filter(function(a) {
            return a && a.inPanel && a.visible && a.nativeTask && a.nativeTask.parent === waveContainer
                   && a.width>1 && a.height>1
        })
        if (result.some(function(a) { return a.nativeTask.contextMenu && a.nativeTask.contextMenu.status === PlasmaExtras.Menu.Open })) return []
        return result
    }
    function panelPointerPosition() {
        if (!waveEligible) return null
        if (wavePointer.hovered && waveContainer) {
            var p=wavePointer.point.position
            if (isFinite(p.x) && isFinite(p.y)) return waveContainer.mapToGlobal(p.x,p.y)
        }
        // Idle pointer checks need not build and validate a complete task row.
        if (!waveArts.some(function(v) { return v && v.hovered })) return null
        var a=panelTaskArts().find(function(v) { return v.hovered })
        return a ? a.mapToGlobal(a.width/2,a.height/2) : null
    }
    function syncPanelCopy(slot,a) {
        // The panel coordinator refreshes live task state while the pointer is
        // moving. Avoid emitting QML property changes when the native delegate
        // still carries the same value; those notifications fan out into the
        // replica's artwork, indicator and binding graph on the GUI thread.
        var owner=panelWaveOwner
        var stats=owner && owner.perfStats ? owner.perfStats : null
        var started=stats ? Date.now() : 0
        var writes=0
        if (slot.sourceArt!==a) {slot.sourceArt=a;writes++}
        if (slot.appKey!==a.appKey && waveKeys(a.appKey).length) {slot.appKey=a.appKey;writes++}
        if (a.decoration && a.decoration !== "unknown" && slot.decoration!==a.decoration) {slot.decoration=a.decoration;writes++}
        if (slot.highlighted!==a.highlighted) {slot.highlighted=a.highlighted;writes++}
        if (slot.launcher!==a.launcher) {slot.launcher=a.launcher;writes++}
        if (slot.starting!==a.starting) {slot.starting=a.starting;writes++}
        var startup=a.startupIndicator || null
        if (slot.startupIndicator!==startup) {slot.startupIndicator=startup;writes++}
        writes+=syncIndicator(slot,a)
        if (stats) {
            stats.taskSyncCalls=(stats.taskSyncCalls || 0)+1
            stats.taskSyncWrites=(stats.taskSyncWrites || 0)+writes
            stats.taskSyncMs=(stats.taskSyncMs || 0)+Math.max(0,Date.now()-started)
        }
        return writes
    }
    function syncIndicator(slot,a) {
        var writes=0
        if (slot.indicatorEnabled!==a.indicatorEnabled) {slot.indicatorEnabled=a.indicatorEnabled;writes++}
        if (slot.runningWindow!==a.runningWindow) {slot.runningWindow=a.runningWindow;writes++}
        if (slot.activeWindow!==a.activeWindow) {slot.activeWindow=a.activeWindow;writes++}
        if (slot.minimizedWindow!==a.minimizedWindow) {slot.minimizedWindow=a.minimizedWindow;writes++}
        if (slot.attentionWindow!==a.attentionWindow) {slot.attentionWindow=a.attentionWindow;writes++}
        if (slot.indicatorAtTop!==a.indicatorAtTop) {slot.indicatorAtTop=a.indicatorAtTop;writes++}
        if (slot.indicatorGap!==a.indicatorGap) {slot.indicatorGap=a.indicatorGap;writes++}
        var audioOpacity=a.nativeAudioBadge && a.nativeAudioBadge.visible ? a.nativeAudioBadge.opacity : 0
        if (slot.replicaAudioOpacity!==audioOpacity) {slot.replicaAudioOpacity=audioOpacity;writes++}
        var muted=!!a.audioMuted
        if (slot.audioMuted!==muted) {slot.audioMuted=muted;writes++}
        return writes
    }
    function makePanelCopy(host,a) {
        var slot=waveCloneComponent.createObject(host)
        if (!slot) return null
        slot.anchors.fill=host
        slot.visible=true
        slot.replicaZoom=Qt.binding(function() { return Math.max(1,host.scale) })
        slot.shadowStrength=Qt.binding(function() { return Math.max(0,Math.min(1,(host.scale-1)/.7)) })
        slot.nativeOffsetX=Qt.binding(function() { return (host.nativeX-host.x)/Math.max(1,host.scale) })
        syncPanelCopy(slot,a)
        return slot
    }
    function waveWeight(distance) {
        var d = Math.abs(distance)
        return d >= 3 ? 0 : (1 + Math.cos(Math.PI * d / 3)) / 2
    }
    // Pure geometry. Preserve every idle center and size; enlarge the gap only
    // when the painted widths need it. The pointer anchors the moving group.
    function wavePositions(items, focus, strength, left, right) {
        if (!items.length) return []
        var n=items.length, scales=[], centers=[], half=[]
        var amount=Math.max(0,Math.min(1,strength))
        if (!n || amount<=0) return items.map(function(a) {return {scale:1,cx:a.cx}})
        var previousWidth=0, previousCenter=0
        for (var i=0;i<n;++i) {
            var a=items[i], painted=a.w*a.extra
            var sc=1+.7*amount*waveWeight((a.cx-focus)/Math.max(1,a.pitch))
            scales[i]=sc; half[i]=painted*sc/2
            if (!i) centers[i]=a.cx
            else {
                var natural=a.cx-previousCenter
                var needed=natural+Math.max(0,half[i]+half[i-1]+2-Math.max(natural,(painted+previousWidth)/2+2))
                centers[i]=centers[i-1]+needed
            }
            previousWidth=painted; previousCenter=a.cx
        }
        // Usual one-pass fit: no additional arrays or cosine evaluations.
        // For a crowded panel, prepare invariant metadata only on a retry.
        if (centers[n-1]+half[n-1]-centers[0]+half[0]>right-left+.001) {
            var weights=[], widths=[], gaps=[], minimums=[]
            for (var i=0;i<n;++i) {
                var a=items[i]
                weights[i]=waveWeight((a.cx-focus)/Math.max(1,a.pitch))
                widths[i]=a.w*a.extra
                if (i) {
                    gaps[i]=a.cx-items[i-1].cx
                    minimums[i]=Math.max(gaps[i],(widths[i]+widths[i-1])/2+2)
                }
            }
            for (var pass=1;pass<13;++pass) {
                amount*=.75
                if (amount<=0 || pass>=12) return items.map(function(a) {return {scale:1,cx:a.cx}})
                for (var i=0;i<n;++i) {
                    var sc=1+.7*amount*weights[i]
                    scales[i]=sc; half[i]=widths[i]*sc/2
                    centers[i]=i ? centers[i-1]+(gaps[i]+Math.max(0,half[i]+half[i-1]+2-minimums[i])) : items[i].cx
                }
                if (centers[n-1]+half[n-1]-centers[0]+half[0]<=right-left+.001) break
            }
        }
        if (!n || amount<=0) return items.map(function(a) {return {scale:1,cx:a.cx}})
        var k = 0
        while (k+1 < n && items[k+1].cx < focus) ++k
        var j = Math.min(n-1,k+1), f = j === k ? 0 : Math.max(0,Math.min(1,(focus-items[k].cx)/Math.max(1,items[j].cx-items[k].cx)))
        var shift = (items[k].cx+(items[j].cx-items[k].cx)*f)-(centers[k]+(centers[j]-centers[k])*f)
        shift = Math.max(left+half[0]-centers[0], Math.min(right-half[n-1]-centers[n-1], shift))
        return items.map(function(a,i) { return {scale:scales[i],cx:centers[i]+shift} })
    }
    function placementFor(art) {
        for (var i=0;i<waveLayout.length;++i) if (waveLayout[i].art === art) return waveLayout[i]
        return null
    }
    function waveKeys(key) {
        return String(key || "").toLowerCase().split(/\s+/).map(function(v) {
            return v.replace(/^applications:/, "").replace(/^file:\/\//, "").split(/[?#]/)[0]
                    .replace(/^.*\//, "").replace(/\.desktop$/, "")
        }).filter(function(v) { return v && v !== "undefined" && v !== "null" })
    }
    function sameWaveKey(a, b) {
        var aa=waveKeys(a), bb=waveKeys(b)
        return aa.some(function(k) { return bb.indexOf(k) !== -1 })
    }
    function clearWaveSlots() {
        var old=waveSlots || []
        waveSlots=[]
        for (var i=0;i<old.length;++i) if (old[i]) { old[i].visible=false; old[i].destroy() }
    }
    function presentedSlotFor(art) {
        if (!waveShowing || !waveWindow || !waveWindow.visible || !waveWindow.presented || !art.inPanel) return false
        for (var i=0;i<waveSlots.length;++i) {
            var slot=waveSlots[i]
            if (!slot || !slot.visible || !slot.artworkReady || !slot.presentedOnce) continue
            if (slot.sourceArt === art) return true
            // A replacement delegate may be constructed before the next timer tick.
            // Hide its native artwork immediately only if the old slot has no live
            // owner and matches both the application identity and its location.
            if ((!slot.sourceArt || waveArts.indexOf(slot.sourceArt) < 0)
                    && sameWaveKey(slot.appKey,art.appKey) && art.nativeTask && art.width > 0) {
                var pos=art.mapToGlobal(0,0)
                if (Math.abs(slot.nativeCenter-(pos.x+art.width/2)) <= Math.max(1,art.nativeTask.width)*.65)
                    return true
            }
        }
        return false
    }
    function markWavePresented() {
        for (var i=0;i<waveSlots.length;++i) {
            var slot=waveSlots[i]
            if (slot && slot.visible && slot.artworkReady && !slot.presentedOnce) slot.presentedOnce=true
        }
    }
    function syncWaveSlots(items, placements, now, left, top, hold) {
        var old=waveSlots.slice(), used=[], chosen=[]
        // Reserve surviving delegates first, including duplicate app identities.
        for (var i=0;i<items.length;++i) {
            var existing=old.find(function(s) { return s && s.sourceArt === items[i].art })
            chosen.push(existing || null)
            if (existing) used.push(existing)
        }
        for (var j=0;j<items.length;++j) {
            var item=items[j], a=item.art, slot=chosen[j]
            if (!slot) {
                var best=null, bestDistance=Infinity
                for (var k=0;k<old.length;++k) {
                    var candidate=old[k]
                    if (!candidate || used.indexOf(candidate)>=0 || !sameWaveKey(candidate.appKey,a.appKey)) continue
                    var distance=Math.abs(candidate.nativeCenter-item.cx)
                    if (distance<=Math.max(1,item.pitch)*1.1 && distance<bestDistance) { best=candidate; bestDistance=distance }
                }
                slot=best || waveCloneComponent.createObject(waveWindow.cloneHost)
                if (!slot) throw Error("Dock Wave: could not create independent artwork")
                used.push(slot); chosen[j]=slot
            }
            // Refresh data, not the component itself. Keep the old valid icon
            // through the launcher's brief empty decoration / startup model.
            syncPanelCopy(slot,a)
            if (slot.nativeCenter!==item.cx) slot.nativeCenter=item.cx
            slot.lastSeen=now
            if (slot.width!==item.w) slot.width=item.w
            if (slot.height!==item.h) slot.height=item.h
            var nextX=placements[j].cx-left-item.w/2, nextY=item.y-top
            if (slot.x!==nextX) slot.x=nextX
            if (slot.y!==nextY) slot.y=nextY
            var globalLeft=placements[j].cx-item.w/2
            if (slot.globalLeft!==globalLeft) slot.globalLeft=globalLeft
            if (slot.globalTop!==item.y) slot.globalTop=item.y
            if (slot.scale!==placements[j].scale) slot.scale=placements[j].scale
            var offset=(item.cx-placements[j].cx)/Math.max(1,slot.scale)
            if (slot.nativeOffsetX!==offset) slot.nativeOffsetX=offset
            if (!slot.visible) slot.visible=true
        }
        // During a click, the model can remove a launcher before inserting its
        // startup/window delegate. Retain only the short-lived orphan replica.
        for (var m=0;m<old.length;++m) {
            var orphan=old[m]
            if (!orphan || used.indexOf(orphan)>=0) continue
            if (hold && now-orphan.lastSeen<1200) {
                if (orphan.sourceArt!==null) orphan.sourceArt=null
                if (orphan.startupIndicator!==null) orphan.startupIndicator=null
                if (orphan.replicaAudioOpacity!==0) orphan.replicaAudioOpacity=0
                var orphanX=orphan.globalLeft-left, orphanY=orphan.globalTop-top
                if (orphan.x!==orphanX) orphan.x=orphanX
                if (orphan.y!==orphanY) orphan.y=orphanY
                chosen.push(orphan)
            } else { orphan.visible=false; orphan.destroy() }
        }
        if (chosen.length !== old.length || chosen.some(function(slot,i) { return slot !== old[i] })) waveSlots=chosen
    }
    function updateWave() {
        if (!waveTracking || waveFailed) { cancelWave(); return }
        var now=Date.now()
        var hold = waveShowing && (now < wavePressUntil || now < waveClickUntil || now < waveActivationUntil)
        if (!waveEligible) { if (!hold) cancelWave(); return }
        if (wavePressUntil && now >= wavePressUntil) { wavePressUntil=0; wavePressedArt=null }
        if (waveClickUntil && now >= waveClickUntil) waveClickUntil=0
        if (waveActivationUntil && now >= waveActivationUntil) waveActivationUntil=0
        var items = [], screen = waveRoot.plasmoid && waveRoot.plasmoid.containment ? waveRoot.plasmoid.containment.screenGeometry : null
        if (!screen || screen.width < 1 || screen.height < 1) { cancelWave(); return }
        for (var i=0;i<waveArts.length;++i) {
            var a=waveArts[i]
            if (!a || !a.inPanel || !a.visible || !a.nativeTask || a.nativeTask.parent !== waveContainer || a.width <= 0 || a.height <= 0) continue
            if (a.nativeTask.contextMenu && a.nativeTask.contextMenu.status === PlasmaExtras.Menu.Open) { cancelWave(); return }
            var pos=a.mapToGlobal(0,0)
            if (!isFinite(pos.x) || !isFinite(pos.y)) continue
            items.push({art:a, cx:pos.x+a.width/2, y:pos.y, w:a.width, h:a.height, pitch:a.nativeTask.width, extra:a.terminal?1.12:1})
        }
        if (!items.length) { if (!hold) cancelWave(); return }
        items.sort(function(a,b) { return a.cx-b.cx })
        // During the remove/insert gap keep the complete previously presented
        // row, so neighbours do not jump into the vacated launcher's space.
        if (hold && waveSlots.some(function(slot) {
            return slot && now-slot.lastSeen < 180 && !items.some(function(item) {
                return item.art === slot.sourceArt || (sameWaveKey(slot.appKey,item.art.appKey)
                    && Math.abs(slot.nativeCenter-item.cx) <= Math.max(1,item.pitch)*1.1)
            })
        })) return
        var target = waveContainer.mapToGlobal(waveX,0).x
        var near=false
        for (var z=0;z<items.length;++z) if (Math.abs(target-items[z].cx)<items[z].pitch) near=true
        var pointerActive = waveActive && near
        // Bridge invalid/absent pointer positions during the native click.
        // Freeze focus only briefly; genuine pointer movement resumes afterwards.
        var clickBridge = hold && !pointerActive
        var active = pointerActive || clickBridge
        if (!active && waveStrength <= .012) { cancelWave(); return }
        var dt=waveTime ? Math.min(50,Math.max(1,now-waveTime)) : 16
        waveTime=now
        var ease=1-Math.exp(-dt/55)
        if (pointerActive && now >= waveFocusHoldUntil) {
            if (waveStrength <= .012) waveFocus=target
            else waveFocus+=(target-waveFocus)*ease
            if (Math.abs(target-waveFocus)<.05) waveFocus=target
        }
        waveStrength+=((active?1:0)-waveStrength)*ease
        if (active && waveStrength>.999) waveStrength=1
        waveAbove=waveRoot.plasmoid.location !== PlasmaCore.Types.TopEdge
        // Fixed window extent throughout a normal hover: avoid moving/resizing
        // the Wayland surface for each animation frame. Use actual screen bounds.
        var left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity,maxPitch=1
        for (var t=0;t<items.length;++t) {
            var v=items[t], ext=v.h*v.extra*.7+18
            left=Math.min(left,v.cx-v.w*v.extra/2); right=Math.max(right,v.cx+v.w*v.extra/2)
            top=Math.min(top,v.y-(waveAbove?ext:8)); bottom=Math.max(bottom,v.y+v.h+(waveAbove?8:ext))
            maxPitch=Math.max(maxPitch,v.pitch)
        }
        left=Math.max(screen.x,Math.floor(left-maxPitch*2.5)); right=Math.min(screen.x+screen.width,Math.ceil(right+maxPitch*2.5))
        top=Math.max(screen.y,Math.floor(top)); bottom=Math.min(screen.y+screen.height,Math.ceil(bottom))
        if (right-left<1 || bottom-top<1) { cancelWave(); return }
        // Keep the compositor surface at the same position/size throughout
        // activation. Enlarge only when real geometry needs more room, never
        // shrink/reposition for a temporary missing launcher during a click.
        if (hold && waveRect.x >= screen.x && waveRect.y >= screen.y
                 && waveRect.x+waveRect.width <= screen.x+screen.width
                 && waveRect.y+waveRect.height <= screen.y+screen.height) {
            left=waveRect.x; right=waveRect.x+waveRect.width
            top=waveRect.y; bottom=waveRect.y+waveRect.height
        } else if (waveShowing) {
            left=Math.max(screen.x,Math.min(left,waveRect.x))
            right=Math.min(screen.x+screen.width,Math.max(right,waveRect.x+waveRect.width))
            top=Math.max(screen.y,Math.min(top,waveRect.y))
            bottom=Math.min(screen.y+screen.height,Math.max(bottom,waveRect.y+waveRect.height))
        }
        var rect=Qt.rect(left,top,right-left,bottom-top)
        var changed=rect.x!==waveRect.x || rect.y!==waveRect.y || rect.width!==waveRect.width || rect.height!==waveRect.height
        // A launcher becoming a startup/window can change the native bounds.
        // Update the existing surface instead of hiding and reopening it.
        if (changed) waveRect=rect
        var placements=wavePositions(items,waveFocus,waveStrength,left+1,right-1)
        waveLayout=items.map(function(a,i) { return {art:a.art,x:placements[i].cx-left-a.w/2,y:a.y-top,scale:placements[i].scale} })
        if (typeof waveWindowIdle !== "undefined") waveWindowIdle.stop()
        if (!waveWindow) {
            try { waveWindow=waveDialogComponent.createObject(motion) }
            catch (e) { console.warn("PARS_MOTION Dock Wave overlay:",e); waveFailed=true; cancelWave(); return }
            if (!waveWindow) { waveFailed=true; cancelWave(); return }
            console.info("PARS_MOTION_WAVE_SURFACE_CREATED")
        }
        syncWaveSlots(items, placements, now, left, top, hold)
        if (!waveShowing || changed) {
            if (!(waveWindow.flags & Qt.WindowTransparentForInput)) {
                console.warn("PARS_MOTION Dock Wave: transparent input flag unavailable")
                waveFailed=true; cancelWave(); return
            }
            waveWindow.x=left; waveWindow.y=top
            waveShownAt=now
            waveShowing=true
        } else if (now-waveShownAt>750 && (!waveWindow.presented || !waveWindow.visible || Math.abs(waveWindow.x-left)>2 || Math.abs(waveWindow.y-top)>2)) {
            console.warn("PARS_MOTION Dock Wave: overflow surface unavailable; native icons restored")
            waveFailed=true; cancelWave()
        }
    }
    function updateFallbackFrame() {
        var previous=waveFocus, previousStrength=waveStrength
        try {
            updateWave()
            fallbackFrameDemand=fallbackWaveBusy && waveShowing && (waveStrength<.999
                || Math.abs(waveFocus-previous)>.025 || Math.abs(waveStrength-previousStrength)>.0005)
        } catch (e) {
            console.warn("PARS_MOTION Dock Wave:",e)
            waveFailed=true; cancelWave(); fallbackFrameDemand=false
        }
    }
    FrameAnimation {
        id: fallbackClock
        running: motion.fallbackWaveBusy && motion.fallbackFrameDemand
        onTriggered: motion.updateFallbackFrame()
    }
    Timer {
        interval: 64; repeat: true
        running: motion.fallbackWaveBusy && !fallbackClock.running
        onTriggered: motion.updateFallbackFrame()
    }
    Component {
        id: waveCloneComponent
        ParsMotionTask {
            overflowReplica: true
            motionState: motion
            inPanel: true
            visible: false
            property Item sourceArt: null
            property real nativeCenter: 0
            property double lastSeen: 0
            property bool presentedOnce: false
            property real globalLeft: 0
            property real globalTop: 0
            transformOrigin: motion.waveAbove ? Item.Bottom : Item.Top
        }
    }
    Component {
        id: waveDialogComponent
        PlasmaCore.Dialog {
            id: waveDialog
            // Qt's Wayland backend installs an empty input region for
            // WindowTransparentForInput. The original panel handles all clicks.
            type: PlasmaCore.Dialog.Tooltip
            location: PlasmaCore.Types.Floating
            backgroundHints: PlasmaCore.Dialog.NoBackground
            flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
            color: "transparent"
            hideOnWindowDeactivate: false
            property bool presented: false
            onVisibleChanged: if (!visible) {
                presented=false
                if (motion.waveShowing) console.info("PARS_MOTION_WAVE_SURFACE_HIDDEN_DURING_HOVER")
            }
            onFrameSwapped: if (visible) {
                motion.markWavePresented()
                if (!presented) presented=true
            }
            visible: motion.waveShowing
            width: motion.waveRect.width
            height: motion.waveRect.height
            property alias cloneHost: overlayHost
            mainItem: Item {
                id: overlayHost
                width: motion.waveRect.width
                height: motion.waveRect.height
            }
        }
    }
    property bool initialized: false
    property bool folderOpen: false
    property bool terminalOpen: false
    property bool settingsOpen: false
    readonly property color accent: prefs.colorFor("hover", prefs.accent)
    readonly property color terminalColor: prefs.colorFor("terminal", prefs.accent)
    readonly property color settingsColor: prefs.colorFor("settings", prefs.accent)
    readonly property bool settingsCustomColor: prefs.colorFor("settings", "") !== ""
    readonly property color folderColor: prefs.folderColor
    function artworkFor(key) { return prefs.artworkFor(key) }
    function duration(ms) { return prefs.duration(ms) }
    property string terminalStyle: "dock"
    function terminalDuration(opening) {
        var times=({dock:[420,350],trace:[460,380],fold:[510,420],relay:[560,430],roll:[480,380],focus:[500,400],reference:[420,360]})
        return duration((times[terminalStyle] || times.dock)[opening?0:1])
    }
    readonly property string settingsStyle: prefs.gearStyle
    readonly property string waveStyle: prefs.waveStyle
    ParsMotionPrefs { id: prefs; readPalette: motion.folderEnabled; readGear: motion.settingsEnabled; readWaveStyle: motion.hoverEnabled; readTerminalStyle: motion.terminalEnabled; deferAppearanceRead: terminalMotion.running || (motion.folderProgress>0 && motion.folderProgress<1) || (motion.settingsProgress>0 && motion.settingsProgress<1) }
    property bool folderLaunchPending: false
    property bool terminalLaunchPending: false
    property bool settingsLaunchPending: false
    Timer { id: folderLaunchTimeout; interval: 1800; onTriggered: motion.folderLaunchPending = false }
    Timer { id: terminalLaunchTimeout; interval: 1800; onTriggered: motion.terminalLaunchPending = false }
    Timer { id: settingsLaunchTimeout; interval: 1800; onTriggered: motion.settingsLaunchPending = false }
    property real folderProgress: folderOpen || folderLaunchPending ? 1 : 0
    readonly property bool terminalTargetOpen: terminalOpen || terminalLaunchPending
    property real terminalProgress: 0
    property real settingsProgress: settingsOpen || settingsLaunchPending ? 1 : 0
    Behavior on folderProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration((motion.folderOpen || motion.folderLaunchPending) ? 480 : 380); easing.type: Easing.InOutCubic } }
    // Keep the same timeline on rapid reversal, with distance-scaled duration.
    function syncTerminalMotion(animate) {
        if (!terminalMotion) return
        var target=terminalTargetOpen ? 1 : 0
        var continuing=terminalMotion.running
        terminalMotion.stop()
        if (!continuing || !animate || !terminalActive) terminalStyle=prefs.terminalStyle
        var ms=Math.round(terminalDuration(terminalTargetOpen)*Math.abs(target-terminalProgress))
        if (!initialized || !animate || !terminalActive || ms<=0) { terminalProgress=target;terminalStyle=prefs.terminalStyle;return }
        terminalMotion.from=terminalProgress;terminalMotion.to=target;terminalMotion.duration=ms;terminalMotion.start()
    }
    onTerminalTargetOpenChanged: syncTerminalMotion(true)
    onTerminalActiveChanged: syncTerminalMotion(false)
    NumberAnimation { id:terminalMotion;target:motion;property:"terminalProgress";easing.type:Easing.Linear;onFinished:motion.terminalStyle=prefs.terminalStyle }
    Connections { target:prefs;function onTerminalStyleChanged(){if(!terminalMotion.running)motion.terminalStyle=prefs.terminalStyle} }
    Behavior on settingsProgress { enabled: motion.initialized; NumberAnimation { duration: motion.duration(motion.settingsStyle === "classic" ? ((motion.settingsOpen || motion.settingsLaunchPending) ? 480 : 380) : 1250); easing.type: Easing.InOutCubic } }
    function scan() {
        var m = taskModel
        if (!m) return
        var f = false, t = false, s = false
        try {
            for (var i = 0; i < m.count; i++) {
                var idx = m.makeModelIndex(i)
                var opened = m.data(idx, TaskManager.AbstractTasksModel.IsWindow) || m.data(idx, TaskManager.AbstractTasksModel.IsGroupParent) || m.data(idx, TaskManager.AbstractTasksModel.IsStartup)
                if (!opened) continue
                var key = String(m.data(idx, TaskManager.AbstractTasksModel.AppId)) + " " + String(m.data(idx, TaskManager.AbstractTasksModel.LauncherUrlWithoutIcon))
                if (/(^|[^a-z0-9])dolphin([^a-z0-9]|$)/i.test(key)) f = true
                if (/(^|[^a-z0-9])konsole([^a-z0-9]|$)/i.test(key)) t = true
                if (/(^|[^a-z0-9])systemsettings([^a-z0-9]|$)/i.test(key)) s = true
                if (f && t && s) break
            }
        } catch (e) {
            console.warn("PARS_MOTION task model:", e)
            return
        }
        folderOpen = f; terminalOpen = t; settingsOpen = s
        // Set confirmed state before clearing anticipation: progress target
        // remains 1 throughout startup -> real window handoff.
        if (f) { folderLaunchPending = false; folderLaunchTimeout.stop() }
        if (t) { terminalLaunchPending = false; terminalLaunchTimeout.stop() }
        if (s) { settingsLaunchPending = false; settingsLaunchTimeout.stop() }
        if(!initialized) { initialized=true; syncTerminalMotion(false) }
    }
    // Coalesce bursts without restarting a one-shot on every signal. A
    // continuously changing task model can no longer postpone scans forever.
    function queueScan() { if (!scanTimer.running) scanTimer.start() }
    Timer { id: scanTimer; interval: 40; repeat: false; onTriggered: motion.scan() }
    Connections {
        target: motion.taskModel
        ignoreUnknownSignals: true
        function onCountChanged() { motion.queueScan() }
        function onDataChanged() { motion.queueScan() }
        function onRowsInserted() { motion.queueScan() }
        function onRowsRemoved() { motion.queueScan() }
        function onRowsMoved() { motion.queueScan() }
        function onModelReset() { motion.queueScan() }
        function onLayoutChanged() { motion.queueScan() }
    }
    onTaskModelChanged: if (scanTimer) motion.queueScan()
    Component.onCompleted: {
        scanTimer.start()
        console.warn("PARS_MOTION_TASK_WAVE_READY v12")
    }
}
