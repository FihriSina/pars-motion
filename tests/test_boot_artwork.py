"""Selectable mascot artwork, edge cleanup, dominant glow and frame generation."""
from pathlib import Path
import tempfile
import unittest

from pars_motion.boot_artwork import (
    MASCOTS, MASCOT_SIZE, WIDTH, HEIGHT, PIPELINE_VERSION, color_hex,
    generate_frames, prepare_mascot, read_rgba_png, render_preview,
    write_rgba_png, _resample_rgba,
)
from pars_motion.boot_splash import progress_payload


class BootArtworkTests(unittest.TestCase):
    def test_bundled_mascots_detect_their_own_colors(self):
        expected = {
            'white-line': (255, 255, 255),
            'white-solid': (255, 255, 255),
            'white-side': (255, 255, 255),
            'white-eyes': (255, 255, 255),
            'white-head-pure': (255, 255, 255),
            'white-side-cheetah': (255, 255, 255),
            'golden': (249, 200, 18),
            'cream': (243, 237, 198),
            'whale': (44, 144, 209),
            'moon-white': (255, 255, 255),
        }
        for name, path in MASCOTS.items():
            with self.subTest(name=name):
                mascot, color = prepare_mascot(path)
                self.assertEqual(len(mascot), MASCOT_SIZE * MASCOT_SIZE * 4)
                self.assertEqual(color, expected[name])
                self.assertGreater(sum(mascot[i + 3] > 0 for i in range(0, len(mascot), 4)), 5000)

    def test_alpha_resampling_does_not_create_dark_edge_fringes(self):
        source = bytes((255, 255, 255, 255, 0, 0, 0, 0))
        resized = _resample_rgba(2, 1, source, 4, 1)
        self.assertEqual(tuple(resized[4:7]), (255, 255, 255))
        self.assertEqual(tuple(resized[8:11]), (255, 255, 255))
        self.assertGreater(resized[7], 0)
        self.assertGreater(resized[11], 0)

    def test_alpha_safe_pipeline_revision_is_versioned(self):
        self.assertEqual(PIPELINE_VERSION, '3')

    def test_preview_is_full_hd_ratio_and_uses_detected_glow(self):
        for name, path in MASCOTS.items():
            with self.subTest(name=name):
                data, color = render_preview(path)
                with tempfile.NamedTemporaryFile(suffix='.png') as handle:
                    handle.write(data); handle.flush()
                    width, height, pixels = read_rgba_png(handle.name)
                self.assertEqual((width, height), (960, 540))
                self.assertEqual(len(pixels), width * height * 4)
                self.assertEqual(color_hex(color), {
                    'white-line': '#ffffff', 'white-solid': '#ffffff', 'white-side': '#ffffff',
                    'white-eyes': '#ffffff', 'white-head-pure': '#ffffff',
                    'white-side-cheetah': '#ffffff', 'golden': '#f9c812', 'cream': '#f3edc6',
                    'whale': '#2c90d1', 'moon-white': '#ffffff',
                }[name])

    def test_whale_and_white_moon_are_separate_selectable_mascots(self):
        self.assertIn('whale', MASCOTS)
        self.assertIn('moon-white', MASCOTS)
        self.assertNotEqual(MASCOTS['whale'].read_bytes(), MASCOTS['moon-white'].read_bytes())
        _, whale_color = prepare_mascot(MASCOTS['whale'])
        _, moon_color = prepare_mascot(MASCOTS['moon-white'])
        self.assertEqual(whale_color, (44, 144, 209))
        self.assertEqual(moon_color, (255, 255, 255))

    def test_custom_flat_background_is_removed_and_color_is_sampled(self):
        width, height = 120, 90
        pixels = bytearray(width * height * 4)
        for i in range(0, len(pixels), 4):
            pixels[i:i + 4] = bytes((255, 255, 255, 255))
        for y in range(18, 72):
            for x in range(34, 86):
                i = (y * width + x) * 4
                pixels[i:i + 4] = bytes((30, 190, 100, 255))
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'custom.png'
            write_rgba_png(width, height, pixels, source)
            mascot, color = prepare_mascot(source)
        self.assertGreater(color[1], color[0] * 2)
        self.assertGreater(color[1], color[2])
        self.assertEqual(mascot[3], 0)
        self.assertEqual(mascot[(MASCOT_SIZE // 2 * MASCOT_SIZE + MASCOT_SIZE // 2) * 4 + 3], 255)

    def test_dark_custom_color_is_brightened_without_changing_its_hue(self):
        width, height = 80, 80
        pixels = bytearray(width * height * 4)
        for i in range(0, len(pixels), 4):
            pixels[i:i + 4] = bytes((0, 0, 0, 0))
        for y in range(12, 68):
            for x in range(12, 68):
                i = (y * width + x) * 4
                pixels[i:i + 4] = bytes((18, 35, 82, 255))
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'dark-blue.png'
            write_rgba_png(width, height, pixels, source)
            _, color = prepare_mascot(source)
        self.assertGreater(color[2], color[0] * 2)
        self.assertGreater(max(color), 200)

    def test_generated_frame_set_is_complete_and_validated_for_root_staging(self):
        with tempfile.TemporaryDirectory() as folder:
            color = generate_frames(MASCOTS['golden'], folder)
            payload = progress_payload(folder)
            self.assertEqual(color, (249, 200, 18))
            self.assertEqual(len(payload), 61)
            self.assertLess(sum(len(frame) for frame in payload.values()), 4 * 1024 * 1024)
            self.assertNotEqual(payload['progress-0000.png'], payload['progress-0060.png'])
            with tempfile.NamedTemporaryFile(suffix='.png') as handle:
                handle.write(payload['progress-0060.png']); handle.flush()
                width, height, rgba = read_rgba_png(handle.name)
            self.assertEqual((width, height), (WIDTH, HEIGHT))
            self.assertEqual(len(rgba), WIDTH * HEIGHT * 4)

    def test_whale_and_moon_generate_progressive_glow_frames(self):
        for name in ('whale', 'moon-white'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                generate_frames(MASCOTS[name], folder)
                payload = progress_payload(folder)
                self.assertEqual(len(payload), 61)
                first = read_rgba_png(Path(folder) / 'progress-0000.png')[2]
                last = read_rgba_png(Path(folder) / 'progress-0060.png')[2]
                first_alpha = sum(first[i + 3] for i in range(0, len(first), 4))
                last_alpha = sum(last[i + 3] for i in range(0, len(last), 4))
                self.assertGreater(last_alpha, first_alpha)

    def test_corrupt_or_incomplete_generated_set_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            generate_frames(MASCOTS['white-line'], folder)
            (Path(folder) / 'progress-0012.png').write_bytes(b'not a png')
            with self.assertRaises(RuntimeError):
                progress_payload(folder)


if __name__ == '__main__':
    unittest.main()
