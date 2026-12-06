"""All interactive icon assets are vector; native preflight verifies Qt decode."""
import hashlib,json,re,unittest,xml.etree.ElementTree as ET
from pars_motion.sddm import BUNDLE,THEMES
class SddmVectorTests(unittest.TestCase):
    def test_vector_assets_and_scaled_decode(self):
        manifest=json.loads((BUNDLE/'manifest.json').read_text())
        for slug in THEMES:
            root=BUNDLE/'themes'/slug; main=(root/'Main.qml').read_text()
            self.assertIn('component ParsGlyph: Image',main)
            self.assertIn('Math.max(1, root.designScale) * 2',main)
            self.assertIn('powerButton.asset + ".svg"',main)
            self.assertNotRegex(main,r'assets/(power|reboot|sleep|eye|eye-off|lock|monitor|keyboard|person)\.png')
            assets=manifest['themes'][slug]['added_files'];self.assertEqual(len(assets),10)
            for name,digest in assets.items():
                path=root/name;self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
                xml=ET.parse(path).getroot();self.assertEqual(xml.attrib['viewBox'],'0 0 24 24');self.assertEqual(xml.attrib['stroke'],'#e9f1f2')
                self.assertTrue(all(node.tag.rsplit('}',1)[-1] in ('svg','path','rect','circle') for node in xml.iter()))
            self.assertNotIn('anchors.fill: statusLine',main)
        self.assertIn('glyph.status===Image.Ready',(BUNDLE/'native-test.qmlpart').read_text())
