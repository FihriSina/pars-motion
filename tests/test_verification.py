"""Regression tests for the mandatory Qt runner; no package installation."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import verify
from pars_motion import patches
from pars_motion.engine import MotionError
from test_motion import FakeEngine, PANEL_SOURCE


class VerificationTests(unittest.TestCase):
    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return verify.main(list(args))

    def test_isolation_restores_environment(self):
        before = os.environ.copy()
        with verify.isolated_environment():
            home = Path(os.environ['HOME'])
            self.assertTrue(home.is_dir())
            self.assertEqual(os.environ['QT_QPA_PLATFORM'], 'offscreen')
            self.assertNotIn('DBUS_SESSION_BUS_ADDRESS', os.environ)
            self.assertEqual(Path(os.environ['XDG_RUNTIME_DIR']).stat().st_mode & 0o777, 0o700)
        self.assertFalse(home.exists())
        self.assertEqual(os.environ.copy(), before)

    def test_missing_qt_blocks_without_install_or_discovery(self):
        with patch.object(verify, 'probe_qt', return_value=(False, 'missing')), patch.object(verify, 'install_qt') as install, patch.object(verify, 'load_suite') as load:
            self.assertEqual(self.invoke(), 2)
            install.assert_not_called(); load.assert_not_called()

    def test_explicit_install_reprobes(self):
        with patch.object(verify, 'probe_qt', side_effect=[(False, 'missing'), (True, 'ready')]) as probe, patch.object(verify, 'install_qt', return_value=True) as install:
            self.assertEqual(self.invoke('--install-deps', '--probe-qt'), 0)
            self.assertEqual(probe.call_count, 2)
            install.assert_called_once_with()

    def test_successful_probe_does_not_install(self):
        with patch.object(verify, 'probe_qt', return_value=(True, 'ready')), patch.object(verify, 'install_qt') as install:
            self.assertEqual(self.invoke('--install-deps', '--probe-qt'), 0)
            install.assert_not_called()

    def test_failed_install_does_not_continue(self):
        with patch.object(verify, 'probe_qt', return_value=(False, 'missing')) as probe, patch.object(verify, 'install_qt', return_value=False), patch.object(verify, 'load_suite') as load:
            self.assertEqual(self.invoke('--install-deps'), 2)
            self.assertEqual(probe.call_count, 1)
            load.assert_not_called()

    def test_probe_timeout_and_abort_block(self):
        with patch.object(verify.subprocess, 'run', side_effect=subprocess.TimeoutExpired('qt', 30)):
            self.assertFalse(verify.probe_qt()[0])
        with patch.object(verify.subprocess, 'run', return_value=subprocess.CompletedProcess(['qt'], -6, '', 'plugin error')):
            self.assertEqual(verify.probe_qt(), (False, 'plugin error'))

    def test_missing_test_discovery_fails_closed(self):
        with patch.object(verify, 'probe_qt', return_value=(True, 'ready')), patch.object(verify, 'load_suite', return_value=unittest.TestSuite()):
            self.assertEqual(self.invoke('--gui-only'), 1)

    def test_panel_qml_compile_error_blocks_install_path_and_suite(self):
        with patch.object(verify,'probe_qt',return_value=(True,'ready')), patch.object(verify,'probe_panel_qml',return_value=(1,'Cannot override FINAL property')), patch.object(verify,'install_qt') as install, patch.object(verify,'load_suite') as load:
            self.assertEqual(self.invoke('--panel-qml','--install-deps'),2)
            install.assert_not_called(); load.assert_not_called()

    def test_panel_qml_missing_bindings_installs_and_reprobes(self):
        with patch.object(verify,'probe_qt',return_value=(True,'ready')), patch.object(verify,'probe_panel_qml',side_effect=[(3,'missing'),(1,'invalid QML')]) as probe, patch.object(verify,'install_qt',return_value=True) as install, patch.object(verify,'load_suite') as load:
            self.assertEqual(self.invoke('--panel-qml','--install-deps'),2)
            install.assert_called_once_with(('python3-pyqt6.qtqml',)); self.assertEqual(probe.call_count,2); load.assert_not_called()

    def test_panel_qml_success_continues_to_full_suite(self):
        with patch.object(verify,'probe_qt',return_value=(True,'ready')), patch.object(verify,'probe_panel_qml',return_value=(0,'ready')), patch.object(verify,'load_suite',return_value=unittest.TestSuite()) as load:
            self.assertEqual(self.invoke('--panel-qml'),1)
            load.assert_called_once_with('full')

    def test_panel_qml_probe_timeout_is_failure(self):
        with patch.object(verify,'stage_panel_qml',return_value=(Path('/tmp/component.qml'),Path('/tmp/integration.qml'),Path('/tmp/baseline.qml'),Path('/tmp/main.qml'))), patch.object(verify.subprocess,'run',side_effect=subprocess.TimeoutExpired('qml',90)):
            self.assertEqual(verify.probe_panel_qml()[0],1)

    def test_stage_real_native_panel_without_editing_original(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'fixture').mkdir(); e=FakeEngine(root/'fixture')
            key='system/'+patches.PANEL+'main.qml'
            native=e.target(key)
            original=PANEL_SOURCE.replace('import QtQuick\n','import QtQuick 2.15\n',1)
            native.write_text(original)
            (native.parent/'LayoutManager.js').write_text('// native helper')
            dest=root/'stage';dest.mkdir()
            component, integration, pristine, main=verify.stage_panel_qml(e,dest)
            self.assertEqual(native.read_text(),original)
            self.assertEqual(pristine.read_text(),original)
            self.assertTrue(integration.read_text().startswith("import QtQuick 2.15\n"))
            self.assertIn(patches.PANEL_WAVE_HOVER,integration.read_text())
            self.assertIn(patches.PANEL_WAVE_ROOT.replace("root.Plasmoid", "root.testContainment"),integration.read_text())
            self.assertEqual(main.read_text(),patches.panel_wave_patch(original))
            self.assertEqual(component.read_bytes(),patches.qml(component.name))
            self.assertEqual((main.parent/'ParsMotionPrefs.qml').read_bytes(),patches.qml('ParsMotionPrefs.qml'))
            self.assertEqual((main.parent/'ParsMotionBridge.qml').read_bytes(),patches.qml('ParsMotionBridge.qml'))
            self.assertEqual((main.parent/'LayoutManager.js').read_text(),'// native helper')
            for name in ('ParsMotionTask.qml','ParsMotionState.qml','ParsMotionPrefs.qml','ParsMotionFolder.qml','ParsMotionGear.qml','ParsMotionBridge.qml'):
                self.assertEqual((main.parent/'pars-motion-task-preflight'/name).read_bytes(),patches.qml(name))
            self.assertNotIn('blocking: false',main.read_text())

    def test_stage_refuses_unmanaged_panel_patch(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'fixture').mkdir(); e=FakeEngine(root/'fixture')
            native=e.target('system/'+patches.PANEL+'main.qml')
            native.write_text(patches.panel_wave_patch(PANEL_SOURCE))
            dest=root/'stage';dest.mkdir()
            with self.assertRaisesRegex(MotionError,'No clean native panel baseline'):
                verify.stage_panel_qml(e,dest)
            self.assertFalse((dest/'org.kde.panel').exists())

    def test_panel_probe_compiles_both_native_root_and_controller(self):
        files=tuple(Path('/tmp')/name for name in ('component.qml','integration.qml','baseline.qml','main.qml'))
        result=subprocess.CompletedProcess(['qt'],0,'both compiled','')
        with patch.object(verify,'stage_panel_qml',return_value=files),patch.object(verify.subprocess,'run',return_value=result) as run:
            self.assertEqual(verify.probe_panel_qml(),(0,'both compiled'))
            args=run.call_args.args[0]
            self.assertEqual(args[-4:],list(map(str,files)))
            self.assertIn('import QtQuick 2.15',verify.PANEL_QML_PROBE)

    def test_native_both_ready_is_full_compile(self):
        self.assertEqual(verify.classify_native_qml(True,True,False,False,[],[]),'compiled')

    def test_native_identical_plasma_runtime_import_is_deferred(self):
        errors=[(10,1,'module "org.kde.plasma.plasmoid" is not installed')]
        self.assertEqual(verify.classify_native_qml(False,False,True,True,errors,errors),'deferred')

    def test_native_other_diagnostics_never_deferred(self):
        missing=(10,1,'module "org.kde.plasma.plasmoid" is not installed')
        other=(11,1,'Cannot override FINAL property')
        for base,patched in (([missing],[missing,other]),([other],[other]),([missing],[(12,1,missing[2])]),([missing],[other]),([missing,other],[missing,other])):
            with self.subTest(base=base,patched=patched):
                self.assertEqual(verify.classify_native_qml(False,False,True,True,base,patched),'failed')

    def test_native_loading_or_patched_only_error_never_deferred(self):
        errors=[(10,1,'module "org.kde.plasma.plasmoid" is not installed')]
        self.assertEqual(verify.classify_native_qml(True,False,False,True,[],errors),'failed')
        self.assertEqual(verify.classify_native_qml(False,False,False,False,errors,errors),'failed')
        self.assertEqual(verify.classify_native_qml(False,True,True,False,errors,[]),'failed')
