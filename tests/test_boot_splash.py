"""Fixture tests: no host boot writes, sudo, daemon or initramfs generation."""
from pathlib import Path
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pars_motion import boot_splash as b
from pars_motion.__main__ import main,parser

K='6.12.118+deb13-amd64'
F='6.12.117+deb13-amd64'
OLD=b'# local settings\n[Daemon]\nTheme=bilge\nShowDelay=5\nDeviceTimeout=8\n\n[Other]\nFlag=yes\n'
CFG=f'''menuentry 'Pardus GNU/Linux' {{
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
'''.encode()

class SplashTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.conf=self.put(b.CONF,OLD);self.grub=self.put(b.GRUB,CFG)
        self.put('proc/cmdline',b'BOOT_IMAGE=/boot/vmlinuz-test root=UUID=test ro quiet splash\n')
        self.put('usr/share/initramfs-tools/hooks/plymouth',b'fixture')
        (self.root/'tmp').mkdir()
        for k in (K,F):
            (self.root/'usr/lib/modules'/k).mkdir(parents=True)
            v,i=b.kernel_path(self.root,k);v.write_bytes(('kernel '+k).encode());i.write_bytes(('original initramfs '+k).encode())
        self.v,self.image=b.kernel_path(self.root,K);self.fallback=b.kernel_path(self.root,F)[1]
        self.old_image=self.image.read_bytes();self.old_fallback=self.fallback.read_bytes()
        self.desc=self.put(b.THEME+'/spinner.plymouth',b'[Plymouth Theme]\nName=Spinner\nModuleName=two-step\n')
        self.plugin=self.put('usr/lib/x86_64-linux-gnu/plymouth/two-step.so',b'fixture plugin')
        self.assets=[self.put(b.THEME+'/'+x,b'fixture png') for x in ('throbber-0001.png','throbber-0002.png','bullet.png','entry.png','lock.png')]
        self.state=self.root/b.STATE
        self.which=patch.object(b.shutil,'which',side_effect=lambda name,**kw:'/usr/bin/'+name);self.which.start();self.addCleanup(self.which.stop)
        self.build=patch.object(b,'build_candidate',side_effect=self.fake_build);self.build_mock=self.build.start();self.addCleanup(self.build.stop)
        self.native=patch.object(b,'native',side_effect=self.fake_native);self.native_mock=self.native.start();self.addCleanup(self.native.stop)
        self.new_members=None;self.bad_extracted_config=False
        self.capture=io.StringIO();ctx=contextlib.redirect_stdout(self.capture);ctx.__enter__();self.addCleanup(ctx.__exit__,None,None,None)

    def put(self,rel,data):
        p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
    def fake_build(self,root,config,image,kernel):
        self.assertEqual(root,self.root);self.assertEqual(kernel,K);self.assertEqual(self.conf.read_bytes(),OLD);self.assertEqual(self.image.read_bytes(),self.old_image)
        self.assertEqual(b.theme_value(config.read_bytes()),'spinner');image.write_bytes(b'new checked initramfs')
    def members(self,k):return {'init','usr/lib/modules/'+k+'/kernel/fs/ext4/ext4.ko','scripts/local-top/cryptroot','usr/sbin/cryptsetup','usr/bin/plymouth','usr/sbin/plymouthd','scripts/init-premount/plymouth','etc/plymouth/plymouthd.conf','usr/lib/x86_64-linux-gnu/plymouth/renderers/drm.so'}
    def fake_native(self,name,*args,**kwargs):
        if name=='lsinitramfs':
            p=Path(args[0])
            if p.name=='initrd.next':
                m=self.new_members if self.new_members is not None else self.members(K)|{x.relative_to(self.root).as_posix() for x in [self.desc,self.plugin,*self.assets]}
            else:m=self.members(F if p==self.fallback else K)|{'usr/share/plymouth/themes/bilge/old.png'}
            return '\n'.join(sorted(m))
        if name=='unmkinitramfs':
            p=Path(args[1])/'main'/b.CONF;p.parent.mkdir(parents=True);p.write_bytes(OLD if self.bad_extracted_config else b.spinner_config(OLD));return
        raise AssertionError('Unexpected command '+name)
    def unchanged(self):
        self.assertEqual(self.image.read_bytes(),self.old_image);self.assertEqual(self.fallback.read_bytes(),self.old_fallback)
        self.assertEqual(self.grub.read_bytes(),CFG);self.assertEqual(self.conf.read_bytes(),OLD);self.assertFalse(self.state.exists())
    def test_direct_isolated_helper_entrypoint_imports_package_artwork(self):
        # The privileged helper invokes boot_splash.py directly under -I.
        # This must retain access to the package's shared artwork constants.
        script=Path(b.__file__).resolve()
        result=subprocess.run([sys.executable,'-I',str(script),'--help'],
            capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('usage:',result.stdout.lower())
        self.assertIn('progress',result.stdout)

    def test_config_preserves_other_keys_and_comments(self):
        data=b.spinner_config(OLD);self.assertIn(b'# local settings',data);self.assertIn(b'DeviceTimeout=8',data);self.assertIn(b'[Other]\nFlag=yes',data);self.assertEqual(b.theme_value(data),'spinner');self.assertIn(b'ShowDelay=0\n',data)
        self.assertEqual(b.spinner_config(data),data)
    def test_conf_without_daemon(self):
        self.assertEqual(b.theme_value(b.spinner_config(b'# original\n[Other]\nFlag=yes\n')),'spinner')
    def test_boot_entries_are_actual_pairs(self):
        self.assertEqual([k for k,_ in b.boot_entries(CFG.decode())],[K,F,F]);self.assertEqual(b.boot_entries('linux /vmlinuz-1 quiet splash\ninitrd /initrd.img-2'),[])
    def test_status_never_initializes_desktop_or_runs_native(self):
        self.assertTrue(b.status(self.root,K)['ready']);self.native_mock.assert_not_called();self.build_mock.assert_not_called();self.unchanged()
        with patch('pars_motion.__main__.Engine',side_effect=AssertionError),patch.object(b,'status',return_value={'ready':True}):self.assertEqual(main(['boot-splash','status']),0)
    def test_activate_and_restore_are_reversible_and_only_one_kernel(self):
        b.activate(self.root,K);self.assertEqual(b.theme_value(self.conf.read_bytes()),'spinner');self.assertEqual(self.image.read_bytes(),b'new checked initramfs');self.assertEqual(self.fallback.read_bytes(),self.old_fallback);self.assertEqual(self.grub.read_bytes(),CFG);self.assertEqual((self.state/'initrd.before').read_bytes(),self.old_image);self.assertEqual((self.state/'config.before').read_bytes(),OLD)
        b.activate(self.root,K);self.assertEqual(self.build_mock.call_count,1)
        b.rollback(self.root,self.state);self.unchanged()
    def test_missing_spinner_refuses_before_build(self):
        self.desc.unlink();self.assertFalse(b.status(self.root,K)['ready'])
        with self.assertRaises(RuntimeError):b.activate(self.root,K)
        self.build_mock.assert_not_called();self.unchanged()
    def test_missing_password_asset_refuses(self):
        (self.root/b.THEME/'lock.png').unlink()
        with self.assertRaises(RuntimeError):b.activate(self.root,K)
        self.unchanged()
    def test_no_fallback_refuses(self):
        self.fallback.unlink()
        with self.assertRaisesRegex(RuntimeError,'fallback'):b.activate(self.root,K)
        self.assertEqual(self.image.read_bytes(),self.old_image);self.assertEqual(self.conf.read_bytes(),OLD);self.assertFalse(self.state.exists())
    def test_nosplash_refuses(self):
        self.put('proc/cmdline',b'quiet noplymouth splash')
        with self.assertRaisesRegex(RuntimeError,'graphical Plymouth'):b.activate(self.root,K)
        self.unchanged()
    def test_booting_older_kernel_refuses(self):
        with self.assertRaisesRegex(RuntimeError,'first supported'):b.activate(self.root,F)
        self.unchanged()
    def test_external_hook_refuses(self):
        p=self.put('etc/initramfs/post-update.d/zz-uki',b'#!/bin/sh\n');p.chmod(0o755)
        with self.assertRaisesRegex(RuntimeError,'post-update hook'):b.activate(self.root,K)
        self.unchanged()
    def test_build_failure_does_not_touch_system(self):
        self.build_mock.side_effect=RuntimeError('namespace unavailable')
        with self.assertRaisesRegex(RuntimeError,'namespace'):b.activate(self.root,K)
        self.unchanged();self.assertFalse(list((self.root/'boot').glob('.pars-plymouth-stage-*')))
    def test_lost_cryptsetup_blocks_candidate(self):
        self.new_members=(self.members(K)-{'usr/sbin/cryptsetup'})|{x.relative_to(self.root).as_posix() for x in [self.desc,self.plugin,*self.assets]}
        with self.assertRaisesRegex(RuntimeError,'cryptsetup'):b.activate(self.root,K)
        self.unchanged()
    def test_wrong_config_inside_candidate_refuses(self):
        self.bad_extracted_config=True
        with self.assertRaisesRegex(RuntimeError,'does not select spinner'):b.activate(self.root,K)
        self.unchanged()
    def test_candidate_without_animation_frames_refuses(self):
        self.new_members=self.members(K)|{self.desc.relative_to(self.root).as_posix(),self.plugin.relative_to(self.root).as_posix()}
        with self.assertRaisesRegex(RuntimeError,'animation frames'):b.activate(self.root,K)
        self.unchanged()
    def test_candidate_without_graphical_renderer_refuses(self):
        self.new_members=(self.members(K)-{'usr/lib/x86_64-linux-gnu/plymouth/renderers/drm.so'})|{x.relative_to(self.root).as_posix() for x in [self.desc,self.plugin,*self.assets]}
        with self.assertRaises(RuntimeError):b.activate(self.root,K)
        self.unchanged()
    def test_read_only_diagnose_distinguishes_missing_spinner(self):
        report=b.diagnose(self.root,K)
        self.assertEqual(report['activation_preflight'],'passed')
        self.assertFalse(report['initramfs']['spinner_descriptor'])
        self.assertEqual(report['managed_activation'],'not found')
        self.assertEqual(report['visual_confirmation'],'not measured')
        self.build_mock.assert_not_called();self.unchanged()
    def test_diagnose_cli_never_requests_write_confirmation(self):
        with patch('pars_motion.__main__.confirm',side_effect=AssertionError),patch.object(b,'operation',return_value=0) as op:
            self.assertEqual(main(['boot-splash','diagnose']),0);op.assert_called_once_with('diagnose')
    def test_partial_commit_rolls_back(self):
        real_replace=b.os.replace
        def fail_once(src,dst):
            if Path(src).name=='initrd.next':raise OSError('simulated power failure before rename')
            return real_replace(src,dst)
        with patch.object(b.os,'replace',side_effect=fail_once),self.assertRaisesRegex(OSError,'simulated'):b.activate(self.root,K)
        self.unchanged()
    def test_interrupted_config_only_commit_can_be_restored(self):
        b.activate(self.root,K)
        self.image.write_bytes(self.old_image)
        b.rollback(self.root,self.state);self.unchanged()
    def test_stale_initrd_is_never_overwritten(self):
        b.activate(self.root,K);self.image.write_bytes(b'external kernel update')
        with self.assertRaisesRegex(RuntimeError,'changed externally'):b.rollback(self.root,self.state)
        self.assertEqual(self.image.read_bytes(),b'external kernel update');self.assertTrue(self.state.exists())
    def test_backup_corruption_blocks_restore(self):
        b.activate(self.root,K);(self.state/'initrd.before').write_bytes(b'corrupt')
        with self.assertRaisesRegex(RuntimeError,'checksum mismatch'):b.rollback(self.root,self.state)
        self.assertEqual(self.image.read_bytes(),b'new checked initramfs');self.assertTrue(self.state.exists())
    def test_cancel_does_not_execute(self):
        with patch('pars_motion.__main__.confirm',return_value=False),patch.object(b,'operation') as op:self.assertEqual(main(['boot-splash','activate']),0);op.assert_not_called()
        self.unchanged()
    def test_invalid_kernel_path_refused(self):
        with self.assertRaises(RuntimeError):b.kernel_path(self.root,'../../etc/shadow')
    def test_cli_dispatch_and_explicit_confirmation(self):
        self.assertTrue(parser().parse_args(['boot-splash','restore','--yes']).yes)
        with patch.object(b,'operation',return_value=7) as op:self.assertEqual(main(['boot-splash','activate','--yes']),7);op.assert_called_once_with('activate')

if __name__=='__main__':unittest.main()
