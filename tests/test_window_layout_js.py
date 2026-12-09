"""Run generated KWin scripts against deterministic window doubles.
This is not a live compositor test. Node is optional for Python-only installs.
"""
import shutil
import subprocess
import unittest
from pars_motion.window_layout import WindowLayoutManager, LATE_WINDOW_BUDGET_MS

HARNESS = r'''
const assert = require('node:assert/strict');
const desktops=[{id:'one'},{id:'two'},{id:'three'}];
const screen={name:'eDP-1',geometry:{x:0,y:0,width:1920,height:1080}};
let messages=[];
function QTimer(){throw new Error('Automatic placement must not use a timer');}
function print(s){messages.push(JSON.parse(s.split(':test:')[1]));}
let clock=0;Date.now=()=>clock;
function sig(){let fns=[];return {connect(f){fns.push(f)},disconnect(f){fns=fns.filter(x=>x!==f)},emit(...a){for(const f of [...fns])f(...a)}}}
const workspace={stackingOrder:[],desktops,screens:[screen],windowAdded:sig(),windowRemoved:sig(),sendClientToScreen(w,o){w.output=o;}};
function windowFor(id,cls,title){return {normalWindow:true,wantsInput:true,desktopFileName:id,resourceClass:cls,caption:title,output:screen,desktops:[desktops[0]],frameGeometry:{x:400,y:200,width:720,height:600},captionChanged:sig(),desktopFileNameChanged:sig(),windowClassChanged:sig(),interactiveMoveResizeStarted:sig(),desktopsChanged:sig(),readyForPaintingChanged:sig(),windowShown:sig(),skipTaskbarChanged:sig(),windowRoleChanged:sig()};}
function add(w){workspace.stackingOrder.push(w);workspace.windowAdded.emit(w);}
'''


def target(id,title,desktop,x,ordinal=0,cls=None):
    return dict(app=id,desktopFile=id,**{'class':cls or id},role='',title=title,x=x,y=0,width=960,height=1040,desktop=desktop,desktopId=['one','two','three'][desktop-1],output='eDP-1',outputIndex=0,instance_index=ordinal,class_instance_index=ordinal)


@unittest.skipUnless(shutil.which('node'),'Node not installed; live KWin remains a separate test')
class GeneratedLayoutTests(unittest.TestCase):
    def run_js(self,targets,setup,check,**extra):
        script=WindowLayoutManager._apply_script({'windows':targets,'_login_restore':True,**extra},'test')
        result=subprocess.run(['node','-'],input=HARNESS+'\n'+setup+'\n'+script+'\n'+check,text=True,capture_output=True,timeout=8)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_pwa_exact_entry_changed_class_and_notification_count(self):
        self.run_js([target('editor','Editor',2,0),target('web.app','(1) Messages',3,960)],
            "let editor=windowFor('editor','editor','Editor');let web=windowFor('web.app','changed-class','(7) Messages');workspace.stackingOrder=[editor,web];",
            "assert.equal(editor.desktops[0].id,'two');assert.equal(web.desktops[0].id,'three');assert.equal(web.frameGeometry.x,960);assert.equal(messages[0].missing.length,0);")

    def test_missing_second_browser_does_not_steal_slot(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "assert.equal(first.frameGeometry.x,0);assert.equal(messages[0].missing.length,1);assert.equal(first.desktops[0].id,'one');")

    def test_lone_ambiguous_browser_left_untouched(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let unknown=windowFor('browser','browser','Loading');workspace.stackingOrder=[unknown];",
            "assert.equal(unknown.frameGeometry.x,400);assert.equal(messages[0].missing.length,2);")

    def test_both_browser_windows_exact_titles_override_reversed_order(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');let second=windowFor('browser','browser','Second');workspace.stackingOrder=[second,first];",
            "assert.equal(first.frameGeometry.x,0);assert.equal(second.frameGeometry.x,960);assert.equal(second.desktops[0].id,'two');assert.equal(messages[0].missing.length,0);")

    def test_late_window_is_placed_but_manual_move_of_first_is_preserved(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "assert.equal(messages.length,1);first.frameGeometry.x=200;let second=windowFor('browser','browser','Second');add(second);assert.equal(second.frameGeometry.x,960);assert.equal(first.frameGeometry.x,200);assert.equal(messages.at(-1).missing.length,0);")

    def test_initially_no_windows_late_arrivals_are_placed(self):
        self.run_js([target('editor','Editor',2,0),target('web.app','Messages',3,960)],
            "", "assert.equal(messages[0].missing.length,2);let editor=windowFor('editor','editor','Editor');add(editor);let web=windowFor('web.app','web.app','Messages');add(web);assert.equal(editor.desktops[0].id,'two');assert.equal(web.desktops[0].id,'three');assert.equal(messages.at(-1).missing.length,0);")

    def test_ambiguous_browser_title_waits_for_identity_event(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let late=windowFor('browser','browser','Loading');workspace.stackingOrder=[late];",
            "assert.equal(late.frameGeometry.x,400);late.caption='Second';late.captionChanged.emit();assert.equal(late.frameGeometry.x,960);assert.equal(late.desktops[0].id,'two');assert.equal(messages.at(-1).missing.length,1);")

    def test_manual_movement_before_title_resolution_is_not_overwritten(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let late=windowFor('browser','browser','Loading');workspace.stackingOrder=[late];",
            "late.interactiveMoveResizeStarted.emit();late.frameGeometry.x=123;late.caption='Second';late.captionChanged.emit();assert.equal(late.frameGeometry.x,123);assert.equal(late.desktops[0].id,'one');")

    def test_after_deadline_new_windows_untouched(self):
        self.run_js([target('editor','Editor',2,0)], "", f"clock={LATE_WINDOW_BUDGET_MS + 1};let late=windowFor('editor','editor','Editor');add(late);assert.equal(late.frameGeometry.x,400);assert.equal(messages.length,1);")

    def test_manual_apply_never_observes_future_windows(self):
        self.run_js([target('editor','Editor',2,0)], "", "let late=windowFor('editor','editor','Editor');add(late);assert.equal(late.frameGeometry.x,400);assert.equal(messages.length,1);", _login_restore=False)

    def test_interactive_window_left_untouched(self):
        self.run_js([target('editor','Editor',2,0)],
            "let editor=windowFor('editor','editor','Editor');editor.move=true;workspace.stackingOrder=[editor];",
            "assert.equal(editor.frameGeometry.x,400);assert.equal(editor.desktops[0].id,'one');assert.equal(messages[0].missing.length,1);")

    def test_correct_assignments_do_not_trigger_setters(self):
        self.run_js([target('editor','Editor',2,0)],
            "let editor=windowFor('editor','editor','Editor');Object.defineProperty(editor,'desktops',{get:()=>[{id:'two'}],set:()=>{throw Error('desktop rewrite')}});Object.defineProperty(editor,'frameGeometry',{get:()=>({x:0,y:0,width:960,height:1040}),set:()=>{throw Error('geometry rewrite')}});editor.output={...screen};workspace.sendClientToScreen=()=>{throw Error('screen rewrite')};workspace.stackingOrder=[editor];",
            "assert.equal(messages[0].missing.length,0);assert.equal(messages[0].applied.length,1);")

    def test_screen_scale_mapping_preserved(self):
        self.run_js([dict(target('editor','Editor',2,835),width=835,height=939)],
            "let editor=windowFor('editor','editor','Editor');workspace.stackingOrder=[editor];",
            "assert.equal(editor.frameGeometry.x,960);assert.equal(editor.desktops[0].id,'two');assert.equal(messages[0].missing.length,0);",
            screens=[dict(name='eDP-1',x=0,y=0,width=1670,height=940)])

    def test_zen_window_after_old_budget_and_title_later(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "clock=11000;let second=windowFor('browser','browser','Loading');add(second);assert.equal(second.frameGeometry.x,400);clock=18000;second.caption='Second';second.captionChanged.emit();assert.equal(second.frameGeometry.x,960);assert.equal(second.desktops[0].id,'two');assert.equal(messages.at(-1).missing.length,0);assert.equal(messages.at(-1).observed_windows[1].first_seen_ms,11000);")

    def test_late_ready_window_and_pending_diagnostics(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "", "clock=12000;let late=windowFor('browser','browser','Second');late.wantsInput=false;add(late);assert.equal(late.frameGeometry.x,400);assert.equal(messages.at(-1).observed_windows[0].eligible,false);clock=15000;late.wantsInput=true;late.readyForPaintingChanged.emit();assert.equal(late.frameGeometry.x,960);assert.equal(late.desktops[0].id,'two');assert.equal(messages.at(-1).observed_windows[0].retired_reason,'placed');")

    def test_skip_taskbar_window_becomes_eligible(self):
        self.run_js([target('browser','First',1,0)], "", "let late=windowFor('browser','browser','First');late.skipTaskbar=true;add(late);assert.equal(late.frameGeometry.x,400);late.skipTaskbar=false;late.skipTaskbarChanged.emit();assert.equal(late.frameGeometry.x,0);")

    def test_desktop_change_of_pending_window_preserved(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let late=windowFor('browser','browser','Loading');workspace.stackingOrder=[late];",
            "clock=11000;late.desktops=[desktops[2]];late.desktopsChanged.emit();late.caption='Second';late.captionChanged.emit();assert.equal(late.desktops[0].id,'three');assert.equal(late.frameGeometry.x,400);assert.equal(messages.at(-1).observed_windows[0].retired_reason,'external-desktop-change');")

    def test_unrelated_windows_not_in_diagnostics(self):
        self.run_js([target('browser','First',1,0)], "let other=windowFor('other','other','Private');workspace.stackingOrder=[other];", "assert.equal(messages[0].observed_windows.length,0);")
