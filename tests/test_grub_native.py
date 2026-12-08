"""GRUB V10 fixture safety tests. No real host GRUB commands or writes."""
from pathlib import Path
from unittest.mock import patch
import io
import contextlib
import tempfile
import subprocess
import struct
import unittest
import zlib
from pars_motion import grub_native as g
from pars_motion.__main__ import main


def fake_font(name,chars,ascent=14,descent=4):
    def section(tag,value):return tag+struct.pack('>I',len(value))+value
    return section(b'FILE',b'PFF2')+section(b'NAME',name.encode()+b'\0')+section(b'ASCE',struct.pack('>H',ascent))+section(b'DESC',struct.pack('>H',descent))+section(b'MAXH',struct.pack('>H',ascent+descent))+section(b'CHIX',b''.join(struct.pack('>IBI',c,0,0) for c in sorted(set(map(ord,chars)))))+b'DATA'+struct.pack('>I',0)


def cfg(rel='bilge',mode='standard',kernel='6.12.118'):
    revision=rel.split('/',1)[0] if '/' in rel else None
    gfx_modes=g.MODES[mode][1] if revision in (g.TAG,g.V8_TAG) else g.LEGACY_GFX_MODES[mode]
    modern=(g.TAG,g.V9_TAG,g.V8_TAG,g.V7_TAG,g.V6_TAG,g.V5_TAG)
    fonts='\n'.join('loadfont ($root)/boot/grub/themes/'+rel+'/'+f for f in (g.FONT_NAMES if revision in modern else g.LEGACY_FONT_NAMES))
    color_section=''
    if revision in (g.TAG,g.V9_TAG):
        slug=next((name for name in g.profiles() for mode in g.MODES if rel==g.slug_path(name,mode)),None)
        if slug:
            normal,highlight=g.terminal_colors(slug)
            wallpaper_section=''
            if slug in ('pars-motion','pars-motion-secure'):
                wallpaper_section=(f'insmod png\n'
                                   f'background_image ($root)/boot/grub/themes/{rel}/terminal-background.png\n')
            color_section=(f'### BEGIN /etc/grub.d/06_pars_motion_terminal_colors ###\n'
                           +wallpaper_section
                           +f'set color_normal={normal}\nset color_highlight={highlight}\n'
                           +f'### END /etc/grub.d/06_pars_motion_terminal_colors ###\n')
    return f'''# Automatically generated
### BEGIN /etc/grub.d/00_header ###
set default="${{saved_entry}}"
set timeout=5
if loadfont unicode ; then
  set gfxmode={gfx_modes}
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
{color_section}### BEGIN /etc/grub.d/05_debian_theme ###
true
### END /etc/grub.d/05_debian_theme ###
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
        for fn in g.LEGACY_FONT_NAMES:(self.bilge/fn).write_bytes(b'legacy font preserved')
        for rel in (g.SANS_PATHS[0],g.MONO_PATHS[0]):
            font=self.root/'usr/share/fonts/truetype'/rel;font.parent.mkdir(parents=True,exist_ok=True);font.write_bytes(b'fixture local outline font')
        (self.root/'etc/grub.d').mkdir(parents=True,exist_ok=True)
        self.defaults=self.root/'etc/default/grub';self.defaults.parent.mkdir(parents=True);self.defaults.write_text('GRUB_THEME="/boot/grub/themes/bilge/theme.txt"\nGRUB_DEFAULT=saved\nGRUB_GFXPAYLOAD_LINUX=keep\n')
        self.original=self.defaults.read_bytes();self.live=g.config_path(self.root);self.live.write_bytes(cfg())
        self.native=patch.object(g,'native',side_effect=self.fake_native);self.mocknative=self.native.start();self.addCleanup(self.native.stop)
        self.out=io.StringIO();self.redirect=contextlib.redirect_stdout(self.out);self.redirect.__enter__();self.addCleanup(self.redirect.__exit__,None,None,None)
    def fake_native(self,name,*args,**kwargs):
        if name=='grub-mkfont':
            family=args[args.index('-n')+1];size=int(args[args.index('-s')+1]);dest=Path(args[args.index('-o')+1])
            self.assertIn('--no-bitmap',args)
            dest.write_bytes(fake_font(f'{family} Regular {size}',g.REQUIRED,size,3))
    def stage(self,slug='pars-glass',mode='standard'):return g.stage(slug,mode,self.root)
    def activate(self,slug='pars-glass',mode='standard'):return g.change('activate',slug,mode,self.root)
    def assert_unchanged(self):self.assertEqual(self.live.read_bytes(),cfg());self.assertEqual(self.defaults.read_bytes(),self.original);self.assertFalse(g.drop_path(self.root).exists())
    def test_list_is_read_only(self):
        with patch('pars_motion.__main__.Engine',side_effect=AssertionError('Desktop Engine initialized')):self.assertEqual(main(['grub-theme','list']),0)
        self.assertIn('crystal-blue',self.out.getvalue());self.assert_unchanged()
    def test_all_20_runtime_assets_verified(self):
        for slug in g.profiles():
            for mode in g.MODES:
                expected=68 if slug in ('pars-motion','pars-motion-secure') else 67
                files=g.asset_files(slug,mode)
                self.assertEqual(len(files),expected)
                self.assertEqual('terminal-background.png' in files,slug in ('pars-motion','pars-motion-secure'))

    def test_all_themes_include_the_grub_timeout_progress_bar(self):
        for slug in g.profiles():
            for mode in g.MODES:
                text=g.asset_files(slug,mode)['theme.txt'].decode('utf-8')
                self.assertEqual(text.count('+ progress_bar {'),1)
                self.assertEqual(text.count('id = \"__timeout__\"'),1)
    def test_v5_unquoted_global_property_is_rejected(self):
        files=g.asset_files('azure-modern','fullhd')
        data=files['theme.txt'].replace(b'terminal-border: "24"',b'terminal-border: 24')
        self.assertNotEqual(data,files['theme.txt'])
        with self.assertRaisesRegex(RuntimeError,'quoted GRUB global property'):g.validate_theme(data,'fullhd',files)
    def test_indexed_and_truncated_pngs_are_rejected(self):
        data=g.asset_files('azure-modern','fullhd')['background.png']
        header=bytearray(data[:33]);header[24]=4;header[25]=3
        header[29:33]=struct.pack('>I',zlib.crc32(header[12:29])&0xffffffff)
        with self.assertRaisesRegex(RuntimeError,'8-bit RGB/RGBA'):g.validate_png(bytes(header)+data[33:],'indexed.png')
        with self.assertRaises(RuntimeError):g.validate_png(data[:-8],'truncated.png')
    def test_v5_to_v10_with_secondary_png_and_restore(self):
        slug,mode='azure-modern','fullhd';old_rel=g.slug_path(slug,mode,g.V5_TAG);new_rel=g.slug_path(slug,mode)
        def background(data,path):
            block=f'### BEGIN /etc/grub.d/05_debian_theme ###\ninsmod png\nif background_image {path}; then\n  true\nelse\n  set menu_color_normal=cyan/blue\nfi\n### END /etc/grub.d/05_debian_theme ###\n'.encode()
            return data.replace(b'### BEGIN /etc/grub.d/10_linux ###',block+b'### BEGIN /etc/grub.d/10_linux ###')
        old=background(cfg(old_rel,mode),'/boot/grub/.background_cache.png');new=background(cfg(new_rel,mode),'/boot/grub/themes/'+new_rel+'/background.png')
        p=g.drop_path(self.root);p.parent.mkdir();p.write_bytes(g.managed_drop(slug,mode,g.V5_TAG));self.live.write_bytes(old)
        self.assertEqual(g.legacy_selection(self.root),(slug,mode))
        with patch.object(g,'candidate',return_value=new):self.activate(slug,mode)
        self.assertEqual(g.configured_selection(self.root),(slug,mode));self.assertEqual(self.live.read_bytes(),new)
        self.assertIn(b'GRUB_BACKGROUND=',p.read_bytes())
        with patch.object(g,'candidate',return_value=background(cfg(),'/boot/grub/.background_cache.png')):g.change('restore',root=self.root)
        self.assertFalse(p.exists())
    def test_secondary_background_guard_preserves_nonvisual_commands(self):
        rel=g.slug_path('pars-glass','standard');old=cfg();new=cfg(rel)
        def block(data,path,extra=''):
            return data.replace(b'### BEGIN /etc/grub.d/10_linux ###',f'### BEGIN /etc/grub.d/05_debian_theme ###\nif background_image {path}; then\n  true\n{extra}else\n  set menu_color_normal=cyan/blue\nfi\n### END /etc/grub.d/05_debian_theme ###\n### BEGIN /etc/grub.d/10_linux ###'.encode())
        old=block(old,'/boot/grub/old.png')
        with self.assertRaisesRegex(RuntimeError,'secondary GRUB background'):g.validate_candidate(old,block(new,'/boot/grub/old.png'),rel,'standard')
        with self.assertRaisesRegex(RuntimeError,'beyond permitted'):g.validate_candidate(old,block(new,'/boot/grub/themes/'+rel+'/background.png','  set timeout=30\n'),rel,'standard')
    def test_stage_is_idempotent_and_fonts_match_resolution(self):
        dest=self.stage();self.stage()
        self.assertEqual(g.font_specs('fullhd')['terminal.pf2'][1],20)
        self.assertEqual(g.font_specs('standard')['terminal.pf2'][1],16)
        for fn,(family,size) in g.font_specs('standard').items():g.validate_font((dest/fn).read_bytes(),family,size)
        self.assertTrue((dest/'theme.txt').is_file());self.assertEqual((dest/'preview.cfg').read_bytes(),g.preview_text('pars-glass','standard'))
        self.assertNotIn(b'&&', (dest/'preview.cfg').read_bytes());self.assertNotIn(b'save_env',(dest/'preview.cfg').read_bytes());self.assert_unchanged()
    def test_stage_upgrades_exact_v0111_reference_bundle_with_textless_wallpaper(self):
        slug,mode='pars-motion','standard'
        dest=self.stage(slug,mode)
        (dest/'terminal-background.png').unlink()
        (dest/'preview.cfg').write_bytes(g.preview_text(slug,mode,terminal_background=False))
        self.stage(slug,mode)
        self.assertTrue((dest/'terminal-background.png').is_file())
        self.assertEqual((dest/'preview.cfg').read_bytes(),g.preview_text(slug,mode))
        self.assert_unchanged()

    def test_stage_rejects_mismatched_font_and_changed_asset(self):
        with patch.object(g,'validate_font',side_effect=RuntimeError('invalid glyphs')),self.assertRaises(RuntimeError):self.stage()
        dest=self.stage();(dest/'theme.txt').write_text('foreign edit')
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
    def test_v9_ice_glass_fullhd_activation_adopts_exact_legacy_terminal_helper(self):
        helper=self.root/'etc/grub.d/06_pars_motion_terminal_colors'
        helper.write_bytes(g.V9_TEXTLESS_TERMINAL_COLOR_SCRIPT)
        helper.chmod(0o755)
        new=cfg(g.slug_path('ice-glass','fullhd'),'fullhd')
        with patch.object(g,'candidate',return_value=new):
            self.activate('ice-glass','fullhd')
        self.assertEqual(helper.read_bytes(),g.TERMINAL_COLOR_SCRIPT)
        self.assertEqual(g.configured_selection(self.root),('ice-glass','fullhd'))
        self.assertEqual(self.live.read_bytes(),new)
        self.assertEqual(self.defaults.read_bytes(),self.original)
    def test_automatic_stage_failure_never_changes_config(self):
        with patch.object(g,'validate_font',side_effect=RuntimeError('bad font')),patch.object(g,'candidate') as generate,self.assertRaises(RuntimeError):self.activate('azure-modern','fullhd')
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
        self.stage();new=cfg(g.slug_path('pars-glass','standard')).replace(('loadfont ($root)/boot/grub/themes/'+g.TAG+'/pars-glass-standard/menu.pf2\n').encode(),b'')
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

    def test_v4_to_v8_same_theme_and_restore(self):
        oldrel=g.slug_path('azure-modern','fullhd',g.LEGACY_TAG);old=cfg(oldrel,'fullhd')
        drop=g.drop_path(self.root);drop.parent.mkdir();drop.write_bytes(g.managed_drop('azure-modern','fullhd',g.LEGACY_TAG));self.live.write_bytes(old)
        self.assertEqual(g.legacy_selection(self.root),('azure-modern','fullhd'));self.assertIsNone(g.configured_selection(self.root))
        new=cfg(g.slug_path('azure-modern','fullhd'),'fullhd')
        with patch.object(g,'candidate',return_value=new):self.activate('azure-modern','fullhd')
        self.assertEqual(self.live.read_bytes(),new);self.assertEqual(g.configured_selection(self.root),('azure-modern','fullhd'));self.assertIsNone(g.legacy_selection(self.root))
        with patch.object(g,'candidate',return_value=cfg()):g.change('restore',root=self.root)
        self.assert_unchanged()
    def test_v4_migration_failure_preserves_legacy_state(self):
        prior=g.managed_drop('pars-glass','standard',g.LEGACY_TAG);old=cfg(g.slug_path('pars-glass','standard',g.LEGACY_TAG))
        p=g.drop_path(self.root);p.parent.mkdir();p.write_bytes(prior);self.live.write_bytes(old)
        with patch.object(g,'candidate',side_effect=RuntimeError('failed')),self.assertRaises(RuntimeError):self.activate()
        self.assertEqual(p.read_bytes(),prior);self.assertEqual(self.live.read_bytes(),old)
    def test_font_validation_rejects_missing_glyphs_wrong_name_or_large_metrics(self):
        family,size=g.font_specs('fullhd')['menu.pf2'];name=f'{family} Regular {size}'
        for data in (fake_font(name,'A'),fake_font('Wrong Regular 26',g.REQUIRED),fake_font(name,g.REQUIRED,50,10)):
            with self.assertRaises(RuntimeError):g.validate_font(data,family,size)
    def test_fullhd_uses_native_size_and_terminal_preserves_diagnostics(self):
        self.assertEqual(g.font_specs('fullhd')['menu.pf2'][1],26)
        for slug in g.profiles():
            for mode in g.MODES:
                text=g.asset_files(slug,mode)['theme.txt'].decode()
                for key,value in (('terminal-left','6%'),('terminal-top','6%'),('terminal-width','88%'),('terminal-height','88%')):
                    self.assertIn(f'{key}: "{value}"',text)
                self.assertIn('terminal-box: "terminal_*.png"',text)
                self.assertIn('desktop-image-scale-method: "crop"',text)
                self.assertNotIn('menuentry',text)

    def test_terminal_color_helper_is_managed_and_visual_only_for_all_themes(self):
        path=g.ensure_terminal_color_script(self.root)
        self.assertEqual(path.read_bytes(),g.TERMINAL_COLOR_SCRIPT)
        self.assertTrue(path.stat().st_mode & 0o111)
        drop=self.root/'theme-drop.cfg'
        script=self.root/'terminal-colors-test.sh'
        script.write_bytes(g.TERMINAL_COLOR_SCRIPT.replace(
            b'/etc/default/grub.d/99-pars-motion-theme.cfg',str(drop).encode()))
        for slug in g.profiles():
            drop.write_bytes(g.managed_drop(slug,'standard'))
            run=subprocess.run(['sh',str(script)],capture_output=True,check=True)
            normal,highlight=g.terminal_colors(slug)
            wallpaper=b''
            if slug in ('pars-motion','pars-motion-secure'):
                wallpaper=(f'insmod png\nbackground_image ($root)/boot/grub/themes/{g.TAG}/{slug}-standard/terminal-background.png\n').encode()
            self.assertEqual(run.stdout,wallpaper+f'set color_normal={normal}\nset color_highlight={highlight}\n'.encode())
        # The helper's GRUB output is visual-only; boot entries remain byte-equivalent.
        original=cfg()
        normal,highlight=g.terminal_colors('pars-motion')
        section=(b'### BEGIN /etc/grub.d/06_pars_motion_terminal_colors ###\n'
                 +f'set color_normal={normal}\nset color_highlight={highlight}\n'.encode()
                 +b'### END /etc/grub.d/06_pars_motion_terminal_colors ###\n')
        changed=original.replace(b'### BEGIN /etc/grub.d/10_linux ###',section+b'### BEGIN /etc/grub.d/10_linux ###')
        self.assertEqual(g.nonvisual(original.decode()),g.nonvisual(changed.decode()))
        altered=path.read_bytes()+b'echo unsafe\n'
        path.write_bytes(altered)
        with self.assertRaisesRegex(RuntimeError,'Unrecognized Pars Motion terminal helper'):
            g.ensure_terminal_color_script(self.root)

    def test_previous_v0111_terminal_helper_is_upgraded_exactly(self):
        path=self.root/'etc/grub.d/06_pars_motion_terminal_colors'
        path.write_bytes(g.PREVIOUS_TERMINAL_COLOR_SCRIPT)
        path.chmod(0o755)
        self.assertEqual(g.ensure_terminal_color_script(self.root),path)
        self.assertEqual(path.read_bytes(),g.TERMINAL_COLOR_SCRIPT)

    def test_previous_v0109_terminal_helper_is_upgraded_exactly(self):
        path=self.root/'etc/grub.d/06_pars_motion_terminal_colors'
        path.write_bytes(g.LEGACY_TERMINAL_COLOR_SCRIPT)
        path.chmod(0o755)
        self.assertEqual(g.ensure_terminal_color_script(self.root),path)
        self.assertEqual(path.read_bytes(),g.TERMINAL_COLOR_SCRIPT)

    def test_exact_v9_textless_terminal_helper_is_upgraded_to_v10_aware_helper(self):
        path=self.root/'etc/grub.d/06_pars_motion_terminal_colors'
        path.write_bytes(g.V9_TEXTLESS_TERMINAL_COLOR_SCRIPT)
        path.chmod(0o755)
        self.assertEqual(len(path.read_bytes()),1401)
        self.assertEqual(g.ensure_terminal_color_script(self.root),path)
        self.assertEqual(path.read_bytes(),g.TERMINAL_COLOR_SCRIPT)
        self.assertIn(b'pars-motion-v10',path.read_bytes())

    def test_modified_v9_textless_terminal_helper_is_still_refused(self):
        path=self.root/'etc/grub.d/06_pars_motion_terminal_colors'
        path.write_bytes(g.V9_TEXTLESS_TERMINAL_COLOR_SCRIPT+b'echo unexpected\n')
        path.chmod(0o755)
        with self.assertRaisesRegex(RuntimeError,'Unrecognized Pars Motion terminal helper'):
            g.ensure_terminal_color_script(self.root)

    def test_reference_theme_candidate_rejects_missing_textless_terminal_wallpaper(self):
        for slug in ('pars-motion','pars-motion-secure'):
            rel=g.slug_path(slug,'standard')
            good=cfg(rel,'standard')
            bad=good.replace(
                f'insmod png\nbackground_image ($root)/boot/grub/themes/{rel}/terminal-background.png\n'.encode(),
                b'',
            )
            with self.assertRaisesRegex(RuntimeError,'missing the text-free terminal wallpaper'):
                g.validate_candidate(cfg(),bad,rel,'standard',g.terminal_colors(slug))

    def test_reference_theme_terminal_wallpaper_is_added_to_candidate_visual_section(self):
        for slug in ('pars-motion','pars-motion-secure'):
            rel=g.slug_path(slug,'standard')
            data=cfg(rel,'standard')
            expected=f'background_image ($root)/boot/grub/themes/{rel}/terminal-background.png'.encode()
            self.assertIn(expected,data)
            self.assertEqual(g.nonvisual(cfg().decode()),g.nonvisual(data.decode()))
        other=cfg(g.slug_path('pars-glass','standard'),'standard')
        self.assertNotIn(b'terminal-background.png',other)

    def test_managed_drop_carries_transparent_terminal_palette_for_every_theme(self):
        for slug in g.profiles():
            normal,highlight=g.terminal_colors(slug)
            data=g.managed_drop(slug,'standard')
            self.assertIn(f'GRUB_COLOR_NORMAL="{normal}"'.encode(),data)
            self.assertIn(f'GRUB_COLOR_HIGHLIGHT="{highlight}"'.encode(),data)
            self.assertEqual(g.parse_drop(data), (slug,'standard'))
        self.assertEqual(g.terminal_colors('pars-motion'),('white/black','white/light-blue'))
        self.assertEqual(g.terminal_colors('ice-glass'),('dark-gray/black','black/light-gray'))

    def test_previous_v0109_dropins_are_accepted_for_safe_upgrade(self):
        for slug in g.profiles():
            for mode in g.MODES:
                legacy=g.legacy_v9_drop(slug,mode)
                self.assertEqual(g.parse_drop(legacy,with_revision=True),(slug,mode,g.V9_TAG))

    def test_terminal_font_metrics_include_descender_padding(self):
        family,size=g.font_specs('fullhd')['terminal.pf2'];name=f'{family} Regular {size}'
        original=fake_font(name,g.REQUIRED,13,4)
        padded=g.pad_terminal_font(original)
        self.assertEqual(len(original),len(padded))
        g.validate_font(padded,family,size)
        sections={};pos=0
        while pos+8<=len(padded):
            tag=padded[pos:pos+4];n=struct.unpack_from('>I',padded,pos+4)[0];pos+=8
            if tag==b'DATA':break
            sections[tag]=padded[pos:pos+n];pos+=n
        ascent=struct.unpack('>H',sections[b'ASCE'])[0];descent=struct.unpack('>H',sections[b'DESC'])[0];height=struct.unpack('>H',sections[b'MAXH'])[0]
        self.assertEqual(descent,12)
        self.assertGreaterEqual(height,ascent+descent+8)
        with self.assertRaises(RuntimeError):g.validate_font(original,family,size)
        self.assertEqual(g.pf2(original,name,g.REQUIRED),g.pf2(padded,name,g.REQUIRED))

    def test_observed_v6_azure_fullhd_drop_in_migrates_and_restores_exactly(self):
        slug,mode='azure-modern','fullhd'
        oldrel=g.slug_path(slug,mode,g.V6_TAG)
        old=cfg(oldrel,mode).replace(
            ('set gfxmode='+g.LEGACY_GFX_MODES[mode]).encode(),
            b'set gfxmode=1920x1080,1024x768,800x600,640x480,auto')
        prior=(g.V6_MARK+
            f'GRUB_THEME=\"/boot/grub/themes/{oldrel}/theme.txt\"\n'+
            'GRUB_GFXMODE=\"1920x1080,1024x768,800x600,640x480,auto\"\n'+
            f'GRUB_BACKGROUND=\"/boot/grub/themes/{oldrel}/background.png\"\n').encode()
        drop=g.drop_path(self.root);drop.parent.mkdir();drop.write_bytes(prior);self.live.write_bytes(old)
        self.assertEqual(len(prior),263)
        self.assertEqual(g.parse_drop(prior,with_revision=True),(slug,mode,g.V6_TAG))
        altered=prior.replace(b'1920x1080,1024x768',b'1920x1080,1024x769')
        with self.assertRaisesRegex(RuntimeError,'Unrecognized GRUB drop-in'):
            g.parse_drop(altered)
        self.assertEqual(g.legacy_selection(self.root),(slug,mode))
        with patch.object(g,'candidate',side_effect=RuntimeError('candidate rejected')):
            with self.assertRaisesRegex(RuntimeError,'candidate rejected'):
                self.activate(slug,mode)
        self.assertEqual(drop.read_bytes(),prior)
        self.assertEqual(self.live.read_bytes(),old)
        new=cfg(g.slug_path(slug,mode),mode)
        with patch.object(g,'candidate',return_value=new):self.activate(slug,mode)
        self.assertEqual(g.configured_selection(self.root),(slug,mode))
        self.assertEqual(drop.read_bytes(),g.managed_drop(slug,mode))
        with patch.object(g,'candidate',return_value=cfg()):g.change('restore',root=self.root)
        self.assert_unchanged()

    def test_v6_to_v10_preserves_menu_fonts_and_native_background(self):
        slug,mode='azure-modern','fullhd';oldrel=g.slug_path(slug,mode,g.V6_TAG);old=cfg(oldrel,mode)
        drop=g.drop_path(self.root);drop.parent.mkdir();drop.write_bytes(g.managed_drop(slug,mode,g.V6_TAG));self.live.write_bytes(old)
        self.assertIn(b'GRUB_BACKGROUND=',drop.read_bytes())
        self.assertEqual(g.legacy_selection(self.root),(slug,mode));self.assertIsNone(g.configured_selection(self.root))
        new=cfg(g.slug_path(slug,mode),mode)
        with patch.object(g,'candidate',return_value=new):self.activate(slug,mode)
        self.assertEqual(g.configured_selection(self.root),(slug,mode))
        self.assertIn(b'Pars V6 Menu Regular 26',g.asset_files(slug,mode)['theme.txt'])
        self.assertIn(b'Pars V9 Terminal Regular 20',g.asset_files(slug,mode)['theme.txt'])

    def test_v10_stage_keeps_existing_v9_theme_files_untouched(self):
        old=self.root/'boot/grub/themes'/g.slug_path('azure-modern','fullhd',g.V9_TAG)
        old.mkdir(parents=True);marker=old/'theme.txt';marker.write_text('previous V8 remains unchanged')
        self.stage('azure-modern','fullhd')
        self.assertEqual(marker.read_text(),'previous V8 remains unchanged')
        self.assertTrue((self.root/'boot/grub/themes'/g.slug_path('azure-modern','fullhd')/'theme.txt').is_file())

    def test_v9_override_migrates_to_v10_and_restores(self):
        slug,mode='azure-modern','fullhd';oldrel=g.slug_path(slug,mode,g.V9_TAG);old=cfg(oldrel,mode)
        drop=g.drop_path(self.root);drop.parent.mkdir();drop.write_bytes(g.managed_drop(slug,mode,g.V9_TAG));self.live.write_bytes(old)
        self.assertEqual(g.legacy_selection(self.root),(slug,mode))
        self.assertIn(g.MODES[mode][1].encode(),drop.read_bytes())
        new=cfg(g.slug_path(slug,mode),mode)
        with patch.object(g,'candidate',return_value=new):self.activate(slug,mode)
        self.assertEqual(g.configured_selection(self.root),(slug,mode))
        self.assertIn(b'pars-motion-v10',drop.read_bytes())
        with patch.object(g,'candidate',return_value=cfg()):g.change('restore',root=self.root)
        self.assert_unchanged()

    def test_v7_override_migrates_with_legacy_gfxmode_and_restores(self):
        slug,mode='azure-modern','fullhd';oldrel=g.slug_path(slug,mode,g.V7_TAG);old=cfg(oldrel,mode)
        drop=g.drop_path(self.root);drop.parent.mkdir();drop.write_bytes(g.managed_drop(slug,mode,g.V7_TAG));self.live.write_bytes(old)
        self.assertIn(g.LEGACY_GFX_MODES[mode].encode(),drop.read_bytes())
        self.assertIn(b'GRUB_BACKGROUND=',drop.read_bytes())
        self.assertEqual(g.legacy_selection(self.root),(slug,mode))
        new=cfg(g.slug_path(slug,mode),mode)
        with patch.object(g,'candidate',return_value=new):self.activate(slug,mode)
        self.assertEqual(g.configured_selection(self.root),(slug,mode))
        self.assertIn(g.MODES[mode][1].encode(),g.managed_drop(slug,mode))
        with patch.object(g,'candidate',return_value=cfg()):g.change('restore',root=self.root)
        self.assert_unchanged()

    def test_v10_gfxmode_does_not_claim_unbundled_high_res_modes(self):
        modes=g.MODES['fullhd'][1].split(',')
        self.assertEqual(modes[0],'1920x1080')
        for mode in modes:
            if mode=='auto':continue
            width,height=map(int,mode.split('x'))
            self.assertLessEqual(width,1920)
            self.assertLessEqual(height,1080)
        self.assertIn('2560x1600',g.LEGACY_GFX_MODES['fullhd'])
        self.assertNotIn('2560x1600',g.MODES['fullhd'][1])
