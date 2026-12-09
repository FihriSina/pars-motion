"""Run the generated one-pass KWin script against deterministic window doubles.
This is not a live compositor test. Node is optional for Python-only installs.
"""
import shutil
import subprocess
import unittest
from pars_motion.window_layout import WindowLayoutManager

HARNESS = r'''
const assert = require('node:assert/strict');
const desktops=[{id:'one'},{id:'two'},{id:'three'}];
const screen={name:'eDP-1',geometry:{x:0,y:0,width:1920,height:1080}};
let messages=[];
function QTimer(){throw new Error('Automatic placement must not use a timer');}
function print(s){messages.push(JSON.parse(s.split(':test:')[1]));}
const workspace={stackingOrder:[],desktops,screens:[screen],sendClientToScreen(w,o){w.output=o;}};
function windowFor(id,cls,title){return {normalWindow:true,wantsInput:true,desktopFileName:id,resourceClass:cls,caption:title,output:screen,desktops:[desktops[0]],frameGeometry:{x:400,y:200,width:720,height:600}};}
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

    def test_late_windows_untouched_no_timer_or_reapply(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "assert.equal(messages.length,1);first.frameGeometry.x=200;let second=windowFor('browser','browser','Second');workspace.stackingOrder.push(second);assert.equal(second.frameGeometry.x,400);assert.equal(first.frameGeometry.x,200);assert.equal(messages[0].missing.length,1);")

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
