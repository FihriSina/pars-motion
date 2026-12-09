#!/usr/bin/env python3
"""Run generated KWin JavaScript regression scenarios (not a live KDE test)."""
import shutil
import sys
import unittest
from pathlib import Path
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
if not shutil.which("node"):
    raise SystemExit("Node.js is required for the optional JavaScript simulation.")
suite=unittest.defaultTestLoader.discover(str(root / "tests"), pattern="test_window_layout_js.py")
result=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
