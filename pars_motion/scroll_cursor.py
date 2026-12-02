"""Export a Firefox-only scroll-direction cursor add-on from the active Xcursor theme."""
from __future__ import annotations
import ctypes as C
import json
import os
from pathlib import Path
import subprocess

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QImage, QPainter, QPen


class ScrollCursorError(RuntimeError):
    pass


class _XcursorImage(C.Structure):
    _fields_ = [
        (name, C.c_uint32) for name in (
            "version", "size", "width", "height", "xhot", "yhot", "delay"
        )
    ] + [("pixels", C.POINTER(C.c_uint32))]


def _config(file, group, key, default):
    try:
        result = subprocess.run(
            ["kreadconfig6", "--file", file, "--group", group,
             "--key", key, "--default", default],
            text=True, capture_output=True, timeout=5, check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else default
    except (OSError, subprocess.TimeoutExpired):
        return default


def _cursor_file(theme):
    roots = [
        Path(os.environ.get("XDG_DATA_HOME", Path.home()/".local/share")) / "icons",
        Path.home()/".icons", Path("/usr/local/share/icons"), Path("/usr/share/icons"),
    ]
    names = ("left_ptr", "default", "arrow")
    for root in roots:
        for name in names:
            candidate = root / theme / "cursors" / name
            if candidate.is_file():
                return candidate
    raise ScrollCursorError(
        f"Could not find the active cursor '{theme}'. Install/select Material Cursors first."
    )


def _load_xcursor(path, size):
    try:
        lib = C.CDLL("libXcursor.so.1")
    except OSError as exc:
        raise ScrollCursorError("libXcursor is required to read the active cursor theme.") from exc
    lib.XcursorFilenameLoadImage.argtypes = [C.c_char_p, C.c_int]
    lib.XcursorFilenameLoadImage.restype = C.POINTER(_XcursorImage)
    lib.XcursorImageDestroy.argtypes = [C.POINTER(_XcursorImage)]
    ptr = lib.XcursorFilenameLoadImage(os.fsencode(path), int(size))
    if not ptr:
        raise ScrollCursorError(f"Could not decode cursor: {path}")
    try:
        item = ptr.contents
        width, height = int(item.width), int(item.height)
        if width <= 0 or height <= 0 or width > 128 or height > 128:
            raise ScrollCursorError("Cursor dimensions are outside the supported range (1–128 px).")
        raw = C.string_at(item.pixels, width * height * 4)
        image = QImage(raw, width, height, width*4, QImage.Format.Format_ARGB32_Premultiplied).copy()
        return image, int(item.xhot), int(item.yhot)
    finally:
        lib.XcursorImageDestroy(ptr)


def export_firefox_extension(destination, accent="#00BFAE"):
    destination = Path(destination)
    theme = _config("kcminputrc", "Mouse", "cursorTheme", "Breeze")
    size = int(_config("kcminputrc", "Mouse", "cursorSize", "24") or 24)
    source = _cursor_file(theme)
    base, hot_x, hot_y = _load_xcursor(source, size)
    destination.mkdir(parents=True, exist_ok=True)
    badge = max(10, min(24, round(base.height() * .42)))
    if base.width() + badge + 2 > 128:
        raise ScrollCursorError("Cursor is too wide to add the scroll direction badge safely.")
    accent_color = QColor(accent)
    for direction in ("up", "down"):
        image = QImage(base.width()+badge+2, base.height(), QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawImage(0, 0, base)
        x = base.width()+1
        y = max(0, min(base.height()-badge, int((base.height()-badge)*.65)))
        painter.setPen(QPen(accent_color, 1.0))
        painter.setBrush(QColor("#263D43"))
        painter.drawEllipse(QRectF(x, y, badge, badge))
        cx, cy = x+badge/2, y+badge/2
        pen = QPen(accent_color.lighter(135), max(1.2, badge*.075))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        d = badge*.22
        if direction == "up":
            points = [(cx,cy+d),(cx,cy-d),(cx-d,cy),(cx,cy-d),(cx+d,cy)]
        else:
            points = [(cx,cy-d),(cx,cy+d),(cx-d,cy),(cx,cy+d),(cx+d,cy)]
        painter.drawLine(int(points[0][0]),int(points[0][1]),int(points[1][0]),int(points[1][1]))
        painter.drawLine(int(points[2][0]),int(points[2][1]),int(points[3][0]),int(points[3][1]))
        painter.drawLine(int(points[3][0]),int(points[3][1]),int(points[4][0]),int(points[4][1]))
        painter.end()
        if not image.save(str(destination/(direction+".png"))):
            raise ScrollCursorError("Could not save the generated cursor image.")

    (destination/"scroll.css").write_text(
        f'''html[data-pars-wheel="up"], html[data-pars-wheel="up"] * {{ cursor: url("up.png") {hot_x} {hot_y}, auto !important; }}\n'''
        f'''html[data-pars-wheel="down"], html[data-pars-wheel="down"] * {{ cursor: url("down.png") {hot_x} {hot_y}, auto !important; }}\n''',
        encoding="utf-8",
    )
    (destination/"scroll.js").write_text(r'''let resetTimer;
function resetCursor(){clearTimeout(resetTimer);document.documentElement.removeAttribute("data-pars-wheel");}
document.addEventListener("wheel",event=>{
 if(event.ctrlKey||event.altKey||event.metaKey||event.shiftKey||event.buttons||!event.deltaY||Math.abs(event.deltaX)>Math.abs(event.deltaY)){resetCursor();return;}
 document.documentElement.setAttribute("data-pars-wheel",event.deltaY<0?"up":"down");
 clearTimeout(resetTimer);resetTimer=setTimeout(resetCursor,250);
},{passive:true,capture:true});
window.addEventListener("blur",resetCursor);window.addEventListener("pagehide",resetCursor);window.addEventListener("pointerdown",resetCursor);
''', encoding="utf-8")
    manifest = {
        "manifest_version": 2,
        "name": "Pars Motion — Material Scroll Cursor",
        "version": "0.1",
        "description": "Shows a small direction badge while scrolling. Uses the active Xcursor theme.",
        "content_scripts": [{
            "matches": ["http://*/*", "https://*/*"],
            "js": ["scroll.js"], "css": ["scroll.css"],
            "all_frames": True, "run_at": "document_idle",
        }],
        "web_accessible_resources": ["up.png", "down.png"],
    }
    (destination/"manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (destination/"README.txt").write_text(
        "Pars Motion scroll cursor (Firefox temporary add-on)\n\n"
        "1. Open about:debugging#/runtime/this-firefox\n"
        "2. Choose Load Temporary Add-on\n"
        "3. Select manifest.json in this folder\n\n"
        "This affects web pages in Firefox only. It does not hook system-wide Wayland scroll events.\n"
        f"Base cursor theme: {theme}\n",
        encoding="utf-8",
    )
    return destination
