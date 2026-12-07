"""Reversible Pars SDDM-to-KDE lock-screen wallpaper synchronization tests."""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pars_motion.lockscreen import LockScreenError, LockScreenWallpaperManager, MANAGED_KEYS
from pars_motion.sddm import BUNDLE, SddmManager, THEMES


class LockScreenWallpaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = self.root / "home" / "tester"
        self.home.mkdir(parents=True)
        self.config = self.home / ".config"
        self.config.mkdir()
        self.data = self.home / ".local" / "share"
        self.state = self.home / ".local" / "state"
        self.cfg = self.config / "kscreenlockerrc"
        self.original = b"[Daemon]\nAutolock=false\nTimeout=0\n[Greeter]\nSomeOtherSetting=true\n"
        self.cfg.write_bytes(self.original)
        self.manager = LockScreenWallpaperManager(
            home=self.home, config_dir=self.config, data_home=self.data,
            state_home=self.state, bundle=BUNDLE,
        )

    def test_all_nine_theme_backgrounds_are_integrity_checked_and_synced(self):
        for slug in THEMES:
            result = self.manager.sync(slug)
            self.assertEqual(result["theme"], slug)
            self.assertTrue(Path(result["image"]).is_file())
            source = BUNDLE / "themes" / slug / "assets" / "background.jpg"
            self.assertEqual(hashlib.sha256(Path(result["image"]).read_bytes()).hexdigest(),
                             hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(self.manager.status()["theme"], slug)
        self.assertIn(b"Autolock=false", self.cfg.read_bytes())
        self.assertIn(b"Timeout=0", self.cfg.read_bytes())
        self.assertIn(b"SomeOtherSetting=true", self.cfg.read_bytes())

    def test_sync_and_restore_returns_exact_original_settings(self):
        self.manager.sync("pars-flow-pure")
        self.assertNotEqual(self.cfg.read_bytes(), self.original)
        result = self.manager.restore()
        self.assertTrue(result["restored"])
        self.assertEqual(result["skipped_external_changes"], [])
        self.assertEqual(self.cfg.read_bytes(), self.original)
        self.assertFalse(self.manager.status()["managed"])

    def test_switching_themes_keeps_original_backup_and_updates_wallpaper(self):
        first = self.manager.sync("pars-flow-pure")
        second = self.manager.sync("pars-neon")
        self.assertNotEqual(first["image"], second["image"])
        self.assertEqual(self.manager.status()["theme"], "pars-neon")
        self.manager.restore()
        self.assertEqual(self.cfg.read_bytes(), self.original)

    def test_external_user_change_is_preserved_on_restore(self):
        self.manager.sync("pars-flow-pure")
        text = self.cfg.read_text(encoding="utf-8").replace("SomeOtherSetting=true", "SomeOtherSetting=false")
        self.cfg.write_text(text, encoding="utf-8")
        # A later Pars theme selection captures the user's changed managed key as the new restore target.
        self.manager.sync("pars-neon")
        text = self.cfg.read_text(encoding="utf-8").replace("WallpaperPlugin=org.kde.image", "WallpaperPlugin=custom.plugin")
        self.cfg.write_text(text, encoding="utf-8")
        result = self.manager.restore()
        self.assertIn("plugin", result["skipped_external_changes"])
        restored = self.cfg.read_text(encoding="utf-8")
        self.assertIn("WallpaperPlugin=custom.plugin", restored)
        self.assertIn("SomeOtherSetting=false", restored)

    def test_original_missing_config_is_removed_after_restore(self):
        self.cfg.unlink()
        self.manager.sync("pars-flow-pure")
        self.manager.restore()
        self.assertFalse(self.cfg.exists())

    def test_original_missing_config_keeps_unrelated_user_settings_added_later(self):
        self.cfg.unlink()
        self.manager.sync("pars-flow-pure")
        with self.cfg.open("a", encoding="utf-8") as stream:
            stream.write("[Daemon]\nAutolock=false\n")
        self.manager.restore()
        self.assertTrue(self.cfg.exists())
        self.assertIn("Autolock=false", self.cfg.read_text(encoding="utf-8"))

    def test_corrupt_state_and_symlinked_config_are_rejected_without_changes(self):
        self.manager.sync("pars-flow-pure")
        state_before = self.manager.state_file.read_bytes()
        self.manager.state_file.write_text("not json", encoding="utf-8")
        config_before = self.cfg.read_bytes()
        with self.assertRaises(LockScreenError):
            self.manager.sync("pars-neon")
        self.assertEqual(self.cfg.read_bytes(), config_before)
        self.manager.state_file.write_bytes(state_before)
        self.cfg.unlink()
        target = self.home / "outside-config"
        target.write_bytes(config_before)
        self.cfg.symlink_to(target)
        with self.assertRaises(LockScreenError):
            self.manager.sync("pars-neon")
        self.assertEqual(target.read_bytes(), config_before)

    def test_unknown_theme_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.sync("not-a-theme")


class SddmLockScreenIntegrationTests(unittest.TestCase):
    class FakeLockScreen:
        def __init__(self):
            self.synced = []
            self.restores = 0
        def sync(self, slug):
            self.synced.append(slug)
            return {"theme": slug}
        def restore(self):
            self.restores += 1
            return {"restored": True}

    def test_activate_syncs_after_sddm_command_succeeds(self):
        fake = self.FakeLockScreen()
        manager = SddmManager(lockscreen=fake)
        completed = subprocess.CompletedProcess(["sudo"], 0)
        with patch("pars_motion.sddm.os.geteuid", return_value=1000), \
             patch.dict(os.environ, {"PARS_MOTION_GUI_AUTH": "1"}), \
             patch("pars_motion.sddm.run", return_value=completed):
            self.assertEqual(manager.operation("activate", "pars-flow-pure"), 0)
        self.assertEqual(fake.synced, ["pars-flow-pure"])

    def test_failed_sddm_operation_does_not_sync_lockscreen(self):
        fake = self.FakeLockScreen()
        manager = SddmManager(lockscreen=fake)
        with patch("pars_motion.sddm.os.geteuid", return_value=1000), \
             patch.dict(os.environ, {"PARS_MOTION_GUI_AUTH": "1"}), \
             patch("pars_motion.sddm.run", side_effect=RuntimeError("sddm failed")):
            with self.assertRaises(RuntimeError):
                manager.operation("activate", "pars-flow-pure")
        self.assertEqual(fake.synced, [])

    def test_restore_restores_previous_lockscreen_settings(self):
        fake = self.FakeLockScreen()
        manager = SddmManager(lockscreen=fake)
        completed = subprocess.CompletedProcess(["sudo"], 0)
        with patch("pars_motion.sddm.os.geteuid", return_value=1000), \
             patch.dict(os.environ, {"PARS_MOTION_GUI_AUTH": "1"}), \
             patch("pars_motion.sddm.run", return_value=completed):
            self.assertEqual(manager.operation("restore"), 0)
        self.assertEqual(fake.restores, 1)


if __name__ == "__main__":
    unittest.main()
