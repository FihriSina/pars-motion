"""User-local, content-addressed panel artwork. No system files or live input changes."""
from pathlib import Path
from hashlib import sha256
from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree as ET
import re
import os
from .engine import atomic
from .icon_colors import IconColors, appearance_lock

KEYS = ('folder','terminal','settings','launcher','wifi','sound','bluetooth','clipboard','control')
LIMIT = 16 * 1024 * 1024
SIDE = 512
DIGEST = re.compile(r'[a-f0-9]{64}\.png\Z')


def check_svg(data):
    # SVG is converted to static pixels before publication. Deny remote or
    # local file references, entities and executable/interactive content.
    try: text=data.decode('utf-8-sig')
    except UnicodeError as exc: raise ValueError('SVG must be UTF-8.') from exc
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)', text, re.I):
        raise ValueError('SVG entities and DTDs are not supported.')
    try: root = ET.fromstring(text)
    except ET.ParseError as exc: raise ValueError('Invalid SVG.') from exc
    if root.tag.rsplit('}',1)[-1] != 'svg': raise ValueError('Expected SVG document.')
    for i, node in enumerate(root.iter()):
        tag=node.tag.rsplit('}',1)[-1].lower()
        if i>12000 or tag in ('script','foreignobject','image','feimage','animate','animatemotion','animatetransform','set'):
            raise ValueError('SVG must contain static, self-contained artwork.')
        for name,value in node.attrib.items():
            name=name.rsplit('}',1)[-1].lower()
            if name.startswith('on') or name=='base' or (name=='href' and not re.fullmatch(r'#[\w.:-]+',value)):
                raise ValueError('External or interactive SVG content is not supported.')
            check_css(value)
        if tag=='style': check_css(node.text or '')


def check_css(text):
    if '@import' in text.lower() or '\\' in text or any(not re.fullmatch(r"\s*['\"]?#[\w.:-]+['\"]?\s*",v) for v in re.findall(r'url\s*\(([^)]*)\)',text,re.I)):
        raise ValueError('External SVG references are not supported.')


def normalize_file(path):
    """Decode only an explicitly chosen local image, then encode a bounded PNG."""
    from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
    from PyQt6.QtGui import QImageReader, QImage
    p=Path(path)
    if not p.is_file(): raise ValueError('Select a regular image file.')
    with p.open('rb') as f: data=f.read(LIMIT+1)
    if len(data)>LIMIT: raise ValueError('Image must be at most 16 MiB.')
    # Detect SVG content independently of the extension; do not let the SVG
    # decoder inspect an unvalidated XML document.
    sniff=data.lstrip(b'\xef\xbb\xbf\xff\xfe\x00 \t\r\n')
    svg=p.suffix.lower()=='.svg' or sniff.startswith(b'<')
    if svg: check_svg(data)
    if svg: fmt=b'svg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'): fmt=b'png'
    elif data.startswith(b'\xff\xd8\xff'): fmt=b'jpeg'
    elif data.startswith((b'GIF87a',b'GIF89a')): fmt=b'gif'
    elif data.startswith(b'BM'): fmt=b'bmp'
    elif data.startswith(b'\x00\x00\x01\x00'): fmt=b'ico'
    elif data.startswith(b'RIFF') and data[8:12]==b'WEBP': fmt=b'webp'
    else: raise ValueError('Unsupported image format. Choose PNG, JPEG, WebP, BMP, ICO, GIF or SVG.')
    src=QBuffer();src.setData(QByteArray(data));src.open(QIODevice.OpenModeFlag.ReadOnly)
    reader=QImageReader(src,fmt);reader.setAutoDetectImageFormat(False)
    if not reader.canRead(): raise ValueError('Image could not be decoded: '+reader.errorString())
    size=reader.size()
    if not size.isValid() or min(size.width(),size.height())<1 or max(size.width(),size.height())>8192 or size.width()*size.height()>16_777_216:
        raise ValueError('Invalid or excessively large image dimensions.')
    # Keep aspect, transparency and source colors. Only the first frame is used.
    if max(size.width(),size.height())>SIDE or svg:
        reader.setScaledSize(size.scaled(QSize(SIDE,SIDE),Qt.AspectRatioMode.KeepAspectRatio))
    reader.setAutoTransform(True)
    image=reader.read()
    if image.isNull(): raise ValueError('Image could not be decoded: '+reader.errorString())
    if max(image.width(),image.height())>SIDE:
        image=image.scaled(SIDE,SIDE,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
    image=image.convertToFormat(QImage.Format.Format_RGBA8888)
    dest=QBuffer();dest.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(dest,'PNG'): raise ValueError('PNG encoding failed.')
    return bytes(dest.data())


class IconArtwork:
    def __init__(self,config_dir):
        self.colors=IconColors(config_dir)
        self.root=Path(config_dir).absolute()/'pars-motion-artwork'

    def path_for(self,uri):
        try:
            url=urlsplit(uri)
            if url.scheme!='file' or url.netloc or url.query or url.fragment: return None
            path=Path(unquote(url.path))
            if path.parent!=self.root or not DIGEST.fullmatch(path.name): return None
            return path
        except (ValueError,TypeError): return None

    def decode(self,serialized):
        values={}
        for token in serialized.split(';'):
            key,sep,uri=token.partition(':')
            if sep and key.startswith('art-') and key[4:] in KEYS and self.path_for(uri) is not None:
                values.setdefault(key[4:],uri)
        return values

    def read(self): return self.decode(self.colors.serialized())

    def local(self,uri):
        path=self.path_for(uri)
        if path is None or self.root.is_symlink() or path.is_symlink() or not path.is_file(): return None
        return path

    def save_one(self,key,png,expected):
        if key not in KEYS: raise ValueError('Unknown artwork slot.')
        with appearance_lock(self.colors.path):
            before=self.colors.serialized(); existing=self.decode(before)
            if existing!=expected: raise ValueError('Artwork changed outside this window. Reload before saving.')
            if png is None: existing.pop(key,None)
            else:
                # Only normalized PNGs from the import dialog should reach here.
                if not isinstance(png,bytes) or len(png)>4*1024*1024 or len(png)<33 or png[:8]!=b'\x89PNG\r\n\x1a\n' or png[12:16]!=b'IHDR':
                    raise ValueError('Expected a normalized PNG.')
                w=int.from_bytes(png[16:20],'big');h=int.from_bytes(png[20:24],'big')
                if not (1<=w<=SIDE and 1<=h<=SIDE): raise ValueError('Invalid normalized dimensions.')
                if self.root.is_symlink(): raise ValueError('Refusing symlinked artwork directory.')
                self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
                path=self.root/(sha256(png).hexdigest()+'.png')
                if path.is_symlink() or (path.exists() and not path.is_file()): raise ValueError('Unsafe artwork path.')
                if path.exists():
                    if path.stat().st_size!=len(png) or path.read_bytes()!=png: raise ValueError('Artwork checksum mismatch.')
                else: atomic(path,png)
                existing[key]=path.as_uri()
            # Preserve existing per-icon colors and unknown future tokens.
            tokens=[t for t in before.split(';') if t and t.partition(':')[0] not in {'art-'+k for k in KEYS}]
            tokens += ['art-'+k+':'+existing[k] for k in KEYS if k in existing]
            self.colors.write_serialized(';'.join(tokens))
            if self.read()!=existing: raise ValueError('Artwork configuration verification failed.')
            return existing
