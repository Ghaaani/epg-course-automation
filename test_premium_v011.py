import io, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import core, codex_ai, ai_thumbnail, workflow
from test_core import sample

def bitmap(size=(1600,900),color='blue'):
    b=io.BytesIO();Image.new('RGB',size,color).save(b,'PNG');return b.getvalue()

class PremiumTests(unittest.TestCase):
    def test_manual_prompt_preserves_english_and_context(self):
        import thumbnail
        prompt=thumbnail.prompt(sample(),2,'en','Blue and orange')
        for term in ('ENGLISH','Formation de test','Blue and orange','logo officiel','référence','Objectifs'):
            self.assertIn(term,prompt)
        self.assertIn('FRANÇAIS',thumbnail.prompt(sample(),2))
    def test_preview_does_not_replace_existing(self):
        import thumbnail
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td); state={'plan':sample(),'files':[{'n':1},{'n':2}]}
            old=core.import_thumbnail(folder,state,bitmap(color='orange'))
            before=old.read_bytes()
            thumbnail.normalized_jpeg(bitmap(color='blue'))
            self.assertEqual(before,old.read_bytes())
            core.import_thumbnail(folder,state,bitmap(color='blue'))
            self.assertNotEqual(before,old.read_bytes())
    def test_missing_or_invalid_saved_image_is_not_ready(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td); state={'thumbnail_file':'EPG_thumbnail_AI.jpg'}
            self.assertIsNone(workflow.selected_thumbnail(folder,state))
            (folder/state['thumbnail_file']).write_bytes(b'not image')
            self.assertIsNone(workflow.selected_thumbnail(folder,state))
    def test_unselected_old_image_is_not_ready(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td); (folder/'EPG_thumbnail_AI.jpg').write_bytes(bitmap())
            self.assertIsNone(workflow.selected_thumbnail(folder,{}))
    def test_old_local_not_silently_reused(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td); (folder/'EPG_thumbnail.png').write_bytes(bitmap())
            state={'plan':sample(),'files':[{'n':1,'original':'001 - A.mp4'},{'n':2,'original':'002 - B.mp4'}], 'thumbnail_file':'EPG_thumbnail.png','thumbnail_origin':'local'}
            with patch.object(core,'make_thumbnail') as gen,patch.object(core,'prepare') as prep:
                self.assertEqual(workflow.run(folder,state,'Cours:PlateformeEPG','',lambda s:None,allow_local=False,auto_thumbnail=False),workflow.THUMBNAIL_REQUIRED)
                gen.assert_not_called();prep.assert_not_called()
            self.assertEqual(state['thumbnail_file'],'EPG_thumbnail.png')
    def test_explicit_local_reuse(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td); (folder/'EPG_thumbnail.png').write_bytes(bitmap())
            state={'plan':sample(),'files':[{'n':1,'original':'001 - A.mp4'},{'n':2,'original':'002 - B.mp4'}], 'thumbnail_file':'EPG_thumbnail.png','thumbnail_origin':'local'}
            with patch.object(core,'make_thumbnail') as gen,patch.object(core,'prepare'),patch.object(core,'upload'),patch.object(core,'share'),patch.object(workflow.epg,'import_epg') as imp:
                workflow.run(folder,state,'Cours:PlateformeEPG','',lambda s:None,allow_local=True)
                gen.assert_not_called();self.assertEqual(imp.call_args.args[2],folder/'EPG_thumbnail.png')
