"""Progress theme migration and rollback fixtures; never touch live boot files."""
from pathlib import Path
from unittest.mock import patch
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pars_motion import boot_splash as b
from pars_motion.__main__ import main
from pars_motion.boot_artwork import MASCOTS, generate_frames

K='6.12.118+deb13-amd64'
F='6.12.117+deb13-amd64'
OLD=b'# local\n[Daemon]\nTheme=spinner\nShowDelay=0\nDeviceTimeout=8\n[Other]\nFlag=yes\n'
CFG=f'''### BEGIN /etc/grub.d/00_header ###
set default="${{saved_entry}}"
set theme=($root)/boot/grub/themes/pars-motion-v7/azure-modern-fullhd/theme.txt
set timeout=5
### END /etc/grub.d/00_header ###
### BEGIN /etc/grub.d/10_linux ###
menuentry 'Pardus GNU/Linux' {{
 linux /boot/vmlinuz-{K} root=UUID=test ro quiet splash
 initrd /boot/intel-ucode.img /boot/initrd.img-{K}
}}
submenu 'Advanced options' {{
 menuentry 'Pardus normal' {{
  linux /boot/vmlinuz-{F} root=UUID=test ro quiet splash
  initrd /boot/initrd.img-{F}
 }}
 menuentry 'Recovery' {{
  linux /boot/vmlinuz-{F} root=UUID=test ro single recovery
  initrd /boot/initrd.img-{F}
 }}
}}
### END /etc/grub.d/10_linux ###
### BEGIN /etc/grub.d/30_uefi-firmware ###
menuentry 'UEFI Firmware Settings' {{ fwsetup }}
### END /etc/grub.d/30_uefi-firmware ###
'''.encode()
NEW=CFG.replace(b'quiet splash\n',('quiet splash '+b.ARG_TEXT+'\n').encode())

class ProgressTests(unittest.TestCase):
    def test_routine_systemd_status_is_suppressed_and_old_auto_dropins_remain_recognized(self):
        self.assertIn('systemd.show_status=error', b.ARG_TEXT)
        self.assertIn('rd.systemd.show_status=error', b.ARG_TEXT)
        self.assertNotIn('systemd.show_status=auto', b.ARG_TEXT)
        self.assertIn(b._drop_bytes(b.AUTO_PROGRESS_ARGS,comment=False), b.KNOWN_DROP_BYTES)
    def test_quiet_mode_hides_kernel_errors_and_all_systemd_status_text(self):
        self.assertIn('loglevel=0', b.QUIET_PROGRESS_ARGS)
        self.assertIn('systemd.show_status=false', b.QUIET_PROGRESS_ARGS)
        self.assertIn('rd.systemd.show_status=false', b.QUIET_PROGRESS_ARGS)
        self.assertIn(b._drop_bytes(b.QUIET_PROGRESS_ARGS,comment=False), b.KNOWN_DROP_BYTES)
        self.assertIn(b._drop_bytes(b.QUIET_PROGRESS_ARGS,comment=True), b.KNOWN_DROP_BYTES)

    def test_grub_progress_parser_accepts_quiet_mode_and_preserves_recovery(self):
        quiet=CFG.replace(b'quiet splash\n',('quiet splash '+' '.join(b.QUIET_PROGRESS_ARGS)+'\n').encode())
        self.assertEqual(b.progress_args_in_grub(quiet),(b.QUIET_PROGRESS_ARGS,2))
        self.assertEqual(b.grub_progress_lines(quiet,remove=True),(CFG,2))
        b.check_progress_grub(NEW,quiet)


    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.conf=self.put(b.CONF,OLD);self.grub=self.put(b.GRUB,CFG)
        self.defaults=self.put('etc/default/grub',b'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n')
        self.put('proc/cmdline',b'quiet splash plymouth.ignore-udev plymouth.debug\n')
        self.put('usr/share/initramfs-tools/hooks/plymouth',b'fixture');(self.root/'tmp').mkdir()
        for k in (K,F):
            (self.root/'usr/lib/modules'/k).mkdir(parents=True);v,i=b.kernel_path(self.root,k);v.write_bytes(('kernel '+k).encode());i.write_bytes(('old image '+k).encode())
        self.v,self.image=b.kernel_path(self.root,K);self.fallback=b.kernel_path(self.root,F)[1];self.old_image=self.image.read_bytes();self.old_fallback=self.fallback.read_bytes()
        self.desc=self.put(b.THEME+'/spinner.plymouth',b'[Plymouth Theme]\nName=Spinner\nModuleName=two-step\n[two-step]\nImageDir=/usr/share/plymouth/themes/spinner\nFont=Sans 12\n[updates]\nSuppressMessages=true\nTitle=Updating\n')
        self.plugin=self.put('usr/lib/x86_64-linux-gnu/plymouth/two-step.so',b'fixture plugin')
        self.assets=[self.put(b.THEME+'/'+name,b'dialog png '+name.encode()) for name in ('throbber-0001.png','throbber-0002.png','bullet.png','entry.png','lock.png','keyboard.png','watermark.png')]
        self.state=self.root/b.PROGRESS_STATE;self.drop=self.root/b.PROGRESS_DROP
        self.original_grub=CFG;self.original_drop=None
        self.bad_asset=False;self.missing_member=False;self.generated=NEW;self.staged_conf=None
        for name,kw in [('which',{'side_effect':lambda name,**kw:'/usr/bin/'+name})]:
            pp=patch.object(b.shutil,name,**kw);pp.start();self.addCleanup(pp.stop)
        for name,fn in [('build_candidate',self.build),('generate_progress_grub',self.generate),('native',self.native)]:
            pp=patch.object(b,name,side_effect=fn);mock=pp.start();setattr(self,name+'_mock',mock);self.addCleanup(pp.stop)
        self.stdout=io.StringIO();ctx=contextlib.redirect_stdout(self.stdout);ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)
    def put(self,rel,data):
        p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
    def members(self,k):return {'init','usr/lib/modules/'+k+'/kernel/fs/ext4/ext4.ko','scripts/local-top/cryptroot','usr/sbin/cryptsetup','usr/bin/plymouth','usr/sbin/plymouthd','scripts/init-premount/plymouth','etc/plymouth/plymouthd.conf','usr/lib/x86_64-linux-gnu/plymouth/renderers/drm.so'}
    def build(self,root,config,image,kernel):
        self.assertEqual(self.conf.read_bytes(),OLD);self.assertEqual(self.grub.read_bytes(),self.original_grub);self.assertEqual(self.image.read_bytes(),self.old_image)
        self.assertRegex(b.theme_value(config.read_bytes()),r'^pars-progress-[0-9a-f]{12}$');self.staged_conf=config.read_bytes();image.write_bytes(b'new progress image')
    def generate(self,root,work,add=True,drop_bytes=None):
        self.assertEqual(self.drop.exists(),self.original_drop is not None)
        if self.original_drop is not None:self.assertEqual(self.drop.read_bytes(),self.original_drop)
        self.assertEqual(self.grub.read_bytes(),self.original_grub);return self.generated
    def native(self,name,*args,**kw):
        if name=='lsinitramfs':
            p=Path(args[0]);k=F if p==self.fallback else K;members=self.members(k)
            if p.name=='initrd.next':
                theme_name=b.theme_value(self.staged_conf);theme=self.root/(b.PROGRESS_THEME+'-'+theme_name.removeprefix('pars-progress-'));members|={x.relative_to(self.root).as_posix() for x in theme.iterdir()};members.add(self.plugin.relative_to(self.root).as_posix())
                if self.missing_member:members.remove('usr/sbin/cryptsetup')
            else:members.add(b.THEME+'/spinner.plymouth')
            return '\n'.join(sorted(members))
        if name=='unmkinitramfs':
            dst=Path(args[1])/'main';p=dst/b.CONF;p.parent.mkdir(parents=True);p.write_bytes(self.staged_conf)
            theme_name=b.theme_value(self.staged_conf);theme=self.root/(b.PROGRESS_THEME+'-'+theme_name.removeprefix('pars-progress-'));target=dst/theme.relative_to(self.root);target.mkdir(parents=True)
            for src in theme.iterdir():
                (target/src.name).write_bytes(b'bad' if self.bad_asset and src.name=='progress-0030.png' else src.read_bytes())
            return
        if name=='grub-script-check':return
        raise AssertionError('Unexpected command: '+name)
    def unchanged(self):
        self.assertEqual(self.image.read_bytes(),self.old_image);self.assertEqual(self.fallback.read_bytes(),self.old_fallback);self.assertEqual(self.conf.read_bytes(),OLD);self.assertEqual(self.grub.read_bytes(),self.original_grub)
        if self.original_drop is None:self.assertFalse(self.drop.exists())
        else:self.assertEqual(self.drop.read_bytes(),self.original_drop)
        self.assertFalse(self.state.exists())
    def activate(self):b.activate_progress(self.root,K)
    def activate_custom(self,folder):b.activate_progress(self.root,K,folder)
    def test_payload_complete_and_frame_bytes_valid(self):
        files=b.progress_payload();self.assertEqual(len(files),61);self.assertNotEqual(files['progress-0000.png'],files['progress-0060.png']);self.assertFalse(any('throbber' in name for name in files))
    def test_selected_mascot_frames_are_staged_without_changing_native_assets(self):
        with tempfile.TemporaryDirectory(prefix='pars-custom-art-') as folder:
            generate_frames(MASCOTS['golden'],folder)
            desc,assets=b.stage_progress(self.root,self.desc,self.assets,folder)
            self.assertEqual((desc.parent/'progress-0060.png').read_bytes(),(Path(folder)/'progress-0060.png').read_bytes())
            self.assertEqual(len(assets),65)
            self.assertEqual(self.desc.read_bytes(),b'[Plymouth Theme]\nName=Spinner\nModuleName=two-step\n[two-step]\nImageDir=/usr/share/plymouth/themes/spinner\nFont=Sans 12\n[updates]\nSuppressMessages=true\nTitle=Updating\n')
            self.assertTrue((desc.parent/'lock.png').is_file())

    def test_artwork_directory_must_be_absolute_and_complete(self):
        with self.assertRaisesRegex(RuntimeError,'absolute path'):
            b.progress_payload('relative-artwork')
        with tempfile.TemporaryDirectory(prefix='pars-art-link-') as folder:
            link=Path(folder)/'link';link.symlink_to(Path(folder),target_is_directory=True)
            with self.assertRaisesRegex(RuntimeError,'symbolic link'):
                b.progress_payload(link)

    def test_generated_progress_animation_uses_full_progress_range(self):
        desc,assets=b.stage_progress(self.root,self.desc,self.assets)
        p=b.parser_conf(desc.read_bytes())
        self.assertEqual(p['two-step']['ShowAnimationPercent'],'1.0')
        self.assertEqual(p['two-step']['ProgressFunction'],'wwoods')
        for mode in ('boot-up','shutdown','reboot'):
            self.assertEqual(p[mode]['UseAnimation'],'true')
            self.assertEqual(p[mode]['UseEndAnimation'],'false')

    def test_descriptor_revision_stages_new_immutable_theme_directory(self):
        old_digest=hashlib.sha256((b.PROGRESS_ASSETS/'manifest.json').read_bytes()).hexdigest()[:12]
        old_theme=self.root/(b.PROGRESS_THEME+'-'+old_digest)
        old_theme.mkdir(parents=True)
        marker=old_theme/'legacy-theme-marker'
        marker.write_bytes(b'preserve previous immutable theme')
        desc,assets=b.stage_progress(self.root,self.desc,self.assets)
        self.assertNotEqual(desc.parent,old_theme)
        self.assertTrue(marker.is_file())
        self.assertEqual(marker.read_bytes(),b'preserve previous immutable theme')
        p=b.parser_conf(desc.read_bytes())
        self.assertEqual(p['two-step']['ShowAnimationPercent'],'1.0')

    def test_native_dialog_and_update_modes_preserved(self):
        desc,assets=b.stage_progress(self.root,self.desc,self.assets);p=b.parser_conf(desc.read_bytes());self.assertEqual(p['Plymouth Theme']['ModuleName'],'two-step');self.assertEqual(p['boot-up']['UseAnimation'],'true');self.assertEqual(p['boot-up']['UseEndAnimation'],'false');self.assertEqual(p['boot-up']['UseProgressBar'],'false');self.assertEqual(p['boot-up']['SuppressMessages'],'true');self.assertEqual(p['two-step']['MessageBelowAnimation'],'false');self.assertEqual(p['updates']['Title'],'Updating');self.assertEqual(p['updates']['UseProgressBar'],'true');self.assertEqual(p['two-step']['Font'],'Sans 12');self.assertTrue((desc.parent/'lock.png').is_file());self.assertFalse(list(desc.parent.glob('throbber*')));self.assertFalse((desc.parent/'watermark.png').exists());self.assertTrue((self.root/b.THEME/'watermark.png').exists());self.assertEqual(len(assets),65)
    def test_config_and_grub_change_only_requested_settings(self):
        self.assertEqual(b.theme_value(b.spinner_config(OLD,'pars-progress')),'pars-progress');self.assertIn(b'DeviceTimeout=8',b.spinner_config(OLD,'pars-progress'));self.assertIn(b'[Other]\nFlag=yes',b.spinner_config(OLD,'pars-progress'));b.check_progress_grub(CFG,NEW);self.assertEqual(b.grub_progress_lines(NEW,remove=True),(CFG,2))
        for bad in (NEW.replace(b'set timeout=5',b'set timeout=0'),NEW.replace(b'root=UUID=test',b'root=UUID=other'),NEW.replace(b'ro single recovery',b'ro single recovery '+b.ARG_TEXT.encode()),NEW.replace(b'quiet splash '+b.ARG_TEXT.encode(),b'quiet splash',1)):
            with self.assertRaises(RuntimeError):b.check_progress_grub(CFG,bad)
    def test_locale_omission_is_repaired_without_weakening_exact_check(self):
        anchor=b'  insmod gfxterm\nfi\nterminal_output gfxterm\n'
        locale=b'  set locale_dir=$prefix/locale\n  set lang=tr_TR\n  insmod gettext\n'
        cfg=CFG.replace(b'set timeout=5\n',b'if loadfont unicode ; then\n'+anchor+b'set timeout=5\n')
        original=cfg.replace(anchor,b'  insmod gfxterm\n'+locale+b'fi\nterminal_output gfxterm\n')
        candidate=cfg.replace(b'quiet splash\n',('quiet splash '+b.ARG_TEXT+'\n').encode())
        expected=original.replace(b'quiet splash\n',('quiet splash '+b.ARG_TEXT+'\n').encode())
        with self.assertRaises(RuntimeError):b.check_progress_grub(original,candidate)
        self.assertEqual(b.preserve_grub_locale(original,candidate),expected)
        self.assertEqual(b.preserve_grub_locale(original,expected),expected)
        self.assertEqual(b.preserve_grub_locale(CFG,NEW),NEW)
        for bad in (candidate.replace(b'set timeout=5',b'set timeout=0'),candidate.replace(b'root=UUID=test',b'root=UUID=other'),candidate.replace(b'ro single recovery',b'ro single recovery '+b.ARG_TEXT.encode()),expected.replace(b'set lang=tr_TR',b'set lang=en_US'),expected.replace(b'  insmod gettext\n',b''),candidate.replace(b'  insmod gfxterm\n',b'  insmod gfxterm\n  insmod extra\n')):
            with self.assertRaises(RuntimeError):b.preserve_grub_locale(original,bad)
        with self.assertRaises(RuntimeError):b.preserve_grub_locale(cfg,expected)

    def test_locale_repair_activation_and_restore(self):
        anchor=b'  insmod gfxterm\nfi\nterminal_output gfxterm\n'
        locale=b'  set locale_dir=$prefix/locale\n  set lang=tr_TR\n  insmod gettext\n'
        cfg=CFG.replace(b'set timeout=5\n',b'if loadfont unicode ; then\n'+anchor+b'set timeout=5\n')
        original=cfg.replace(anchor,b'  insmod gfxterm\n'+locale+b'fi\nterminal_output gfxterm\n')
        self.grub.write_bytes(original)
        generated=cfg.replace(b'quiet splash\n',('quiet splash '+b.ARG_TEXT+'\n').encode())
        expected=original.replace(b'quiet splash\n',('quiet splash '+b.ARG_TEXT+'\n').encode())
        def build(root,config,image,kernel):
            self.assertEqual(self.grub.read_bytes(),original)
            self.staged_conf=config.read_bytes();image.write_bytes(b'new progress image')
        self.build_candidate_mock.side_effect=build
        self.generate_progress_grub_mock.side_effect=lambda root,work:generated
        self.activate()
        self.assertEqual(self.grub.read_bytes(),expected)
        self.assertEqual((self.state/'grub.before').read_bytes(),original)
        self.assertTrue(any(call.args[0]=='grub-script-check' and Path(call.args[1]).name=='grub.after' for call in self.native_mock.call_args_list))
        b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.grub.read_bytes(),original)
        self.assertEqual(self.image.read_bytes(),self.old_image)
        self.assertFalse(self.state.exists());self.assertFalse(self.drop.exists())

    def test_migration_and_restore(self):
        self.activate();self.assertRegex(b.theme_value(self.conf.read_bytes()),r'^pars-progress-[0-9a-f]{12}$');self.assertEqual(self.drop.read_bytes(),b.DROP_BYTES);self.assertEqual(self.grub.read_bytes(),NEW);self.assertEqual(self.image.read_bytes(),b'new progress image');self.assertEqual(self.fallback.read_bytes(),self.old_fallback);self.assertEqual((self.state/'initrd.before').read_bytes(),self.old_image)
        self.activate();self.assertEqual(self.build_candidate_mock.call_count,1);b.restore_progress(self.root,self.state,K);self.unchanged()
    def test_display_status_does_not_read_root_only_private_journal(self):
        self.activate()
        with patch.object(b,'progress_journal',side_effect=PermissionError(13,'Permission denied')):
            result=b.display_status(self.root)
        self.assertTrue(result['managed'],result['reason'])
        self.assertEqual(result['mode'],'normal')

    def test_display_status_does_not_read_root_only_grub_config(self):
        self.activate()
        with patch.object(b,'progress_args_in_grub',side_effect=PermissionError(13,'Permission denied')):
            result=b.display_status(self.root)
        self.assertTrue(result['managed'],result['reason'])
        self.assertEqual(result['mode'],'normal')

    def test_display_status_still_rejects_unknown_public_dropin(self):
        self.activate()
        self.drop.write_bytes(self.drop.read_bytes()+b'# external change\n')
        result=b.display_status(self.root)
        self.assertFalse(result['managed'])
        self.assertIn('not a recognized Pars Motion configuration',result['reason'])

    def test_display_status_and_quiet_toggle_are_reversible_for_owned_drop(self):
        self.activate()
        self.assertEqual(b.display_status(self.root)['mode'],'normal')
        quiet=CFG.replace(b'quiet splash\n',('quiet splash '+' '.join(b.QUIET_PROGRESS_ARGS)+'\n').encode())
        with patch.object(b,'running_kernel',return_value=K),patch.object(b,'generate_progress_grub',return_value=quiet):
            b.configure_display(self.root,'quiet')
        self.assertEqual(self.drop.read_bytes(),b._drop_bytes(b.QUIET_PROGRESS_ARGS))
        self.assertEqual(self.grub.read_bytes(),quiet)
        self.assertEqual(b.display_status(self.root)['mode'],'quiet')
        b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.grub.read_bytes(),CFG)
        self.assertFalse(self.drop.exists())
        self.assertFalse(self.state.exists())

    def test_display_toggle_updates_adopted_drop_checksum_and_restore_preserves_it(self):
        self.original_drop=b._drop_bytes(b.PROGRESS_ARGS,comment=False)
        self.drop.parent.mkdir(parents=True,exist_ok=True);self.drop.write_bytes(self.original_drop)
        self.original_grub=NEW;self.grub.write_bytes(NEW);self.generated=NEW
        self.activate()
        before=json.loads((self.state/'journal.json').read_text())
        quiet=CFG.replace(b'quiet splash\n',('quiet splash '+' '.join(b.QUIET_PROGRESS_ARGS)+'\n').encode())
        with patch.object(b,'running_kernel',return_value=K),patch.object(b,'generate_progress_grub',return_value=quiet):
            b.configure_display(self.root,'quiet')
        after=json.loads((self.state/'journal.json').read_text())
        self.assertIs(after['drop_preexisting'],True)
        self.assertNotEqual(after['drop_preexisting_sha'],before['drop_preexisting_sha'])
        self.assertEqual(after['drop_preexisting_sha'],hashlib.sha256(self.drop.read_bytes()).hexdigest())
        self.assertEqual(b.display_status(self.root)['mode'],'quiet')
        b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.grub.read_bytes(),quiet)
        self.assertEqual(self.drop.read_bytes(),b._drop_bytes(b.QUIET_PROGRESS_ARGS,comment=False))

    def test_mascot_update_preserves_quiet_mode_for_owned_drop(self):
        self.activate()
        quiet=CFG.replace(b'quiet splash\n',('quiet splash '+' '.join(b.QUIET_PROGRESS_ARGS)+'\n').encode())
        with patch.object(b,'running_kernel',return_value=K),patch.object(b,'generate_progress_grub',return_value=quiet):
            b.configure_display(self.root,'quiet')
        self.original_grub=CFG
        self.generated=quiet
        with tempfile.TemporaryDirectory(prefix='pars-art-quiet-update-') as folder:
            generate_frames(MASCOTS['golden'],folder)
            self.activate_custom(folder)
        self.assertEqual(self.drop.read_bytes(),b._drop_bytes(b.QUIET_PROGRESS_ARGS))
        self.assertEqual(self.grub.read_bytes(),quiet)
        self.assertEqual(b.display_status(self.root)['mode'],'quiet')

    def test_display_toggle_refuses_external_drop_drift_without_changes(self):
        self.activate();old_grub=self.grub.read_bytes();self.drop.write_bytes(self.drop.read_bytes()+b'# external\n')
        changed=self.drop.read_bytes()
        with patch.object(b,'running_kernel',return_value=K),self.assertRaisesRegex(RuntimeError,'recognized Pars Motion'):
            b.configure_display(self.root,'quiet')
        self.assertEqual(self.grub.read_bytes(),old_grub);self.assertEqual(self.drop.read_bytes(),changed)

    def test_adopts_exact_preexisting_managed_override_and_preserves_it_on_restore(self):
        self.original_drop=b.DROP_BYTES
        self.drop.parent.mkdir(parents=True,exist_ok=True)
        self.drop.write_bytes(self.original_drop)
        self.original_grub=NEW
        self.grub.write_bytes(self.original_grub)
        self.generated=NEW
        self.activate()
        record=json.loads((self.state/'journal.json').read_text())
        self.assertIs(record['drop_preexisting'],True)
        self.assertEqual(self.drop.read_bytes(),b.DROP_BYTES)
        self.assertEqual(self.grub.read_bytes(),NEW)
        b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.image.read_bytes(),self.old_image)
        self.assertEqual(self.grub.read_bytes(),NEW)
        self.assertEqual(self.drop.read_bytes(),b.DROP_BYTES)
        self.assertFalse(self.state.exists())

    def test_adopts_exact_one_line_recovery_drop_in_and_preserves_it_on_restore(self):
        self.original_drop=b._drop_bytes(b.PROGRESS_ARGS,comment=False)
        self.drop.parent.mkdir(parents=True,exist_ok=True)
        self.drop.write_bytes(self.original_drop)
        self.original_grub=NEW
        self.grub.write_bytes(self.original_grub)
        self.generated=NEW
        self.activate()
        record=json.loads((self.state/'journal.json').read_text())
        self.assertIs(record['drop_preexisting'],True)
        self.assertEqual(record['drop_preexisting_sha'],hashlib.sha256(self.original_drop).hexdigest())
        self.assertEqual(self.drop.read_bytes(),self.original_drop)
        b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.grub.read_bytes(),NEW)
        self.assertEqual(self.drop.read_bytes(),self.original_drop)
        self.assertEqual(self.image.read_bytes(),self.old_image)
        self.assertFalse(self.state.exists())

    def test_rejects_modified_preexisting_plymouth_override_without_changes(self):
        self.drop.parent.mkdir(parents=True,exist_ok=True)
        self.drop.write_bytes(b.DROP_BYTES+b'# external edit\n')
        self.original_drop=self.drop.read_bytes()
        with self.assertRaisesRegex(RuntimeError,'differs from known managed compatibility files'):
            self.activate()
        self.unchanged()
        self.build_candidate_mock.assert_not_called()

    def test_restore_with_preexisting_drop_preserves_later_grub_theme_change(self):
        self.original_drop=b._drop_bytes(b.PROGRESS_ARGS,comment=False)
        self.drop.parent.mkdir(parents=True,exist_ok=True)
        self.drop.write_bytes(self.original_drop)
        self.original_grub=NEW
        self.grub.write_bytes(self.original_grub)
        self.generated=NEW
        self.activate()
        changed=NEW.replace(b'pars-motion-v7/azure-modern-fullhd',b'pars-motion-v9/ice-glass-fullhd')
        self.grub.write_bytes(changed)
        b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.grub.read_bytes(),changed)
        self.assertEqual(self.drop.read_bytes(),self.original_drop)
        self.assertEqual(self.image.read_bytes(),self.old_image)
        self.assertFalse(self.state.exists())

    def test_preexisting_override_requires_matching_generated_grub_arguments(self):
        self.original_drop=b.DROP_BYTES
        self.drop.parent.mkdir(parents=True,exist_ok=True)
        self.drop.write_bytes(self.original_drop)
        self.original_grub=CFG
        with self.assertRaises(RuntimeError):
            self.activate()
        self.unchanged()
        self.build_candidate_mock.assert_not_called()

    def test_changing_mascot_restores_and_rebuilds_the_managed_theme(self):
        self.activate()
        original_theme=b.theme_value(self.conf.read_bytes())
        with tempfile.TemporaryDirectory(prefix='pars-new-mascot-') as folder:
            generate_frames(MASCOTS['golden'],folder)
            b.activate_progress(self.root,K,folder)
            new_theme=b.theme_value(self.conf.read_bytes())
            self.assertNotEqual(original_theme,new_theme)
            self.assertRegex(new_theme,r'^pars-progress-[0-9a-f]{12}$')
            self.assertEqual(self.build_candidate_mock.call_count,2)
            self.assertEqual((self.root/b.PROGRESS_STATE/'journal.json').is_file(),True)
            b.restore_progress(self.root,self.state,K)
            self.unchanged()

    def test_existing_spinner_journal_survives_migration(self):
        previous=self.root/b.STATE;previous.mkdir();orig=b'prior distro initrd';conf=b'[Daemon]\nTheme=bilge\n'
        sha=lambda x:hashlib.sha256(x).hexdigest()
        for name,data in [('initrd.before',orig),('config.before',conf),('config.after',OLD)]: (previous/name).write_bytes(data)
        d={'version':1,'kernel':K,'kernel_sha':b.sha(self.v),'original_image':sha(orig),'new_image':sha(self.old_image),'original_config':sha(conf),'new_config':sha(OLD),'image_mode':0o644,'config_mode':0o644};(previous/'journal.json').write_text(json.dumps(d))
        self.activate();b.restore_progress(self.root,self.state,K);self.unchanged();self.assertEqual((previous/'journal.json').read_text(),json.dumps(d));b.rollback(self.root,previous);self.assertEqual(self.image.read_bytes(),orig);self.assertEqual(self.conf.read_bytes(),conf)
    def test_stale_spinner_journal_rejected(self):
        previous=self.root/b.STATE;previous.mkdir();(previous/'journal.json').write_text('{}')
        with self.assertRaises(RuntimeError):self.activate()
        self.build_candidate_mock.assert_not_called();self.unchanged()
    def test_compatibility_must_have_been_tested(self):
        self.put('proc/cmdline',b'quiet splash plymouth/ignore-udev')
        with self.assertRaisesRegex(RuntimeError,'First test'):self.activate()
        self.build_candidate_mock.assert_not_called();self.unchanged()
    def test_candidate_assets_verified_byte_for_byte(self):
        self.bad_asset=True
        with self.assertRaisesRegex(RuntimeError,'theme checksum mismatch'):self.activate()
        self.unchanged();self.generate_progress_grub_mock.assert_not_called()
    def test_rebuildable_fontconfig_cache_members_may_be_omitted(self):
        cache_members={
            'var/cache/fontconfig/573ec803664ed168555e0e8b6d0f0c7f-le64.cache-9',
            'var/cache/fontconfig/62f91419b9ebdb69757e7e41ab641235-le64.cache-9',
        }
        theme_members={self.desc.relative_to(self.root).as_posix(),self.plugin.relative_to(self.root).as_posix()}
        theme_members.update(p.relative_to(self.root).as_posix() for p in self.assets[:2])
        old=self.members(K)|theme_members|cache_members
        new=self.members(K)|theme_members
        b.compare_members(old,new,K,self.desc.relative_to(self.root).as_posix(),self.plugin.relative_to(self.root).as_posix(),[p.relative_to(self.root).as_posix() for p in self.assets[:2]])

    def test_unrecognized_fontconfig_member_still_blocks_candidate(self):
        theme_members={self.desc.relative_to(self.root).as_posix(),self.plugin.relative_to(self.root).as_posix()}
        theme_members.update(p.relative_to(self.root).as_posix() for p in self.assets[:2])
        old=self.members(K)|theme_members|{'var/cache/fontconfig/custom.conf'}
        new=self.members(K)|theme_members
        with self.assertRaisesRegex(RuntimeError,'custom.conf'):
            b.compare_members(old,new,K,self.desc.relative_to(self.root).as_posix(),self.plugin.relative_to(self.root).as_posix(),[p.relative_to(self.root).as_posix() for p in self.assets[:2]])

    def test_candidate_nonvisual_member_cannot_disappear(self):
        self.missing_member=True
        with self.assertRaisesRegex(RuntimeError,'cryptsetup'):self.activate()
        self.unchanged()
    def test_grub_regeneration_difference_blocks_install(self):
        self.generated=NEW.replace(b'set timeout=5',b'set timeout=0')
        with self.assertRaisesRegex(RuntimeError,'beyond'):self.activate()
        self.unchanged()
    def test_failed_grub_publication_restores_initramfs_and_config(self):
        original=b.copy_atomic
        def fail(src,dest,mode):
            if src.name=='grub.after':raise OSError('simulated write failure')
            return original(src,dest,mode)
        with patch.object(b,'copy_atomic',side_effect=fail),self.assertRaisesRegex(OSError,'simulated'):self.activate()
        self.unchanged()
    def test_rollback_preserves_later_grub_visual_change(self):
        self.activate();changed=NEW.replace(b'azure-modern-fullhd',b'pars-glass-fullhd');self.grub.write_bytes(changed)
        b.restore_progress(self.root,self.state,K);self.assertEqual(self.grub.read_bytes(),CFG.replace(b'azure-modern-fullhd',b'pars-glass-fullhd'));self.assertEqual(self.image.read_bytes(),self.old_image);self.assertFalse(self.state.exists());self.assertFalse(self.drop.exists())
    def test_external_initramfs_is_never_replaced(self):
        self.activate();self.image.write_bytes(b'updated by distro')
        with self.assertRaisesRegex(RuntimeError,'changed externally'):b.restore_progress(self.root,self.state,K)
        self.assertEqual(self.image.read_bytes(),b'updated by distro');self.assertTrue(self.state.exists());self.assertTrue(self.drop.exists())
    def test_concurrent_drop_in_changes_block_publication(self):
        def generate(root,work):self.put('etc/default/grub.d/external.cfg',b'GRUB_TIMEOUT=8\n');return NEW
        self.generate_progress_grub_mock.side_effect=generate
        with self.assertRaisesRegex(RuntimeError,'changed during'):self.activate()
        self.unchanged()
    def test_progress_action_dispatch(self):
        with patch.object(b,'operation',return_value=0) as op:self.assertEqual(main(['boot-splash','progress','--yes']),0);op.assert_called_once_with('progress')
    def test_display_action_dispatches_quiet_mode(self):
        with patch.object(b,'operation',return_value=0) as op:
            self.assertEqual(main(['boot-splash','display','--mode','quiet','--yes']),0)
            op.assert_called_once_with('display',display_mode='quiet')

    def test_display_mode_is_passed_only_to_privileged_boot_helper(self):
        result=type('Result',(),{'returncode':0})()
        with patch.object(b.os,'geteuid',return_value=1000),patch.dict(b.os.environ,{'PARS_MOTION_GUI_AUTH':'1'}),patch.object(b.subprocess,'run',return_value=result) as run:
            self.assertEqual(b.operation('display',display_mode='quiet'),0)
        command=run.call_args.args[0]
        self.assertIn('display',command)
        self.assertEqual(command[command.index('--mode')+1],'quiet')

    def test_quiet_screen_control_is_integrated_in_boot_splash_page(self):
        gui=Path('pars_motion/gui.py').read_text()
        for token in ('splashQuietCheck','splashDisplayApply','splash_display_action','display_status()'):
            self.assertIn(token,gui)
        for key in ('splash_display_title','splash_display_intro','splash_display_quiet','splash_display_result_quiet'):
            self.assertIn("'"+key+"'",Path('pars_motion/i18n.py').read_text())


    def test_progress_dispatch_passes_custom_artwork_directory(self):
        with tempfile.TemporaryDirectory(prefix='pars-art-cli-') as folder:
            with patch.object(b,'operation',return_value=0) as op:
                self.assertEqual(main(['boot-splash','progress','--yes','--artwork-dir',folder]),0)
                op.assert_called_once_with('progress',artwork_dir=folder)

    def test_privileged_helper_receives_only_explicit_artwork_path(self):
        with tempfile.TemporaryDirectory(prefix='pars-art-sudo-') as folder:
            with patch.object(b.os,'geteuid',return_value=1000),patch.dict(b.os.environ,{'PARS_MOTION_GUI_AUTH':'1'}),patch.object(b.subprocess,'run',return_value=type('Result',(),{'returncode':0})()) as run:
                self.assertEqual(b.operation('progress',folder),0)
            command=run.call_args.args[0]
            self.assertIn('--artwork-dir',command)
            self.assertEqual(command[command.index('--artwork-dir')+1],folder)

if __name__=='__main__':unittest.main()
