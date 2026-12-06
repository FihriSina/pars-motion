"""New launcher's actual QML geometry, transition and upgrade contracts."""
import json, shutil, subprocess, unittest
from pars_motion import launcher_math as model, patches, i18n

SOURCE=patches.qml('ParsMotionLauncher.qml').decode()
GEOMETRY=SOURCE.split('// BEGIN LAUNCHER GEOMETRY',1)[1].split('\n',1)[1].split('// END LAUNCHER GEOMETRY',1)[0]

class LauncherMotionTests(unittest.TestCase):
    def test_catalog_and_geometry(self):
        self.assertEqual(len(patches.LAUNCHER_STYLES),28)
        self.assertEqual(tuple(patches.LAUNCHER_STYLES[-4:]),model.EMBLEMS)
        for key in model.EMBLEMS:
            self.assertIn(key,i18n.LAUNCHER_STYLE_LABELS)
            self.assertEqual(len(i18n.LAUNCHER_STYLE_LABELS[key]),5)
            g=model.emblem_geometry(key)
            self.assertTrue(all(0<=v<=100 for p in g['crescent']+g['star'] for v in p))
            self.assertEqual(len(g['crescent']),113)
            self.assertAlmostEqual(g['crescent'][0][0],g['crescent'][-1][0])
            self.assertAlmostEqual(g['crescent'][0][1],g['crescent'][-1][1])
        a=model.emblem_geometry('hilal')['crescent']; b=model.emblem_geometry('ters-hilal')['crescent']
        for x,y in zip(a,b):self.assertAlmostEqual(x[0]+y[0],100);self.assertAlmostEqual(x[1],y[1])
        f=model.emblem_geometry('turk-bayragi');self.assertAlmostEqual(f['flag'][2]/f['flag'][3],1.5)
        self.assertEqual(len(f['star']),10)
        self.assertIn('#E30A17',SOURCE)

    def test_pose_endpoints_bounds_and_monotonic_crossfade(self):
        for key in patches.LAUNCHER_STYLES:
            previous=-1
            for i in range(1001):
                p=model.launcher_pose(key,i/1000)
                self.assertAlmostEqual(p['originalOpacity']+p['glyphOpacity'],1)
                self.assertGreaterEqual(p['glyphOpacity'],previous);previous=p['glyphOpacity']
                self.assertTrue(.75<=p['glyphScale']<=1.02)
                self.assertTrue(.85<=p['originalScale']<=1)
            start=model.launcher_pose(key,0);end=model.launcher_pose(key,1)
            self.assertEqual((start['originalOpacity'],start['glyphOpacity'],start['originalScale'],start['originalRotation']),(1,0,1,0))
            self.assertEqual((end['originalOpacity'],end['glyphOpacity'],end['glyphScale'],end['glyphRotation']),(0,1,1,0))

    def test_cache_and_shared_phase_contract(self):
        panel=patches.qml('ParsMotionPanelWave.qml').decode()
        for token in ('live: visible && !root.cacheableOriginal','recursive: false','scheduleUpdate()','onPainted: root.builtinGlyphReady=true','hideSource: root.replacingNative','if (motion.running) motion.stop()','motion.duration=Math.max(1,Math.round(ms*remaining))','if (ms <= 0'):
            self.assertIn(token,SOURCE)
        self.assertNotIn('onProgressChanged: artwork.requestPaint()',SOURCE)
        for token in ('externalProgress: launcherArt.progress','launcherCopy.item.glyphReady','launcherArt.pose.originalOpacity','launcherArt.pose.originalScale','launcherArt.pose.originalRotation','PARS_MOTION_PANEL_WAVE_READY v17'):
            self.assertIn(token,panel)

    def test_retarget_uses_remaining_phase_and_never_animates_replica(self):
        if not shutil.which('node'):
            self.assertIn('motion.from=localProgress; motion.to=target',SOURCE);return
        retarget=SOURCE.split('    function retarget() {',1)[1].split('\n    }',1)[0]
        script="""const assert=require('node:assert/strict');
let initialized=true, externalProgress=-1, active=true, opened=true, localProgress=0, duration=520, closeDuration=420, starts=0;
let motion={running:false,to:0,from:0,duration:0,start(){starts++;this.running=true},stop(){this.running=false}};
function retarget(){"""+retarget+"""}
retarget();assert.equal(motion.from,0);assert.equal(motion.to,1);assert.equal(motion.duration,520);assert.equal(starts,1);
localProgress=.25;opened=false;retarget();assert.equal(motion.from,.25);assert.equal(motion.to,0);assert.equal(motion.duration,105);assert.equal(starts,2);
localProgress=.2;opened=true;retarget();assert.equal(motion.from,.2);assert.equal(motion.duration,416);assert.equal(starts,3);
externalProgress=.4;retarget();assert.equal(motion.running,false);assert.equal(starts,3);
externalProgress=-1;duration=0;retarget();assert.equal(localProgress,1);assert.equal(starts,3);
active=false;retarget();assert.equal(localProgress,0);assert.equal(motion.running,false);
"""
        subprocess.check_call(['node','-e',script],timeout=15)

    def test_qml_python_geometry_parity_when_node_available(self):
        # Core runs on Pardus without Node; the Qt preflight is mandatory there.
        # Where Node is present, run the actual QML math rather than a mock.
        if not shutil.which('node'):
            self.assertIn('function launcherPose',GEOMETRY); return
        keys=list(patches.LAUNCHER_STYLES)
        code=GEOMETRY+'\nconst keys='+json.dumps(keys)+';console.log(JSON.stringify({poses:keys.map(k=>Array.from({length:201},(_,i)=>launcherPose(k,i/200))),emblems:keys.slice(-4).map(emblemGeometry)}));'
        actual=json.loads(subprocess.check_output(['node','-e',code],text=True,timeout=15))
        for key,poses in zip(keys,actual['poses']):
            for i,p in enumerate(poses):
                for field,value in model.launcher_pose(key,i/200).items():self.assertAlmostEqual(value,p[field],places=12)
        for key,geometry in zip(model.EMBLEMS,actual['emblems']):
            expected=model.emblem_geometry(key)
            for field in ('crescent','star'):
                for a,b in zip(geometry[field],expected[field]):
                    for u,v in zip(a,b):self.assertAlmostEqual(u,v,places=12)
            self.assertEqual(geometry['flag'],expected['flag'])
        print('5628 QML/Python launcher poses and all four emblem geometries matched',flush=True)
