"""Panel timing policy and coalescing; JS simulation is not live frame timing."""
import os
import re
import shutil
import tempfile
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

    def test_task_replica_sync_skips_unchanged_property_writes(self):
        self.assertIn('if (slot.sourceArt!==a) {slot.sourceArt=a;writes++}', STATE)
        self.assertIn('if (slot.indicatorEnabled!==a.indicatorEnabled)', STATE)
        self.assertIn('task_sync_writes=', PANEL)
        self.js(STATE, ['waveKeys', 'syncIndicator', 'syncPanelCopy'], r'''let writes=0;
let now=1000;Date.now=()=>now;
let panelWaveOwner={waveBusy:true,perfStats:{taskSyncCalls:0,taskSyncMs:0,taskSyncWrites:0}};
const slot=new Proxy({sourceArt:null,appKey:"",decoration:"",highlighted:false,launcher:false,starting:false,startupIndicator:null,
 indicatorEnabled:false,runningWindow:false,activeWindow:false,minimizedWindow:false,attentionWindow:false,indicatorAtTop:false,
 indicatorGap:0,replicaAudioOpacity:0,audioMuted:false}, {set(target,key,value){writes++;target[key]=value;return true}});
const art={appKey:"applications:org.kde.dolphin.desktop",decoration:"folder",highlighted:true,launcher:true,starting:false,startupIndicator:null,
 indicatorEnabled:true,runningWindow:true,activeWindow:false,minimizedWindow:false,attentionWindow:false,indicatorAtTop:true,
 indicatorGap:2,nativeAudioBadge:{visible:true,opacity:.7},audioMuted:false};
syncPanelCopy(slot,art);
const firstWrites=writes;
assert.ok(firstWrites>0,"initial sync populates the replica");
assert.equal(panelWaveOwner.perfStats.taskSyncCalls,1);
assert.equal(panelWaveOwner.perfStats.taskSyncWrites,firstWrites);
syncPanelCopy(slot,art);
assert.equal(writes,firstWrites,"unchanged task and indicator values emit no property writes");
assert.equal(panelWaveOwner.perfStats.taskSyncCalls,2);
art.activeWindow=true;art.nativeAudioBadge.opacity=.4;now+=10;
syncPanelCopy(slot,art);
assert.equal(writes,firstWrites+2,"only the two changed properties are assigned");
assert.equal(slot.activeWindow,true);
assert.equal(slot.replicaAudioOpacity,.4);
assert.equal(panelWaveOwner.perfStats.taskSyncWrites,firstWrites+2);
''')

    def test_pointer_activity_uses_cheap_boolean_without_geometry_scan(self):
        self.assertIn('readonly property bool panelPointerActive: panelPointerIsActive()', STATE)
        self.assertIn('typeof state.panelPointerActive === "boolean"', PANEL)
        self.assertIn('typeof state.panelPointerActive !== "boolean" || state.panelPointerActive', PANEL)
        self.js(STATE, ['panelPointerIsActive'], r'''let waveEligible=true;
let wavePointer={hovered:false};
let waveFallbackActive=false;
let waveArts=[{hovered:false},{hovered:false}];
assert.equal(panelPointerIsActive(),false);
wavePointer.hovered=true;assert.equal(panelPointerIsActive(),true);
wavePointer.hovered=false;waveFallbackActive=true;assert.equal(panelPointerIsActive(),true);
waveFallbackActive=false;waveArts[1].hovered=true;assert.equal(panelPointerIsActive(),true);
waveEligible=false;assert.equal(panelPointerIsActive(),false);
''')

    def test_report_throttles_each_event_code_independently(self):
        self.assertIn('property var reportThrottle: ({})', PANEL)
        self.assertNotIn('lastReportAt', PANEL)
        self.js(PANEL, ['report'], r'''let now=1000;Date.now=()=>now;
let reportThrottle={};let emitted=[];
let console={info:(...args)=>emitted.push(args)};
report("POINTER","native applet observer active");
report("TRAY_FOCUS","systemtray[0]");
report("POINTER","native applet observer active");
assert.equal(emitted.length,2,"interleaved event must not bypass pointer throttle");
now+=2999;report("TRAY_FOCUS","systemtray[1]");
assert.equal(emitted.length,2,"tray focus is throttled by code, not changing detail");
now+=1;report("TRAY_FOCUS","systemtray[2]");
assert.equal(emitted.length,3);
now+=6999;report("POINTER","native applet observer active");
assert.equal(emitted.length,3);
now+=1;report("POINTER","native applet observer active");
assert.equal(emitted.length,4);
report("TRAY_OBSERVER_FALLBACK","TypeError: first");
report("TRAY_OBSERVER_FALLBACK","TypeError: second");
assert.equal(emitted.length,5,"repeated observer errors are rate limited");
now+=2000;report("TRAY_OBSERVER_FALLBACK","TypeError: second");
assert.equal(emitted.length,6,"persistent errors become visible again");
''')

    def test_adaptive_timer_contract(self):
        for marker in ('interval: wave.wavePollDelay(wave.waveBusy)', 'interval: wave.observerPollDelay(wave.waveBusy)', 'interval: wave.launcherPollDelay(wave.inputActive, launcherArt.opened, launcherArt.progress, !!wave.launcherTargetApplet)', 'readonly property int frameInterval: 16', 'onHoveredChanged: wave.wake()', 'function onExpandedChanged() { wave.syncLauncherExpansion() }', 'running: wave.safe && wave.waveBusy && wave.frameDemand', 'running: wave.safe && !frameClock.running', 'function geometryScanInterval(now, steady, slow)'):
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

    def test_geometry_discovery_is_throttled_below_render_rate(self):
        self.js(PANEL, ['geometryScanInterval'], r'''let clickHoldUntil=0;
assert.equal(geometryScanInterval(1000,false,false),128,"moving pointer geometry scans are reduced below 8 Hz while frame motion remains native");
assert.equal(geometryScanInterval(1000,true,false),256,"settled overlay geometry remains below 4 Hz");
assert.equal(geometryScanInterval(1000,false,true),160,"slow-frame recovery remains bounded");
assert.equal(geometryScanInterval(1000,true,true),400,"slow settled geometry remains low frequency");
assert.equal(geometryScanInterval(2001,false,false),128);
clickHoldUntil=2000;assert.equal(geometryScanInterval(1000,false,false),32,"held click keeps fast geometry discovery");
''')


    def test_qml_performance_summary_is_bounded_and_resets_counters(self):
        self.js(PANEL, ['flushPerformanceStats'], r'''let perfStats={windowAt:0,ticks:12,tickMs:8,pointerSamples:12,pointerMs:3,groupScans:2,groupMs:2,placements:8,placementMs:3,placementSolveMs:2,placementApplyMs:1,placementWrites:24,placementXWrites:12,placementYWrites:2,placementScaleWrites:10,placementSubpixelSkips:5,placementItems:40,trayTransformWrites:3,taskSyncCalls:4,taskSyncMs:1,taskSyncWrites:2};
let reports=[];function report(code,detail){reports.push([code,detail])}
flushPerformanceStats(1000);
assert.equal(reports.length,0);
perfStats.ticks=12;perfStats.tickMs=8;perfStats.pointerSamples=12;perfStats.pointerMs=3;perfStats.groupScans=2;perfStats.groupMs=2;perfStats.placements=8;perfStats.placementMs=3;
flushPerformanceStats(10999);assert.equal(reports.length,0,"summary waits for the bounded window");
flushPerformanceStats(11000);assert.equal(reports.length,1);
assert.equal(reports[0][0],"PERF");
assert.ok(reports[0][1].includes("ticks=12"));
assert.ok(reports[0][1].includes("group_scans=2"));
assert.ok(reports[0][1].includes("placement_solve_ms=2"));
assert.ok(reports[0][1].includes("placement_apply_ms=1"));
assert.ok(reports[0][1].includes("placement_writes=24"));
assert.ok(reports[0][1].includes("placement_x_writes=12"));
assert.ok(reports[0][1].includes("placement_y_writes=2"));
assert.ok(reports[0][1].includes("placement_scale_writes=10"));
assert.ok(reports[0][1].includes("placement_subpixel_skips=5"));
assert.ok(reports[0][1].includes("tray_transform_writes=3"));
assert.equal(perfStats.ticks,0);assert.equal(perfStats.groupScans,0);
assert.equal(perfStats.placementWrites,0);assert.equal(perfStats.placementSolveMs,0);
assert.equal(perfStats.placementXWrites,0);assert.equal(perfStats.placementScaleWrites,0);
assert.equal(perfStats.placementSubpixelSkips,0);
flushPerformanceStats(21000);assert.equal(reports.length,1,"empty windows do not emit noise");
''')

    def test_placement_workspace_reuses_records_and_preserves_geometry(self):
        self.assertIn('property var placementWorkspace:', PANEL)
        self.assertIn('placementWorkspace)', PANEL)
        self.js(PANEL, ['weight', 'positions'], r'''const items=Array.from({length:8},(_,i)=>({cx:42+i*46,w:38,pitch:38,extra:i===3?1.12:1}));
const workspace={result:[],scales:[],centers:[],half:[],weights:[],widths:[],gaps:[],minimums:[]};
function same(a,b){assert.equal(a.length,b.length);for(let i=0;i<a.length;i++){assert.ok(Math.abs(a[i].scale-b[i].scale)<1e-12);assert.ok(Math.abs(a[i].cx-b[i].cx)<1e-12)}}
let expected=positions(items,154,.85,0,900);
let actual=positions(items,154,.85,0,900,workspace);same(actual,expected);
assert.equal(workspace.weights.length,0,"normal layouts do not populate crowded-fit weights");
assert.equal(workspace.widths.length,0,"normal layouts do not populate crowded-fit widths");
const resultRef=workspace.result, records=workspace.result.slice();
expected=positions(items,260,.65,0,900);actual=positions(items,260,.65,0,900,workspace);same(actual,expected);
assert.equal(workspace.result,resultRef,"result array is reused");for(let i=0;i<records.length;i++)assert.equal(workspace.result[i],records[i],"result record is reused");
const crowded=items.map((v,i)=>({...v,cx:35+i*34,w:52,pitch:34}));
expected=positions(crowded,150,1,0,280);actual=positions(crowded,150,1,0,280,workspace);same(actual,expected);
assert.equal(workspace.weights.length,crowded.length,"crowded layouts populate reusable fit weights");
assert.equal(workspace.widths.length,crowded.length,"crowded layouts populate reusable fit widths");
actual=positions(crowded,150,0,0,280,workspace);for(let i=0;i<crowded.length;i++){assert.equal(actual[i].scale,1);assert.equal(actual[i].cx,crowded[i].cx)}
''')

    def test_placement_deadband_is_subpixel_and_bounded(self):
        self.assertIn('placementValueChanged(slot.x,x,1/64)', PANEL)
        self.assertIn('placementValueChanged(slot.scale,scale,1/4096)', PANEL)
        self.assertIn('placement_x_writes=', PANEL)
        self.assertIn('placement_scale_writes=', PANEL)
        self.js(PANEL, ['placementValueChanged'], r'''
assert.equal(placementValueChanged(10,10,1/64),false,"identical values do not write");
assert.equal(placementValueChanged(10,10+1/128,1/64),false,"subpixel position drift is suppressed");
assert.equal(placementValueChanged(10,10+1/32,1/64),true,"visible position changes are applied");
assert.equal(placementValueChanged(1,1+1/8192,1/4096),false,"tiny scale drift is suppressed");
assert.equal(placementValueChanged(1,1+1/2048,1/4096),true,"meaningful scale changes are applied");
assert.equal(placementValueChanged(NaN,1,1/64),true,"non-finite values fail open and are not hidden");
''')

    def test_tray_observer_deep_scan_is_skipped_when_topology_is_stable(self):
        self.assertIn('syncTrayObservers(!!force)', PANEL)
        self.assertIn('trayObserverNeedsScan(targets,trayObservers,!!force,now,lastTrayObserverDeepSync)', PANEL)
        self.assertIn('trayScanAt=0; cachedTrayItems=[]', PANEL)
        self.assertIn('wave.groupScanAt=0; wave.cachedGroups=[]', PANEL)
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

    def test_read_only_performance_diagnostic_script_is_included(self):
        script=Path(__file__).resolve().parent.parent/'docs'/'diagnose-panel-performance.sh'
        self.assertTrue(script.is_file())
        text=script.read_text()
        for marker in ('IDLE_BASELINE', 'PANEL_HOVER', 'IDLE_RECOVERY', '/proc', 'gpu_busy_percent', 'TRAY_FOCUS', '|PERF|', 'PARS_DIAG_SAMPLE_SECONDS', 'thread_snapshot', 'Top CPU threads', 'ACTIVE PLASMA APPLETS', 'Report saved to:'):
            self.assertIn(marker,text)
        self.assertNotRegex(text,r'(?m)^\s*sudo\b')
        self.assertNotIn('kwriteconfig',text)
        self.assertNotIn('systemctl restart',text)

    def test_performance_diagnostic_runs_without_interactive_input(self):
        script=Path(__file__).resolve().parent.parent/'docs'/'diagnose-panel-performance.sh'
        with tempfile.TemporaryDirectory() as home:
            env=os.environ.copy()
            env.update({
                'HOME': home,
                'PARS_DIAG_PREP_SECONDS': '0',
                'PARS_DIAG_SAMPLE_SECONDS': '1',
            })
            proc=subprocess.run(['bash',str(script)],capture_output=True,text=True,env=env,timeout=15)
            self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)
            reports=list(Path(home).glob('pars-motion-panel-performance-*.txt'))
            self.assertEqual(len(reports),1)
            text=reports[0].read_text()
            for marker in ('IDLE_BASELINE','PANEL_HOVER','IDLE_RECOVERY','Top CPU threads','ACTIVE PLASMA APPLETS','RELEVANT USER JOURNAL','RELEVANT KERNEL / DRM JOURNAL'):
                self.assertIn(marker,text)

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
    def test_active_frame_clock_skips_queued_pointer_callbacks(self):
        self.js(PANEL, ['wake'], r'''let safe=true,wakePending=false,group=null,launcherSafe=true,lastWakeAt=0,frameDemand=false,lastFrameAt=0,lastTick=0,trayLocalAmount=0,trayLocalTime=0;
let frameClock={running:true},queue=[],calls=[],point={x:100,y:50};
let Qt={callLater(fn){queue.push(fn)}};
function pointerPosition(){return point}
function launcherWorkDeferred(){return false}
function syncLauncher(){calls.push("launcher")}
function refreshTrayObservers(){calls.push("tray")}
function runTick(){calls.push("tick")}
function stop(e){throw Error(e)}
for(let i=0;i<200;i++) wake();
assert.equal(frameDemand,true);
assert.equal(queue.length,0,"active FrameAnimation consumes pointer state without queued callbacks");
assert.deepEqual(calls,[]);
frameClock.running=false;
wake();assert.equal(queue.length,1,"a resting render clock still receives one wake callback");
queue.shift()();assert.deepEqual(calls,["launcher","tick"]);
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
