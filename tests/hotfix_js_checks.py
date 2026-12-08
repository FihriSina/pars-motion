"""Behavioural tests of the actual QML JavaScript, without claiming a Qt render."""
import hashlib, json, re, shutil, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
import tempfile
from pars_motion import patches
from pars_motion.sddm import BUNDLE, THEMES
import sys
sys.path.insert(0,str(BUNDLE))
import install_manager as sdm

def function(source, name):
    # These top-level QML functions end at their own four-space closing brace.
    match=re.search(r'^    function '+name+r'\([^\n]*\) \{.*?^    \}',source,re.M|re.S)
    if not match: raise AssertionError('Missing function: '+name)
    return match.group(0)

@unittest.skipUnless(shutil.which('node'), 'Node.js is optional for JS-level tests')
class LiveHotfixTests(unittest.TestCase):
    def js(self, functions, test, source=None):
        q=source or patches.qml('ParsMotionPanelWave.qml').decode()
        code='const assert=require("node:assert/strict");\n'+ '\n'.join(function(q,n) for n in functions)+'\n'+test
        proc=subprocess.run(['node','-e',code],capture_output=True,text=True,timeout=15)
        self.assertEqual(proc.returncode,0,proc.stderr)
    def test_first_frame_does_not_wait_for_slow_capture(self):
        self.js(['finishPresentation','restoreSlot','skipCapture'],r'''
let safe=true,showing=true,presented=false,presentationDirty=true,lastFrameAt=100,extent={x:0,y:0},surface={visible:true,x:0,y:0};
let launcherArt={suppressed:false},wave={},reports=[];
function report(c,d){reports.push(c)}
let hiderComponent={createObject(w,properties){return {sourceItem:properties.sourceItem,destroy(){this.destroyed=true}}}};
let task={nativeItem:{panelWavePresented:false},taskCopy:{},ready:true};
let tray={nativeItem:{},ready:false,plugin:"systemtray[0]"};
let launcher={nativeItem:{},ready:true,launcherMorph:true};
let replicas=[task,tray,launcher];
finishPresentation();assert.equal(presented,true);assert.equal(task.nativeItem.panelWavePresented,true);assert.equal(launcherArt.suppressed,true);assert.equal(tray.hider,undefined);
skipCapture(tray,"timeout");tray.ready=true;finishPresentation();assert.equal(tray.hider,undefined);assert.equal(task.nativeItem.panelWavePresented,true);
let readinessReads=0;Object.defineProperty(task,"ready",{get(){readinessReads++;return true}});
finishPresentation();assert.equal(readinessReads,0);
let later={nativeItem:{},ready:true};replicas.push(later);presentationDirty=true;finishPresentation();assert.equal(later.replaced,true);assert.equal(later.hider.sourceItem,later.nativeItem);
restoreSlot(launcher);assert.equal(launcherArt.suppressed,false);assert.equal(launcher.hider,null);
''')
    def test_hover_wake_coalesces_and_refreshes_geometry(self):
        self.js(['wake'],r'''
let now=1000;Date.now=()=>now;
let safe=true,wakePending=false,group=null,groupScanAt=100,trayScanAt=100,launcherSafe=true,lastWakeAt=0,frameDemand=false,lastFrameAt=0,lastTick=0,trayLocalAmount=0,trayLocalTime=0;
let frameClock={running:false};
let queue=[],calls=[],point=null;let Qt={callLater(fn){queue.push(fn)}};
function pointerPosition(){return point}
function launcherWorkDeferred(){return false}
function refreshTrayObservers(){calls.push("tray")} function syncLauncher(){calls.push("launcher")}
function runTick(){calls.push("tick");groupScanAt=0} function stop(e){throw Error(e)}
wake();wake();assert.equal(queue.length,1);queue.shift()();assert.equal(groupScanAt,0);assert.equal(trayScanAt,100);assert.deepEqual(calls,["launcher","tray","tick"]);
point={x:100,y:50};calls=[];now+=16;wake();queue.shift()();assert.deepEqual(calls,["launcher","tick"]);
safe=false;wake();assert.equal(queue.length,0);
''')
    def test_first_wave_step_has_nonzero_magnification(self):
        self.js(['weight','positions'],r'''
let items=[{cx:50,w:32,pitch:36,extra:1},{cx:86,w:32,pitch:36,extra:1},{cx:122,w:32,pitch:36,extra:1}];
let first=positions(items,86,.22,0,250);assert(first[1].scale>1.1);assert(first[1].scale>first[0].scale);assert(first[1].scale>first[2].scale);
let idle=positions(items,86,0,0,250);assert.deepEqual(idle.map(x=>x.scale),[1,1,1]);assert.deepEqual(idle.map(x=>x.cx),[50,86,122]);
''')
    def test_cached_preferences_preserve_first_valid_value_and_fallback(self):
        self.js(['parseColors','colorFor','featureEnabled'],r'''
let runtimeFeatures="wifi,sound",runtimeFeatureList=runtimeFeatures.split(",");
let parsedColors=parseColors("wifi:bad;wifi:#123ABC;wifi:#333333;sound:#aabbcc;invalid:#12345;__proto__:#112233");
assert.equal(colorFor("wifi","fallback"),"#123ABC");assert.equal(colorFor("sound","fallback"),"#aabbcc");
assert.equal(colorFor("invalid","fallback"),"fallback");assert.equal(colorFor("constructor","fallback"),"fallback");
assert.equal(colorFor("__proto__","fallback"),"#112233");assert.equal(featureEnabled("wifi"),true);assert.equal(featureEnabled("hover"),false);
runtimeFeatures="all";runtimeFeatureList=runtimeFeatures.split(",");assert.equal(featureEnabled("hover"),true);
parsedColors=parseColors("wifi:#000000");assert.equal(colorFor("wifi","fallback"),"#000000");
''',patches.qml('ParsMotionPrefs.qml').decode())
    def test_launcher_idle_geometry_is_bounded_without_open_delay(self):
        self.js(['launcherExpanded','syncLauncherExpansion','launcherWorkDeferred','syncLauncher'],r'''
let now=1000;Date.now=()=>now;let geometry=0,discovery=0,paint=0;
let compact={},app={compactRepresentationItem:compact,plasmoid:{expanded:false,pluginName:"kickoff"}};
let launcherSafe=true,launcherTargetApplet=app,launcherCompactItem=compact,lastLauncherGeometry=now,lastLauncherScan=now,launcherMotionHot=false,launcherMotionUntil=0;
let launcherArt={sourceItem:compact,opened:false,progress:0,x:0,y:0,width:32,height:32,artworkRect:{x:0,y:0,width:32,height:32}};
let pointer={hovered:false},widgetHoverActive=false;
let Qt={point:(x,y)=>({x,y}),rect:(x,y,width,height)=>({x,y,width,height})};
function mapFromGlobal(p){return p}function launcherApplet(){discovery++;return app}function launcherGeometry(){geometry++;return {x:0,y:0,w:32,h:32}}
function launcherArtworkRect(){paint++;return {x:0,y:0,w:32,h:32}}function launcherArtworkItem(){return compact}
function report(){}function resetLauncher(){throw Error("unexpected reset")}
for(let i=0;i<100;i++){now+=50;syncLauncher()}
assert.equal(discovery,20);assert.equal(geometry,20);assert(paint<=6);
let previous=geometry;now+=50;app.plasmoid.expanded=true;syncLauncher();assert.equal(launcherArt.opened,true);assert.equal(geometry,previous,"native expansion signal avoids geometry discovery");
launcherArt.progress=.5;now+=50;app.plasmoid.expanded=false;syncLauncher();assert.equal(launcherArt.opened,false);assert.equal(geometry,previous,"native collapse signal avoids geometry discovery");
launcherArt.progress=0;now+=50;previous=geometry;syncLauncher(true);assert.equal(geometry,previous+1);
''')
    def test_all_six_themes_prefer_real_turkish_q_once(self):
        for slug in THEMES:
            with self.subTest(theme=slug):
                self.js(['initializeKeyboard'],r'''
let initialLayoutResolved=false,layoutManuallyChosen=false,keyboardAvailable=true,actualLayout=0,password={text:""},busy=false,choiceControl=null,layouts={};
let keyboard={currentLayout:0,layouts:[{shortName:"us",longName:"English (US)"},{shortName:"tr",longName:"Turkish (F)"},{shortName:"tr",longName:"Turkish"}]};
initializeKeyboard();assert.equal(keyboard.currentLayout,2);assert.equal(initialLayoutResolved,true);
keyboard.currentLayout=0;initializeKeyboard();assert.equal(keyboard.currentLayout,0);
initialLayoutResolved=false;keyboard.layouts=[{shortName:"us",longName:"English (US)"}];initializeKeyboard();assert.equal(keyboard.currentLayout,0);assert.equal(initialLayoutResolved,false);
keyboard.layouts.push({shortName:"tr",longName:"Turkish"});password.text="typed";initializeKeyboard();assert.equal(keyboard.currentLayout,0);assert.equal(initialLayoutResolved,true);
''',(BUNDLE/'themes'/slug/'Main.qml').read_text())

