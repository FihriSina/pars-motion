    function pointerPosition() {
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
        if (!pointer.hovered || !panelLayout) return null
        var pt=pointer.point.position
        return isFinite(pt.x) && isFinite(pt.y) ? panelLayout.mapToGlobal(pt.x,pt.y) : null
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
            var r=(!excluded(cell.item.iconContainer) ? nativeRect(cell.item.iconContainer) : null) || cellRect
            if (r && cellRect) {
                r.hit=cellRect; r.pitch=Math.max(1,cellRect.w); r.plugin="systemtray["+i+"]"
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
        return result.filter(function(g) { return g.items.length>0 && g.items.length<=24 })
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
const assert=require('node:assert/strict');
let checks=0;
function check(condition,label){assert.ok(condition,label);checks++}
let failedItems=[], reports=[], stopped=0;
function report(code,detail){reports.push([code,detail])}
function stop(){stopped++}
function item(x,y,w,h,plugin,extras={}){return Object.assign({visible:true,width:w,height:h,mapToGlobal:(a,b)=>({x:x+a,y:y+b}),plasmoid:{pluginName:plugin}},extras)}
const screen={x:0,y:0,width:1920,height:1080};
const launcher=item(5,1032,44,44,'org.kde.plasma.kickoff');
const tasks=item(55,1032,840,44,'org.kde.plasma.icontasks');
const control=item(903,1032,44,44,'KdeControlStation');
const trayIcons=Array.from({length:8},(_,i)=>item(953+i*36,1040,28,28,'tray-icon'));
const cells=trayIcons.map((ico,i)=>({visible:true,item:item(949+i*36,1032,36,44,'tray-cell',{iconContainer:ico})}));
const grid={visible:true,count:8,itemAtIndex:i=>cells[i],parent:{children:[]}};
const tray=item(949,1032,300,44,'org.kde.plasma.systemtray',{internalSystray:{visibleLayout:grid,oneRowOrColumn:true}});
const clock=item(1255,1032,90,44,'org.kde.plasma.digitalclock');
function container(app){return {isAppletContainer:true,visible:true,applet:app,width:app.width,height:app.height,mapToGlobal:app.mapToGlobal,parsMotionHover:{hovered:false,point:{position:{x:10,y:15}}}}}
let panelLayout={children:[launcher,tasks,control,tray,clock].map(container),mapToGlobal:(x,y)=>({x:x+5,y:y+1032})};
let pointer={hovered:false,point:{position:{x:50,y:12}}};
check(pointerPosition()===null,'idle');
panelLayout.children[2].parsMotionHover.hovered=true;
check(pointerPosition().x===913,'native control hover works without root hover');
check(pointerPosition().y===1047,'native hover global y');
panelLayout.children[2].parsMotionHover.hovered=false;pointer.hovered=true;
check(pointerPosition().x===55,'layout hover fallback');
const gg=groups(screen);
check(gg.length===2,'separate native task group');
check(gg[0].items[0].item===launcher,'launcher detected');
check(gg[1].items.length===10,'control tray and clock detected separately');
check(hitGroup(gg,913,1047)===gg[1],'control hit');
check(hitGroup(gg,953,1050)===gg[1],'tray hit');
check(hitGroup(gg,15,1050)===gg[0],'launcher hit');
check(hitGroup(gg,200,1050)===null,'task wave excluded');
const lb=surfaceBounds(gg[0],screen);
check(lb.left===0 && lb.right>80,'launcher visual room despite neighboring task');
const lp=positions(gg[0].items,27,1,lb.left,lb.right);
check(lp[0].scale===1.7,'launcher reaches 70 percent growth');
markCaptureFailure({nativeItem:trayIcons[2],plugin:'tray[2]'},'test');
check(stopped===1&&reports.length===1,'failure isolated and logged');
const after=groups(screen);
check(after[1].items.some(a=>a.item===cells[2].item),'failed icon retries cell');
check(after[1].items.some(a=>a.item===control),'control survives other capture failure');
markCaptureFailure({nativeItem:cells[2].item,plugin:'tray[2]'},'test');
check(groups(screen).some(g=>g.items.some(a=>a.item===clock)),'other groups survive second failure');
for(let n=1;n<=14;n++) for(const pitch of [20,28,36,44,64]) for(const strength of [0,.1,.25,.5,.75,1]){
    const items=Array.from({length:n},(_,i)=>({x:5+i*pitch,y:1030,w:pitch-3,h:44,cx:5+i*pitch+(pitch-3)/2,pitch:pitch}));
    const b=surfaceBounds({items},screen);
    for(const focus of [items[0].cx,items[Math.floor(n/2)].cx,items[n-1].cx]){
        const p=positions(items,focus,strength,b.left,b.right);
        for(let i=0;i<n;i++){
            const a=items[i],g=p[i];
            check(g.scale>=1-1e-9&&g.scale<=1.7+1e-9,'uniform valid scale');
            if(!strength)check(g.cx===a.cx&&g.scale===1,'idle geometry');
            check(g.cx-a.w*g.scale/2>=b.left-1e-6&&g.cx+a.w*g.scale/2<=b.right+1e-6,'screen bounds');
            if(i){const prev=p[i-1],pa=items[i-1];check(g.cx-prev.cx+1e-6>=a.w*g.scale/2+pa.w*prev.scale/2,'no intra-group overlap');}
        }
    }
}
console.log('Extracted QML JavaScript checks:',checks,'passed (mock geometry and observers, not live Plasma)');
