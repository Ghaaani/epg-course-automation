import io, tempfile, unittest, hashlib
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import ai_thumbnail as ai, core
from test_core import sample

class TestAIThumbnail(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        self.state={'plan':sample(),'files':[{'n':1},{'n':2}], 'thumbnail_file':'EPG_thumbnail_AI.jpg'}
        self.final=self.folder/'EPG_thumbnail_AI.jpg'
        self.final.write_bytes(b'original approved')
        core.save(self.folder,self.state)
        buff=io.BytesIO(); Image.new('RGB',(2048,1152),'#335577').save(buff,'JPEG')
        self.raw=buff.getvalue()
    def tearDown(self):self.tmp.cleanup()
    def generate(self):
        jpeg=ai.thumbnail.normalized_jpeg(self.raw)
        path=self.folder/ai.PENDING
        path.write_bytes(jpeg)
        self.state['ai_thumbnail_pending']={'plan_hash':ai.plan_hash(self.state),'sha256':hashlib.sha256(jpeg).hexdigest(),'model':'codex_builtin'}
        core.save(self.folder,self.state)
        return path
    def test_generate_approval_persistence(self):
        candidate=self.generate()
        self.assertEqual(self.final.read_bytes(),b'original approved')
        self.state=core.load(self.folder)
        self.assertTrue(self.state['ai_thumbnail_pending'])
        self.assertNotIn('secret-test',(self.folder/core.STATE).read_text())
        with Image.open(candidate) as im:self.assertEqual(im.size,(1600,900))
        ai.approve(self.folder,self.state)
        self.assertEqual(self.final.read_bytes(),candidate.read_bytes())
        self.assertNotIn('ai_thumbnail_pending',core.load(self.folder))
    def test_tamper(self):
        p=self.generate(); p.write_bytes(b'invalid')
        with self.assertRaises(ValueError):ai.approve(self.folder,self.state)
        self.assertEqual(self.final.read_bytes(),b'original approved')
    def test_plan_change(self):
        self.generate(); self.state['plan']['title']='Different'
        with self.assertRaises(ValueError):ai.approve(self.folder,self.state)
    def test_discard(self):
        self.generate(); ai.discard(self.folder,self.state)
        self.assertEqual(self.final.read_bytes(),b'original approved')
        self.assertNotIn('ai_thumbnail_pending',core.load(self.folder))
    def test_invalid_manual_image_keeps_approved_file(self):
        with self.assertRaises(Exception):core.import_thumbnail(self.folder,self.state,b'not image')
        self.assertNotIn('ai_thumbnail_pending',self.state)
        self.assertEqual(self.final.read_bytes(),b'original approved')
