#!/usr/bin/env python3
"""Build the default white-line Plymouth progress art without runtime dependencies."""
from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pars_motion.boot_artwork import MASCOTS, generate_frames, render_preview


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mascot", choices=tuple(MASCOTS), default="white-line")
    parser.add_argument("--image", help="Optional RGBA PNG to use instead of a bundled mascot")
    args = parser.parse_args()
    source = Path(args.image).expanduser() if args.image else MASCOTS[args.mascot]
    output = ROOT / "pars_motion" / "boot_progress_assets"
    color = generate_frames(source, output)
    preview, _ = render_preview(source)
    (output / "preview.png").write_bytes(preview)
    print(f"Generated 61 progress frames; detected glow color #{color[0]:02x}{color[1]:02x}{color[2]:02x}.")


if __name__ == "__main__":
    main()
