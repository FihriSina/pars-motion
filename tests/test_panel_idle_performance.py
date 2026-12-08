"""Panel timing policy and coalescing; JS simulation is not live frame timing."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from pars_motion import patches

PANEL=patches.qml('ParsMotionPanelWave.qml').decode()
STATE=patches.qml('ParsMotionState.qml').decode()
TRAY=patches.qml('ParsMotionTray.qml').decode()

def function(source,name):
    start=source.index('function '+name+'(')
    pos=source.index('{',start); depth=0
    for i in range(pos,len(source)):
        if source[i]=='{':depth+=1
        elif source[i]=='}':
            depth-=1
            if depth==0:return source[start:i+1]
    raise AssertionError(name)

class IdlePanelPerformanceTests(unittest.TestCase):
    def js(self, source, names, script):
        funcs='\n'.join(function(source,name) for name in names)
        if not shutil.which('node'):
            self.assertTrue(funcs);return
        proc=subprocess.run(['node','-e','const assert=require("node:assert/strict");\n'+funcs+'\n'+script],capture_output=True,text=True,timeout=10)
        self.assertEqual(proc.returncode,0,proc.stderr)

    def test_adaptive_timer_contract(self):
        for marker in ('interval: wave.wavePollDelay(wave.waveBusy)', 'interval: wave.observerPollDelay(wave.waveBusy)', 'interval: wave.launcherPollDelay(wave.inputActive, launcherArt.opened, launcherArt.progress, !!wave.launcherTargetApplet)', 'readonly property int frameInterval: 16', 'onHoveredChanged: wave.wake()', 'function onExpandedChanged() { wave.syncLauncherExpansion() }', 'running: wave.safe && wave.waveBusy && wave.frameDemand', 'running: wave.safe && !frameClock.running'):
            self.assertIn(marker,PANEL)
        self.js(PANEL,['wavePollDelay','launcherPollDelay','observerPollDelay'],'''
const frameInterval=16;
assert.equal(wavePollDelay(false),500);assert.equal(wavePollDelay(true),64);
assert.equal(observerPollDelay(false),2500);assert.equal(observerPollDelay(true),750);
assert.equal(launcherPollDelay(false,false,0,true),250);
assert.equal(launcherPollDelay(false,true,1,true),150);
assert.equal(launcherPollDelay(false,false,.5,true),50);
assert.equal(launcherPollDelay(true,false,0,true),50);
assert.equal(launcherPollDelay(false,false,0,false),1000);
''')
    def test_tray_observer_cleanup_tolerates_parent_destroyed_objects(self):
        for marker in (
            'function destroyQmlObject(object)',
            'function releaseTrayObserver(observer)',
            'releaseTrayObserver(old)',
            'releaseTrayObserver(trayObservers[i])',
            'destroyQmlObject(previous)',
        ):
            self.assertIn(marker, PANEL)
        self.assertNotIn('old.handler.destroy()', PANEL)
        self.js(PANEL, ['destroyQmlObject', 'releaseTrayObserver'], r'''let events=[];
let observer={
  handler:{destroy(){throw new Error("parent already destroyed handler")}},
  bridges:[{destroy(){events.push("bridge")}}, {destroy(){throw new Error("already destroyed bridge")}}],
  areas:[1,2],
  effect:{destroy(){events.push("effect")}}
};
releaseTrayObserver(observer);
assert.deepEqual(events,["bridge","effect"]);
assert.equal(observer.handler,null);
assert.deepEqual(observer.bridges,[]);
assert.deepEqual(observer.areas,[]);
assert.equal(observer.effect,null);
assert.equal(destroyQmlObject(null),false);
assert.equal(destroyQmlObject({destroy(){return true}}),true);
''')

    def test_tray_observer_deep_scan_is_skipped_when_topology_is_stable(self):
        self.assertIn('syncTrayObservers(!!force)', PANEL)
        self.assertIn('trayObserverNeedsScan(targets,trayObservers,!!force,now,lastTrayObserverDeepSync)', PANEL)
        self.js(PANEL, ['trayObserverNeedsScan'], r'''const a={},b={},c={};
const targets=[a,b], observers=[{item:a},{item:b}];
assert.equal(trayObserverNeedsScan(targets,observers,false,1000,0),true);
assert.equal(trayObserverNeedsScan(targets,observers,false,2000,1000),false);
assert.equal(trayObserverNeedsScan([a,c],observers,false,2100,1000),true);
assert.equal(trayObserverNeedsScan(targets,observers,false,4000,1000),true);
assert.equal(trayObserverNeedsScan(targets,observers,true,1100,1000),true);
assert.equal(trayObserverNeedsScan(targets,observers,false,900,1000),true);
''')

    def test_qml_observer_error_diagnostic_is_bounded_and_keeps_stack(self):
        self.js(PANEL,['diagnosticError'],r'''const stack="TypeError: observer failed\n at syncTrayObservers (ParsMotionPanelWave.qml:280)\n at refreshTrayObservers (ParsMotionPanelWave.qml:250)\n at Timer.onTriggered (ParsMotionPanelWave.qml:1340)\nextra";
const detail=diagnosticError({stack});
assert.ok(detail.includes("TypeError: observer failed"));
assert.ok(detail.includes("ParsMotionPanelWave.qml:280"));
assert.ok(detail.length<=800);
assert.equal(diagnosticError("plain failure"),"plain failure");
''')

    def test_disappearing_native_item_blocks_overlay_rebuild_until_pointer_exit(self):
        self.assertIn('var detail="native item disappeared plugin="+s.plugin+" index="+i',PANEL)
        self.assertIn('stop(detail); return',PANEL)
        self.assertIn('if (reason) {\n            blockedUntilExit=true',PANEL)
        self.assertIn('if (blockedUntilExit) { if (!hit) blockedUntilExit=false; return }',PANEL)

    def test_frame_health_diagnostics_report_measured_gaps(self):
        self.assertIn('report("FRAME_DELAY","gap_ms="+Math.round(gap)+" action=native_restore")',PANEL)
        self.assertIn('report("FRAME_HEALTH","slow=true gap_ms="+Math.round(gap)+" late_frames="+lateFrames)',PANEL)
        self.assertIn('report("FRAME_HEALTH","sustained_delay gap_ms="+Math.round(gap)+" action=native_restore")',PANEL)
        self.js(PANEL,['observeFrame'],r'''let lastFrameAt=1000,slowFrames=false,retryAfter=0,lateFrames=0,healthyFrames=0,frameInterval=16,group=null;
let reports=[],stopped=[],suspended=[];
function report(code,detail){reports.push([code,detail])}
function suspendTaskFallback(value){suspended.push(value)}
function stop(reason){stopped.push(reason)}
assert.equal(observeFrame(1050),true);
assert.equal(observeFrame(1100),true);
assert.equal(observeFrame(1150),true);
assert.equal(slowFrames,true);
assert.ok(reports.some(x=>x[0]==="FRAME_HEALTH" && x[1].includes("gap_ms=50")));
assert.equal(observeFrame(1450),false);
assert.ok(reports.some(x=>x[0]==="FRAME_DELAY" && x[1].includes("gap_ms=300")));
assert.equal(stopped.length,1);
''')

    def test_read_only_target_diagnostic_script_is_included(self):
        script=Path(__file__).resolve().parent.parent/'docs'/'diagnose-panel.sh'
        self.assertTrue(script.is_file())
        text=script.read_text()
        for marker in ('kscreen-doctor -o','/sys/class/drm','journalctl --user','journalctl -k','SIX-SECOND PROCESS CPU/RSS SAMPLE','Report saved to:'):
            self.assertIn(marker,text)
        self.assertNotRegex(text,r'(?m)^\s*sudo\b')
        self.assertNotIn('kwriteconfig',text)
        self.assertNotIn('systemctl restart',text)

    def test_wake_burst_coalesced(self):
        self.js(PANEL,['wake'],'''
let now=1000;Date.now=()=>now;
let safe=true,wakePending=false,group=null,launcherSafe=true,lastWakeAt=0,frameDemand=false,lastFrameAt=0,lastTick=0,trayLocalAmount=0,trayLocalTime=0;
let frameClock={running:false};function launcherWorkDeferred(){return false}
let queue=[],calls=[],point=null;let Qt={callLater(fn){queue.push(fn)}};
function pointerPosition(){return point}
function refreshTrayObservers(force){assert.equal(force,false);calls.push("tray")}
function syncLauncher(force){assert.equal(force,false);calls.push("launcher")}
function runTick(){calls.push("tick")} function stop(e){throw Error(e)}
wake();wake();assert.equal(queue.length,1);queue.shift()();assert.deepEqual(calls,["launcher","tray","tick"]);
now+=2;wake();queue.shift()();assert.equal(calls.length,3);
now+=16;point={x:100,y:50};wake();queue.shift()();assert.deepEqual(calls.slice(3),["launcher","tick"]);
safe=false;wake();assert.equal(queue.length,0);
''')
    def test_duplicate_ticks_and_tray_scans_are_bounded(self):
        self.js(PANEL,['runTick','refreshTrayObservers'],'''
let now=1000;Date.now=()=>now;
let safe=true,ticking=false,lastRunAt=0,lastTrayObserverSync=0,frames=0,scans=0,frameDemand=false,waveFocusX=0,trayLocalX=0,trayLocalY=0,lastFrameAt=0;
function motionNeedsFrame(){return false}
function tick(){frames++;runTick()} function stop(e){throw Error(e)}
function syncTrayObservers(){scans++}
for(let i=0;i<120;i++){now=1000+i;runTick();refreshTrayObservers(false)}
assert.equal(frames,15);assert.equal(scans,1);
now=1120;refreshTrayObservers(false);assert.equal(scans,2);
safe=false;refreshTrayObservers(true);assert.equal(scans,2);
safe=true;refreshTrayObservers(true);assert.equal(scans,3);
now=900;runTick();assert.equal(frames,16);
''')
    def test_task_model_signals_coalesce_without_starvation(self):
        self.assertNotIn('scanTimer.restart()',STATE)
        self.assertIn('interval: 40; repeat: false; onTriggered: motion.scan()',STATE)
        self.js(STATE,['queueScan'],'''
let starts=0;const scanTimer={running:false,start(){starts++;this.running=true}};
for(let i=0;i<1000;i++)queueScan();assert.equal(starts,1);
scanTimer.running=false;queueScan();assert.equal(starts,2);
''')
    def test_wifi_read_only_for_visible_connected_native_icon(self):
        self.assertIn('interval:5000;repeat:true;running:!art.waveReplica&&art.visible&&art.mode==="wifi"&&art.wifiAvailable&&prefs.featureEnabled("wifi")',TRAY)
        self.assertIn('onNetworkIconChanged: if (initialized) readWifi()',TRAY)
        self.assertIn('--rescan no',TRAY)
        self.js(TRAY,['readWifi'],'''
let waveReplica=false,visible=true,mode="wifi",wifiAvailable=true,wifiCommand="nmcli",enabled=true;
let requests=0,prefs={featureEnabled:()=>enabled};
let wifiReader={connectedSources:[],connectSource(name){requests++;this.connectedSources.push(name)}};
readWifi();readWifi();assert.equal(requests,1);
wifiReader.connectedSources=[];visible=false;readWifi();visible=true;wifiAvailable=false;readWifi();wifiAvailable=true;waveReplica=true;readWifi();waveReplica=false;enabled=false;readWifi();assert.equal(requests,1);
enabled=true;readWifi();assert.equal(requests,2);
''')
    def test_missing_launcher_fallback_probe_is_bounded(self):
        self.js(PANEL,['syncLauncher'],'''
let now=1000;Date.now=()=>now;
let launcherSafe=true,launcherTargetApplet=null,lastLauncherGeometry=0,probes=0;
function launcherApplet(){probes++;return null} function resetLauncher(){lastLauncherGeometry=0}
for(let i=0;i<100;i++){now=1000+i*16;syncLauncher(false)}
assert.equal(probes,2);syncLauncher(true);assert.equal(probes,3);
''')
