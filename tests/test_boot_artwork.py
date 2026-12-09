"""Selectable mascot artwork, edge cleanup, dominant glow and frame generation."""
from pathlib import Path
import tempfile
import unittest

from pars_motion.boot_artwork import (
    MASCOTS, MASCOT_SIZE, WIDTH, HEIGHT, PIPELINE_VERSION, color_hex,
    generate_frames, prepare_mascot, read_rgba_png, read_png_bytes, render_preview,
    write_rgba_png, _resample_rgba, _box_blur, render_frame,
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
            'moon-realistic': (255, 255, 255),
            'whale-classic': (59, 107, 209),
            'whale-moon-clouds': (132, 149, 209),
            'moon-crater-detail': (255, 255, 255),
            'whale-origami-geometric': (43, 153, 246),
            'whale-origami-blue': (42, 171, 234),
            'planet-orange': (243, 102, 2),
            'planet-golden-orange': (247, 176, 57),
            'moon-pastel': (245, 216, 173),
            'whale-origami-minimal': (25, 140, 238),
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
        self.assertEqual(PIPELINE_VERSION, '4')

    def test_preview_is_full_hd_ratio_and_uses_detected_glow(self):
        preview_names = ('white-line', 'whale-moon-clouds', 'planet-orange')
        for name in preview_names:
            path = MASCOTS[name]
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
                    'moon-realistic': '#ffffff', 'whale-classic': '#3b6bd1',
                    'whale-moon-clouds': '#8495d1', 'moon-crater-detail': '#ffffff',
                    'whale-origami-geometric': '#2b99f6', 'whale-origami-blue': '#2aabea',
                    'planet-orange': '#f36602', 'planet-golden-orange': '#f7b039', 'moon-pastel': '#f5d8ad',
                    'whale-origami-minimal': '#198cee',
                }[name])

    def test_whale_and_white_moon_are_separate_selectable_mascots(self):
        self.assertIn('whale', MASCOTS)
        self.assertIn('moon-white', MASCOTS)
        self.assertNotEqual(MASCOTS['whale'].read_bytes(), MASCOTS['moon-white'].read_bytes())
        _, whale_color = prepare_mascot(MASCOTS['whale'])
        _, moon_color = prepare_mascot(MASCOTS['moon-white'])
        self.assertEqual(whale_color, (44, 144, 209))
        self.assertEqual(moon_color, (255, 255, 255))

    def test_nine_galaxy_mascots_are_independent_bundled_choices(self):
        expected = (
            'moon-realistic', 'whale-classic', 'whale-moon-clouds',
            'moon-crater-detail', 'whale-origami-geometric',
            'whale-origami-blue', 'planet-orange', 'moon-pastel',
            'whale-origami-minimal',
        )
        self.assertTrue(set(expected) <= set(MASCOTS))
        assets = []
        for name in expected:
            path = MASCOTS[name]
            self.assertTrue(path.is_file(), name)
            self.assertFalse(path.is_symlink(), name)
            width, height, _ = read_rgba_png(path)
            self.assertLessEqual(max(width, height), 512, name)
            self.assertGreater(min(width, height), 0, name)
            assets.append(path.read_bytes())
        self.assertEqual(len(set(assets)), len(expected))
        gui = (Path(__file__).resolve().parents[1] / 'pars_motion' / 'gui.py').read_text()
        i18n = (Path(__file__).resolve().parents[1] / 'pars_motion' / 'i18n.py').read_text()
        labels = {
            'moon-realistic': 'splash_mascot_moon_realistic',
            'whale-classic': 'splash_mascot_whale_classic',
            'whale-moon-clouds': 'splash_mascot_whale_moon_clouds',
            'moon-crater-detail': 'splash_mascot_moon_crater',
            'whale-origami-geometric': 'splash_mascot_whale_origami_geometric',
            'whale-origami-blue': 'splash_mascot_whale_origami_blue',
            'planet-orange': 'splash_mascot_planet_orange',
            'moon-pastel': 'splash_mascot_moon_pastel',
            'whale-origami-minimal': 'splash_mascot_whale_origami_minimal',
        }
        for mascot, label in labels.items():
            self.assertIn(f"'{mascot}':'{label}'", gui)
            self.assertIn(f"'{label}'", i18n)

    def test_nine_galaxy_mascots_render_progress_dependent_glow(self):
        names = ('moon-realistic', 'whale-classic', 'whale-moon-clouds',
                 'moon-crater-detail', 'whale-origami-geometric',
                 'whale-origami-blue', 'planet-orange', 'moon-pastel',
                 'whale-origami-minimal')
        for name in names:
            with self.subTest(name=name):
                mascot, accent = prepare_mascot(MASCOTS[name])
                alpha = bytes(mascot[i + 3] for i in range(0, len(mascot), 4))
                blur = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 7, 3)
                halo = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 3, 2)
                first = read_png_bytes(render_frame(mascot, accent, 0.0, blur, halo))[2]
                last = read_png_bytes(render_frame(mascot, accent, 1.0, blur, halo))[2]
                first_alpha = sum(first[i + 3] for i in range(0, len(first), 4))
                last_alpha = sum(last[i + 3] for i in range(0, len(last), 4))
                self.assertGreater(last_alpha, first_alpha)

    def test_additional_golden_orange_planet_is_a_distinct_transparent_choice(self):
        self.assertIn('planet-golden-orange', MASCOTS)
        self.assertNotEqual(MASCOTS['planet-golden-orange'].read_bytes(), MASCOTS['planet-orange'].read_bytes())
        width, height, pixels = read_rgba_png(MASCOTS['planet-golden-orange'])
        self.assertEqual((width, height), (512, 512))
        self.assertEqual(pixels[3], 0)
        mascot, color = prepare_mascot(MASCOTS['planet-golden-orange'])
        self.assertEqual(color, (247, 176, 57))
        self.assertGreater(sum(mascot[i + 3] > 0 for i in range(0, len(mascot), 4)), 20000)
        gui = (Path(__file__).resolve().parents[1] / 'pars_motion' / 'gui.py').read_text()
        i18n = (Path(__file__).resolve().parents[1] / 'pars_motion' / 'i18n.py').read_text()
        self.assertIn("'planet-golden-orange':'splash_mascot_planet_golden_orange'", gui)
        self.assertIn("'splash_mascot_planet_golden_orange'", i18n)

    def test_golden_orange_planet_glow_strengthens_with_boot_progress(self):
        mascot, accent = prepare_mascot(MASCOTS['planet-golden-orange'])
        alpha = bytes(mascot[i + 3] for i in range(0, len(mascot), 4))
        blur = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 7, 3)
        halo = _box_blur(alpha, MASCOT_SIZE, MASCOT_SIZE, 3, 2)
        first = read_png_bytes(render_frame(mascot, accent, 0.0, blur, halo))[2]
        last = read_png_bytes(render_frame(mascot, accent, 1.0, blur, halo))[2]
        first_alpha = sum(first[i + 3] for i in range(0, len(first), 4))
        last_alpha = sum(last[i + 3] for i in range(0, len(last), 4))
        self.assertGreater(last_alpha, first_alpha)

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

    def test_mascot_core_and_glow_brighten_only_the_transparent_art_region(self):
        mascot = bytearray(MASCOT_SIZE * MASCOT_SIZE * 4)
        center = ((MASCOT_SIZE // 2) * MASCOT_SIZE + (MASCOT_SIZE // 2)) * 4
        mascot[center:center + 4] = bytes((255, 255, 255, 255))
        empty_blur = bytes(MASCOT_SIZE * MASCOT_SIZE)
        empty_halo = bytes(MASCOT_SIZE * MASCOT_SIZE)
        frames = [read_png_bytes(render_frame(bytes(mascot), (40, 160, 240), p, empty_blur, empty_halo))[2]
                  for p in (0.0, 0.5, 1.0)]
        x = (WIDTH - MASCOT_SIZE) // 2 + MASCOT_SIZE // 2
        y = 16 + MASCOT_SIZE // 2
        pixel = (y * WIDTH + x) * 4
        core_alpha = [frame[pixel + 3] for frame in frames]
        self.assertGreater(core_alpha[0], 0)
        self.assertLess(core_alpha[0], core_alpha[1])
        self.assertLess(core_alpha[1], core_alpha[2])
        self.assertEqual(core_alpha[2], 255)
        # The PNG remains transparent outside the mascot and progress bar;
        # no full-screen brightness overlay is introduced.
        self.assertEqual([frame[3] for frame in frames], [0, 0, 0])

    def test_progress_bar_fill_brightness_rises_with_progress(self):
        mascot = bytes(MASCOT_SIZE * MASCOT_SIZE * 4)
        empty = bytes(MASCOT_SIZE * MASCOT_SIZE)
        frames = [read_png_bytes(render_frame(mascot, (255, 255, 255), p, empty, empty))[2]
                  for p in (0.0, 0.25, 0.5, 1.0)]
        y = 242
        fill_x = 40
        track_x = 340
        fill_alpha = [frame[(y * WIDTH + fill_x) * 4 + 3] for frame in frames]
        track_alpha = [frame[(y * WIDTH + track_x) * 4 + 3] for frame in frames[:3]]
        self.assertEqual(fill_alpha[0], track_alpha[0])
        self.assertLess(fill_alpha[1], fill_alpha[2])
        self.assertLess(fill_alpha[2], fill_alpha[3])
        self.assertEqual(track_alpha, [28, 28, 28])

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
