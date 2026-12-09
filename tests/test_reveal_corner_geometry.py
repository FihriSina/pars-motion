"""Exercise the native classifier, independent of the Qt plugin runtime."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which('g++'), 'C++ compiler required for native geometry test')
class RevealCornerGeometryTests(unittest.TestCase):
    def test_corner_contact(self):
        source = r'''
#include "edge_geometry.h"
#include <cassert>
#include <limits>
int main() {
    using ParsReveal::cornerContact;
    const ParsReveal::Rect screen{0,0,1920,1080};
    // Actual user-reported Konsole, Dolphin, and floating manager geometries.
    assert(cornerContact({960,0,960,541},screen));
    assert(cornerContact({960,539,960,541},screen));
    assert(!cornerContact({482.806,120.340,1120,811},screen));
    assert(cornerContact({0,0,960,540},screen));
    assert(cornerContact({0,540,960,540},screen));
    assert(cornerContact({0,0,960,1080},screen));
    assert(!cornerContact({960,200,960,500},screen));
    assert(!cornerContact({400,0,800,500},screen));
    assert(!cornerContact({957,539,960,541},screen));
    assert(!cornerContact({0,99,1,1},screen));
    assert(!cornerContact({-10,0,960,540},screen));
    assert(!cornerContact({0,0,0,0},screen));
    assert(!cornerContact({0,0,960,540},{0,0,0,0}));
    assert(!cornerContact({0,0,std::numeric_limits<double>::quiet_NaN(),540},screen));
    assert(cornerContact({-960,540,960,540},{-1920,0,1920,1080}));
    assert(cornerContact({835,0,835,470},{0,0,1670,940}));
    assert(cornerContact({835,470,835,470},{0,0,1670,940}));
}
'''
        include = Path(__file__).resolve().parents[1] / 'pars_motion' / 'reveal_geometry_native'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.cpp';p.write_text(source)
            binary=Path(d)/'check'
            subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(include),str(p),'-o',str(binary)],check=True,timeout=20)
            subprocess.run([str(binary)],check=True,timeout=5)

if __name__=='__main__': unittest.main()
