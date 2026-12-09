"""Tests for one-shot KDE session window-layout restoration."""
import base64
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from pars_motion.window_layout import RULE_PREFIX, LATE_WINDOW_BUDGET_MS, RESTORE_STRATEGY, WindowLayoutError, WindowLayoutManager


class FakeManager(WindowLayoutManager):
    def __init__(self, *args, snapshot=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixture = snapshot or {
            "captured_at": "2026-12-07T21:00:00+0300",
            "session_type": "wayland",
            "desktop_count": 3,
            "screens": [{"name": "eDP-1", "index": 0, "x": 0, "y": 0, "width": 1670, "height": 940}],
            "windows": [
                {"app": "app.zen_browser.zen", "class": "app.zen_browser.zen", "resourceName": "zen",
                 "role": "", "title": "Zen", "x": 0, "y": 0, "width": 835, "height": 939,
                 "desktop": 1, "desktopId": "desktop-one", "output": "eDP-1", "outputIndex": 0},
                {"app": "org.kde.konsole", "class": "org.kde.konsole", "resourceName": "konsole",
                 "role": "", "title": "Konsole", "x": 835, "y": 0, "width": 835, "height": 470,
                 "desktop": 1, "desktopId": "desktop-one", "output": "eDP-1", "outputIndex": 0},
                {"app": "org.kde.dolphin", "class": "org.kde.dolphin", "resourceName": "dolphin",
                 "role": "", "title": "Dolphin", "x": 835, "y": 470, "width": 835, "height": 470,
                 "desktop": 1, "desktopId": "desktop-one", "output": "eDP-1", "outputIndex": 0},
                {"app": "com.microsoft.VSCode", "class": "com.microsoft.VSCode", "resourceName": "code",
                 "role": "", "title": "Visual Studio Code", "x": 0, "y": 0, "width": 835, "height": 937,
                 "desktop": 2, "desktopId": "desktop-two", "output": "eDP-1", "outputIndex": 0},
            ],
            "skipped_duplicate_classes": [],
            "excluded_apps": ["flameshot"],
        }
        self.applied_result = {"applied": [w["app"] for w in self.fixture["windows"]], "missing": []}

    def capture(self, include_duplicate_windows=True, launch_missing_apps=False):
        windows, duplicate_groups, skipped = self._normalise_captured_windows(
            self.fixture["windows"], include_duplicate_windows=include_duplicate_windows
        )
        result = dict(self.fixture)
        result["windows"] = windows
        result["duplicate_window_groups"] = duplicate_groups
        result["skipped_duplicate_classes"] = skipped
        result["include_duplicate_windows"] = include_duplicate_windows
        result["launch_missing_apps"] = launch_missing_apps
        return result

    def _apply_once(self, snapshot):
        return self.applied_result

    def _reconfigure_kwin(self):
        self.runner(["/usr/bin/qdbus6", "org.kde.KWin", "/KWin", "reconfigure"], timeout=15)


class WindowLayoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = self.root / "home" / "tester"
        self.home.mkdir(parents=True)
        self.config = self.home / ".config"
        self.config.mkdir()
        self.state_home = self.home / ".local" / "state"
        self.manager = FakeManager(home=self.home, config_dir=self.config, state_home=self.state_home)
        self.manager.runner = lambda command, timeout=15: subprocess.CompletedProcess(command, 0, "ok", "")

    def _which(self, name):
        return {"pars-motion": "/home/tester/.local/bin/pars-motion", "qdbus6": "/usr/bin/qdbus6"}.get(name)

    def _save(self, **kwargs):
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            return self.manager.save(**kwargs)

    def test_system_install_autostart_prefers_system_launcher(self):
        with patch("pars_motion.window_layout.__file__",
                   "/usr/lib/pars-motion/pars_motion/window_layout.py"):
            with patch("pars_motion.window_layout.shutil.which",
                       return_value="/home/tester/.local/bin/pars-motion"):
                with patch("pars_motion.window_layout.Path.is_file", return_value=True), \
                     patch("pars_motion.window_layout.os.access", return_value=True):
                    content = self.manager._autostart_data().decode("utf-8")
        self.assertIn(
            'Exec="/usr/bin/pars-motion" window-layout restore-session --yes',
            content,
        )

    def test_save_creates_snapshot_and_phase_two_autostart_without_kwin_rules(self):
        result = self._save()
        self.assertEqual(result["window_count"], 4)
        self.assertFalse(result["persistent_kwin_rules"])
        self.assertFalse(self.manager.rules_file.exists())
        desktop = self.manager.autostart_file.read_text(encoding="utf-8")
        self.assertIn("window-layout restore-session --yes", desktop)
        self.assertIn("X-KDE-autostart-phase=2", desktop)
        self.assertEqual(desktop.splitlines()[0], "[Desktop Entry]")
        self.assertEqual(len(desktop.splitlines()), 8)
        self.assertNotIn(r"\n", desktop)
        self.assertTrue(self.manager._valid_autostart(desktop.encode()))
        state = json.loads(self.manager.state_file.read_text(encoding="utf-8"))
        self.assertEqual(state["schema"], 3)
        self.assertEqual(state["mode"], "session")
        self.assertEqual(state["restore_mode"], "once-after-ksmserver-session-restore")


    def _legacy_escaped_entry(self):
        self._save()
        original = self.manager.autostart_file.read_bytes()
        state = json.loads(self.manager.state_file.read_text())
        bad = original.replace(b"\n", b"\\n")
        state["autostart_sha256"] = hashlib.sha256(bad).hexdigest()
        self.manager.autostart_file.write_bytes(bad)
        self.manager.state_file.write_text(json.dumps(state))
        return original, state, bad

    def test_repair_escaped_autostart_preserves_snapshot_and_is_idempotent(self):
        correct, previous, bad = self._legacy_escaped_entry()
        self.assertFalse(self.manager.status()["automatic_restore_enabled"])
        self.assertFalse(self.manager.status()["autostart_format_valid"])
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            result = self.manager.repair_autostart()
            again = self.manager.repair_autostart()
        self.assertTrue(result["snapshot_preserved"])
        self.assertFalse(again["repaired"])
        self.assertEqual(self.manager.autostart_file.read_bytes(), correct)
        self.assertEqual(Path(result["backup"], "autostart.desktop").read_bytes(), bad)
        state = json.loads(self.manager.state_file.read_text())
        self.assertEqual(state["snapshot"], previous["snapshot"])
        self.assertEqual(state["autostart_sha256"], hashlib.sha256(correct).hexdigest())
        self.assertTrue(self.manager.status()["automatic_restore_enabled"])

    def test_repair_refuses_externally_changed_autostart(self):
        correct, previous, bad = self._legacy_escaped_entry()
        changed = bad + b"# changed"
        self.manager.autostart_file.write_bytes(changed)
        with self.assertRaisesRegex(WindowLayoutError, "differs"):
            self.manager.repair_autostart()
        self.assertEqual(self.manager.autostart_file.read_bytes(), changed)
        self.assertEqual(json.loads(self.manager.state_file.read_text()), previous)

    def test_repair_does_not_reenable_missing_autostart(self):
        self._save()
        self.manager.autostart_file.unlink()
        with self.assertRaisesRegex(WindowLayoutError, "missing or disabled"):
            self.manager.repair_autostart()
        self.assertFalse(self.manager.autostart_file.exists())

    def test_session_save_records_multiple_browser_windows_separately(self):
        self.manager.fixture["windows"].append({
            "app": "app.zen_browser.zen", "class": "app.zen_browser.zen", "resourceName": "zen",
            "role": "", "title": "Second browser window", "x": 835, "y": 0,
            "width": 835, "height": 470, "desktop": 1,
            "desktopId": "desktop-one", "output": "eDP-1", "outputIndex": 0,
        })
        result = self._save()
        self.assertEqual(result["window_count"], 5)
        self.assertEqual(len(result["duplicate_window_groups"]), 1)
        self.assertEqual([w["instance_index"] for w in result["windows"] if w["app"] == "app.zen_browser.zen"], [0, 1])
        self.assertEqual([w["class_instance_index"] for w in result["windows"] if w["class"] == "app.zen_browser.zen"], [0, 1])
        self.assertEqual(self.manager.status()["window_count"], 5)

    def test_save_does_not_create_per_app_remember_rules(self):
        self._save()
        self.assertFalse(self.manager.rules_file.exists())
        self.assertNotIn("Remember", self.manager.autostart_file.read_text(encoding="utf-8"))

    def test_status_reports_one_shot_restore_and_no_persistent_rules(self):
        self._save()
        status = self.manager.status()
        self.assertTrue(status["managed"])
        self.assertTrue(status["automatic_restore_enabled"])
        self.assertFalse(status["persistent_kwin_rules"])
        self.assertEqual(status["window_count"], 4)

    def test_restore_session_does_not_launch_apps_even_with_legacy_opt_in(self):
        self._save(launch_missing_apps=True)
        runtime = self.root / "runtime"
        runtime.mkdir()
        with patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(runtime), "XDG_SESSION_ID": "42", "XDG_SESSION_TYPE": "wayland"}):
            with patch.object(self.manager, "_launch_missing_applications",
                              return_value={"launched": [{"app": "app.zen_browser.zen"}], "unavailable": []}) as launch:
                result = self.manager.restore_session()
        launch.assert_not_called()
        self.assertTrue(result["restored"])
        self.assertEqual(result["application_launch"]["launched"], [])
        self.assertEqual(result["application_launch"]["managed_by"], "KDE")

    def test_restore_session_runs_once_per_runtime_session(self):
        self._save()
        runtime = self.root / "runtime"
        runtime.mkdir()
        with patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(runtime), "XDG_SESSION_ID": "42", "XDG_SESSION_TYPE": "wayland"}):
            first = self.manager.restore_session()
            second = self.manager.restore_session()
        self.assertTrue(first["restored"])
        self.assertEqual(len(first["applied"]), 4)
        self.assertTrue(second["already_restored_this_login"])

    def test_restore_session_never_reapplies_already_placed_windows(self):
        self._save()
        runtime = self.root / "runtime"
        runtime.mkdir()
        partial = {
            "applied": ["app.zen_browser.zen"],
            "missing": ["com.microsoft.VSCode", "org.kde.dolphin", "org.kde.konsole"],
        }
        with patch.dict(os.environ, {
            "XDG_RUNTIME_DIR": str(runtime),
            "XDG_SESSION_ID": "42",
            "XDG_SESSION_TYPE": "wayland",
        }):
            with patch.object(self.manager, "_apply_once",
                              side_effect=[partial, self.manager.applied_result]) as apply:
                with patch("pars_motion.window_layout.time.sleep"):
                    result = self.manager.restore_session()

        self.assertTrue(result["restored"])
        self.assertTrue(result["partial"])
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["late_window_budget_ms"], LATE_WINDOW_BUDGET_MS)
        self.assertEqual(result["restore_strategy"], RESTORE_STRATEGY)
        self.assertEqual(apply.call_count, 1)
        self.assertTrue(apply.call_args.args[0]["_login_restore"])
        self.assertTrue((runtime / "pars-motion-window-layout-restored").exists())

    def test_generated_script_has_only_bounded_single_shot_timer(self):
        source = self.manager._apply_script({**self.manager.fixture, "_login_restore": True}, "token")
        self.assertIn("settleTimer.singleShot=true", source)
        self.assertIn("if (observing && hasUnmatchedDuplicates())", source)
        self.assertEqual(source.count("settleTimer.start()"), 1)
        self.assertNotIn("setInterval", source)
        self.assertIn("subscribe(workspace.windowAdded", source)
        self.assertIn("retire(found)", source)
        self.assertIn("Date.now() >= deadline", source)

    def test_kwin_script_unloads_before_reading_journal(self):
        marker = "PARS_WINDOW_LAYOUT_APPLY:token:"
        calls = []
        def runner(command, timeout=20):
            calls.append(command)
            if "org.kde.kwin.Scripting.loadScript" in command:
                value = "42"
            elif command[0] == "/usr/bin/journalctl":
                value = marker + '{"applied":[],"missing":[]}'
            else:
                value = "true"
            return subprocess.CompletedProcess(command, 0, value, "")
        self.manager.runner = runner
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}),              patch("pars_motion.window_layout.os.geteuid", return_value=1000),              patch("pars_motion.window_layout.shutil.which", side_effect=lambda name: "/usr/bin/" + name):
            result = self.manager._run_kwin_script("print('test')", marker)
        self.assertEqual(json.loads(result), {"applied": [], "missing": []})
        self.assertEqual(len(calls), 4)
        self.assertIn("org.kde.kwin.Script.run", calls[1])
        self.assertIn("org.kde.kwin.Scripting.unloadScript", calls[2])
        self.assertEqual(calls[3][0], "/usr/bin/journalctl")
        self.assertIn("--grep", calls[3])

    def test_missing_journal_marker_does_not_restart_script(self):
        marker = "PARS_WINDOW_LAYOUT_APPLY:token:"
        calls = []
        def runner(command, timeout=20):
            calls.append(command)
            if command[0] == "/usr/bin/journalctl":
                raise WindowLayoutError("/usr/bin/journalctl exited 1: no matches")
            return subprocess.CompletedProcess(command, 0, "42", "")
        self.manager.runner = runner
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}),              patch("pars_motion.window_layout.os.geteuid", return_value=1000),              patch("pars_motion.window_layout.shutil.which", side_effect=lambda name: "/usr/bin/" + name),              patch("pars_motion.window_layout.time.sleep") as sleep:
            with self.assertRaisesRegex(WindowLayoutError, "not retried"):
                self.manager._run_kwin_script("print('test')", marker)
        self.assertEqual(len(calls), 5)
        self.assertIn("org.kde.kwin.Scripting.unloadScript", calls[2])
        sleep.assert_called_once_with(0.15)

    def test_restore_session_empty_result_is_still_claimed_once(self):
        self._save()
        runtime = self.root / "runtime"
        runtime.mkdir()
        partial = {
            "applied": [],
            "missing": [w["app"] for w in self.manager.fixture["windows"]],
        }
        with patch.dict(os.environ, {
            "XDG_RUNTIME_DIR": str(runtime),
            "XDG_SESSION_ID": "42",
            "XDG_SESSION_TYPE": "wayland",
        }):
            with patch.object(self.manager, "_apply_once", return_value=partial):
                with patch("pars_motion.window_layout.time.monotonic",
                           side_effect=[0.0, 0.0, 91.0]):
                    result = self.manager.restore_session()

        self.assertFalse(result["restored"])
        self.assertTrue(result["partial"])
        self.assertTrue((runtime / "pars-motion-window-layout-restored").exists())
        with patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(runtime), "XDG_SESSION_ID": "42"}):
            self.assertTrue(self.manager.restore_session()["already_restored_this_login"])

    def test_restore_removes_only_automatic_restore_entry_and_snapshot(self):
        self._save()
        result = self.manager.restore()
        self.assertTrue(result["restored"])
        self.assertFalse(self.manager.autostart_file.exists())
        self.assertFalse(self.manager.state_file.exists())
        self.assertFalse(self.manager.rules_file.exists())

    def test_apply_is_one_shot_and_does_not_write_rules(self):
        self._save()
        result = self.manager.apply()
        self.assertEqual(len(result["applied"]), 4)
        self.assertFalse(self.manager.rules_file.exists())

    def test_rules_mode_creates_persistent_remember_rules_without_autostart(self):
        original = "[General]\ncount=1\nrules=user-rule\n\n[user-rule]\nDescription=User rule\nwmclass=org.example.App\n"
        self.manager.rules_file.write_text(original, encoding="utf-8")
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            result = self.manager.save(mode="rules")
        self.assertEqual(result["mode"], "rules")
        self.assertTrue(result["persistent_kwin_rules"])
        self.assertEqual(result["window_count"], 4)
        self.assertFalse(self.manager.autostart_file.exists())
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("Description=User rule", text)
        self.assertEqual(text.count("positionrule=4"), 4)
        self.assertEqual(text.count("sizerule=4"), 4)
        state = json.loads(self.manager.state_file.read_text(encoding="utf-8"))
        self.assertEqual(state["schema"], 3)
        self.assertEqual(state["mode"], "rules")
        self.assertTrue(self.manager.status()["persistent_kwin_rules"])
        self.assertTrue(self.manager.status()["matches"])

    def test_v0114_legacy_remember_state_can_be_refreshed_in_rules_mode(self):
        original = "[General]\ncount=1\nrules=user-rule\n\n[user-rule]\nDescription=User rule\nwmclass=org.example.App\n"
        current = original + "\n[pars-old]\nDescription=" + RULE_PREFIX + "org.kde.dolphin\nwmclass=org.kde.dolphin\n"
        self.manager.rules_file.write_text(current, encoding="utf-8")
        legacy = {
            "schema": 1, "snapshot": self.manager.fixture, "rule_ids": ["pars-old"],
            "original_existed": True,
            "original_config_b64": base64.b64encode(original.encode()).decode("ascii"),
            "original_mode": 0o600,
            "applied_sha256": hashlib.sha256(current.encode()).hexdigest(),
        }
        self.manager.state_file.parent.mkdir(parents=True)
        self.manager.state_file.write_text(json.dumps(legacy), encoding="utf-8")
        result = self._save_rules()
        self.assertEqual(result["mode"], "rules")
        self.assertEqual(self.manager.status()["rules_expected"], 4)
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("[user-rule]", text)
        self.assertEqual(text.count("positionrule=4"), 4)

    def test_v0115_session_state_migrates_to_rules_mode(self):
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            autostart = self.manager._autostart_data()
        self.manager.autostart_file.parent.mkdir(parents=True)
        self.manager.autostart_file.write_bytes(autostart)
        self.manager.state_file.parent.mkdir(parents=True)
        legacy = {"schema": 2, "snapshot": self.manager.fixture,
                  "autostart_sha256": hashlib.sha256(autostart).hexdigest()}
        self.manager.state_file.write_text(json.dumps(legacy), encoding="utf-8")
        result = self._save_rules()
        self.assertEqual(result["mode"], "rules")
        self.assertFalse(self.manager.autostart_file.exists())
        self.assertTrue(self.manager.status()["persistent_kwin_rules"])

    def test_rules_mode_does_not_reposition_later_manual_windows_by_autostart(self):
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            self._save_rules()
        result = self.manager.restore_session()
        self.assertFalse(result["restored"])
        self.assertIn("persistent KWin rules", result["reason"])

    def _save_rules(self):
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            return self.manager.save(mode="rules")

    def test_switch_from_rules_to_session_removes_only_managed_rules(self):
        original = "[General]\ncount=1\nrules=user-rule\n\n[user-rule]\nDescription=User rule\nwmclass=org.example.App\n"
        self.manager.rules_file.write_text(original, encoding="utf-8")
        self._save_rules()
        result = self._save()
        self.assertEqual(result["mode"], "session")
        self.assertTrue(self.manager.autostart_file.exists())
        self.assertEqual(self.manager.rules_file.read_text(encoding="utf-8"), original)
        self.assertNotIn(RULE_PREFIX, self.manager.rules_file.read_text(encoding="utf-8"))
        self.assertFalse(self.manager.status()["persistent_kwin_rules"])

    def test_switch_from_session_to_rules_removes_owned_autostart(self):
        self._save()
        self.assertTrue(self.manager.autostart_file.exists())
        result = self._save_rules()
        self.assertEqual(result["mode"], "rules")
        self.assertFalse(self.manager.autostart_file.exists())
        self.assertTrue(self.manager.status()["persistent_kwin_rules"])

    def test_restore_rules_mode_restores_original_kwin_rules_exactly(self):
        original = "[General]\ncount=1\nrules=user-rule\n\n[user-rule]\nDescription=User rule\nwmclass=org.example.App\n"
        self.manager.rules_file.write_text(original, encoding="utf-8")
        self._save_rules()
        result = self.manager.restore()
        self.assertTrue(result["restored"])
        self.assertEqual(result["previous_mode"], "rules")
        self.assertEqual(self.manager.rules_file.read_text(encoding="utf-8"), original)
        self.assertFalse(self.manager.state_file.exists())

    def test_rules_mode_preserves_external_kwin_edits_when_disabling(self):
        self._save_rules()
        with self.manager.rules_file.open("a", encoding="utf-8") as stream:
            stream.write("\n[external-rule]\nDescription=External\nwmclass=org.external.App\n")
        result = self.manager.restore()
        self.assertTrue(result["external_changes_preserved"])
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("[external-rule]", text)
        self.assertNotIn(RULE_PREFIX, text)


    def test_capture_keeps_separate_windows_from_same_browser(self):
        windows = [
            {"app": "app.zen_browser.zen", "class": "zen", "resourceName": "zen", "role": "",
             "title": "First tab", "x": 0, "y": 0, "width": 800, "height": 700, "desktop": 1},
            {"app": "app.zen_browser.zen", "class": "zen", "resourceName": "zen", "role": "",
             "title": "Second tab", "x": 800, "y": 0, "width": 800, "height": 700, "desktop": 1},
        ]
        saved, groups, skipped = WindowLayoutManager._normalise_captured_windows(windows)
        self.assertEqual(len(saved), 2)
        self.assertEqual([item["instance_index"] for item in saved], [0, 1])
        self.assertEqual([item["class_instance_index"] for item in saved], [0, 1])
        self.assertEqual(groups, [["app.zen_browser.zen", "zen", "", "2"]])
        self.assertEqual(skipped, [])

    def test_legacy_session_snapshot_disables_extra_app_launches(self):
        self._save()
        state = json.loads(self.manager.state_file.read_text(encoding="utf-8"))
        state["snapshot"].pop("launch_missing_apps", None)
        self.manager.state_file.write_text(json.dumps(state), encoding="utf-8")
        self.assertFalse(self.manager.status()["launch_missing_apps"])

    def test_session_snapshot_legacy_launch_flag_is_ignored(self):
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            result = self.manager.save(launch_missing_apps=True)
        self.assertFalse(result["launch_missing_apps"])
        state = json.loads(self.manager.state_file.read_text(encoding="utf-8"))
        self.assertFalse(state["snapshot"]["launch_missing_apps"])
        self.assertFalse(self.manager.status()["launch_missing_apps"])

    def test_launch_missing_apps_starts_multiwindow_application_once(self):
        first = dict(self.manager.fixture["windows"][0])
        first["desktopFile"] = "app.zen_browser.zen"
        second = dict(first, title="Second Zen window", x=835)
        snapshot = {"windows": [first, second]}
        current_two = [dict(first), dict(second)]
        self.manager._probe_current_windows = Mock(side_effect=[[], current_two])
        with patch("pars_motion.window_layout.shutil.which", return_value="/usr/bin/gtk-launch"):
            with patch("pars_motion.window_layout.subprocess.Popen") as popen:
                result = self.manager._launch_missing_applications(snapshot)
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(popen.call_args_list[0].args[0], ["/usr/bin/gtk-launch", "app.zen_browser.zen"])
        self.assertEqual(len(result["launched"]), 1)
        self.assertEqual(result["launched"][0]["windows_seen"], 2)
        self.assertEqual(result["partial"], [])
        self.assertEqual(result["unavailable"], [])

    def test_launch_missing_apps_does_not_relaunch_app_when_one_window_is_present(self):
        first = dict(self.manager.fixture["windows"][0])
        first["desktopFile"] = "app.zen_browser.zen"
        second = dict(first, title="Second Zen window", x=835)
        snapshot = {"windows": [first, second]}
        self.manager._probe_current_windows = Mock(return_value=[dict(first)])
        with patch("pars_motion.window_layout.shutil.which", return_value="/usr/bin/gtk-launch"):
            with patch("pars_motion.window_layout.subprocess.Popen") as popen:
                result = self.manager._launch_missing_applications(snapshot)
        popen.assert_not_called()
        self.assertEqual(len(result["already_present"]), 1)
        self.assertEqual(result["partial"][0]["windows_seen"], 1)
        self.assertEqual(result["partial"][0]["windows_expected"], 2)

    def test_window_identity_fallback_accepts_missing_desktop_id_but_rejects_conflict(self):
        target = {"app": "app.zen_browser.zen", "desktopFile": "app.zen_browser.zen",
                  "class": "zen", "resourceName": "zen", "role": ""}
        missing_id = {"app": "zen", "desktopFile": "", "class": "zen", "resourceName": "zen", "role": ""}
        other_app = {"app": "brave-whatsapp", "desktopFile": "brave-whatsapp",
                     "class": "zen", "resourceName": "zen", "role": ""}
        self.assertTrue(self.manager._window_identity_matches(target, missing_id))
        self.assertFalse(self.manager._window_identity_matches(target, other_app))

    def test_apply_script_uses_global_pairing_and_instance_order_before_geometry(self):
        script = WindowLayoutManager._apply_script({"windows": [{
            "app": "app.zen_browser.zen", "class": "zen", "role": "", "title": "First",
            "x": 0, "y": 0, "width": 800, "height": 600, "instance_index": 0,
            "class_instance_index": 0,
        }]}, "test-token")
        self.assertIn("pairs.sort(function(a, b)", script)
        self.assertIn("score += Math.max(0, 50000 - ordinalDelta * 10000)", script)
        self.assertIn("score += Math.max(0, 1000 -", script)
        self.assertIn("class_instance_index", script)
        self.assertIn('strategy:pair.titleExact ? "title"', script)

    def test_desktop_entry_fallback_expands_field_codes_without_a_shell(self):
        applications = self.home / ".local/share/applications"
        applications.mkdir(parents=True)
        desktop = applications / "app.zen_browser.zen.desktop"
        desktop.write_text(
            "[Desktop Entry]\nType=Application\nName=Zen Browser\nExec=/usr/bin/true %U --title=%c --desktop=%k\n",
            encoding="utf-8",
        )
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(self.home / ".local/share"), "XDG_DATA_DIRS": "/usr/share"}):
            command, cwd = self.manager._desktop_entry_command("app.zen_browser.zen")
        self.assertEqual(command[0], "/usr/bin/true")
        self.assertIn("--title=Zen Browser", command)
        self.assertIn(f"--desktop={desktop}", command)
        self.assertIsNone(cwd)

    def test_launch_missing_apps_skips_windows_without_a_desktop_entry(self):
        window = dict(self.manager.fixture["windows"][0])
        window["desktopFile"] = ""
        snapshot = {"windows": [window]}
        self.manager._probe_current_windows = Mock(return_value=[])
        with patch("pars_motion.window_layout.shutil.which", return_value="/usr/bin/gtk-launch"):
            with patch("pars_motion.window_layout.subprocess.Popen") as popen:
                result = self.manager._launch_missing_applications(snapshot)
        popen.assert_not_called()
        self.assertEqual(result["unavailable"][0]["app"], window["app"])

    def test_duplicate_browser_windows_can_be_excluded_by_option(self):
        windows = [
            {"app": "app.zen_browser.zen", "class": "zen", "resourceName": "zen", "role": "",
             "title": "First tab", "x": 0, "y": 0, "width": 800, "height": 700, "desktop": 1},
            {"app": "app.zen_browser.zen", "class": "zen", "resourceName": "zen", "role": "",
             "title": "Second tab", "x": 800, "y": 0, "width": 800, "height": 700, "desktop": 1},
            {"app": "org.kde.konsole", "class": "konsole", "resourceName": "konsole", "role": "",
             "title": "Terminal", "x": 0, "y": 700, "width": 800, "height": 300, "desktop": 1},
        ]
        saved, groups, skipped = WindowLayoutManager._normalise_captured_windows(
            windows, include_duplicate_windows=False
        )
        self.assertEqual([item["app"] for item in saved], ["app.zen_browser.zen", "org.kde.konsole"])
        self.assertEqual(len(groups), 1)
        self.assertEqual(skipped, [["app.zen_browser.zen", "zen", ""]])

    def test_persistent_rules_refuse_ambiguous_duplicate_windows(self):
        self.manager.fixture["windows"].append({
            "app": "app.zen_browser.zen", "class": "app.zen_browser.zen", "resourceName": "zen",
            "role": "", "title": "Second browser window", "x": 500, "y": 0,
            "width": 800, "height": 700, "desktop": 1,
            "desktopId": "desktop-one", "output": "eDP-1", "outputIndex": 0,
        })
        with self.assertRaisesRegex(WindowLayoutError, "cannot safely distinguish"):
            self.manager.save(mode="rules", include_duplicate_windows=True)

    def test_probe_excludes_capture_tools_and_non_normal_windows(self):
        script = self.manager._probe_script("token")
        self.assertIn('"flameshot"', script)
        self.assertIn('"pars-motion"', script)
        self.assertIn("w.specialWindow", script)
        self.assertIn("w.transient", script)
        self.assertIn("w.skipTaskbar", script)
        self.assertIn("resourceName", script)
        self.assertIn("desktopFile || cls || resourceName", script)
        self.assertIn("minimized: !!w.minimized", script)

    def test_apply_script_uses_plain_geometry_object_not_qt_rect(self):
        script = self.manager._apply_script(self.manager.fixture, "token")
        self.assertIn("workspace.stackingOrder", script)
        self.assertIn("targetTitle === candidateTitle", script)
        self.assertIn("candidate.groupIndex", script)
        self.assertIn("found.desktops = [desiredDesktop]", script)
        self.assertIn("found.frameGeometry = rect", script)
        self.assertIn("var rect = {x:target.x,y:target.y,width:target.width,height:target.height}", script)
        self.assertNotIn("Qt.rect", script)
        self.assertIn("workspace.sendClientToScreen", script)

    def test_legacy_v0114_remember_rules_are_removed_on_next_save(self):
        original = "[General]\ncount=1\nrules=user-rule\n\n[user-rule]\nDescription=User rule\nwmclass=org.example.App\n"
        current = original + "\n[pars-old]\nDescription=" + RULE_PREFIX + "org.kde.dolphin\nwmclass=org.kde.dolphin\n"
        self.manager.rules_file.write_text(current, encoding="utf-8")
        legacy = {
            "schema": 1,
            "snapshot": self.manager.fixture,
            "rule_ids": ["pars-old"],
            "original_existed": True,
            "original_config_b64": base64.b64encode(original.encode()).decode("ascii"),
            "original_mode": 0o600,
            "applied_sha256": hashlib.sha256(current.encode()).hexdigest(),
        }
        self.manager.state_file.parent.mkdir(parents=True)
        self.manager.state_file.write_text(json.dumps(legacy), encoding="utf-8")
        result = self._save()
        self.assertTrue(result["legacy_rules_removed"])
        self.assertEqual(self.manager.rules_file.read_text(encoding="utf-8"), original)
        self.assertNotIn(RULE_PREFIX, self.manager.rules_file.read_text(encoding="utf-8"))
        self.assertEqual(self.manager.status()["window_count"], 4)

    def test_legacy_migration_preserves_external_kwin_edits(self):
        current = "[General]\ncount=2\nrules=user-rule,pars-old\n\n[user-rule]\nDescription=User rule\n\n[pars-old]\nDescription=" + RULE_PREFIX + "org.kde.dolphin\n"
        self.manager.rules_file.write_text(current, encoding="utf-8")
        legacy = {
            "schema": 1, "snapshot": self.manager.fixture, "rule_ids": ["pars-old"],
            "original_existed": False, "original_config_b64": None, "original_mode": 0o600,
            "applied_sha256": "external-change-hash",
        }
        self.manager.state_file.parent.mkdir(parents=True)
        self.manager.state_file.write_text(json.dumps(legacy), encoding="utf-8")
        result = self._save()
        self.assertTrue(result["external_kwin_edits_preserved"])
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("[user-rule]", text)
        self.assertNotIn(RULE_PREFIX, text)
        self.assertIn("rules=user-rule", text)

    def test_external_autostart_entry_is_not_overwritten(self):
        self.manager.autostart_file.parent.mkdir(parents=True)
        self.manager.autostart_file.write_text("[Desktop Entry]\nName=Other\n", encoding="utf-8")
        with patch("pars_motion.window_layout.shutil.which", side_effect=self._which):
            with self.assertRaisesRegex(WindowLayoutError, "different contents"):
                self.manager.save()
        self.assertEqual(self.manager.autostart_file.read_text(encoding="utf-8"), "[Desktop Entry]\nName=Other\n")

    def test_status_without_saved_layout_is_non_destructive(self):
        status = self.manager.status()
        self.assertFalse(status["managed"])
        self.assertFalse(status["snapshot_exists"])
        self.assertFalse(status["rules_file_exists"])
        self.assertEqual(status["default_mode"], "session")
        self.assertEqual(status["available_modes"], ["session", "rules"])
        self.assertFalse(self.manager.rules_file.exists())

    def test_symlinked_rules_file_is_rejected_during_legacy_cleanup(self):
        target = self.root / "outside"
        target.write_text("[General]\n", encoding="utf-8")
        self.manager.rules_file.symlink_to(target)
        with self.assertRaises(WindowLayoutError):
            self.manager._read_rules()
        self.assertEqual(target.read_text(encoding="utf-8"), "[General]\n")


if __name__ == "__main__":
    unittest.main()
