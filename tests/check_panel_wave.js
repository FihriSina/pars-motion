// Execute the actual QML functions with mock native geometry and renderer.
// This validates JS coordination and fallback, not Qt or Wayland rendering.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const qml=fs.readFileSync(path.join(__dirname,'../pars_motion/qml/ParsMotionPanelWave.qml'),'utf8');
function extract(name){
 const start=qml.indexOf('function '+name+'(');assert.ok(start>=0,name);
 const open=qml.indexOf('{',start);let depth=0;
 for(let i=open;i<qml.length;i++){if(qml[i]==='{')depth++;if(qml[i]==='}'&&--depth===0)return qml.slice(start,i+1);}
 throw Error(name);
}
let now=10000,checks=0, captures=0,hides=0,restored=0,created=0;
function check(condition,label){assert.ok(condition,label);checks++}
const screen={x:0,y:0,width:1000,height:700};
function item(x,y,w,h,plugin,extras={}){
 return Object.assign({visible:true,children:[],width:w,height:h,mapToGlobal:(a,b)=>({x:x+a,y:y+b}),plasmoid:{pluginName:plugin},
 grabToImage(cb){captures++;cb({url:'image://mock/'+captures});return true}},extras);
}
const a=item(100,654,36,36,'art',{appKey:'a',nativeTask:item(96,650,44,44),panelWavePresented:false});
const b=item(144,654,36,36,'art',{appKey:'b',nativeTask:item(140,650,44,44),panelWavePresented:false,terminal:true});
let arts=[a,b], nativePointer=null;
const state={panelWaveOwner:null,suspended:false,suspendForPanelOverload(){this.suspended=true},panelTaskArts:()=>arts,panelPointerPosition:()=>nativePointer,
 sameWaveKey:(a,b)=>a===b,makePanelCopy(host,art){created++;return {artworkReady:true,sourceArt:art}},
 syncPanelCopy(copy,art){copy.sourceArt=art;copy.runningWindow=art.runningWindow}};
const tasks=item(95,650,95,44,'org.kde.plasma.icontasks',{parsMotionState:state});
const launcher=item(42,650,44,44,'org.kde.plasma.kickoff');
const widget=item(192,650,44,44,'widget');
const clock=item(240,650,82,44,'org.kde.plasma.digitalclock');
function container(app){return {isAppletContainer:true,visible:true,applet:app,width:app.width,height:app.height,mapToGlobal:app.mapToGlobal,parsMotionHover:{hovered:false,point:{position:{x:15,y:22}}}}}
let panelLayout={children:[launcher,tasks,widget,clock].map(container),mapToGlobal:(x,y)=>({x:x+42,y:y+650})};
let pointer={hovered:false,point:{position:{x:0,y:0}}};
let ctx={console,Date:{now:()=>now},Math,isFinite,panelLayout,pointer,screenRect:screen,safe:true,above:true,widgetHoverActive:true,
 wake(){},wave:{},launcherSafe:false,launcherMotionHot:false,launcherMotionUntil:0,launcherArt:{progress:0,opened:false},captureScale:1.7,slowFrames:false,lateFrames:0,healthyFrames:0,lastFrameAt:0,lastTrayObserverSync:0,lastTrayObserverDeepSync:0,retryAfter:0,captureInFlight:false,captureDeadline:0,captureSerial:0,orphanedReadbacks:0,trayPlacementPending:false,cachedGroups:[],groupScanAt:0,cachedTrayItems:[],trayScanAt:0,lastCopySync:0,lastLayoutAt:0,lastLayoutFocus:-1,lastLayoutStrength:-1,placementWorkspace:{result:[],scales:[],centers:[],half:[],weights:[],widths:[],gaps:[],minimums:[]},recentStarts:[],get frameInterval(){return 16},trayObservers:[],trayFocus:"",trayEventPoint:null,trayEventDelegate:null,trayEventSource:null,trayEventAt:0,trayLocalAmount:0,trayLocalX:0,trayLocalY:0,trayLocalTime:0,trayLiveReported:false,failedItems:[],claimedStates:[],reportThrottle:{},replicas:[],group:null,surface:null,extent:{},showing:false,presented:false,firstFrameSeen:false,presentationDirty:true,blockedUntilExit:false,generation:0,strength:0,waveFocusX:0,lastTick:0,shownAt:0,nextGrab:0,lastHover:0,startedAt:0,clickHoldUntil:0,modelGapAt:0,
 prefs:{duration:()=>140},Qt:{rect:(x,y,width,height)=>({x,y,width,height}),size:(width,height)=>({width,height}),WindowTransparentForInput:1},
 surfaceComponent:{createObject(){return {flags:1,host:{},get visible(){return ctx.showing}}}},
 replicaComponent:{createObject(_parent,props){return {...props,taskCopy:null,pending:false,skipped:false,replaced:false,result:null,requestedAt:0,capturedAt:0,scale:1,visible:true,failed:false,get liveArtwork(){return !!(this.iconSource||this.customTray||this.controlSource)},get ready(){return this.nativeTray|| (this.taskCopy?this.taskCopy.artworkReady:this.liveArtwork||!!this.result)},set imageUrl(url){this._imageUrl=url;if(url)ctx.presentationDirty=true},get imageUrl(){return this._imageUrl||""},destroy(){this.destroyed=true}}}},
 trayMouseBridgeComponent:{createObject(_parent,props){return {...props,destroy(){this.destroyed=true}}}},
 trayTransformComponent:{createObject(_parent,props){return {...props,attachedScale:true,magnification:1,shiftX:0,shiftY:0,destroy(){this.destroyed=true}}}},
 trayHoverComponent:{createObject(item){return {hovered:false,point:{position:{x:0,y:0}},destroy(){this.destroyed=true}}}},
 hiderComponent:{createObject(_parent,props){hides++;return {...props,destroy(){assert.equal(this.sourceItem,null);restored++}}}}
};
vm.createContext(ctx);
const names=['launcherWorkDeferred','geometryScanInterval','report','trayTargets','trayNativeMouseAreas','noteTrayEvent','forgetTrayEvent','refreshTrayObservers','destroyQmlObject','releaseTrayObserver','trayObserverNeedsScan','syncTrayObservers','pointInRect','nativeMousePosition','trayPointerPosition','pointerPosition','nativeRect','isTaskManager','trayItems','allLiveTrayItems','liveTrayGeometry','resetTrayTransforms','applyTrayTransform','updateLocalTray','nativeArtwork','isApplicationLauncher','liveIcon','customTrayArtwork','controlArtwork','launcherArtworkRect','launcherShadowRect','groups','hitGroup','sameGroup','sameLayout','claimTasks','releaseTasks','hasTask','noteTaskPress','noteTaskActivation','weight','positions','surfaceBounds','placementValueChanged','stop','suspendTaskFallback','start','capture','skipCapture','restoreSlot','finishPresentation','applyPlacements','observeFrame','tick'];
vm.runInContext(names.map(extract).join('\n'),ctx);
function tick(ms=16,present=true){now+=ms;ctx.tick();if(present&&ctx.showing){ctx.firstFrameSeen=true;ctx.finishPresentation()}}
check(ctx.geometryScanInterval(1000,false,false)===128,'moving geometry scan interval');
check(ctx.geometryScanInterval(1000,true,false)===256,'settled geometry scan interval');
ctx.clickHoldUntil=1001;check(ctx.geometryScanInterval(1000,false,false)===32,'click geometry scan interval');ctx.clickHoldUntil=0;
check(ctx.pointerPosition()===null,'idle pointer');
nativePointer={x:118,y:672};check(ctx.pointerPosition().x===118,'native task hover fallback');
let g=ctx.groups(screen);check(g.length===1&&g[0].items.length===5,'mixed tasks/widgets are one group');
check(g[0].items.filter(i=>i.taskState).length===2,'both task delegates recognized');
check(g[0].items[0].launcherPaint.width>0,'launcher receives virtual shadow geometry');
check(!g[0].items[3].launcherPaint,'ordinary applets are unchanged');
const paintedIcon=item(50,658,30,30,'icon',{paintedWidth:24,paintedHeight:20});
launcher.children=[paintedIcon];
let l=ctx.groups(screen)[0].items[0].launcherPaint;
check(l.width===24&&l.height===20&&l.x===11&&l.y===13,'launcher shadow uses actual painted icon dimensions');
launcher.children=[];
check(ctx.hitGroup(g,101,651)===g[0],'native hit area, not just artwork');
check(ctx.hitGroup(g,214,672)===g[0],'widget shares the same group');
ctx.launcherMotionHot=true;tick(16,false);check(captures===0,"launcher morph defers expensive readbacks while starting live copies");ctx.launcherMotionHot=false;
for(let i=0;i<10;i++)tick(16,false);check(state.panelWaveOwner===ctx.wave,'single owner claims native row');
check(created===2&&captures===3,'only generic widgets captured; task copies live');
check(ctx.replicas[0].launcherPaint.width>0,'launcher shadow geometry copied to independent layer');
check(!a.panelWavePresented&&!b.panelWavePresented&&hides===0,'no native hidden before frame');
ctx.finishPresentation();check(ctx.presented&&a.panelWavePresented&&b.panelWavePresented&&hides===3,'first frame hides originals');
for(let i=0;i<20;i++)tick();
check(ctx.replicas[1].scale>1.5&&ctx.replicas[2].scale>1,'application and neighbour magnification');
check(ctx.replicas[1].taskCopy.sourceArt===a,'copy owns live task art');
// Stable hover should scan less often and never repeat the same layout solve.
for(let i=0;i<50;i++)tick();
let scans=0,solves=0;const discover=ctx.groups,place=ctx.applyPlacements;
ctx.groups=function(...args){scans++;return discover(...args)};
ctx.applyPlacements=function(...args){solves++;return place(...args)};
for(let i=0;i<64;i++)tick();
check(scans>=3&&scans<=4,'stable hover uses 256 ms discovery rather than render-rate discovery');
check(solves===0,'stationary geometry does not rerun the solver');
// Settled maintenance deliberately uses a 64 ms timer. Its cadence is not a
// missed render frame and must never put a healthy overlay into overload mode.
for(let i=0;i<20;i++) {now+=64;ctx.tick(false);ctx.finishPresentation()}
check(ctx.presented&&!ctx.slowFrames&&ctx.lastFrameAt===0,'settled maintenance does not trigger false overload fallback');
clock.width+=2;for(let i=0;i<18;i++)tick();
check(solves>=1&&ctx.replicas[4].width===84,'actual native geometry changes invalidate the layout');
clock.width-=2;for(let i=0;i<18;i++)tick();
scans=0;solves=0;
for(let i=0;i<16;i++){nativePointer={x:118+i*2,y:672};tick()}
check(scans>=2&&scans<=3&&solves>=10,'moving pointer uses 128 ms geometry discovery while animation remains frame-driven');
nativePointer={x:118,y:672};for(let i=0;i<50;i++)tick();
ctx.groups=discover;ctx.applyPlacements=place;

// A held click must not scan the entire panel every animation frame.
scans=0;ctx.groups=function(...args){scans++;return discover(...args)};
ctx.noteTaskPress(a,true);for(let i=0;i<64;i++)tick();
check(scans>=31&&scans<=33,'held native click scans about half as often, preserving motion');
ctx.groups=discover;
const copy=ctx.replicas[1].taskCopy, surface=ctx.surface;
ctx.noteTaskPress(a,true);nativePointer=null;tick();check(ctx.presented&&ctx.strength>.9,'press retains magnification');
ctx.noteTaskPress(a,false);check(ctx.noteTaskActivation(a),'accepted activation holds group');
arts=[b];tick();check(ctx.presented&&ctx.replicas[1].taskCopy===copy,'short model gap retains surface');
const replacement={...a,runningWindow:true,panelWavePresented:false};arts=[replacement,b];tick();
check(ctx.replicas[1].taskCopy===copy&&copy.sourceArt===replacement&&copy.runningWindow,'launcher replacement reuses live art and indicator state');
check(!a.panelWavePresented&&replacement.panelWavePresented,'native hide transfers to replacement');
nativePointer={x:214,y:672};for(let i=0;i<20;i++)tick();
check(ctx.surface===surface&&ctx.presented&&created===2,'cross-boundary hover retains same surface');
check(ctx.replicas[3].scale>1.5&&ctx.replicas[2].scale>1,'widget focus also magnifies nearby task');
clock.width+=2;for(let i=0;i<9;i++)tick();check(ctx.presented&&ctx.surface===surface,'small width changes no longer restart surface');
ctx.stop('test rollback');check(state.panelWaveOwner===null&&!replacement.panelWavePresented&&!b.panelWavePresented&&restored===3,'fallback restores originals and releases task owner');
check(!ctx.showing&&ctx.replicas.length===0,'fallback clears layer');
nativePointer=null;tick();check(!ctx.blockedUntilExit,'failure resets when pointer leaves');
// A native widget capture rejection must never strand a hidden task row.
widget.grabToImage=()=>false;nativePointer={x:118,y:672};for(let i=0;i<30;i++)tick();
check(state.panelWaveOwner===ctx.wave&&replacement.panelWavePresented,'live tasks stay presented despite unrelated capture failure');
let failed=ctx.replicas.find(s=>s.nativeItem===widget);check(failed&&failed.skipped&&!failed.hider,'failed native widget isolated; original not hidden');
check(!ctx.blockedUntilExit,'capture failure does not poison other icons');
// Geometry: extra width for Konsole, idle centers and non-overlap throughout.
const mixed=ctx.groups(screen)[0].items;
for(const amount of [0,.25,.5,.75,1]) for(const focus of [90,118,162,214]){
 const p=ctx.positions(mixed,focus,amount,0,1000);
 for(let i=0;i<mixed.length;i++){
  const a=mixed[i];check(p[i].scale>=1&&p[i].scale<=1.7,'scale bound');
  if(!amount)check(p[i].scale===1&&p[i].cx===a.cx,'idle position');
  if(i){const b=mixed[i-1],base=(a.w*a.extra+b.w*b.extra)/2+2;const overlap=Math.max(0,base-(a.cx-b.cx));check(p[i].cx-p[i-1].cx+1e-6>=(a.w*a.extra*p[i].scale+b.w*b.extra*p[i-1].scale)/2+2-overlap,'scaled spacing');}
 }
}
// Native tray delegates: distinct art, nested MouseArea fallback, and removal.
ctx.stop("");ctx.recentStarts=[];ctx.failedItems=[];ctx.blockedUntilExit=false;nativePointer=null;
widget.grabToImage=function(cb){captures++;cb({url:"image://mock/"+captures});return true};
const trayArt=item(342,654,24,36,'wifi');const trayCell=item(338,650,32,44,'trayCell',{iconContainer:trayArt,children:[]});
const trayArt2=item(376,654,24,36,'sound');const trayCell2=item(372,650,32,44,'trayCell2',{iconContainer:trayArt2,children:[]});
const compact=item(343,659,22,22,'compact',{parent:trayArt});trayCell.applet={compactRepresentationItem:compact};
const nested=item(339,651,30,42,'nativeMouse',{containsMouse:true,mouseX:12,mouseY:18,hoverEnabled:true});trayCell.children=[nested];
const rows=[{visible:true,item:trayCell},{visible:true,item:trayCell2}];const grid={visible:true,count:2,itemSize:24,itemAtIndex:i=>rows[i],parent:{children:[]}};
const tray=item(338,650,66,44,'org.kde.plasma.systemtray',{internalSystray:{visibleLayout:grid,oneRowOrColumn:true}});
panelLayout.children.push(container(tray));ctx.syncTrayObservers();check(ctx.trayObservers.length===2,'observe visible tray cells individually');
check(ctx.pointerPosition().x===351,'nested native MouseArea fallback supplies actual pointer');
// Multi-row layout uses native tray transforms; single-row uses overflow.
tray.internalSystray.oneRowOrColumn=false;
let trayGroup=ctx.groups(screen)[0];check(!trayGroup.items.some(v=>v.trayEntry),'multi-row tray stays outside combined overflow group');
for(let i=0;i<25;i++)tick();check(ctx.trayObservers[0].effect.magnification>1.3,'actual native wifi transform magnifies');
check(!ctx.group,'multi-row tray uses local transform without overflow');
nested.containsMouse=false;let h=ctx.trayObservers[1].handler;h.hovered=true;h.point.position={x:16,y:22};
for(let i=0;i<20;i++)tick();check(ctx.trayObservers[1].effect.magnification>1.3,'second tray artwork magnifies through passive observer');
check(ctx.trayFocus==='systemtray[1]','tray focus diagnostic');
nested.containsMouse=true;ctx.noteTrayEvent(trayCell,nested,{x:14,y:19});check(ctx.pointerPosition().x===353,'native position event wins over stale observer');
ctx.forgetTrayEvent(nested);nested.containsMouse=false;
ctx.stop("");check(ctx.trayObservers.every(o=>!o.effect||o.effect.magnification===1),'stop restores native transformations');
ctx.blockedUntilExit=true;for(let i=0;i<20;i++)tick();
check(!ctx.presented&&ctx.trayObservers[1].effect.magnification>1.3,'native fallback animates with overlay blocked');
check(ctx.trayObservers[0].effect.magnification>1.1,'fallback affects the neighbouring tray icon');
h.hovered=false;for(let i=0;i<30;i++)tick();check(ctx.trayObservers.every(o=>!o.effect||o.effect.magnification===1),'native fallback fades to idle');
ctx.stop("");const removed=ctx.trayObservers[1].handler;const removedEffect=ctx.trayObservers[1].effect;rows.pop();grid.count=1;ctx.syncTrayObservers();check(removed.destroyed&&ctx.trayObservers.length===1,'removed tray entry observer is released');check(removedEffect.destroyed,'removed delegate transform released');
// Full-height tray geometry cannot scale inside a Wayland panel window.
// The same native click cell is retained while the overflow copy is displayed.
ctx.stop("");ctx.recentStarts=[];ctx.failedItems=[];ctx.blockedUntilExit=false;
tray.internalSystray.oneRowOrColumn=true;grid.itemSize=44;trayCell.width=44;trayArt.width=44;trayArt.height=44;
let full=ctx.trayItems(tray)[0];check(full.trayEntry&&!full.nativeTray&&full.w===44,'full-height icon routes to overflow');
nested.containsMouse=true;nested.mouseX=20;nested.mouseY=20;
for(let i=0;i<35;i++)tick();
let fi=ctx.group.items.findIndex(v=>v.item===trayArt);let fullSlot=ctx.replicas[fi];
check(ctx.presented&&fullSlot.scale>1.4&&!!fullSlot.result&&!!fullSlot.hider,'full-height tray scales using captured overflow');
check(ctx.pointerPosition().x===359,'native tray hit cell still receives pointer');
ctx.stop("");check(fullSlot.result===null&&!fullSlot.imageUrl&&!fullSlot.hider,'overflow capture and native hide released');
nested.containsMouse=false;grid.itemSize=24;trayCell.width=32;trayArt.width=24;trayArt.height=36;
// Stalled GPU readback is bounded across successive overlay generations.
ctx.stop("");ctx.recentStarts=[];ctx.failedItems=[];ctx.blockedUntilExit=false;nativePointer={x:118,y:672};
let callback=null,queued=0;
const originalGrab=launcher.grabToImage;
launcher.grabToImage=cb=>{queued++;callback=cb;return true};
tick();check(ctx.captureInFlight&&queued===1,'one asynchronous GPU request outstanding');
for(let i=0;i<10;i++)tick();check(queued===1,'no second request while GPU is busy');
ctx.stop("");for(let i=0;i<10;i++)tick();check(queued===1&&ctx.group,'live-first surface can return while old GPU request outstanding');
const liveGroup=ctx.group;callback({url:'image://mock/stale'});check(!ctx.captureInFlight&&ctx.group===liveGroup,'stale callback unlocks without mutating new overlay');
launcher.grabToImage=originalGrab;
for(let i=0;i<30;i++)tick();check(ctx.presented,'surface recovers after old callback');
let before=captures;for(let i=0;i<60;i++)tick();check(captures-before<=5,'stable hover has bounded readbacks');
for(let i=0;i<5;i++)tick(80);check(ctx.slowFrames&&ctx.frameInterval===16,'late frames reduce maintenance, retain motion cadence');
for(let i=0;i<120;i++)tick();check(!ctx.slowFrames&&ctx.frameInterval===16,'healthy frames restore maintenance cadence');
for(let i=0;i<5;i++)tick(80);check(ctx.slowFrames,'repeated load re-enters maintenance mode');
for(let i=0;i<5;i++)tick(100);check(!ctx.group&&ctx.blockedUntilExit&&ctx.retryAfter>now,'sustained delay restores native panel and backs off');
check(state.panelWaveOwner===null&&!replacement.panelWavePresented,'watchdog releases native task artwork');
check(state.suspended,'watchdog prevents immediate creation of standalone task overflow');
nativePointer=null;ctx.stop("");ctx.retryAfter=0;ctx.slowFrames=false;ctx.recentStarts=[];ctx.blockedUntilExit=false;
ctx.launcherSafe=true;ctx.launcherArt=item(42,650,44,44,'morph',{active:true,sourceItem:launcher,progress:0,opened:false,artworkRect:ctx.Qt.rect(5,5,34,34)});ctx.launcherWaveCaptureReported=false;
nativePointer={x:65,y:672};for(let i=0;i<25;i++)tick();
let morph=ctx.replicas.find(s=>s.launcherMorph);check(ctx.presented&&morph,'launcher morph participates in optimized group');
// The live morph reads the shared timeline, rather than capturing each frame.
check(qml.includes('externalProgress: launcherArt.progress'),'live progress is bound to native timeline');
ctx.launcherArt.opened=true;ctx.launcherArt.progress=1;for(let i=0;i<20;i++)tick();check(ctx.replicas.includes(morph),'opened morph keeps its replica');
ctx.launcherArt.opened=false;ctx.launcherArt.progress=0;for(let i=0;i<20;i++)tick();check(ctx.replicas.includes(morph),'closed morph keeps its replica');
ctx.stop("");ctx.recentStarts=[];ctx.blockedUntilExit=false;
for(let i=0;i<3;i++){tick();ctx.stop("")}
tick();check(!ctx.group&&ctx.blockedUntilExit&&ctx.retryAfter>now,'rapid overlay rebuild loop blocked');
// A Control Station with native animated art must never enter the capture queue.
ctx.stop("");ctx.recentStarts=[];ctx.blockedUntilExit=false;ctx.retryAfter=0;ctx.slowFrames=false;
ctx.launcherSafe=false;ctx.captureInFlight=false;ctx.nextGrab=0;
const controlArt=item(192,650,44,44,'control-art',{isParsMotionControl:true,waveReplica:false,motionEnabled:true,ready:true,progress:0});
widget.plasmoid.pluginName='KdeControlStation';widget.children=[controlArt];
let controlGrabs=0;controlArt.grabToImage=widget.grabToImage=()=>{controlGrabs++;return false};
nativePointer={x:214,y:672};
let controlGroup=ctx.groups(screen).find(g=>g.items.some(v=>v.controlSource===controlArt));
check(!!controlGroup,'marked Control Station detected');
let controlEntry=controlGroup.items.find(v=>v.controlSource===controlArt);
check(controlEntry.hit.item===widget&&controlEntry.item===controlArt,'art only replaced, original hit target retained');
for(let i=0;i<45;i++)tick();
let cs=ctx.replicas.find(s=>s.controlSource===controlArt);
check(ctx.presented&&cs&&cs.liveArtwork&&cs.ready&&cs.hider,'live vector replica presented');
check(controlGrabs===0,'no Control Station GPU capture while hovered');
ctx.capture(cs,now);check(controlGrabs===0,'direct capture request refused');
for(let j=0;j<45;j++){controlArt.progress=j/44;tick()}
check(ctx.replicas.includes(cs)&&controlGrabs===0,'open animation retains same live replica without readback');
ctx.stop("");check(!cs.hider,'original vector restored on stop');
controlArt.motionEnabled=false;
check(!ctx.groups(screen).some(g=>g.items.some(v=>v.controlSource)),'disabled motion preserves native icon route');
controlArt.motionEnabled=true;controlArt.visible=false;
check(!ctx.groups(screen).some(g=>g.items.some(v=>v.controlSource)),'custom or hidden icon preserves native route');
check(qml.includes('mirrorSource: copy.controlSource'),'mirror uses the native phase and colors');
console.log(`${checks}/${checks} mixed-panel QML JavaScript checks passed (mock renderer, not Qt/Wayland).`);
