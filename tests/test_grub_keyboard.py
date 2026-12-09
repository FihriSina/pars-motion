from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import subprocess
import unittest

from pars_motion.grub_keyboard import KeyboardLayout, build_keymap, first_system_layout


class GrubKeyboardTests(unittest.TestCase):
    def test_kde_first_layout_and_matching_variant_win(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "root"
            home = Path(temp) / "home" / "test-user"
            (home / ".config").mkdir(parents=True)
            (home / ".config" / "kxkbrc").write_text(
                "[Layout]\nUse=true\nModel=pc105\nLayoutList=tr,us\nVariantList=f,\n",
                encoding="utf-8",
            )
            default = root / "etc/default/keyboard"
            default.parent.mkdir(parents=True)
            default.write_text('XKBLAYOUT="us"\n', encoding="utf-8")
            self.assertEqual(first_system_layout(home, root), KeyboardLayout("tr", "f", "pc105", "KDE"))

    def test_system_keyboard_is_used_when_kde_layout_is_disabled(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "root"
            home = Path(temp) / "home" / "test-user"
            (home / ".config").mkdir(parents=True)
            (home / ".config" / "kxkbrc").write_text(
                "[Layout]\nUse=false\nLayoutList=us,tr\n", encoding="utf-8"
            )
            default = root / "etc/default/keyboard"
            default.parent.mkdir(parents=True)
            default.write_text(
                'XKBMODEL="pc104"\nXKBLAYOUT="tr,us"\nXKBVARIANT="q,f"\n',
                encoding="utf-8",
            )
            self.assertEqual(first_system_layout(home, root), KeyboardLayout("tr", "q", "pc104", "system"))

    def test_invalid_layout_is_not_passed_to_compiler(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "root"
            default = root / "etc/default/keyboard"
            default.parent.mkdir(parents=True)
            default.write_text('XKBLAYOUT="../../bad"\n', encoding="utf-8")
            self.assertIsNone(first_system_layout(Path(temp) / "home", root))

    def test_build_keymap_uses_first_layout_and_variant(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "system.gkb"
            layout = KeyboardLayout("tr", "f", "pc105", "KDE")
            commands = {
                "grub-kbdcomp": "/usr/bin/grub-kbdcomp",
                "ckbcomp": "/usr/bin/ckbcomp",
                "grub-mklayout": "/usr/bin/grub-mklayout",
            }

            def fake_run(args, **kwargs):
                output.write_bytes(b"GKB-TEST-MAP-0123456789")
                return subprocess.CompletedProcess(args, 0, "", "")

            with patch("pars_motion.grub_keyboard.shutil.which", side_effect=commands.get), \
                 patch("pars_motion.grub_keyboard.subprocess.run", side_effect=fake_run) as run:
                self.assertEqual(build_keymap(layout, output), output)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][3:], ["-model", "pc105", "-layout", "tr", "-variant", "f"])

    def test_direct_compiler_fallback_uses_ckbcomp_and_grub_mklayout(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "system.gkb"
            commands = {"grub-kbdcomp": None, "ckbcomp": "/usr/bin/ckbcomp", "grub-mklayout": "/usr/bin/grub-mklayout"}
            calls = []

            def fake_run(args, **kwargs):
                calls.append((args, kwargs))
                if args[0] == "/usr/bin/ckbcomp":
                    return subprocess.CompletedProcess(args, 0, b"compiled-linux-keymap", b"")
                output.write_bytes(b"GKB-FALLBACK-TEST-012345")
                return subprocess.CompletedProcess(args, 0, b"", b"")

            with patch("pars_motion.grub_keyboard.shutil.which", side_effect=commands.get), \
                 patch("pars_motion.grub_keyboard.subprocess.run", side_effect=fake_run):
                build_keymap(KeyboardLayout("tr", "q"), output)
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0][0][1:], ["-model", "pc105", "-layout", "tr", "-variant", "q"])
            self.assertEqual(calls[1][1]["input"], b"compiled-linux-keymap")
            self.assertTrue(output.is_file())

    def test_missing_compiler_fails_without_creating_map(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "system.gkb"
            with patch("pars_motion.grub_keyboard.shutil.which", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "grub-common and console-setup"):
                    build_keymap(KeyboardLayout("tr"), output)
            self.assertFalse(output.exists())

    def test_existing_output_is_never_overwritten(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / "system.gkb"
            output.write_bytes(b"existing")
            with self.assertRaisesRegex(RuntimeError, "Refusing to overwrite"):
                build_keymap(KeyboardLayout("tr"), output)
            self.assertEqual(output.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
