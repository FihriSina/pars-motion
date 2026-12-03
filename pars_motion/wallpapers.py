"""User-owned wallpaper library and KDE Plasma's native wallpaper/slideshow.

Never write plasmashell's config file directly, patch QML, or start a timer
service. Selection folders contain only links; imported originals survive upgrades.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata
from urllib.parse import urlparse, unquote
from .performance import BoundedCache, file_version, cacheable_file_version

IMAGE = 'org.kde.image'
SLIDESHOW = 'org.kde.slideshow'
EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.bmp'}
PRESETS = (30, 60, 120, 300, 600, 900, 1800, 3600, 86400)
MIN_INTERVAL, MAX_INTERVAL = 5, 86400
# QtQuick.Image FillMode values (Plasma 6.3.6), KDE SortingMode values.
FILL_MODES = (2, 1, 0, 6)  # crop, fit, stretch, pad/center
SORT_MODES = (0, 1, 2)  # random, name ascending, name descending

class WallpaperError(RuntimeError):
    pass

@dataclass(frozen=True)
class Wallpaper:
    path: Path
    name: str

@dataclass(frozen=True)
class Settings:
    mode: str = 'single'
    single: str = ''
    selected: tuple[str, ...] = ()
    interval: int = 60
    order: int = 0
    fill: int = 2
    screen: int = -1  # all attached screens of the current activity


def _catalog():
    try:
        entries = json.loads(Path(__file__).with_name('wallpaper_names.json').read_text(encoding='utf-8'))
        return {e['source'].casefold(): e['name'] for e in entries}, {e['sha256']: e['name'] for e in entries}
    except (OSError, ValueError, TypeError, KeyError):
        return {}, {}

SOURCE_NAMES, HASH_NAMES = _catalog()


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def image_file(path: Path) -> bool:
    """Cheap type/header check; the Qt page also probes image readability."""
    if path.suffix.lower() not in EXTENSIONS or path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open('rb') as stream:
            header = stream.read(16)
    except OSError:
        return False
    ext = path.suffix.lower()
    return ((ext == '.png' and header.startswith(b'\x89PNG\r\n\x1a\n')) or
            (ext in {'.jpg', '.jpeg'} and header.startswith(b'\xff\xd8\xff')) or
            (ext == '.webp' and header[:4] == b'RIFF' and header[8:12] == b'WEBP') or
            (ext == '.bmp' and header.startswith(b'BM')))


def walk_images(root):
    root = Path(root)
    if root.is_file():
        if image_file(root):
            yield root
        return
    if not root.is_dir() or root.is_symlink():
        return
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not (Path(folder)/d).is_symlink())
        for file in sorted(files):
            if not file.startswith('.'):
                path = Path(folder)/file
                if image_file(path):
                    yield path


def friendly_name(path: Path, fallback: str) -> str:
    known = SOURCE_NAMES.get(path.name.casefold())
    if known:
        return known
    text = unicodedata.normalize('NFC', path.stem)
    folded = text.casefold()
    if (len(text) > 58 or re.search(r'chat[\s_-]*gpt|openai|dall[\s_-]*e|imagegen|screenshot|generated|^a[_ ](?:wide|high|cinematic|clean|sleek|crisp|single|modern)|^img[_ -]?\d|^\d{4}[-_]', folded)):
        return fallback
    text = re.sub(r'[_-]+', ' ', text)
    text = ''.join(c for c in text if c.isalnum() or c in ' .()')
    text = re.sub(r'\s+', ' ', text).strip(' .')
    return text[:58] if text and not text.isdecimal() else fallback


def local_path(value):
    if not isinstance(value, str) or not value:
        return ''
    if value.startswith('file:'):
        parsed = urlparse(value)
        if parsed.netloc not in ('', 'localhost'):
            return ''
        return unquote(parsed.path)
    return value if value.startswith('/') else ''


def _paths(value):
    if isinstance(value, list):
        return [x for x in value if isinstance(x, str) and x]
    if isinstance(value, str) and value:
        return [value]  # native managed playlists always contain exactly one directory
    return []


def _js(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'))


def _dbus(script):
    """Bounded calls with argument separation; never use a shell."""
    # busctl returns typed JSON with --json=short, avoiding qdbus's text escaping.
    cmd = shutil.which('busctl')
    if cmd:
        args = [cmd, '--user', '--timeout=5s', '--json=short', 'call', 'org.kde.plasmashell',
                '/PlasmaShell', 'org.kde.PlasmaShell', 'evaluateScript', 's', script]
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=7, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise WallpaperError(str(e)) from e
        if result.returncode:
            raise WallpaperError((result.stderr or result.stdout).strip() or 'Plasma D-Bus call failed')
        try:
            data = json.loads(result.stdout)['data']
            if isinstance(data, list) and len(data) == 1 and isinstance(data[0], str):
                return data[0]
        except (KeyError, TypeError, ValueError):
            pass
        raise WallpaperError('Unexpected Plasma D-Bus response')
    qdbus = shutil.which('qdbus6') or shutil.which('qdbus-qt6') or shutil.which('qdbus')
    if not qdbus and Path('/usr/lib/qt6/bin/qdbus').is_file():
        qdbus = '/usr/lib/qt6/bin/qdbus'
    if not qdbus:
        raise WallpaperError('Plasma D-Bus client unavailable (busctl or qdbus6)')
    try:
        result = subprocess.run([qdbus, 'org.kde.plasmashell', '/PlasmaShell',
                                 'org.kde.PlasmaShell.evaluateScript', script],
                                capture_output=True, text=True, timeout=7, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise WallpaperError(str(e)) from e
    if result.returncode:
        raise WallpaperError((result.stderr or result.stdout).strip() or 'Plasma D-Bus call failed')
    return result.stdout.strip()


STATUS_SCRIPT = '''(function() {
    var result = [];
    var activity = currentActivity();
    var list = desktopsForActivity(activity);
    for (var i = 0; i < list.length; i++) {
        var d = list[i];
        if (d.screen < 0 || d.screen >= screenCount) continue;
        var plugin = d.wallpaperPlugin;
        d.currentConfigGroup = ['Wallpaper', plugin, 'General'];
        var image = d.readConfig('Image', ''), fill = d.readConfig('FillMode', 2);
        // Read saved slideshow choices even in single-image mode, without changing the active plugin.
        d.currentConfigGroup = ['Wallpaper', 'org.kde.slideshow', 'General'];
        result.push({id:d.id, screen:d.screen, plugin:plugin, image:image, fill:fill,
            paths:d.readConfig('SlidePaths', []), unchecked:d.readConfig('UncheckedSlides', []),
            interval:d.readConfig('SlideInterval', plugin === 'org.kde.slideshow' ? 900 : 60),
            order:d.readConfig('SlideshowMode', 0)});
    }
    print(JSON.stringify({activity:activity, screens:result}));
})();'''


def apply_script(activity: str, screens: list[int], plugin: str, config: dict) -> str:
    # User paths are JSON string literals, not executable JavaScript.
    return '''(function() {
    var activity = %s, ids = %s, plugin = %s, config = %s;
    if (currentActivity() !== activity) throw Error('Activity changed; refresh first');
    var list = desktopsForActivity(activity), targets = [];
    for (var i = 0; i < list.length; i++) {
        var d = list[i];
        if (ids.indexOf(d.screen) !== -1 && d.screen >= 0 && d.screen < screenCount) targets.push(d);
    }
    if (targets.length !== ids.length) throw Error('Screen configuration changed; refresh first');
    for (var j = 0; j < targets.length; j++) {
        var d = targets[j];
        d.wallpaperPlugin = plugin;
        d.currentConfigGroup = ['Wallpaper', plugin, 'General'];
        Object.keys(config).forEach(function(key) { d.writeConfig(key, config[key]); });
        d.reloadConfig();
    }
    print('PARS_WALLPAPER_OK:' + targets.length);
})();''' % (_js(activity), _js(screens), _js(plugin), _js(config))


class WallpaperManager:
    def __init__(self, home=None, data_dir=None, runner=None):
        home = Path(home or Path.home())
        self.data = Path(data_dir) if data_dir is not None else Path(os.environ.get('XDG_DATA_HOME', str(home/'.local/share')))/'pars-motion'
        self.library = self.data/'wallpapers'
        self.playlists = self.data/'wallpaper-slideshows'
        self.runner = runner or _dbus
        self._live = runner is None
        self._digest_cache = BoundedCache(4096,4096)

    def ensure_library(self):
        if self.library.is_symlink():
            raise WallpaperError('Wallpaper library must be a real directory')
        self.library.mkdir(parents=True, exist_ok=True)
        return self.library

    def scan(self):
        self.ensure_library()
        items = []
        for index, path in enumerate(walk_images(self.library), 1):
            fallback = f'Duvar Kağıdı {index:03d}'
            items.append(Wallpaper(path.absolute(), friendly_name(path, fallback)))
        return sorted(items, key=lambda item: (item.name.casefold(), str(item.path)))

    def library_digest(self, path):
        version=file_version(path)
        if version is None:raise OSError('Wallpaper is no longer a regular file: '+str(path))
        stable = cacheable_file_version(version)
        if stable:
            cached = self._digest_cache.get(version)
            if cached is not None:
                return cached
        digest = sha_file(path)
        if file_version(path) != version:
            raise OSError('Wallpaper changed during import: '+str(path))
        # Never promote a racy observation simply because hashing took time.
        if stable:
            self._digest_cache.put(version, digest)
        return digest

    def import_paths(self, sources):
        """Copy each unique file once, never overwrite or rename user originals."""
        self.ensure_library()
        known = {}
        for p in walk_images(self.library):
            try:
                known[self.library_digest(p)] = p
            except OSError:
                continue
        added, duplicates, errors = [], 0, []
        for source in sources:
            for path in walk_images(source):
                tmp = None
                try:
                    source_version=file_version(path)
                    if source_version is None:raise OSError('Wallpaper is no longer a regular file: '+str(path))
                    digest = sha_file(path)
                    if file_version(path)!=source_version:raise OSError('Wallpaper changed during import: '+str(path))
                    if digest in known:
                        duplicates += 1
                        continue
                    name = HASH_NAMES.get(digest) or friendly_name(path, f'Duvar Kağıdı {len(known)+1:03d}')
                    ext = '.jpg' if path.suffix.lower() == '.jpeg' else path.suffix.lower()
                    dest = self.library/(name + ext)
                    n = 2
                    while dest.exists() or dest.is_symlink():
                        dest = self.library/(f'{name} {n:02d}' + ext)
                        n += 1
                    with tempfile.NamedTemporaryFile(dir=self.library, prefix='.import-', delete=False) as f:
                        tmp = Path(f.name)
                    shutil.copyfile(path, tmp)
                    if file_version(path)!=source_version or sha_file(tmp)!=digest:
                        raise OSError('Wallpaper changed during copy: '+str(path))
                    # No overwrite even if another instance imported at the same time.
                    os.link(tmp, dest)
                    tmp.unlink();tmp=None
                    # The new file has a fresh timestamp: let a later scan
                    # hash and cache it once its metadata is stable.
                    known[digest] = dest
                    added.append(dest)
                except OSError as e:
                    errors.append(str(e))
                finally:
                    if tmp is not None:
                        tmp.unlink(missing_ok=True)
        return added, duplicates, errors

    def status(self):
        try:
            result = json.loads(self.runner(STATUS_SCRIPT))
            screens = result['screens']
            if not isinstance(result['activity'], str) or not isinstance(screens, list) or not screens:
                raise ValueError('No connected Plasma desktop')
            if any(not isinstance(s, dict) or type(s.get('screen')) is not int or not isinstance(s.get('plugin'), str) for s in screens):
                raise ValueError('Invalid desktop information')
            if len({s['screen'] for s in screens}) != len(screens):
                raise ValueError('Duplicate Plasma screen information')
            return {'activity': result['activity'], 'screens': sorted(screens, key=lambda x:x['screen'])}
        except (ValueError, KeyError, TypeError) as e:
            raise WallpaperError('Could not read live Plasma wallpaper configuration: '+str(e)) from e

    def _playlist_files(self, path):
        try:
            folder = Path(path)
            if folder.parent.resolve() != self.playlists.resolve() or folder.is_symlink() or not folder.is_dir():
                return ()
            files = {str(p.resolve()) for p in folder.iterdir() if p.is_symlink() and p.resolve().is_relative_to(self.library.resolve()) and image_file(p.resolve())}
            return tuple(sorted(files))
        except (OSError, RuntimeError, ValueError):
            return ()

    def settings_from_status(self, status, screen=-1):
        rows = [r for r in status['screens'] if screen == -1 or r['screen'] == screen]
        if not rows:
            return Settings(screen=screen)
        row = rows[0]
        mode = 'slideshow' if row['plugin'] == SLIDESHOW else 'single'
        image = local_path(row.get('image'))
        images = {str(w.path.resolve()):str(w.path) for w in self.scan()}
        single = images.get(str(Path(image).resolve()), '') if image else ''
        paths = _paths(row.get('paths'))
        selected = self._playlist_files(paths[0]) if len(paths) == 1 else ()
        selected = tuple(sorted(images[p] for p in selected if p in images))
        # Mixed displays are not represented as if they shared a selection.
        if any(r['plugin'] != row['plugin'] or
               (mode == 'single' and local_path(r.get('image')) != image) or
               (mode == 'slideshow' and (_paths(r.get('paths')) != paths or r.get('interval') != row.get('interval') or r.get('order') != row.get('order'))) or
               r.get('fill') != row.get('fill') for r in rows[1:]):
            single, selected = '', ()
        interval = row.get('interval')
        if type(interval) is not int or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
            interval = 60
        order = row.get('order') if row.get('order') in SORT_MODES else 0
        fill = row.get('fill') if row.get('fill') in FILL_MODES else 2
        return Settings(mode, single, selected, interval, order, fill, screen)

    def _validate(self, values):
        if values.mode not in ('single', 'slideshow') or type(values.interval) is not int or not MIN_INTERVAL <= values.interval <= MAX_INTERVAL:
            raise WallpaperError('Invalid wallpaper mode or duration')
        if values.order not in SORT_MODES or values.fill not in FILL_MODES or type(values.screen) is not int or values.screen < -1:
            raise WallpaperError('Invalid wallpaper options')
        paths = [values.single] if values.mode == 'single' else list(dict.fromkeys(values.selected))
        if len(paths) < (1 if values.mode == 'single' else 2):
            raise WallpaperError('Choose a wallpaper or at least two slideshow images')
        library = {str(item.path): item.path for item in self.scan()}
        if any(p not in library for p in paths):
            raise WallpaperError('A selected image is missing or outside the wallpaper library')
        return [library[p].resolve() for p in paths]

    def playlist(self, paths):
        if self.playlists.is_symlink():
            raise WallpaperError('Unsafe slideshow directory')
        self.playlists.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(_js(sorted(str(p) for p in paths)).encode()).hexdigest()[:24]
        dest = self.playlists/digest
        # Use immutable sets so old activities and previous playlists keep working.
        if dest.exists() or dest.is_symlink():
            if set(self._playlist_files(dest)) != {str(p) for p in paths}:
                raise WallpaperError('Existing slideshow directory is incomplete; choose another set or restore its files')
            return dest
        with tempfile.TemporaryDirectory(dir=self.playlists, prefix='.stage-') as tmp:
            stage = Path(tmp)/'links'
            stage.mkdir()
            for i, path in enumerate(sorted(paths), 1):
                (stage/(f'{i:05d}-'+path.name)).symlink_to(path)
            try:
                stage.rename(dest)
            except OSError:
                if set(self._playlist_files(dest)) != {str(p) for p in paths}:
                    raise
        return dest

    def apply(self, values):
        paths = self._validate(values)
        state = self.status()
        screens = [row['screen'] for row in state['screens'] if values.screen == -1 or row['screen'] == values.screen]
        if not screens:
            raise WallpaperError('The selected screen is no longer connected')
        plugin = IMAGE if values.mode == 'single' else SLIDESHOW
        if self._live:
            roots = [self.data.parent, *map(Path, os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':'))]
            if not any((root/'plasma/wallpapers'/plugin/'metadata.json').is_file() or (root/'plasma/wallpapers'/plugin/'metadata.desktop').is_file() for root in roots):
                raise WallpaperError('Required Plasma wallpaper plugin is not installed: '+plugin)
        config = {'FillMode':values.fill}
        if plugin == IMAGE:
            config.update(Image=paths[0].as_uri(), PreviewImage='null')
        else:
            folder = self.playlist(paths)
            config.update(SlidePaths=[str(folder)], SlideInterval=values.interval, SlideshowMode=values.order,
                          SlideshowFoldersFirst=False, UncheckedSlides=[])
        response = self.runner(apply_script(state['activity'], screens, plugin, config))
        if response.strip() != f'PARS_WALLPAPER_OK:{len(screens)}':
            raise WallpaperError('Plasma did not confirm the wallpaper change')
        after = self.status()
        if after['activity'] != state['activity']:
            raise WallpaperError('Activity changed during apply; refresh to check the result')
        actual = {r['screen']:r for r in after['screens']}
        for screen in screens:
            row = actual.get(screen, {})
            if row.get('plugin') != plugin or row.get('fill') != values.fill:
                raise WallpaperError('Plasma wallpaper change was not verified; refresh to check the result')
            if plugin == IMAGE and local_path(row.get('image')) != str(paths[0]):
                raise WallpaperError('Plasma did not confirm the selected image')
            if plugin == SLIDESHOW and ([str(Path(p)) for p in _paths(row.get('paths'))] != config['SlidePaths'] or row.get('interval') != values.interval or row.get('order') != values.order or _paths(row.get('unchecked'))):
                raise WallpaperError('Plasma did not confirm the slideshow settings')
        return after
