"""Exercise the generated KWin script with deterministic JavaScript window doubles.
Not a live compositor test. Node is optional for users of the Python-only suite.
"""
import json
import shutil
import subprocess
import unittest
from pars_motion.window_layout import WindowLayoutManager

HARNESS = r'''
const assert = require('node:assert/strict');
const desktops=[{id:'one'},{id:'two'},{id:'three'}];
const screen={name:'eDP-1',geometry:{x:0,y:0,width:1920,height:1080}};
let clock=0, tick=null, messages=[];
const Date={now:()=>clock};
function QTimer(){this.timeout={connect:f=>tick=f};this.start=()=>{};this.stop=()=>{tick=null};}
function print(s){messages.push(JSON.parse(s.split(':test:')[1]));}
const workspace={stackingOrder:[],desktops,screens:[screen],sendClientToScreen(w,o){w.output=o;}};
function windowFor(id,cls,title){return {normalWindow:true,wantsInput:true,desktopFileName:id,resourceClass:cls,caption:title,output:screen,desktops:[desktops[0]],frameGeometry:{x:400,y:200,width:720,height:600}};}
function advance(ms){clock+=ms;if(tick)tick();}
'''

def target(id,title,desktop,x,ordinal=0,cls=None):
    return dict(app=id,desktopFile=id,**{'class':cls or id},role='',title=title,x=x,y=0,width=960,height=1040,desktop=desktop,desktopId=['one','two','three'][desktop-1],output='eDP-1',outputIndex=0,instance_index=ordinal,class_instance_index=ordinal)

@unittest.skipUnless(shutil.which('node'),'Node not installed; live KWin remains a separate test')
class GeneratedLayoutTests(unittest.TestCase):
    def run_js(self,targets,setup,check):
        script=WindowLayoutManager._apply_script({'windows':targets,'_login_restore':True},'test')
        result=subprocess.run(['node','-'],input=HARNESS+'\n'+setup+'\n'+script+'\n'+check,text=True,capture_output=True,timeout=8)
        self.assertEqual(result.returncode,0,result.stderr)
    def test_late_pwa_exact_entry_and_user_moved_window_not_reapplied(self):
        self.run_js([target('editor','Editor',2,0),target('web.app','(1) Messages',3,960)],
            "let editor=windowFor('editor','editor','Editor'); workspace.stackingOrder=[editor];",
            "assert.equal(editor.desktops[0].id,'two');editor.frameGeometry.x=123;advance(2000);let web=windowFor('web.app','changed-class','(7) Messages');workspace.stackingOrder.push(web);advance(100);assert.equal(web.desktops[0].id,'three');assert.equal(web.frameGeometry.x,960);assert.equal(editor.frameGeometry.x,123);assert.equal(messages[0].missing.length,0);")
    def test_missing_second_browser_does_not_steal_slot(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "assert.equal(first.frameGeometry.x,0);advance(3500);assert.equal(messages[0].missing.length,1);assert.equal(first.desktops[0].id,'one');")
    def test_late_identity_can_match_without_moving_an_already_placed_window(self):
        self.run_js([target('web.app','Messages',3,960)],
            "let web=windowFor('browser','browser','Loading');workspace.stackingOrder=[web];",
            "assert.equal(web.frameGeometry.x,400);web.desktopFileName='web.app';web.caption='Messages';advance(2100);assert.equal(web.desktops[0].id,'three');assert.equal(messages[0].missing.length,0);")
    def test_user_moved_unmatched_window_is_not_claimed(self):
        self.run_js([target('web.app','Messages',3,960)],
            "let web=windowFor('browser','browser','Loading');workspace.stackingOrder=[web];",
            "web.frameGeometry.x=12;web.desktopFileName='web.app';web.caption='Messages';advance(2100);advance(1500);assert.equal(web.frameGeometry.x,12);assert.equal(messages[0].missing.length,1);")
    def test_late_second_browser_correct_desktop(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "first.frameGeometry.x=200;let second=windowFor('browser','browser','Second');workspace.stackingOrder.push(second);advance(2300);assert.equal(second.desktops[0].id,'two');assert.equal(second.frameGeometry.x,960);assert.equal(first.frameGeometry.x,200);assert.equal(messages[0].missing.length,0);")
