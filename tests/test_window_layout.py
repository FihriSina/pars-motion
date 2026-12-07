"""Tests for reversible Wayland window-layout snapshots and KWin rules."""
import base64
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pars_motion.window_layout import RULE_PREFIX, WindowLayoutError, WindowLayoutManager


class FakeManager(WindowLayoutManager):
    def __init__(self, *args, snapshot=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixture = snapshot or {
            "captured_at": "2026-12-07T21:00:00+0300",
            "session_type": "wayland",
            "desktop_count": 3,
            "screens": [{"name": "eDP-1", "index": 0}],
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
        }

    def capture(self):
        return self.fixture

    def apply(self):
        return {"applied": [w["app"] for w in self.fixture["windows"]], "missing": []}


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
        self.manager = FakeManager(home=self.home, config_dir=self.config,
                                   state_home=self.state_home)
        self.manager.runner = lambda command, timeout=15: subprocess.CompletedProcess(command, 0, "ok", "")

    def _save(self):
        with patch("pars_motion.window_layout.shutil.which", return_value="/usr/bin/qdbus6"):
            return self.manager.save()

    def test_save_creates_apply_initially_rules_for_app_geometry_desktop_and_output(self):
        result = self._save()
        self.assertEqual(result["window_count"], 4)
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("position=835,470", text)
        self.assertIn("positionrule=4", text)
        self.assertIn("size=835,470", text)
        self.assertIn("sizerule=4", text)
        self.assertIn("desktops=desktop-two", text)
        self.assertIn("desktopsrule=4", text)
        self.assertIn("screen=0", text)
        self.assertIn("screenrule=4", text)
        self.assertNotIn("desktop=2", text)
        self.assertEqual(self.manager.status()["rules_present"], 4)

    def test_save_preserves_existing_user_rules_and_updates_general_list(self):
        original = (
            "[General]\ncount=1\nrules=user-rule\n\n"
            "[user-rule]\nDescription=User rule\nwmclass=org.example.App\nwmclassmatch=1\n"
        )
        self.manager.rules_file.write_text(original, encoding="utf-8")
        self._save()
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("[user-rule]", text)
        self.assertIn("Description=User rule", text)
        self.assertIn("count=5", text)
        self.assertIn("rules=user-rule,", text)

    def test_second_save_replaces_only_pars_motion_rules(self):
        self._save()
        first = self.manager.status()
        self.manager.fixture["windows"][0]["x"] = 123
        self._save()
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("position=123,0", text)
        self.assertEqual(text.count(RULE_PREFIX), 4)
        self.assertEqual(self.manager.status()["window_count"], 4)

    def test_restore_returns_exact_original_rules_file(self):
        original = b"[General]\ncount=1\nrules=existing\n\n[existing]\nDescription=Keep\n"
        self.manager.rules_file.write_bytes(original)
        self._save()
        result = self.manager.restore()
        self.assertFalse(result["external_changes_preserved"])
        self.assertEqual(self.manager.rules_file.read_bytes(), original)
        self.assertFalse(self.manager.status()["managed"])

    def test_restore_removes_managed_rules_but_preserves_external_edits(self):
        self._save()
        with self.manager.rules_file.open("a", encoding="utf-8") as stream:
            stream.write("\n[external-rule]\nDescription=Added later\nwmclass=external\n")
        result = self.manager.restore()
        self.assertTrue(result["external_changes_preserved"])
        text = self.manager.rules_file.read_text(encoding="utf-8")
        self.assertIn("[external-rule]", text)
        self.assertNotIn(RULE_PREFIX, text)
        self.assertFalse(self.manager.status()["managed"])

    def test_status_without_saved_layout_is_non_destructive(self):
        self.assertEqual(self.manager.status(), {
            "managed": False, "snapshot_exists": False, "rules_file_exists": False
        })
        self.assertFalse(self.manager.rules_file.exists())

    def test_apply_script_uses_stable_app_identity_and_wayland_window_properties(self):
        script = self.manager._apply_script(self.manager.fixture, "token")
        self.assertIn("workspace.stackingOrder", script)
        self.assertIn("desktopFileName", script)
        self.assertIn("resourceClass", script)
        self.assertIn("found.desktops = [workspace.desktops[t.desktop - 1]]", script)
        self.assertIn("found.frameGeometry = Qt.rect", script)
        self.assertIn("workspace.sendClientToScreen", script)

    def test_probe_ignores_panels_popups_and_all_desktops_windows(self):
        script = self.manager._probe_script("token")
        self.assertIn("w.specialWindow", script)
        self.assertIn("w.transient", script)
        self.assertIn("w.skipTaskbar", script)
        self.assertIn("w.onAllDesktops", script)
        self.assertIn("desktopId = String(w.desktops[0].id", script)

    def test_capture_skips_ambiguous_duplicate_application_windows(self):
        windows = self.manager.fixture["windows"]
        windows.append(dict(windows[0]))
        self.manager.fixture = dict(self.manager.fixture, windows=windows)
        # capture() is overridden in this fixture, so test the duplicate filtering
        # by using the production post-processing through a temporary subclass.
        class CaptureManager(WindowLayoutManager):
            def _run_kwin_script(self, source, marker, timeout=20):
                return json.dumps({"desktopCount": 3, "windows": windows})
        manager = CaptureManager(home=self.home, config_dir=self.config, state_home=self.state_home)
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            captured = manager.capture()
        self.assertEqual(len(captured["windows"]), 3)
        self.assertEqual(captured["desktop_count"], 3)
        self.assertEqual(len(captured["skipped_duplicate_classes"]), 1)

    def test_symlinked_rules_file_is_rejected(self):
        target = self.root / "outside"
        target.write_text("[General]\n", encoding="utf-8")
        self.manager.rules_file.symlink_to(target)
        with self.assertRaises(WindowLayoutError):
            self.manager._read_rules()
        self.assertEqual(target.read_text(encoding="utf-8"), "[General]\n")


if __name__ == "__main__":
    unittest.main()
