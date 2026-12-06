"""v0.1.92 frame scheduling and launcher handoff; no real FPS claim."""
from pathlib import Path
import shutil
import subprocess
import unittest
from pars_motion import patches

PANEL=patches.qml('ParsMotionPanelWave.qml').decode()
STATE=patches.qml('ParsMotionState.qml').decode()
LAUNCHER=patches.qml('ParsMotionLauncher.qml').decode()
GEAR=patches.qml('ParsMotionGear.qml').decode()


def extract(source, name):
    start=source.index('function '+name+'(')
    pos=source.index('{',start); depth=0
    for i in range(pos,len(source)):
        if source[i]=='{':depth+=1
        elif source[i]=='}':
            depth-=1
            if depth==0:return source[start:i+1]
    raise AssertionError(name)


class PanelFrameMotionTests(unittest.TestCase):
    def js(self,source,names,body):
        funcs='\n'.join(extract(source,n) for n in names)
        if not shutil.which('node'):
            self.assertTrue(funcs);return
        proc=subprocess.run(['node','-e','const assert=require("node:assert/strict");\n'+funcs+'\n'+body],capture_output=True,text=True,timeout=12)
        self.assertEqual(proc.returncode,0,proc.stderr)

    def test_render_clock_does_not_drop_high_refresh_frames(self):
        self.js(PANEL,['runTick'],'''
let now=1000;Date.now=()=>now;
let ticking=false,lastRunAt=0,frameDemand=false,waveFocusX=0,trayLocalX=0,trayLocalY=0,frames=0,lastFrameAt=0;
function tick(){frames++;runTick(true)} // reentrancy must still be suppressed
function motionNeedsFrame(){return true}
function stop(e){throw Error(e)}
for (let hz of [60,90,120,144,165,240]) {
    let before=frames;
    for(let i=0;i<hz;i++){now+=1000/hz;runTick(true)}
    assert.equal(frames-before,hz);
}
let before=frames;now+=1;runTick(false);assert.equal(frames,before);
now+=9;runTick(false);assert.equal(frames,before+1);
assert.equal(ticking,false);assert.equal(frameDemand,true);
''')

    def test_active_frame_clock_rests_when_settled_and_resumes(self):
        self.js(PANEL,['motionNeedsFrame','wavePollDelay'],'''
let safe=true,blockedUntilExit=false,retryAfter=0,lastWakeAt=0,group=null,presented=false,strength=0,trayLocalAmount=0;
assert.equal(motionNeedsFrame(1000,false),false);
assert.equal(wavePollDelay(false),500);
lastWakeAt=1000;assert.equal(motionNeedsFrame(1010,false),true);
assert.equal(motionNeedsFrame(1141,false),false);
group={};assert.equal(motionNeedsFrame(1200,false),true);
presented=true;strength=.4;assert.equal(motionNeedsFrame(1300,false),true);
strength=1;assert.equal(motionNeedsFrame(1300,false),false);
assert.equal(motionNeedsFrame(1300,true),true);
strength=.6;assert.equal(motionNeedsFrame(1300,false),true);
group=null;trayLocalAmount=.5;assert.equal(motionNeedsFrame(1300,false),true);
trayLocalAmount=1;assert.equal(motionNeedsFrame(1300,false),false);
assert.equal(motionNeedsFrame(1300,true),true);
retryAfter=1600;assert.equal(motionNeedsFrame(1300,true),false);
blockedUntilExit=true;assert.equal(motionNeedsFrame(1700,true),false);
blockedUntilExit=false;safe=false;assert.equal(motionNeedsFrame(1800,true),false);
''')

    def test_native_pointer_event_does_not_duplicate_frame_or_scan_during_morph(self):
        self.js(PANEL,['wake'],'''
let now=1000;Date.now=()=>now;
let safe=true,frameDemand=false,wakePending=false,group=null,launcherSafe=true,lastWakeAt=0,hot=true,lastFrameAt=0,lastTick=0,trayLocalAmount=0,trayLocalTime=0;
let frameClock={running:true},queue=[],calls=[];
let Qt={callLater(fn){queue.push(fn)}};
function launcherWorkDeferred(){return hot}
function pointerPosition(){return null}
function syncLauncher(){calls.push("launcher")}
function refreshTrayObservers(){calls.push("tray")}
function runTick(){calls.push("tick")}
function stop(e){throw Error(e)}
for(let i=0;i<200;i++)wake();assert.equal(queue.length,1);assert.equal(frameDemand,true);
queue.shift()();assert.deepEqual(calls,[]);
now+=20;hot=false;wake();queue.shift()();assert.deepEqual(calls,["launcher","tray"]);
now+=20;frameClock.running=false;wake();queue.shift()();assert.deepEqual(calls,["launcher","tray","launcher","tray","tick"]);
''')

    def test_native_expansion_is_immediate_idempotent_and_geometry_free(self):
        self.js(PANEL,['launcherExpanded','syncLauncherExpansion','launcherWorkDeferred','syncLauncher'],'''
let now=1000;Date.now=()=>now;let reports=[],scans=0;
let compact={},app={compactRepresentationItem:compact,plasmoid:{expanded:false,pluginName:"kickoff"}};
let launcherSafe=true,launcherTargetApplet=app,launcherCompactItem=compact,lastLauncherGeometry=now;
let launcherArt={sourceItem:compact,opened:false,progress:0};
let launcherMotionHot=false,launcherMotionUntil=0;
function report(c,d){reports.push([c,d])}
function launcherApplet(){scans++;throw Error("unexpected topology traversal")}
let pointer={hovered:true},widgetHoverActive=true;
app.plasmoid.expanded=true;assert.equal(syncLauncherExpansion(),true);assert.equal(launcherArt.opened,true);
assert.equal(syncLauncherExpansion(),false);assert.equal(reports.length,1);
assert.equal(launcherWorkDeferred(1099),true);assert.equal(launcherWorkDeferred(1100),false);
launcherMotionHot=true;now=1500;for(let i=0;i<100;i++)syncLauncher(false);assert.equal(scans,0);
app.plasmoid.expanded=false;syncLauncher(false);assert.equal(launcherArt.opened,false);assert.equal(reports.length,2);
launcherMotionHot=false;now=1550;syncLauncher(false);assert.equal(scans,0);
app.compactRepresentationItem={};assert.equal(syncLauncherExpansion(),false);assert.equal(reports.length,2);
''')

    def test_task_fallback_rests_and_restarts(self):
        self.js(STATE,['updateFallbackFrame'],'''
let waveFocus=5,waveStrength=1,fallbackFrameDemand=true,fallbackWaveBusy=true,waveShowing=true,waveFailed=false,mode="settled";
function updateWave(){if(mode==="moving")waveFocus+=1;if(mode==="closing")waveStrength=.4;if(mode==="closed"){waveStrength=0;waveShowing=false;fallbackWaveBusy=false}if(mode==="error")throw Error("fixture")}
function cancelWave(){waveShowing=false;fallbackWaveBusy=false}
updateFallbackFrame();assert.equal(fallbackFrameDemand,false);
mode="moving";updateFallbackFrame();assert.equal(fallbackFrameDemand,true);
mode="closing";updateFallbackFrame();assert.equal(fallbackFrameDemand,true);
mode="closed";updateFallbackFrame();assert.equal(fallbackFrameDemand,false);
mode="error";updateFallbackFrame();assert.equal(waveFailed,true);assert.equal(fallbackFrameDemand,false);
''')

    def test_single_phase_and_native_mirror_fallback_contract(self):
        for needle in ('nativeMirrorEligible','nativeMirror.valid','!root.nativeMirrorReady',
                       'sourceItem: root.active && !root.externalOriginal ? root.sourceItem : null',
                       'hideSource: root.replacingNative','live: visible && !root.cacheableOriginal',
                       'externalProgress<0 || motion.running','motion.from=localProgress; motion.to=target'):
            self.assertIn(needle,LAUNCHER)
        self.assertIn('externalProgress: launcherArt.progress',PANEL)
        self.assertNotIn('onProgressChanged: artwork.requestPaint()',LAUNCHER)
        self.assertIn('width: parent.width * 8.1/32',GEAR)
        self.assertIn('opacity: .55*gear.progress',GEAR)
        self.assertNotIn('onProgressChanged()',GEAR)
        self.assertIn('!launcherWorkDeferred(now)',PANEL)
        self.assertIn('running: motion.fallbackWaveBusy && motion.fallbackFrameDemand',STATE)
        self.assertIn('running: motion.fallbackWaveBusy && !fallbackClock.running',STATE)
        self.assertIn('onPointChanged: if (hovered) parsPanelWave.wake()',patches.PANEL_WAVE_HOVER)
