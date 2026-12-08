"""Control Station geometry, bounded vector artwork and independent durations."""
import math
import unittest
from pars_motion import control_math as cm, patches

class ControlGeometryTests(unittest.TestCase):
    def test_styles_and_exact_resting_endpoints(self):
        self.assertEqual(set(cm.DURATIONS),set(patches.CONTROL_STYLES))
        self.assertEqual(cm.DURATIONS['magnet'],460)
        for style in patches.CONTROL_STYLES:
            for row in range(2):
                for p in (0,1):
                    g=cm.geometry(style,p,row);ref=cm.geometry('reference',p,row)
                    for key in ('x','y','width','height','tilt','scale','trace','tick','t'):
                        self.assertAlmostEqual(g[key],ref[key],places=10,msg=(style,row,p,key))
    def test_geometry_inside_icon_at_all_phases(self):
        for style in patches.CONTROL_STYLES:
            for row in range(2):
                for step in range(501):
                    g=cm.geometry(style,step/500,row)
                    self.assertTrue(all(math.isfinite(x) for x in g.values()))
                    self.assertGreater(g['width'],0);self.assertGreater(g['height'],0)
                    self.assertTrue(0<=g['trace']<=1 and 0<=g['tick']<=1)
                    cy=20.1952 if row==0 else 43.8112;angle=math.radians(g['tilt'])
                    co,si=math.cos(angle),math.sin(angle)
                    # Conservative rail rectangle bounds (not merely rounded corners).
                    for x in (-g['width']/2,g['width']/2):
                        for y in (-g['height']/2,g['height']/2):
                            self.assertTrue(0<=32+x*co-y*si<=64 and 0<=cy+x*si+y*co<=64,(style,row,step))
                    dx,dy=g['x']-32,g['y']-cy
                    x,y=32+dx*co-dy*si,cy+dx*si+dy*co;r=cm.K*g['scale']
                    self.assertTrue(r<=x<=64-r and r<=y<=64-r,(style,row,step))
    def test_each_motion_has_distinct_character(self):
        self.assertGreater(cm.geometry('cascade',.4,0)['t'],cm.geometry('cascade',.4,1)['t'])
        self.assertGreater(cm.geometry('magnet',.82,0)['t'],1)
        self.assertLess(cm.geometry('orbit',.5,0)['y'],20.1952)
        self.assertLess(cm.geometry('fold',.5,0)['tilt'],-14)
        self.assertLess(cm.geometry('aperture',.5,0)['width'],30)
        self.assertGreater(cm.geometry('signal',.3,0)['trace'],0)
    def test_no_new_render_timer_canvas_or_shader(self):
        qml=patches.qml('ParsMotionControl.qml').decode()
        for forbidden in ('Canvas {','ShaderEffect {','Timer {','layer.enabled: true','grabToImage('):self.assertNotIn(forbidden,qml)
        self.assertIn('readControlStyle: true',qml)
        self.assertIn('FrameAnimation {',qml)
        self.assertNotIn('NumberAnimation {',qml)
        self.assertIn('motionClock.running = false',qml)
        self.assertIn('motionClock.running = true',qml)
        self.assertIn('elapsedTime * 1000 / duration',qml)
        self.assertIn('Math.abs(target-progress)',qml);self.assertIn('prefs.duration(',qml)
        self.assertIn('motionFrom = progress',qml);self.assertIn('motionTo = target',qml)
        prefs=patches.qml('ParsMotionPrefs.qml').decode()
        self.assertIn('property bool readControlStyle: false',prefs)
        self.assertIn('readControlStyle && prefs.visible',prefs)

    def test_click_motion_uses_render_clock_and_reverses_from_current_phase(self):
        qml=patches.qml('ParsMotionControl.qml').decode()
        self.assertIn('var continuing = motionClock.running',qml)
        self.assertIn('motionFrom = progress',qml)
        self.assertIn('motionTo = target',qml)
        self.assertIn('art.progress = art.motionFrom + (art.motionTo - art.motionFrom) * phase',qml)
        self.assertIn('if (phase >= 1)',qml)
        self.assertIn('PARS_MOTION_CONTROL_MOTION frames=',qml)
        self.assertIn('smoothFrameTime * 1000',qml)
        self.assertIn('if (!initialized || waveReplica) return',qml)
        self.assertIn('deferAppearanceRead: motionClock.running',qml)
        self.assertNotIn('Timer {',qml)
        self.assertNotIn('NumberAnimation {',qml)

    def test_live_replica_reuses_geometry_without_polling(self):
        qml=patches.qml('ParsMotionControl.qml').decode()
        for marker in ('polling: !art.waveReplica','mirrorSource.upperPose','mirrorSource.lowerPose','mirrorSource.progress','mirrorSource.activeStyle','mirrorSource.mixedInk','if (!initialized || waveReplica) return','scale:row.pose.scale','deferAppearanceRead: motionClock.running'):
            self.assertIn(marker,qml)
        wave=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('controlSource:v.controlSource || null','slot.controlSource || slot.liveArtwork','q.controlSource || q.liveArtwork','mirrorSource: copy.controlSource','v.controlSource===other.controlSource'):
            self.assertIn(marker,wave)
        self.assertIn('system/'+patches.PANEL+'ParsMotionControl.qml',patches.allowed_keys())
