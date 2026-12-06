"""GRUB V4 fixture safety tests. No real host GRUB commands or writes."""
from pathlib import Path
from unittest.mock import patch
import io
import contextlib
import tempfile
import struct
import unittest
from pars_motion import grub_native as g
from pars_motion.__main__ import main


def fake_font(name,chars):
    def section(tag,value):return tag+struct.pack('>I',len(value))+value
    return section(b'FILE',b'PFF2')+section(b'NAME',name.encode()+b'\0')+section(b'CHIX',b''.join(struct.pack('>IBI',c,0,0) for c in sorted(set(map(ord,chars)))))+b'DATA'+struct.pack('>I',0)


def cfg(rel='bilge',mode='standard',kernel='6.12.118'):
    fonts='\n'.join('loadfont ($root)/boot/grub/themes/'+rel+'/'+f for f in g.FONT_NAMES)
    return f'''# Automatically generated
### BEGIN /etc/grub.d/00_header ###
set default="${{saved_entry}}"
set timeout=5
if loadfont unicode ; then
  set gfxmode={g.MODES[mode][1]}
  load_video
  insmod gfxterm
fi
terminal_output gfxterm
insmod gfxmenu
{fonts}
insmod png
set theme=($root)/boot/grub/themes/{rel}/theme.txt
export theme
### END /etc/grub.d/00_header ###
### BEGIN /etc/grub.d/10_linux ###
menuentry 'Pardus GNU/Linux' --class pardus {{
 linux /boot/vmlinuz-{kernel} root=UUID=abc quiet splash
 initrd /boot/initrd.img-{kernel}
}}
submenu 'Advanced options for Pardus GNU/Linux' {{
 menuentry 'Recovery' {{
  linux /boot/vmlinuz-{kernel} recovery
 }}
}}
### END /etc/grub.d/10_linux ###
### BEGIN /etc/grub.d/30_uefi-firmware ###
menuentry 'UEFI Firmware Settings' {{ fwsetup }}
### END /etc/grub.d/30_uefi-firmware ###
'''.encode()

class NativeGrubTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.bilge=self.root/'boot/grub/themes/bilge';self.bilge.mkdir(parents=True)
        for fn,(name,chars) in g.FONT_NAMES.items():(self.bilge/fn).write_bytes(fake_font(name,chars+'ÇĞİÖŞÜçğıöşü'))
        self.defaults=self.root/'etc/default/grub';self.defaults.parent.mkdir(parents=True);self.defaults.write_text('GRUB_THEME="/boot/grub/themes/bilge/theme.txt"\nGRUB_DEFAULT=saved\nGRUB_GFXPAYLOAD_LINUX=keep\n')
        self.original=self.defaults.read_bytes();self.live=g.config_path(self.root);self.live.write_bytes(cfg())
        self.native=patch.object(g,'native');self.mocknative=self.native.start();self.addCleanup(self.native.stop)
        self.out=io.StringIO();self.redirect=contextlib.redirect_stdout(self.out);self.redirect.__enter__();self.addCleanup(self.redirect.__exit__,None,None,None)
    def stage(self,slug='pars-glass',mode='standard'):return g.stage(slug,mode,self.root)
    def activate(self,slug='pars-glass',mode='standard'):return g.change('activate',slug,mode,self.root)
    def assert_unchanged(self):self.assertEqual(self.live.read_bytes(),cfg());self.assertEqual(self.defaults.read_bytes(),self.original);self.assertFalse(g.drop_path(self.root).exists())
    def test_list_is_read_only(self):
        with patch('pars_motion.__main__.Engine',side_effect=AssertionError('Desktop Engine initialized')):self.assertEqual(main(['grub-theme','list']),0)
        self.assertIn('crystal-blue',self.out.getvalue());self.assert_unchanged()
    def test_all_20_runtime_assets_verified(self):
        for slug in g.profiles():
            for mode in g.MODES:self.assertEqual(len(g.asset_files(slug,mode)),58)
    def test_stage_is_idempotent_and_local_fonts_exact(self):
        dest=self.stage();self.stage()
        for fn in g.FONT_NAMES:self.assertEqual((dest/fn).read_bytes(),(self.bilge/fn).read_bytes())
        self.assertTrue((dest/'theme.txt').is_file());self.assertEqual((dest/'preview.cfg').read_bytes(),g.preview_text('pars-glass','standard'))
        self.assertNotIn(b'&&', (dest/'preview.cfg').read_bytes());self.assertNotIn(b'save_env',(dest/'preview.cfg').read_bytes());self.assert_unchanged()
    def test_stage_rejects_mismatched_font_and_changed_asset(self):
        f=self.bilge/'terminus-16.pf2';original=f.read_bytes();f.write_bytes(b'invalid')
        with self.assertRaises(RuntimeError):self.stage()
        f.write_bytes(original);dest=self.stage();(dest/'theme.txt').write_text('foreign edit')
        with self.assertRaises(RuntimeError):self.stage()
        self.assert_unchanged();self.assertEqual((dest/'theme.txt').read_text(),'foreign edit')
    def test_activation_prepares_missing_theme(self):
        slug,mode='azure-modern','fullhd'
        target=self.root/'boot/grub/themes'/g.slug_path(slug,mode)
        self.assertFalse(target.exists())
        self.assertIsNone(g.configured_selection(self.root))
        new=cfg(g.slug_path(slug,mode),mode)
        with patch.object(g,'candidate',return_value=new):self.activate(slug,mode)
        self.assertTrue((target/'theme.txt').is_file())
        self.assertEqual(self.live.read_bytes(),new)
        self.assertEqual(g.configured_selection(self.root),(slug,mode))
        self.assertEqual(self.defaults.read_bytes(),self.original)
    def test_automatic_stage_failure_never_changes_config(self):
        (self.bilge/'terminus-16.pf2').write_bytes(b'bad font')
        with patch.object(g,'candidate') as generate,self.assertRaises(RuntimeError):self.activate('azure-modern','fullhd')
        generate.assert_not_called();self.assert_unchanged()
    def test_unstaged_candidate_failure_keeps_original_cfg(self):
        with patch.object(g,'candidate',side_effect=RuntimeError('generation failed')),self.assertRaisesRegex(RuntimeError,'generation failed'):
            self.activate('azure-modern','fullhd')
        self.assert_unchanged()
    def test_configured_selection_ignores_foreign_override(self):
        drop=g.drop_path(self.root);drop.parent.mkdir();drop.write_text('# foreign')
        self.assertIsNone(g.configured_selection(self.root));self.assertEqual(drop.read_text(),'# foreign')
    def test_activation_switch_restore_and_original_defaults(self):
        self.stage();first=g.slug_path('pars-glass','standard');new=cfg(first)
        with patch.object(g,'candidate',return_value=new):self.activate()
        self.assertEqual(self.live.read_bytes(),new);self.assertEqual(self.defaults.read_bytes(),self.original);self.assertEqual(g.drop_path(self.root).read_bytes(),g.managed_drop('pars-glass','standard'))
        self.assertEqual((self.root/'boot/grub/pars-motion-v4-before.cfg').read_bytes(),cfg())
        self.stage('violet-haze','fullhd');new2=cfg(g.slug_path('violet-haze','fullhd'),'fullhd')
        with patch.object(g,'candidate',return_value=new2):self.activate('violet-haze','fullhd')
        self.assertEqual(self.live.read_bytes(),new2)
        with patch.object(g,'candidate',return_value=cfg()):g.change('restore',root=self.root)
        self.assert_unchanged()
    def test_kernel_entry_change_rejected_and_override_removed(self):
        self.stage();new=cfg(g.slug_path('pars-glass','standard'),kernel='6.12.999')
        with patch.object(g,'candidate',return_value=new),self.assertRaisesRegex(RuntimeError,'beyond permitted'):self.activate()
        self.assert_unchanged()
    def test_timeout_and_payload_changes_rejected(self):
        self.stage();new=cfg(g.slug_path('pars-glass','standard')).replace(b'set timeout=5',b'set timeout=30')
        with patch.object(g,'candidate',return_value=new),self.assertRaises(RuntimeError):self.activate()
        self.assert_unchanged()
    def test_candidate_failure_rolls_back_drop_in(self):
        self.stage()
        with patch.object(g,'candidate',side_effect=RuntimeError('generation failed')),self.assertRaisesRegex(RuntimeError,'generation failed'):self.activate()
        self.assert_unchanged()
    def test_unrecognized_override_refused(self):
        self.stage();p=g.drop_path(self.root);p.parent.mkdir();p.write_text('# foreign')
        with self.assertRaisesRegex(RuntimeError,'Unrecognized'):self.activate()
        self.assertEqual(p.read_text(),'# foreign');self.assertEqual(self.live.read_bytes(),cfg())
    def test_candidate_requires_font_loads(self):
        self.stage();new=cfg(g.slug_path('pars-glass','standard')).replace(b'loadfont ($root)/boot/grub/themes/pars-motion-v4/pars-glass-standard/terminus-16.pf2\n',b'')
        with patch.object(g,'candidate',return_value=new),self.assertRaisesRegex(RuntimeError,'did not load'):self.activate()
        self.assert_unchanged()
    def test_restore_refuses_to_overwrite_changed_entries(self):
        self.stage();new=cfg(g.slug_path('pars-glass','standard'))
        with patch.object(g,'candidate',return_value=new):self.activate()
        with patch.object(g,'candidate',return_value=cfg(kernel='6.12.999')),self.assertRaises(RuntimeError):g.change('restore',root=self.root)
        self.assertEqual(self.live.read_bytes(),new);self.assertEqual(g.drop_path(self.root).read_bytes(),g.managed_drop('pars-glass','standard'))
    def test_other_theme_not_silently_replaced(self):
        self.stage();self.live.write_bytes(cfg('third-party'))
        with self.assertRaisesRegex(RuntimeError,'not the expected'):self.activate()
        self.assertEqual(self.live.read_bytes(),cfg('third-party'))
    def test_interrupted_before_commit_recovers_drop_in(self):
        self.stage();p=g.drop_path(self.root);p.parent.mkdir();desired=g.managed_drop('pars-glass','standard');p.write_bytes(desired)
        state=self.root/'var/lib/pars-motion-grub';state.mkdir(parents=True);(state/'grub.cfg.before-operation').write_bytes(cfg())
        g.write_pending(state/'pending.json',cfg(),None,desired);g.recover_pending(self.root)
        self.assert_unchanged();self.assertFalse((state/'pending.json').exists())
    def test_interrupted_after_commit_recognizes_committed_config(self):
        self.stage();p=g.drop_path(self.root);p.parent.mkdir();desired=g.managed_drop('pars-glass','standard');p.write_bytes(desired)
        state=self.root/'var/lib/pars-motion-grub';state.mkdir(parents=True);(state/'grub.cfg.before-operation').write_bytes(cfg())
        new=cfg(g.slug_path('pars-glass','standard'));self.live.write_bytes(new);g.write_pending(state/'pending.json',cfg(),None,desired,new);g.recover_pending(self.root)
        self.assertEqual(self.live.read_bytes(),new);self.assertEqual(p.read_bytes(),desired);self.assertFalse((state/'pending.json').exists())
    def test_recovery_refuses_external_cfg(self):
        self.stage();p=g.drop_path(self.root);p.parent.mkdir();desired=g.managed_drop('pars-glass','standard');p.write_bytes(desired)
        state=self.root/'var/lib/pars-motion-grub';state.mkdir(parents=True);(state/'grub.cfg.before-operation').write_bytes(cfg());g.write_pending(state/'pending.json',cfg(),None,desired)
        external=cfg(kernel='6.12.999');self.live.write_bytes(external)
        with self.assertRaisesRegex(RuntimeError,'Unrecognized interrupted'):g.recover_pending(self.root)
        self.assertEqual(self.live.read_bytes(),external);self.assertEqual(p.read_bytes(),desired);self.assertTrue((state/'pending.json').exists())
