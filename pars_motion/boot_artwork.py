"""Small standard-library PNG pipeline for the selectable Plymouth mascot.

The GUI converts user-selected images to RGBA PNG with Qt. This module then
removes a flat edge-connected background, derives a representative glow color,
and creates the fraction-linked Plymouth frames without Pillow or a daemon.
"""
from __future__ import annotations

from collections import deque
import colorsys
import hashlib
import json
import math
from pathlib import Path
import struct
import zlib

WIDTH = 392
HEIGHT = 296
MASCOT_SIZE = 208
FRAME_COUNT = 61
PIPELINE_VERSION = '4'
ASSET_DIR = Path(__file__).resolve().parent / "boot_progress_assets"
MASCOT_DIR = ASSET_DIR / "mascots"
MASCOTS = {
    "white-line": MASCOT_DIR / "white-line.png",
    "white-solid": MASCOT_DIR / "white-solid.png",
    "white-side": MASCOT_DIR / "white-side.png",
    "white-eyes": MASCOT_DIR / "white-eyes.png",
    "white-head-pure": MASCOT_DIR / "white-head-pure.png",
    "white-side-cheetah": MASCOT_DIR / "white-side-cheetah.png",
    "golden": MASCOT_DIR / "golden.png",
    "cream": MASCOT_DIR / "cream.png",
    "whale": MASCOT_DIR / "whale.png",
    "moon-white": MASCOT_DIR / "moon-white.png",
    "moon-realistic": MASCOT_DIR / "moon-realistic.png",
    "whale-classic": MASCOT_DIR / "whale-classic.png",
    "whale-moon-clouds": MASCOT_DIR / "whale-moon-clouds.png",
    "moon-crater-detail": MASCOT_DIR / "moon-crater-detail.png",
    "whale-origami-geometric": MASCOT_DIR / "whale-origami-geometric.png",
    "whale-origami-blue": MASCOT_DIR / "whale-origami-blue.png",
    "planet-orange": MASCOT_DIR / "planet-orange.png",
    "planet-golden-orange": MASCOT_DIR / "planet-golden-orange.png",
    "moon-pastel": MASCOT_DIR / "moon-pastel.png",
    "whale-origami-minimal": MASCOT_DIR / "whale-origami-minimal.png",
}


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def read_rgba_png(path: str | Path) -> tuple[int, int, bytes]:
    """Read non-interlaced 8-bit RGBA PNGs, including all PNG row filters."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Image must be a PNG file.")
    pos = 8
    width = height = None
    compressed = bytearray()
    ended = False
    while pos + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 12 + length
        if end > len(data):
            raise ValueError("Truncated PNG chunk.")
        payload = data[pos + 8:pos + 8 + length]
        expected_crc = struct.unpack_from(">I", data, pos + 8 + length)[0]
        if zlib.crc32(data[pos + 4:pos + 8 + length]) & 0xFFFFFFFF != expected_crc:
            raise ValueError("Invalid PNG checksum.")
        if kind == b"IHDR":
            if length != 13:
                raise ValueError("Invalid PNG header.")
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if depth != 8 or color != 6 or compression or filtering or interlace:
                raise ValueError("Image must be a non-interlaced 8-bit RGBA PNG.")
            if not width or not height or width * height > 4_194_304:
                raise ValueError("Image dimensions exceed the supported limit.")
        elif kind == b"IDAT":
            compressed.extend(payload)
        elif kind == b"IEND":
            ended = length == 0
            pos = end
            break
        pos = end
    if not ended or width is None or height is None or pos != len(data):
        raise ValueError("Incomplete PNG image.")
    try:
        raw = zlib.decompress(bytes(compressed))
    except zlib.error as exc:
        raise ValueError("Invalid PNG compressed image data.") from exc
    stride = width * 4
    if len(raw) != height * (stride + 1):
        raise ValueError("Unexpected PNG pixel data length.")
    pixels = bytearray(height * stride)
    offset = 0
    for y in range(height):
        filt = raw[offset]
        offset += 1
        row = bytearray(raw[offset:offset + stride])
        offset += stride
        previous = pixels[(y - 1) * stride:y * stride] if y else None
        if filt == 1:
            for i in range(stride):
                row[i] = (row[i] + (row[i - 4] if i >= 4 else 0)) & 255
        elif filt == 2:
            for i in range(stride):
                row[i] = (row[i] + (previous[i] if previous is not None else 0)) & 255
        elif filt == 3:
            for i in range(stride):
                left = row[i - 4] if i >= 4 else 0
                up = previous[i] if previous is not None else 0
                row[i] = (row[i] + ((left + up) // 2)) & 255
        elif filt == 4:
            for i in range(stride):
                left = row[i - 4] if i >= 4 else 0
                up = previous[i] if previous is not None else 0
                upper_left = previous[i - 4] if previous is not None and i >= 4 else 0
                row[i] = (row[i] + _paeth(left, up, upper_left)) & 255
        elif filt != 0:
            raise ValueError("Unsupported PNG row filter.")
        pixels[y * stride:(y + 1) * stride] = row
    return width, height, bytes(pixels)


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def write_rgba_png(width: int, height: int, pixels: bytes | bytearray, path: str | Path | None = None) -> bytes:
    if width <= 0 or height <= 0 or len(pixels) != width * height * 4:
        raise ValueError("Invalid RGBA image geometry.")
    stride = width * 4
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])
    payload = (b"\x89PNG\r\n\x1a\n"
               + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
               + _chunk(b"IDAT", zlib.compress(bytes(raw), 1))
               + _chunk(b"IEND", b""))
    if path is not None:
        Path(path).write_bytes(payload)
    return payload


def _resample_rgba(width: int, height: int, pixels: bytes, nw: int, nh: int) -> bytes:
    """Bilinear resampling in premultiplied-alpha space.

    Interpolating RGB independently from alpha creates dark or colored fringes
    around transparent artwork. Premultiplication keeps fully transparent source
    pixels from contaminating antialiased edges; output is converted back to
    straight RGBA for the existing PNG and compositing pipeline.
    """
    if nw <= 0 or nh <= 0 or len(pixels) != width * height * 4:
        raise ValueError("Invalid RGBA resampling geometry.")
    if nw == width and nh == height:
        return pixels
    out = bytearray(nw * nh * 4)
    for y in range(nh):
        sy = (y + 0.5) * height / nh - 0.5
        y0 = max(0, min(height - 1, int(math.floor(sy))))
        y1 = min(height - 1, y0 + 1)
        fy = max(0.0, min(1.0, sy - y0))
        for x in range(nw):
            sx = (x + 0.5) * width / nw - 0.5
            x0 = max(0, min(width - 1, int(math.floor(sx))))
            x1 = min(width - 1, x0 + 1)
            fx = max(0.0, min(1.0, sx - x0))
            dst = (y * nw + x) * 4
            indices = ((y0 * width + x0) * 4, (y0 * width + x1) * 4,
                       (y1 * width + x0) * 4, (y1 * width + x1) * 4)
            weights = ((1.0 - fx) * (1.0 - fy), fx * (1.0 - fy),
                       (1.0 - fx) * fy, fx * fy)
            alpha = sum(pixels[index + 3] * weight for index, weight in zip(indices, weights))
            if alpha <= 0.0:
                continue
            out[dst + 3] = max(0, min(255, round(alpha)))
            for channel in range(3):
                premultiplied = sum(pixels[index + channel] * pixels[index + 3] * weight
                                    for index, weight in zip(indices, weights))
                out[dst + channel] = max(0, min(255, round(premultiplied / alpha)))
    return bytes(out)


def _resize_rgba(width: int, height: int, pixels: bytes, max_side: int) -> tuple[int, int, bytes]:
    scale = min(1.0, max_side / max(width, height))
    if scale >= 1.0:
        return width, height, pixels
    nw, nh = max(1, round(width * scale)), max(1, round(height * scale))
    return nw, nh, _resample_rgba(width, height, pixels, nw, nh)


def _corner_background(width: int, height: int, pixels: bytes) -> tuple[int, int, int] | None:
    stride = width * 4
    samples = []
    for ox, oy in ((0, 0), (width - 5, 0), (0, height - 5), (width - 5, height - 5)):
        for y in range(max(0, oy), min(height, oy + 5)):
            for x in range(max(0, ox), min(width, ox + 5)):
                i = y * stride + x * 4
                if pixels[i + 3] >= 220:
                    samples.append((pixels[i], pixels[i + 1], pixels[i + 2]))
    if len(samples) < 24:
        return None
    samples.sort(key=lambda c: (c[0] + c[1] + c[2], c[0], c[1], c[2]))
    mid = samples[len(samples) // 2]
    distances = [math.sqrt(sum((v - mid[i]) ** 2 for i, v in enumerate(c))) for c in samples]
    if sum(d <= 55 for d in distances) / len(distances) < 0.78:
        return None
    return tuple(round(sum(c[i] for c, d in zip(samples, distances) if d <= 55) /
                       max(1, sum(d <= 55 for d in distances))) for i in range(3))


def _remove_edge_background(width: int, height: int, pixels: bytes) -> bytes:
    bg = _corner_background(width, height, pixels)
    if bg is None:
        return pixels
    stride = width * 4
    total = width * height
    out = bytearray(pixels)
    visited = bytearray(total)
    queue = deque()

    def near_background(index: int) -> bool:
        i = index * 4
        if out[i + 3] < 12:
            return False
        dr, dg, db = out[i] - bg[0], out[i + 1] - bg[1], out[i + 2] - bg[2]
        return dr * dr + dg * dg + db * db <= 90 * 90

    def seed(index: int) -> None:
        if not visited[index] and near_background(index):
            visited[index] = 1
            queue.append(index)

    for x in range(width):
        seed(x)
        seed((height - 1) * width + x)
    for y in range(height):
        seed(y * width)
        seed(y * width + width - 1)

    while queue:
        index = queue.popleft()
        i = index * 4
        dr, dg, db = out[i] - bg[0], out[i + 1] - bg[1], out[i + 2] - bg[2]
        distance = math.sqrt(dr * dr + dg * dg + db * db)
        if distance <= 28:
            out[i + 3] = 0
        else:
            fade = min(1.0, max(0.0, (distance - 28.0) / 62.0))
            out[i + 3] = round(out[i + 3] * fade)
        x, y = index % width, index // width
        if x and not visited[index - 1] and near_background(index - 1):
            visited[index - 1] = 1; queue.append(index - 1)
        if x + 1 < width and not visited[index + 1] and near_background(index + 1):
            visited[index + 1] = 1; queue.append(index + 1)
        if y and not visited[index - width] and near_background(index - width):
            visited[index - width] = 1; queue.append(index - width)
        if y + 1 < height and not visited[index + width] and near_background(index + width):
            visited[index + width] = 1; queue.append(index + width)
    return bytes(out)


def _crop_and_fit(width: int, height: int, pixels: bytes) -> bytes:
    stride = width * 4
    min_x, min_y, max_x, max_y = width, height, -1, -1
    for y in range(height):
        for x in range(width):
            if pixels[y * stride + x * 4 + 3] > 10:
                min_x, min_y = min(min_x, x), min(min_y, y)
                max_x, max_y = max(max_x, x), max(max_y, y)
    if max_x < min_x or max_y < min_y:
        raise ValueError("No visible subject found in the selected image.")
    pad_x = max(2, round((max_x - min_x + 1) * 0.035))
    pad_y = max(2, round((max_y - min_y + 1) * 0.035))
    min_x, min_y = max(0, min_x - pad_x), max(0, min_y - pad_y)
    max_x, max_y = min(width - 1, max_x + pad_x), min(height - 1, max_y + pad_y)
    cw, ch = max_x - min_x + 1, max_y - min_y + 1
    crop = bytearray(cw * ch * 4)
    for y in range(ch):
        src = ((min_y + y) * width + min_x) * 4
        dst = y * cw * 4
        crop[dst:dst + cw * 4] = pixels[src:src + cw * 4]
    fit = MASCOT_SIZE - 12
    scale = min(fit / cw, fit / ch)
    nw, nh = max(1, round(cw * scale)), max(1, round(ch * scale))
    resized = _resample_rgba(cw, ch, bytes(crop), nw, nh)
    canvas = bytearray(MASCOT_SIZE * MASCOT_SIZE * 4)
    ox, oy = (MASCOT_SIZE - nw) // 2, (MASCOT_SIZE - nh) // 2
    for y in range(nh):
        src = y * nw * 4
        dst = ((oy + y) * MASCOT_SIZE + ox) * 4
        canvas[dst:dst + nw * 4] = resized[src:src + nw * 4]
    return bytes(canvas)


def _dominant_color(pixels: bytes) -> tuple[int, int, int]:
    bins = [[0, 0, 0, 0] for _ in range(24)]
    dark_bins = [[0, 0, 0, 0] for _ in range(24)]
    bright = [0, 0, 0, 0]
    for i in range(0, len(pixels), 4):
        r, g, b, a = pixels[i:i + 4]
        if a < 70:
            continue
        maximum, minimum = max(r, g, b), min(r, g, b)
        value = maximum / 255.0
        saturation = (maximum - minimum) / maximum if maximum else 0.0
        if value > 0.20 and saturation > 0.105:
            if maximum == r:
                hue = ((g - b) / (maximum - minimum)) % 6
            elif maximum == g:
                hue = (b - r) / (maximum - minimum) + 2
            else:
                hue = (r - g) / (maximum - minimum) + 4
            slot = int((hue / 6.0) * 24) % 24
            weight = a * (0.35 + saturation)
            dark_bins[slot][0] += r * weight
            dark_bins[slot][1] += g * weight
            dark_bins[slot][2] += b * weight
            dark_bins[slot][3] += weight
            if value > 0.36:
                bins[slot][0] += r * weight
                bins[slot][1] += g * weight
                bins[slot][2] += b * weight
                bins[slot][3] += weight
        if value > 0.48:
            weight = a
            bright[0] += r * weight; bright[1] += g * weight
            bright[2] += b * weight; bright[3] += weight
    chosen = max(bins if any(item[3] for item in bins) else dark_bins, key=lambda item: item[3])
    if chosen[3] > 0:
        base = tuple(max(0, min(255, round(chosen[i] / chosen[3]))) for i in range(3))
        hue, saturation, value = colorsys.rgb_to_hsv(*(channel / 255.0 for channel in base))
        if saturation > 0.10 and value < 0.82:
            return tuple(round(channel * 255) for channel in colorsys.hsv_to_rgb(hue, saturation, 0.82))
        return base if saturation > 0.10 else (255, 255, 255)
    if bright[3] > 0:
        color = tuple(max(0, min(255, round(bright[i] / bright[3]))) for i in range(3))
        return color if max(color) - min(color) > 18 else (255, 255, 255)
    return (255, 255, 255)


def prepare_mascot(path: str | Path) -> tuple[bytes, tuple[int, int, int]]:
    width, height, pixels = read_rgba_png(path)
    width, height, pixels = _resize_rgba(width, height, pixels, 512)
    pixels = _remove_edge_background(width, height, pixels)
    mascot = _crop_and_fit(width, height, pixels)
    return mascot, _dominant_color(mascot)


def _box_blur(values: bytes, width: int, height: int, radius: int, passes: int = 2) -> bytes:
    current = list(values)
    for _ in range(passes):
        horizontal = [0] * (width * height)
        for y in range(height):
            row = y * width
            prefix = [0]
            running = 0
            for x in range(width):
                running += current[row + x]
                prefix.append(running)
            for x in range(width):
                left, right = max(0, x - radius), min(width - 1, x + radius)
                horizontal[row + x] = round((prefix[right + 1] - prefix[left]) / (right - left + 1))
        vertical = [0] * (width * height)
        for x in range(width):
            prefix = [0]
            running = 0
            for y in range(height):
                running += horizontal[y * width + x]
                prefix.append(running)
            for y in range(height):
                top, bottom = max(0, y - radius), min(height - 1, y + radius)
                vertical[y * width + x] = round((prefix[bottom + 1] - prefix[top]) / (bottom - top + 1))
        current = vertical
    return bytes(current)


def _over_pixel(canvas: bytearray, index: int, color: tuple[int, int, int], alpha: int) -> None:
    if alpha <= 0:
        return
    da = canvas[index + 3]
    if da == 0:
        canvas[index:index + 4] = bytes((*color, alpha))
        return
    out_a = alpha + (da * (255 - alpha) + 127) // 255
    for channel in range(3):
        canvas[index + channel] = max(0, min(255, round((color[channel] * alpha + canvas[index + channel] * da * (255 - alpha) / 255) / out_a)))
    canvas[index + 3] = out_a


def _smoothstep(progress: float) -> float:
    """Ease visual intensity without changing the measured fill position."""
    p = max(0.0, min(1.0, float(progress)))
    return p * p * (3.0 - 2.0 * p)


def _rounded_bar(canvas: bytearray, progress: float) -> None:
    x0, y0, width, height = 36, 239, 320, 6
    progress = max(0.0, min(1.0, float(progress)))
    intensity = _smoothstep(progress)
    center_y, radius = y0 + height / 2.0, height / 2.0
    fill_end = x0 + width * progress
    track_alpha = 28
    fill_alpha = round(track_alpha + (255 - track_alpha) * intensity)
    for y in range(y0, y0 + height):
        py = y + 0.5
        dy = abs(py - center_y)
        for x in range(x0, x0 + width):
            px = x + 0.5
            dx = max(abs(px - (x0 + width / 2.0)) - (width / 2.0 - radius), 0.0)
            if dx * dx + dy * dy > radius * radius:
                continue
            alpha = fill_alpha if progress > 0 and px <= fill_end else track_alpha
            _over_pixel(canvas, (y * WIDTH + x) * 4, (255, 255, 255), alpha)


def render_frame(mascot: bytes, accent: tuple[int, int, int], progress: float,
                 blur: bytes | None = None, halo: bytes | None = None) -> bytes:
    if len(mascot) != MASCOT_SIZE * MASCOT_SIZE * 4:
        raise ValueError("Unexpected mascot dimensions.")
    progress = max(0.0, min(1.0, float(progress)))
    intensity = _smoothstep(progress)
    alpha = bytes(mascot[i + 3] for i in range(0, len(mascot), 4))
    blur = blur if blur is not None else _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 7, 3)
    halo = halo if halo is not None else _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 3, 2)
    canvas = bytearray(WIDTH * HEIGHT * 4)
    ox, oy = (WIDTH - MASCOT_SIZE) // 2, 16
    # Keep the artwork itself dim at the first frame; its core and matching
    # halo then brighten together with Plymouth's smoothed progress fraction.
    core_opacity = 0.14 + 0.86 * intensity
    for y in range(MASCOT_SIZE):
        for x in range(MASCOT_SIZE):
            src = (y * MASCOT_SIZE + x) * 4
            blur_alpha = round(blur[y * MASCOT_SIZE + x] * (0.015 + 0.82 * intensity))
            halo_alpha = round(halo[y * MASCOT_SIZE + x] * (0.005 + 0.30 * intensity))
            glow_alpha = min(255, blur_alpha + round(halo_alpha * (255 - blur_alpha) / 255))
            dst = ((oy + y) * WIDTH + ox + x) * 4
            _over_pixel(canvas, dst, accent, glow_alpha)
            logo_alpha = round(mascot[src + 3] * core_opacity)
            if logo_alpha:
                if logo_alpha == 255:
                    canvas[dst:dst + 4] = mascot[src:src + 4]
                else:
                    _over_pixel(canvas, dst, tuple(mascot[src:src + 3]), logo_alpha)
    _rounded_bar(canvas, progress)
    return write_rgba_png(WIDTH, HEIGHT, canvas)


def render_preview(path: str | Path) -> tuple[bytes, tuple[int, int, int]]:
    mascot, accent = prepare_mascot(path)
    alpha = bytes(mascot[i + 3] for i in range(0, len(mascot), 4))
    blur = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 7, 3)
    halo = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 3, 2)
    frame = read_png_bytes(render_frame(mascot, accent, 0.70, blur, halo))
    frame_w, frame_h, frame_pixels = frame
    preview_w, preview_h = 960, 540
    preview = bytearray(preview_w * preview_h * 4)
    for i in range(0, len(preview), 4):
        preview[i:i + 4] = b"\x00\x00\x00\xff"
    ox, oy = (preview_w - frame_w) // 2, (preview_h - frame_h) // 2
    for y in range(frame_h):
        for x in range(frame_w):
            src = (y * frame_w + x) * 4
            dst = ((oy + y) * preview_w + ox + x) * 4
            a = frame_pixels[src + 3]
            if a == 255:
                preview[dst:dst + 4] = frame_pixels[src:src + 4]
            elif a:
                for channel in range(3):
                    preview[dst + channel] = round(frame_pixels[src + channel] * a / 255)
                preview[dst + 3] = 255
    return write_rgba_png(preview_w, preview_h, preview), accent


def read_png_bytes(data: bytes) -> tuple[int, int, bytes]:
    """Decode an internally generated RGBA PNG without touching the filesystem."""
    import tempfile
    from pathlib import Path
    with tempfile.NamedTemporaryFile(suffix=".png") as handle:
        handle.write(data); handle.flush()
        return read_rgba_png(handle.name)


def generate_frames(image_path: str | Path, output_dir: str | Path) -> tuple[int, int, int]:
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    mascot, accent = prepare_mascot(image_path)
    alpha = bytes(mascot[i + 3] for i in range(0, len(mascot), 4))
    blur = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 7, 3)
    halo = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 3, 2)
    manifest = {}
    for index in range(FRAME_COUNT):
        name = f"progress-{index:04d}.png"
        data = render_frame(mascot, accent, index / (FRAME_COUNT - 1), blur, halo)
        (target / name).write_bytes(data)
        manifest[name] = hashlib.sha256(data).hexdigest()
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return accent


def color_hex(color: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % color
