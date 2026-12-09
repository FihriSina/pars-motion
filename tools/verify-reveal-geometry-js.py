#!/usr/bin/env python3
"""Run the generated QML's pure geometry decisions as JavaScript, not as live Qt.
Usage: python tools/verify-reveal-geometry-js.py [installed-aurorae.qml]
"""
import json
import re
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pars_motion.aurorae_reveal import patch_qml

if len(sys.argv) > 1:
    source = Path(sys.argv[1]).read_text()
else:
    import runpy
    source = runpy.run_path(str(Path(__file__).resolve().parents[1]/'tests/test_aurorae_reveal.py'))['SOURCE']
qml = patch_qml(source, only_maximized=False)
props = ['Docked','CanHideBackground','CanCollapse','Top','BackgroundOpacity','BackgroundOffset','MaskVisible']
expressions = {}
for name in props:
    match = re.search(r'readonly property \w+ parsReveal'+name+r':\s*(.*?)(?=\n    (?:readonly property|property|//|function|onParsReveal|Behavior))', qml, re.S)
    if match is None:
        raise SystemExit('Missing generated property '+name)
    expressions[name] = match.group(1).strip()
js = '''const assert = require('node:assert/strict');
function geometry(maximized,edges,borderless,collapse,eligible,collapsed,progress,vertical=false,corner=false){
    const parsRevealCorner=corner;
    const Qt={TopEdge:1,LeftEdge:2,RightEdge:4,BottomEdge:8};
    const decoration={client:{maximized,maximizedVertically:vertical,adjacentScreenEdges:edges}};
    const parsRevealEligible=eligible, parsRevealFullTop=26,
          parsRevealBorderless=borderless, parsRevealCollapseHeader=collapse,
          parsRevealCollapsed=collapsed, parsRevealProgress=progress, parsRevealOffset=-26*(1-progress);
'''
for name in props:
    js += '    const parsReveal'+name+' = '+expressions[name]+';\n'
js += '''    return [parsRevealDocked,parsRevealCanHideBackground,parsRevealCanCollapse,parsRevealTop,parsRevealBackgroundOpacity,parsRevealBackgroundOffset || 0,parsRevealMaskVisible];
}
assert.deepEqual(geometry(false,0,true,true,true,true,0),[false,true,false,26,0,-26,false]);
assert.deepEqual(geometry(false,3,true,true,true,true,0),[true,true,true,3,0,-26,false]);
assert.deepEqual(geometry(true,0,true,true,true,true,0),[true,true,true,3,0,-26,false]);
assert.deepEqual(geometry(false,undefined,true,true,true,true,0),[false,true,false,26,0,-26,false]);
assert.deepEqual(geometry(false,3,false,true,true,true,0),[true,false,false,26,1,0,true]);
assert.deepEqual(geometry(false,3,true,false,true,true,0),[true,true,false,26,0,-26,false]);
assert.deepEqual(geometry(false,3,true,true,false,true,1),[true,false,false,26,1,0,true]);
assert.deepEqual(geometry(false,3,true,true,true,false,1),[true,true,true,26,1,0,true]);
assert.deepEqual(geometry(false,0,true,true,true,false,1),[false,true,false,26,1,0,true]);
assert.deepEqual(geometry(false,0,true,true,true,true,0,true),[true,true,true,3,0,-26,false]);
assert.deepEqual(geometry(false,0,true,true,true,false,0.5),[false,true,false,26,0.5,-13,true]);
assert.deepEqual(geometry(false,0,true,true,true,true,0,false,true),[true,true,true,3,0,-26,false]);
assert.deepEqual(geometry(false,0,true,false,true,true,0,false,true),[true,true,false,26,0,-26,false]);
console.log('13 generated JavaScript geometry scenarios passed (not live QML).');
'''
subprocess.run(['node','-e',js],check=True)
