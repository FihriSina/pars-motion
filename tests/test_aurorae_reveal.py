"""Structural and isolated filesystem tests; live KWin QML is not simulated."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pars_motion.aurorae_reveal import (AuroraeRevealManager,AURORAE,MARKER,RECEIPT,patch_qml,TitlebarError,REVEAL_DEFAULTS,reveal_settings)
from pars_motion.titlebar import PLUGIN
DEFAULTS = REVEAL_DEFAULTS

# Minimal structural fixture of supported source anchors. No external theme assets.
SOURCE='''import QtQuick
Decoration {
    id: root
    property bool animate: false
    property alias decorationMask: maskItem.mask
    Component.onCompleted: {
        borders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTop);});
        maximizedBorders.top    = Qt.binding(function() { return Math.max(0, auroraeTheme.borderTopMaximized);});
        root.animate = true;
    }
    Item {
        id: titleRect
        Component.onCompleted: {
            decoration.installTitleItem(titleRect);
        }
    }
    Item {
        id: decorationActive
        opacity: shown ? 1 : 0
        Behavior on opacity {
            enabled: root.animate
            NumberAnimation { duration: 150 }
        }
    }
    Item {
        id: decorationInactive
        opacity: (!decoration.client.active && backgroundSvg.supportsInactive) ? 1 : 0
        Behavior on opacity {
            enabled: root.animate
            NumberAnimation { duration: 150 }
        }
    }
    Item {
        id: decorationMaximized
        opacity: shown ? 1 : 0
        Behavior on opacity {
            enabled: root.animate
            NumberAnimation { duration: 150 }
        }
    }
    Item {
        id: decorationMaximizedInactive
        opacity: (!decoration.client.active && decoration.client.maximized && backgroundSvg.supportsMaximizedInactive) ? 1 : 0
        Behavior on opacity {
            enabled: root.animate
            NumberAnimation { duration: 150 }
        }
    }
    Item {
        id: leftButtonGroup
        property string retained: "native SVG"
    }
    Item {
        id: rightButtonGroup
    }
    Text {
        id: caption
        text: decoration.client.caption
    }
    Item {
        id: maskItem
    }
}
'''
FILES=('aurorae.qml','Decoration.qml','AuroraeButtonGroup.qml','AuroraeButton.qml','AuroraeMaximizeButton.qml','DecorationButton.qml','MenuButton.qml','AppMenuButton.qml')

class Fake(AuroraeRevealManager):
    def __init__(self,home):
        super().__init__(home=home,config_dir=home/'.config',env={'XDG_SESSION_TYPE':'wayland'},source_dir=home/'system')
        self.source_dir.mkdir()
        for n in FILES:(self.source_dir/n).write_text(SOURCE if n=='aurorae.qml' else 'import QtQuick\nItem {}\n')
        self.library=AURORAE;self.theme='__aurorae__svg__Example';self.checks=0;self.fail_check=False
    def compatible(self):return True
    def _read_key(self,key,default=''):
        return self.library if key=='library' else self.theme if key=='theme' else default
    def _geometry_payload(self):
        return {'parsgeometry/qmldir':b'plugin parsgeometry\n','parsgeometry/libparsgeometry.so':b'fixture'}
    def _formatter(self):return '/fake/qmlformat'
    def command(self,*args,timeout=5):
        if args[0]!='/fake/qmlformat':raise AssertionError(args)
        self.checks+=1
        assert MARKER in Path(args[1]).read_text()
        if self.fail_check:raise TitlebarError('Syntax check failed')
        return 'syntactically checked by fake test tool'

class RevealTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name);self.m=Fake(self.home)
        p=patch('pars_motion.titlebar.os.geteuid',return_value=1000);p.start();self.addCleanup(p.stop)
    def test_geometry_native_controls_and_passive_hover(self):
        out=patch_qml(SOURCE,**DEFAULTS)
        self.assertIn('borders.top    = Qt.binding(function() { return root.parsRevealNormalTop;});',out)
        self.assertIn('maximizedBorders.top    = Qt.binding(function() { return root.parsRevealMaxTop;});',out)
        self.assertIn('parsRevealCanCollapse && parsRevealCollapsed ? 3 : parsRevealFullTop',out)
        self.assertIn('property string retained: "native SVG"',out)
        self.assertEqual(out.count('transform: Translate { y: root.parsRevealBackgroundOffset }'),4)
        self.assertEqual(out.count('* root.parsRevealBackgroundOpacity'),4)
        self.assertNotIn('Behavior on parsRevealTop',out)
        self.assertNotIn('Behavior on maximizedBorders',out)
        self.assertIn('parsRevealProgress <= 0.0',out)
        self.assertIn('parsRevealCollapsed = false;\n        parsRevealShown = true;',out)
        self.assertIn('parsRevealCanHideBackground && parsRevealDocked',out)
        self.assertIn('&& parsRevealFullTop > 3 && parsRevealBorderless',out)
        self.assertIn('auroraeTheme.borderLeft <= 0 && auroraeTheme.borderRight <= 0 && auroraeTheme.borderBottom <= 0',out)
        self.assertIn('Easing.OutCubic : Easing.InOutCubic',out)
        self.assertEqual(out.count('borders.top    ='),1)
        self.assertEqual(out.count('maximizedBorders.top    ='),1)
        self.assertEqual(out.count('decoration.installTitleItem(titleRect);'),1)
        self.assertEqual(out.count('transform: Translate { y: root.parsRevealOffset }'),3)
        self.assertIn('HoverHandler {',out);self.assertIn('blocking: false',out)
        self.assertNotIn('setBorders(',out);self.assertNotIn('windowClass',out)
    def test_floating_keeps_geometry_but_hides_background(self):
        out=patch_qml(SOURCE,only_maximized=False,collapse_header=True)
        self.assertIn('decoration.client.adjacentScreenEdges & (Qt.TopEdge | Qt.LeftEdge | Qt.RightEdge | Qt.BottomEdge)',out)
        self.assertIn('|| decoration.client.maximizedVertically',out)
        self.assertIn('parsRevealCanHideBackground && parsRevealDocked',out)
        self.assertIn('parsRevealBackgroundOpacity: parsRevealCanHideBackground ? parsRevealProgress : 1.0',out)
        self.assertIn('parsRevealBackgroundOffset: parsRevealCanHideBackground ? parsRevealOffset : 0',out)
        self.assertIn('onParsRevealDockedChanged: {',out)
        self.assertIn('if (!parsRevealCanCollapse) parsRevealCollapsed = false;',out)
    def test_hidden_decoration_mask_is_cleared_without_changing_client_blur(self):
        out=patch_qml(SOURCE,only_maximized=False)
        self.assertIn('property var decorationMask: root.parsRevealMaskVisible ? maskItem.mask : undefined',out)
        self.assertIn('parsRevealMaskVisible: !parsRevealCanHideBackground || parsRevealProgress > 0.001',out)
        self.assertNotIn('property alias decorationMask: maskItem.mask',out)
        self.assertIn('id: maskItem',out)
        self.assertNotIn('setBlurRegion(',out)
        with self.assertRaises(TitlebarError):
            patch_qml(SOURCE.replace('property alias decorationMask: maskItem.mask','property var decorationMask: maskItem.mask'))

    def test_native_geometry_only_when_needed_and_reversible(self):
        settings={**DEFAULTS,'only_maximized':False}
        out=patch_qml(SOURCE,**settings)
        self.assertIn('import "parsgeometry" as PG',out)
        self.assertIn('parsRevealCorner: parsGeometry.corner',out)
        self.assertNotIn('PG.EdgeProbe',patch_qml(SOURCE,**DEFAULTS))
        self.assertNotIn('PG.EdgeProbe',patch_qml(SOURCE,only_maximized=False,collapse_header=False))
        self.m.enable(**settings)
        self.assertTrue((self.m.overlay/'parsgeometry/libparsgeometry.so').is_file())
        self.assertFalse(self.m.status()['needs_update'])
        self.m.configure(**DEFAULTS)
        self.assertFalse((self.m.overlay/'parsgeometry').exists())
        self.m.disable()
    def test_failed_geometry_build_preserves_overlay(self):
        self.m.enable(**DEFAULTS)
        old=(self.m.overlay/'aurorae.qml').read_bytes()
        with patch.object(self.m,'_geometry_payload',side_effect=TitlebarError('native build failed')):
            with self.assertRaises(TitlebarError):self.m.configure(only_maximized=False)
        self.assertEqual((self.m.overlay/'aurorae.qml').read_bytes(),old)
    def test_native_overlay_drift_refused(self):
        self.m.enable(only_maximized=False)
        (self.m.overlay/'parsgeometry/libparsgeometry.so').write_bytes(b'changed')
        with self.assertRaises(TitlebarError):self.m.disable()

    def test_previous_receipt_explicit_update(self):
        import json
        status=self.m.enable(**DEFAULTS)
        self.assertFalse(status['needs_update'])
        receipt=self.m.overlay/RECEIPT
        record=json.loads(receipt.read_text());record.pop('revision');receipt.write_text(json.dumps(record))
        self.assertTrue(self.m.status()['needs_update'])
        self.assertFalse(self.m.configure(**DEFAULTS)['needs_update'])
        self.assertEqual(len(list(self.m.state.glob('aurorae-before-update-*/aurorae/aurorae.qml'))),1)
    def test_visual_only_and_migration(self):
        self.assertTrue(self.m.preferences()['collapse_header'])
        self.m.config.mkdir()
        self.m.settings_path.write_text('[Reveal]\nduration=300\ndelay=800\nonly_maximized=true\nexceptions=""\n')
        self.assertTrue(self.m.preferences()['collapse_header'])
        self.m.configure(collapse_header=False)
        self.assertFalse(self.m.preferences()['collapse_header'])
        self.assertIn('parsRevealCollapseHeader: false',patch_qml(SOURCE,**self.m.preferences()))
        self.assertFalse(self.m.enable(**self.m.preferences())['applied_settings']['collapse_header'])
        self.m.disable()
        with self.assertRaises(TitlebarError):reveal_settings(collapse_header='true')
    def test_all_background_variants_required(self):
        for name in ('decorationActive','decorationInactive','decorationMaximized','decorationMaximizedInactive'):
            with self.assertRaises(TitlebarError):patch_qml(SOURCE.replace('id: '+name+'\n','id: other\n'),**DEFAULTS)
    def test_settings_and_globs(self):
        out=patch_qml(SOURCE,duration=400,delay=1200,only_maximized=False,exceptions='*Dolphin*;A.B?')
        self.assertIn('duration: 400',out);self.assertIn('interval: 1200',out)
        self.assertIn('parsRevealOnlyMaximized: false',out);self.assertIn('^.*Dolphin.*$',out)
        self.assertIn('decoration.client.caption',out)
        self.assertIn('A\\\\.B.',out)
    def test_unsupported_source_refused(self):
        for bad in (SOURCE.replace('id: caption','id: other'),SOURCE+MARKER,SOURCE.replace('auroraeTheme.borderTopMaximized','other')):
            with self.assertRaises(TitlebarError):patch_qml(bad,**DEFAULTS)
    def test_status_and_preflight_no_writes(self):
        before=self.m._source();s=self.m.status();self.assertTrue(s['installed']);self.assertFalse(s['configured'])
        self.assertFalse(self.m.config.exists());self.m.install();self.assertEqual(self.m.checks,1)
        self.assertFalse(self.m.overlay.exists());self.assertFalse(self.m.config.exists());self.assertEqual(self.m._source(),before)
    def test_enable_and_restore_preserve_system(self):
        before=self.m._source();s=self.m.enable(**DEFAULTS)
        self.assertTrue(s['configured']);self.assertFalse(s['active']);self.assertTrue(s['pending_login']);self.assertEqual(self.m.checks,1)
        self.assertEqual(self.m.library,AURORAE);self.assertEqual(self.m._source(),before)
        self.assertTrue((self.m.overlay/RECEIPT).exists())
        self.assertEqual((self.m.overlay/'Decoration.qml').read_bytes(),before['Decoration.qml'])
        self.assertFalse(self.m.disable()['configured']);self.assertFalse(self.m.overlay.exists());self.assertEqual(self.m._source(),before)
        self.assertEqual(len(list(self.m.state.glob('aurorae-disabled-*/aurorae/aurorae.qml'))),1)
    def test_failed_syntax_never_installs(self):
        self.m.fail_check=True
        with self.assertRaises(TitlebarError):self.m.enable(**DEFAULTS)
        self.assertFalse(self.m.overlay.exists());self.assertFalse(self.m.settings_path.exists())
    def test_existing_external_override_untouched(self):
        self.m.overlay.mkdir(parents=True);f=self.m.overlay/'aurorae.qml';f.write_text('external')
        for op in (lambda:self.m.enable(**DEFAULTS),self.m.disable):
            with self.assertRaises(TitlebarError):op()
        self.assertEqual(f.read_text(),'external');self.assertTrue(self.m.status()['error'])
    def test_changed_override_refuses_removal(self):
        self.m.enable(**DEFAULTS);f=self.m.overlay/'aurorae.qml';f.write_text('external edit')
        with self.assertRaises(TitlebarError):self.m.disable()
        self.assertEqual(f.read_text(),'external edit')
    def test_unsupported_theme_and_legacy_block(self):
        self.m.theme='another';self.assertTrue(self.m.status()['error'])
        with self.assertRaises(TitlebarError):self.m.enable(**DEFAULTS)
        self.m.library=PLUGIN
        self.assertTrue(self.m.status()['legacy'])
        self.assertFalse(self.m.overlay.exists())
    def test_source_update_reported_and_off_still_available(self):
        self.m.enable(**DEFAULTS);(self.m.source_dir/'MenuButton.qml').write_text('changed')
        self.assertIn('changed',self.m.status()['error'])
        self.assertFalse(self.m.disable()['configured'])
    def test_configure_while_enabled_stages_next_login(self):
        self.m.enable(**DEFAULTS)
        previous=(self.m.overlay/'aurorae.qml').read_bytes()
        status=self.m.configure(duration=400,delay=1000,only_maximized=False)
        self.assertTrue(status['configured']); self.assertTrue(status['pending_login'])
        self.assertFalse(status['applied_settings']['only_maximized'])
        self.assertEqual(self.m.preferences()['duration'],400)
        self.assertIn('parsRevealOnlyMaximized: false',(self.m.overlay/'aurorae.qml').read_text())
        backups=list(self.m.state.glob('aurorae-before-update-*/aurorae/aurorae.qml'))
        self.assertEqual(len(backups),1);self.assertEqual(backups[0].read_bytes(),previous)
    def test_configure_bad_syntax_preserves_previous_overlay(self):
        self.m.enable(**DEFAULTS); previous=(self.m.overlay/'aurorae.qml').read_bytes()
        self.m.fail_check=True
        with self.assertRaises(TitlebarError):self.m.configure(only_maximized=False)
        self.assertEqual((self.m.overlay/'aurorae.qml').read_bytes(),previous)
        self.assertEqual(self.m.preferences(),DEFAULTS)
    def test_configure_write_failure_restores_previous_overlay(self):
        self.m.enable(**DEFAULTS); previous=(self.m.overlay/'aurorae.qml').read_bytes()
        with patch.object(self.m,'_write_preferences',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.m.configure(only_maximized=False)
        self.assertEqual((self.m.overlay/'aurorae.qml').read_bytes(),previous)
        self.assertEqual(self.m.preferences(),DEFAULTS)
    def test_configure_drift_refuses_update(self):
        self.m.enable(**DEFAULTS); f=self.m.overlay/'aurorae.qml';f.write_text('external')
        with self.assertRaises(TitlebarError):self.m.configure(only_maximized=False)
        self.assertEqual(f.read_text(),'external')
    def test_symlink_refused(self):
        self.m.overlay.parent.mkdir(parents=True);self.m.overlay.symlink_to(self.m.source_dir)
        with self.assertRaises(TitlebarError):self.m.enable(**DEFAULTS)
        self.assertTrue(self.m.overlay.is_symlink())

if __name__=='__main__':unittest.main()
