// Developer-side simulation of the actual QML JavaScript. No Qt or KWin claims.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname,'../pars_motion/qml/ParsMotionState.qml'),'utf8');
function extract(name) {
    const start=source.indexOf('function '+name+'(');
    assert.ok(start>=0,name);
    let open=source.indexOf('{',start),depth=0;
    for(let i=open;i<source.length;i++) {
        if(source[i]==='{')depth++;
        else if(source[i]==='}' && --depth===0)return source.slice(start,i+1);
    }
    throw Error(name);
}
let now=10000,checks=0;
const ctx={console, Date:{now:()=>now}, Math, isFinite,
    Qt:{rect:(x,y,width,height)=>({x,y,width,height}),WindowTransparentForInput:1},
    PlasmaCore:{Types:{TopEdge:0}},PlasmaExtras:{Menu:{Open:1}},
    TaskManager:{AbstractTasksModel:{AppId:0,LauncherUrlWithoutIcon:1,IsWindow:2,IsGroupParent:3,IsStartup:4}}};
const container={mapToGlobal:(x,y)=>({x,y})};
const task={parent:container,width:44,contextMenu:null};
const a={inPanel:true,visible:true,nativeTask:task,width:36,height:36,terminal:false,folder:true,settings:false,launcher:true,appKey:"org.kde.dolphin applications:org.kde.dolphin.desktop",decoration:"folder",mapToGlobal:()=>({x:282,y:600})};
const b={...a,nativeAudioBadge:{visible:true,opacity:.7},audioMuted:true,nativeTask:{...task},folder:false,appKey:"org.kde.konsole applications:org.kde.konsole.desktop",decoration:"terminal",mapToGlobal:()=>({x:326,y:600})};
function timer(){return {running:false,restart(){this.running=true},stop(){this.running=false}}}
const wnd={flags:1,x:172,y:566,visible:true,presented:true,cloneHost:{}};
let created=0,destroyed=0;
const waveCloneComponent={createObject(){created++;return {artworkReady:true,presentedOnce:false,visible:false,appKey:'',sourceArt:null,destroy(){destroyed++;this.destroyed=true}}}};
Object.assign(ctx,{panelWaveOwner:null,waveRoot:{plasmoid:{containment:{screenGeometry:{x:0,y:0,width:1000,height:700}},location:1}},waveContainer:container,waveArts:[a,b],waveLayout:[],waveSlots:[],waveCloneComponent,waveActivationUntil:0,waveFocusHoldUntil:0,waveTracking:true,waveEligible:true,waveFailed:false,waveShowing:false,waveActive:true,waveX:300,waveStrength:0,waveFocus:300,waveTime:0,waveShownAt:0,wavePressUntil:0,waveClickUntil:0,wavePressedArt:null,waveRect:ctx.Qt.rect(0,0,1,1),waveWindow:wnd,initialized:true,folderOpen:false,terminalOpen:false,settingsOpen:false,folderLaunchPending:false,terminalLaunchPending:false,settingsLaunchPending:false,folderLaunchTimeout:timer(),terminalLaunchTimeout:timer(),settingsLaunchTimeout:timer()});
vm.createContext(ctx);
vm.runInContext(['noteWavePress','noteActivation','unregisterWaveArt','cancelWave','waveWeight','wavePositions','placementFor','waveKeys','sameWaveKey','syncPanelCopy','syncIndicator','clearWaveSlots','presentedSlotFor','markWavePresented','syncWaveSlots','updateWave','scan'].map(extract).join('\n'),ctx);
function tick(ms=16){now+=ms;ctx.updateWave();if(ctx.waveShowing)ctx.markWavePresented()}
function check(cond,msg){assert.ok(cond,msg);checks++}
for(let i=0;i<30;i++)tick();
check(ctx.waveShowing && ctx.waveStrength>.99,'hover reaches near-full strength');
const before=ctx.placementFor(a).scale;
const oldSlot=ctx.waveSlots[0], otherSlot=ctx.waveSlots[1];
check(created===2 && ctx.presentedSlotFor(a),'two independent replicas are presented');
check(otherSlot.replicaAudioOpacity===.7&&otherSlot.audioMuted,'audio badge copies native fade and mute state');
b.nativeAudioBadge.opacity=.3;b.audioMuted=false;tick();check(otherSlot.replicaAudioOpacity===.3&&!otherSlot.audioMuted,'live audio state refreshes');
b.nativeAudioBadge.visible=false;tick();check(otherSlot.replicaAudioOpacity===0,'native hidden badge disappears from replica');
ctx.noteWavePress(a,true);ctx.waveActive=false;tick();
check(ctx.waveShowing && ctx.placementFor(a).scale>=before-1e-6,'mouse press and transient hover loss never shrink');
check(!ctx.folderLaunchPending,'press alone does not anticipate launch');
ctx.noteWavePress(a,false);ctx.noteActivation(a);tick();
check(ctx.folderLaunchPending && ctx.folderLaunchTimeout.running,'accepted click starts custom animation');
ctx.waveEligible=false;tick();
check(ctx.waveShowing && ctx.waveSlots[0]===oldSlot,'transient row layout change retains displayed magnification');
ctx.waveEligible=true;ctx.waveActive=true;ctx.waveX=0;tick();
check(ctx.waveShowing && ctx.placementFor(a).scale>=before-1e-6,'invalid pointer coordinates are bridged without shrinking');
ctx.waveActive=false;ctx.waveX=300;
check(ctx.waveShowing && ctx.placementFor(a).scale>=before-1e-6,'click release preserves enlarged size');
ctx.taskModel={count:1,makeModelIndex:()=>0,data:(_idx,role)=>['org.kde.dolphin','applications:org.kde.dolphin.desktop',false,false,true][role]};
ctx.scan();
check(ctx.folderOpen && !ctx.folderLaunchPending && !ctx.folderLaunchTimeout.running,'confirmed startup keeps target open');
// Real task-model gap: remove a pinned launcher for a frame, then insert startup.
ctx.unregisterWaveArt(a);tick();
check(ctx.waveSlots[0]===oldSlot && oldSlot.visible && !oldSlot.destroyed,'removed launcher keeps its enlarged artwork');
check(ctx.waveSlots[1]===otherSlot && created===2 && destroyed===0,'unrelated icon does not get recreated');
const replacement={...a,appKey:' applications:org.kde.dolphin.desktop',decoration:null,launcher:false,starting:true};
ctx.waveArts=[replacement,b];
check(ctx.presentedSlotFor(replacement),'matching replacement native icon is suppressed before the next tick');
tick();
check(ctx.waveSlots[0]===oldSlot && oldSlot.sourceArt===replacement,'startup adopts the existing replica');
check(oldSlot.decoration==='folder' && oldSlot.starting,'empty startup decoration preserves last good icon');
check(oldSlot.scale>=before-1e-6 && ctx.waveSlots[1]===otherSlot,'no scale reset and no neighbour recreation');
const windowTask={...replacement,starting:false,decoration:'folder-open'};
ctx.unregisterWaveArt(replacement);tick();ctx.waveArts=[windowTask,b];tick();
check(ctx.waveSlots[0]===oldSlot && oldSlot.sourceArt===windowTask && !oldSlot.starting,'window adopts same replica without reload');
check(created===2 && destroyed===0,'entire click to window handoff keeps both original replicas');
// Move native bounds, as can happen when launchers turn into windows.
b.mapToGlobal=()=>({x:330,y:600});tick();
check(ctx.waveShowing && ctx.waveWindow===wnd && ctx.placementFor(windowTask).scale>=before-1e-6,'geometry change reuses visible surface');
ctx.waveActive=true;ctx.waveX=348;tick(120);
check(ctx.waveFocus>300,'live pointer position takes precedence over click grace');
ctx.waveActive=false;tick(1300);
check(ctx.waveShowing && ctx.waveStrength>0 && ctx.waveStrength<1,'leaving after grace eases down');
for(let i=0;i<25;i++)tick();
check(!ctx.waveShowing && ctx.waveStrength===0,'normal artwork returns after easing');
ctx.waveActive=true;for(let i=0;i<20;i++)tick();
ctx.noteWavePress(windowTask,true);ctx.noteWavePress(windowTask,false);
check(!ctx.folderLaunchPending,'canceled press never launches animation');
ctx.waveTracking=false;tick();
check(!ctx.waveShowing && ctx.wavePressUntil===0 && ctx.waveClickUntil===0 && ctx.waveSlots.length===0,'drag/unsupported panel cancels hold');
console.log(`${checks}/${checks} simulated QML JavaScript transition checks passed (not live Qt/Wayland).`);
