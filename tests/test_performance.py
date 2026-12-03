"""Cache limits, invalidation and unchanged native preference semantics."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.performance import BoundedCache, file_version, cacheable_file_version, STAT_QUIET_NS
from pars_motion.wallpapers import WallpaperManager, sha_file
from test_wallpapers import PNG


class PerformanceTests(unittest.TestCase):
    def test_weight_and_entry_limits_lru(self):
        cache=BoundedCache(10,2)
        cache.put('a',1,4);cache.put('b',2,4)
        self.assertEqual(cache.get('a'),1)
        cache.put('c',3,4)
        self.assertIsNone(cache.get('b'));self.assertEqual(cache.get('a'),1)
        self.assertLessEqual(cache.weight,10);self.assertLessEqual(len(cache),2)
        cache.put('a',7,12);self.assertIsNone(cache.get('a'));self.assertEqual(cache.weight,4)
        cache.put('d',4);cache.put('e',5);self.assertEqual(len(cache),2)
        self.assertEqual(cache.weight,2)

    def test_file_version_tracks_replacement_and_rejects_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'image.png';p.write_bytes(PNG);first=file_version(p)
            p.write_bytes(PNG+b'changed');self.assertNotEqual(first,file_version(p))
            q=root/'other.png';q.write_bytes(PNG);q.replace(p)
            self.assertNotEqual(first,file_version(p))
            link=root/'link.png';link.symlink_to(p);self.assertIsNone(file_version(link))
            p.unlink();self.assertIsNone(file_version(p))

    def test_repeat_import_does_not_rehash_unchanged_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.png';source.write_bytes(PNG+b'a')
            m=WallpaperManager(data_dir=root/'data');added,dupes,errors=m.import_paths([source])
            self.assertEqual((len(added),dupes,errors),(1,0,[]))
            # Simulate the quiet window elapsing, without sleeping or relying
            # on this filesystem's clock resolution. Prime the stable cache.
            settled=max(file_version(added[0])[-2:])+STAT_QUIET_NS+1
            with patch('pars_motion.performance.time_ns', return_value=settled):
                self.assertEqual(m.import_paths([source]),([],1,[]))
                with patch('pars_motion.wallpapers.sha_file', wraps=sha_file) as hash_file:
                    self.assertEqual(m.import_paths([source]),([],1,[]))
                    self.assertEqual(hash_file.call_count,1)
                    self.assertEqual(hash_file.call_args.args[0],source)
            # An unambiguously different metadata version invalidates the cache.
            added[0].write_bytes(PNG+b'changed-size')
            with patch('pars_motion.wallpapers.sha_file', wraps=sha_file) as hash_file:
                new,dupes,errors=m.import_paths([source]);self.assertEqual((len(new),dupes,errors),(1,0,[]))
                self.assertEqual(hash_file.call_count,3)  # library, source, copied bytes
            self.assertEqual(new[0].read_bytes(),source.read_bytes())

    def test_same_tick_same_size_edit_is_not_a_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.png';source.write_bytes(PNG+b'a')
            m=WallpaperManager(data_dir=root/'data');added,dupes,errors=m.import_paths([source])
            self.assertEqual((len(added),dupes,errors),(1,0,[]))
            target=added[0];version=file_version(target)
            now=max(version[-2:])+1
            def coarse_stat(path):
                return version if Path(path)==target else file_version(path)
            with patch('pars_motion.wallpapers.file_version', side_effect=coarse_stat), patch('pars_motion.performance.time_ns', return_value=now):
                self.assertEqual(m.import_paths([source]),([],1,[]))
                # Identical simulated inode/size/mtime/ctime, different bytes.
                target.write_bytes(PNG+b'b')
                new,dupes,errors=m.import_paths([source])
                self.assertEqual((len(new),dupes,errors),(1,0,[]))
                self.assertEqual(target.read_bytes(),PNG+b'b')
                self.assertEqual(new[0].read_bytes(),PNG+b'a')

    def test_cache_quiet_window_uses_both_timestamps(self):
        now=10*STAT_QUIET_NS
        with patch('pars_motion.performance.time_ns', return_value=now):
            self.assertFalse(cacheable_file_version(None))
            self.assertFalse(cacheable_file_version(('p',1,2,3,0,now)))
            self.assertFalse(cacheable_file_version(('p',1,2,3,now,0)))
            self.assertFalse(cacheable_file_version(('p',1,2,3,0,now-STAT_QUIET_NS)))
            self.assertTrue(cacheable_file_version(('p',1,2,3,0,now-STAT_QUIET_NS-1)))

    def test_same_tick_source_edit_during_copy_is_not_published(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.png';source.write_bytes(PNG+b'a')
            m=WallpaperManager(data_dir=root/'data');real=shutil.copyfile
            version=file_version(source)
            def coarse_stat(path):
                return version if Path(path)==source else file_version(path)
            def change_and_copy(src,dest):
                source.write_bytes(PNG+b'b');real(src,dest)
            with patch('pars_motion.wallpapers.file_version', side_effect=coarse_stat), patch('pars_motion.wallpapers.shutil.copyfile', side_effect=change_and_copy):
                added,dupes,errors=m.import_paths([source])
            self.assertEqual((added,dupes),([],0));self.assertEqual(len(errors),1)
            self.assertEqual(list(m.library.iterdir()),[])

    def test_source_changed_mid_copy_is_not_published(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.png';source.write_bytes(PNG+b'a')
            m=WallpaperManager(data_dir=root/'data');real=shutil.copyfile
            def copy_and_change(src,dest):
                real(src,dest);source.write_bytes(PNG+b'changed')
            with patch('pars_motion.wallpapers.shutil.copyfile', side_effect=copy_and_change):
                added,dupes,errors=m.import_paths([source])
            self.assertEqual((added,dupes),([],0));self.assertEqual(len(errors),1)
            self.assertEqual(list(m.library.iterdir()),[])
