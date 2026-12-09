"""Run generated KWin scripts against deterministic window doubles.
This is not a live compositor test. Node is optional for Python-only installs.
"""
import shutil
import subprocess
import unittest
from pars_motion.window_layout import WindowLayoutManager, LATE_WINDOW_BUDGET_MS, DUPLICATE_SETTLE_CHECK_MS

HARNESS = r'''
const assert = require('node:assert/strict');
const desktops=[{id:'one'},{id:'two'},{id:'three'}];
const screen={name:'eDP-1',geometry:{x:0,y:0,width:1920,height:1080}};
let messages=[];
let timers=[];
function QTimer(){this.timeout=sig();this.singleShot=false;this.interval=0;this.running=false;
    this.start=()=>{assert.equal(this.singleShot,true);assert.ok(this.interval>0);this.running=true;this.due=clock+this.interval;timers.push(this);};
    this.stop=()=>{this.running=false;};}
function advanceTo(t){clock=t;for(const timer of [...timers]){if(timer.running&&timer.due<=t){timer.running=false;timer.timeout.emit();}}}
function print(s){messages.push(JSON.parse(s.split(':test:')[1]));}
let clock=0;Date.now=()=>clock;
function sig(){let fns=[];return {connect(f){fns.push(f)},disconnect(f){fns=fns.filter(x=>x!==f)},emit(...a){for(const f of [...fns])f(...a)}}}
const workspace={stackingOrder:[],desktops,screens:[screen],windowAdded:sig(),windowRemoved:sig(),sendClientToScreen(w,o){w.output=o;}};
function windowFor(id,cls,title){return {normalWindow:true,wantsInput:true,desktopFileName:id,resourceClass:cls,caption:title,output:screen,desktops:[desktops[0]],frameGeometry:{x:400,y:200,width:720,height:600},captionChanged:sig(),desktopFileNameChanged:sig(),windowClassChanged:sig(),interactiveMoveResizeStarted:sig(),desktopsChanged:sig(),readyForPaintingChanged:sig(),frameGeometryChanged:sig(),clientGeometryChanged:sig(),activeChanged:sig(),outputChanged:sig(),windowShown:sig(),skipTaskbarChanged:sig(),windowRoleChanged:sig()};}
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
            "assert.equal(messages.length,2);first.frameGeometry.x=200;let second=windowFor('browser','browser','Second');add(second);assert.equal(second.frameGeometry.x,960);assert.equal(first.frameGeometry.x,200);assert.equal(messages.at(-1).missing.length,0);")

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


    def test_live_zen_external_assignment_then_first_title(self):
        # Reproduce the reported order, including the generic second window title.
        self.run_js([dict(target('app.zen_browser.zen','YouTube',2,835),width=835,height=939),
                     dict(target('app.zen_browser.zen','Technical review',1,0,1),width=835,height=939)],
            "", "clock=1602;let first=windowFor('app.zen_browser.zen','app.zen_browser.zen','Zen Browser');add(first);clock=2222;let second=windowFor('app.zen_browser.zen','app.zen_browser.zen','Zen Browser');add(second);let dest=[desktops[1]];second.desktops=dest;second.desktopsChanged.emit();assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).observed_windows[1].retired,false);clock=15400;first.caption='Technical review';first.captionChanged.emit();assert.equal(first.frameGeometry.x,0);assert.equal(second.frameGeometry.x,960);assert.equal(second.frameGeometry.width,960);assert.equal(second.frameGeometry.height,1080);assert.equal(second.desktops,dest);let r=messages.at(-1);assert.equal(r.missing.length,0);assert.equal(r.matched[1].strategy,'desktop-aligned-remaining-slot');assert.equal(r.matched[1].requested_geometry.width,960);assert.equal(r.saved_screens[0].width,1670);assert.equal(r.current_screens[0].width,1920);assert.equal(r.observed_windows[1].desktop_change_ms,2222);second.frameGeometry.x=840;second.caption='YouTube';second.captionChanged.emit();assert.equal(second.frameGeometry.x,840);",
            screens=[dict(name='eDP-1',x=0,y=0,width=1670,height=939)])

    def test_aligned_second_after_first_already_placed(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "let second=windowFor('browser','browser','Loading');add(second);second.desktops=[desktops[1]];second.desktopsChanged.emit();assert.equal(second.frameGeometry.x,960);assert.equal(messages.at(-1).missing.length,0);assert.equal(messages.at(-1).matched[1].strategy,'desktop-aligned-remaining-slot');")

    def test_aligned_candidate_user_move_before_first_title_wins(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','Loading');let second=windowFor('browser','browser','Loading');workspace.stackingOrder=[first,second];",
            "second.desktops=[desktops[1]];second.desktopsChanged.emit();second.interactiveMoveResizeStarted.emit();second.frameGeometry.x=123;first.caption='First';first.captionChanged.emit();assert.equal(second.frameGeometry.x,123);assert.equal(messages.at(-1).missing.length,1);assert.equal(messages.at(-1).observed_windows[1].retired_reason,'interactive-move');")

    def test_second_external_desktop_move_wins(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','Loading');let second=windowFor('browser','browser','Loading');workspace.stackingOrder=[first,second];",
            "second.desktops=[desktops[1]];second.desktopsChanged.emit();second.desktops=[desktops[2]];second.desktopsChanged.emit();first.caption='First';first.captionChanged.emit();second.caption='Second';second.captionChanged.emit();assert.equal(second.desktops[0].id,'three');assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")

    def test_aligned_fallback_does_not_choose_between_two_unmatched_candidates(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');let second=windowFor('browser','browser','Loading');let extra=windowFor('browser','browser','Loading');workspace.stackingOrder=[first,second,extra];",
            "second.desktops=[desktops[1]];second.desktopsChanged.emit();assert.equal(second.frameGeometry.x,400);assert.equal(extra.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);second.caption='Second';second.captionChanged.emit();assert.equal(second.frameGeometry.x,960);assert.equal(extra.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,0);")

    def test_external_desktop_change_with_conflicting_title_not_recovered(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','Loading');let second=windowFor('browser','browser','Loading');workspace.stackingOrder=[first,second];",
            "second.desktops=[desktops[1]];second.desktopsChanged.emit();second.caption='First';second.captionChanged.emit();first.caption='First';first.captionChanged.emit();assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")

    def test_aligned_fallback_does_not_move_to_another_output(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');workspace.stackingOrder=[first];",
            "let second=windowFor('browser','browser','Loading');second.output={name:'HDMI',geometry:{x:1920,y:0,width:1920,height:1080}};add(second);second.desktops=[desktops[1]];second.desktopsChanged.emit();assert.equal(second.output.name,'HDMI');assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")

    def test_aligned_fallback_does_not_use_failed_sibling(self):
        self.run_js([target('browser','First',1,0),target('browser','Second',2,960,1)],
            "let first=windowFor('browser','browser','First');Object.defineProperty(first,'frameGeometry',{get:()=>({x:400,y:0,width:720,height:600}),set:()=>{throw Error('geometry rejected')}});workspace.stackingOrder=[first];",
            "let second=windowFor('browser','browser','Loading');add(second);second.desktops=[desktops[1]];second.desktopsChanged.emit();assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,2);")


    def test_live_zen_generic_second_starts_on_first_desktop(self):
        self.run_js([dict(target('app.zen_browser.zen','YouTube — Zen Browser',2,835),width=835,height=939),
                     dict(target('app.zen_browser.zen','Technical review — Zen Browser',1,0,1),width=835,height=939)],
            "", """
            clock=1681;let first=windowFor('app.zen_browser.zen','app.zen_browser.zen','Zen Browser');add(first);
            first.caption='Technical review — Zen Browser';first.captionChanged.emit();
            clock=2251;let second=windowFor('app.zen_browser.zen','app.zen_browser.zen','Zen Browser');add(second);
            assert.equal(first.frameGeometry.x,0);assert.equal(second.frameGeometry.x,960);
            assert.equal(second.frameGeometry.width,960);assert.equal(second.frameGeometry.height,1080);
            assert.equal(second.desktops[0].id,'two');let r=messages.at(-1);
            assert.equal(r.missing.length,0);assert.equal(r.matched[1].strategy,'generic-caption-remaining-slot');
            assert.equal(r.unverified_geometry.length,0);
            """, screens=[dict(name='eDP-1',x=0,y=0,width=1670,height=939)])

    def test_generic_second_waits_until_first_title_known(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','Browser');let second=windowFor('browser','browser','Browser');workspace.stackingOrder=[second,first];",
            "assert.equal(messages[0].missing.length,2);first.caption='First — Browser';first.captionChanged.emit();assert.equal(second.desktops[0].id,'two');assert.equal(messages.at(-1).missing.length,0);")

    def test_generic_second_with_two_candidates_remains_ambiguous(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','First — Browser');let second=windowFor('browser','browser','Browser');let extra=windowFor('browser','browser','Browser');workspace.stackingOrder=[first,second,extra];",
            "assert.equal(second.frameGeometry.x,400);assert.equal(extra.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")

    def test_generic_remaining_rejects_unrelated_page_title(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','First — Browser');let second=windowFor('browser','browser','Unrelated — Browser');workspace.stackingOrder=[first,second];",
            "assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")

    def test_generic_remaining_does_not_override_manual_move(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','Browser');let second=windowFor('browser','browser','Browser');workspace.stackingOrder=[first,second];",
            "second.interactiveMoveResizeStarted.emit();second.frameGeometry.x=123;first.caption='First — Browser';first.captionChanged.emit();assert.equal(second.frameGeometry.x,123);assert.equal(second.desktops[0].id,'one');assert.equal(messages.at(-1).missing.length,1);")

    def test_generic_remaining_rejects_unrelated_desktop_and_output(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','First — Browser');let second=windowFor('browser','browser','Browser');second.desktops=[desktops[2]];workspace.stackingOrder=[first,second];",
            "assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','First — Browser');let second=windowFor('browser','browser','Browser');second.output={name:'HDMI',geometry:{x:1920,y:0,width:1920,height:1080}};workspace.stackingOrder=[first,second];",
            "assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,1);")

    def test_exact_duplicate_waits_for_ready_surface(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','First — Browser');first.readyForPainting=false;workspace.stackingOrder=[first];",
            "assert.equal(first.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,2);first.readyForPainting=true;first.readyForPaintingChanged.emit();assert.equal(first.frameGeometry.x,0);assert.equal(messages.at(-1).missing.length,1);")

    def test_asynchronous_geometry_readback_does_not_retry(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            """let first=windowFor('browser','browser','First — Browser');let second=windowFor('browser','browser','Browser');
            let actual={...first.frameGeometry}, requested=null, writes=0;
            Object.defineProperty(first,'frameGeometry',{get:()=>actual,set:r=>{requested={...r};writes++;}});
            workspace.stackingOrder=[first,second];""",
            """assert.equal(writes,1);let r=messages.at(-1);assert.equal(r.missing.length,0);
            assert.equal(r.unverified_geometry.length,1);assert.equal(r.matched[0].geometry_status,'pending');
            assert.equal(r.observed_windows[0].retired_reason,'assignment-issued');
            assert.equal(second.frameGeometry.x,960);clock=5000;actual={...requested};first.frameGeometryChanged.emit();
            r=messages.at(-1);assert.equal(r.unverified_geometry.length,0);assert.equal(r.matched[0].geometry_status,'confirmed');
            clock=6000;actual={...requested,x:480};first.frameGeometryChanged.emit();
            assert.equal(messages.at(-1).matched[0].geometry_status,'changed-after-confirmation');
            clock=7000;actual={...requested};first.frameGeometryChanged.emit();
            assert.equal(messages.at(-1).matched[0].geometry_status,'confirmed');assert.equal(writes,1);
            first.interactiveMoveResizeStarted.emit();actual={...requested,x:123};first.frameGeometryChanged.emit();
            assert.equal(messages.at(-1).matched[0].geometry_status,'user-controlled');assert.equal(writes,1);
            """)

    def test_generic_fallback_is_login_only(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','First — Browser');workspace.stackingOrder=[first];",
            "let second=windowFor('browser','browser','Browser');add(second);assert.equal(second.frameGeometry.x,400);", _login_restore=False)

    def test_after_deadline_no_geometry_diagnostics_or_rewrites(self):
        self.run_js([target('editor','Editor',1,0)],
            "let first=windowFor('editor','editor','Editor');workspace.stackingOrder=[first];",
            f"clock={LATE_WINDOW_BUDGET_MS + 1};let n=messages.length;first.frameGeometry.x=333;first.frameGeometryChanged.emit();assert.equal(messages.length,n);assert.equal(first.frameGeometry.x,333);")


    def test_both_zen_generic_then_title_silently_loaded(self):
        self.run_js([target('browser','YouTube — Zen Browser',2,960),target('browser','Review — Zen Browser',1,0,1)],
            "", f"""
            clock=1588;let first=windowFor('browser','browser','Zen Browser');add(first);
            clock=2176;let second=windowFor('browser','browser','Zen Browser');add(second);
            assert.equal(messages.at(-1).missing.length,2);first.caption='Review — Zen Browser';
            advanceTo({DUPLICATE_SETTLE_CHECK_MS});let r=messages.at(-1);
            assert.equal(r.missing.length,0);assert.equal(first.frameGeometry.x,0);assert.equal(second.frameGeometry.x,960);
            assert.equal(second.desktops[0].id,'two');assert.equal(r.report_event,'duplicate-settle-check');assert.equal(r.settle_check_status,'completed');
            assert.equal(timers.length,1);assert.equal(timers[0].running,false);
            """)

    def test_settle_does_not_guess_two_generic_windows(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','Browser');let second=windowFor('browser','browser','Browser');workspace.stackingOrder=[first,second];",
            f"advanceTo({DUPLICATE_SETTLE_CHECK_MS});assert.equal(first.frameGeometry.x,400);assert.equal(second.frameGeometry.x,400);assert.equal(messages.at(-1).missing.length,2);assert.equal(messages.at(-1).elapsed_ms,{DUPLICATE_SETTLE_CHECK_MS});")

    def test_pending_geometry_detects_missed_caption_without_retrying_placed(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','Browser');let second=windowFor('browser','browser','Browser');workspace.stackingOrder=[first,second];",
            "first.caption='First — Browser';first.frameGeometryChanged.emit();assert.equal(first.frameGeometry.x,0);assert.equal(second.frameGeometry.x,960);assert.equal(messages.at(-1).missing.length,0);first.frameGeometry.x=333;first.frameGeometryChanged.emit();assert.equal(first.frameGeometry.x,333);")

    def test_deferred_check_preserves_manual_movement(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','Browser');let second=windowFor('browser','browser','Browser');workspace.stackingOrder=[first,second];",
            f"second.interactiveMoveResizeStarted.emit();second.frameGeometry.x=123;first.caption='First — Browser';advanceTo({DUPLICATE_SETTLE_CHECK_MS});assert.equal(second.frameGeometry.x,123);assert.equal(first.frameGeometry.x,0);assert.equal(messages.at(-1).missing.length,1);")

    def test_deferred_check_never_reassigns_confirmed_or_unique_window(self):
        self.run_js([target('editor','Editor',1,0),target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let editor=windowFor('editor','editor','Editor');let first=windowFor('browser','browser','First — Browser');workspace.stackingOrder=[editor,first];",
            f"editor.frameGeometry.x=555;first.frameGeometry.x=222;let second=windowFor('browser','browser','Browser');workspace.stackingOrder.push(second);advanceTo({DUPLICATE_SETTLE_CHECK_MS});assert.equal(editor.frameGeometry.x,555);assert.equal(first.frameGeometry.x,222);assert.equal(second.frameGeometry.x,960);assert.equal(messages.at(-1).missing.length,0);")

    def test_no_settle_timer_in_manual_mode_or_unique_only(self):
        self.run_js([target('editor','Editor',1,0)], "", "assert.equal(timers.length,0);")
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)], "", "assert.equal(timers.length,0);", _login_restore=False)

    def test_settle_deadline_does_not_modify_any_windows(self):
        self.run_js([target('browser','First — Browser',1,0),target('browser','Second — Browser',2,960,1)],
            "let first=windowFor('browser','browser','Browser');let second=windowFor('browser','browser','Browser');workspace.stackingOrder=[first,second];",
            f"first.caption='First — Browser';advanceTo({LATE_WINDOW_BUDGET_MS+1});assert.equal(first.frameGeometry.x,400);assert.equal(second.frameGeometry.x,400);assert.equal(timers[0].running,false);")
