"""Locate the bundled static preview. No GRUB, EFI or system configuration access."""
from pathlib import Path

def preview_path():
    return Path(__file__).resolve().parent / "grub_preview" / "index.html"
