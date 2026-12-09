"""Exercise the generated read-only script, not the real KWin compositor."""
import json
import shutil
import subprocess
import unittest
from unittest.mock import Mock

from pars_motion.reveal_diagnostics import inspect_windows, probe_script


class RevealDiagnosticTests(unittest.TestCase):
    def test_read_only_result(self):
        manager = Mock()
        manager._run_kwin_script.return_value = '[{"app":"test","tiled":false}]'
        result = inspect_windows(manager)
        self.assertEqual(result, {'read_only':True,'windows':[{'app':'test','tiled':False}]})
        source, marker = manager._run_kwin_script.call_args.args
        self.assertIn(marker.split(':')[1], source)
        self.assertNotIn('w.frameGeometry =', source)
        self.assertNotIn('w.tile =', source)
        self.assertNotIn('activeWindow =', source)

    @unittest.skipUnless(shutil.which('node'), 'Node is unavailable')
    def test_tiled_vs_coordinate_only(self):
        prefix = r'''
const assert=require('node:assert/strict');
const KWin={MaximizeArea:1};
const area={x:0,y:0,width:1920,height:1080};
const base={normalWindow:true, desktopFileName:'test', maximizeMode:0,
    frameGeometry:{x:960,y:0,width:960,height:540},
    clientGeometry:{x:960,y:28,width:960,height:512},output:{geometry:area}};
const tileRect={x:0.5,y:0,width:0.5,height:0.5};
const workspace={clientArea:()=>area,stackingOrder:[
    {...base,tile:null}, {...base,tile:{padding:0,relativeGeometry:tileRect}},
    {...base,tile:{padding:4,relativeGeometry:tileRect}},
    {...base,frameGeometry:{x:100,y:100,width:500,height:400},tile:null},
    {...base,frameGeometry:{x:3000,y:0,width:600,height:500},tile:null},
    {...base,normalWindow:false}]};
function print(v){ const rows=JSON.parse(v.split('PARS_REVEAL_INSPECT:test:')[1]);
    assert.equal(rows.length,5);
    assert.equal(rows[0].tiled,false); assert.deepEqual(rows[0].screen_contact,['top','right']);
    assert.equal(rows[0].top_border,28); assert.deepEqual(rows[0].tile_anchors,[]);
    assert.equal(rows[1].tiled,true); assert.deepEqual(rows[1].tile_anchors,['top','right']);
    assert.equal(rows[2].tile_padding,4); assert.deepEqual(rows[2].tile_anchors,[]);
    assert.deepEqual(rows[3].screen_contact,[]); assert.deepEqual(rows[4].screen_contact,[]);
}
'''
        subprocess.run(['node','-e',prefix+probe_script('test')],check=True)
