"""V0.14 offline one-click and uncertain-save recovery tests."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from PIL import Image
from playwright.sync_api import TimeoutError
import core, epg, workflow, codex_ai
from locks import exclusive
from test_core import sample

class OneClickTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.folder=Path(self.temp.name)
        self.state={"files":[{"n":1,"original":"001 - A.mp4"},{"n":2,"original":"002 - B.mp4"}],"language":"en"}
    def tearDown(self):self.temp.cleanup()

    def test_one_click_generates_cover_prompt_and_imports(self):
        order=[]
        def step(name):
            return lambda *a,**kw:order.append(name)
        with patch.object(codex_ai,"generate_plan",return_value=sample()) as generate,patch.object(core,"prepare",side_effect=step("prepare")),patch.object(core,"upload",side_effect=step("upload")),patch.object(core,"share",side_effect=step("share")),patch.object(epg,"import_epg",side_effect=step("import")) as importer:
            self.assertEqual(workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None),"complete")
            generate.assert_called_once()
            self.assertEqual(importer.call_args.args[2],self.folder/"EPG_thumbnail.png")
        self.assertEqual(order,["prepare","upload","share","import"])
        self.assertEqual(self.state["thumbnail_origin"],"local")
        with Image.open(self.folder/"EPG_thumbnail.png") as img:
            self.assertEqual(img.size,(1600,900))
            self.assertLess((self.folder/"EPG_thumbnail.png").stat().st_size,5_000_000)
        self.assertIn("ENGLISH",(self.folder/"EPG_thumbnail_prompt.txt").read_text(encoding="utf-8"))

    def test_existing_manual_image_retained_and_pending_ignored(self):
        self.state["plan"]=sample()
        raw=io.BytesIO()
        Image.new("RGB",(1600,900),"green").save(raw,"PNG")
        image=core.import_thumbnail(self.folder,self.state,raw.getvalue())
        before=image.read_bytes()
        self.state["ai_thumbnail_pending"]={"file":"old_proposal.jpg"}
        with patch.object(core,"make_thumbnail") as make,patch.object(core,"prepare"),patch.object(core,"upload"),patch.object(core,"share"),patch.object(epg,"import_epg") as imp:
            workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None)
            make.assert_not_called()
            self.assertEqual(imp.call_args.args[2],image)
        self.assertEqual(before,image.read_bytes())
        self.assertNotIn("ai_thumbnail_pending",self.state)

    def test_interruption_reuses_saved_plan_and_image(self):
        with patch.object(codex_ai,"generate_plan",return_value=sample()) as generate,patch.object(core,"prepare"),patch.object(core,"upload",side_effect=[RuntimeError("network"),None]),patch.object(core,"share"),patch.object(epg,"import_epg"):
            with self.assertRaisesRegex(RuntimeError,"network"):
                workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None)
            state=core.load(self.folder)
            before=(self.folder/"EPG_thumbnail.png").read_bytes()
            with patch.object(core,"make_thumbnail") as make:
                self.assertEqual(workflow.run(self.folder,state,"Cours:PlateformeEPG","",lambda s:None),"complete")
                make.assert_not_called()
            generate.assert_called_once()
            self.assertEqual(before,(self.folder/"EPG_thumbnail.png").read_bytes())

    def test_course_lock_blocks_second_session_and_releases(self):
        path=self.folder/".epg-course.lock"
        with exclusive(path):
            with self.assertRaisesRegex(RuntimeError,"déjà"):
                with exclusive(path):pass
        with exclusive(path):pass

class TimeoutTests(unittest.TestCase):
    def test_timeout_confirmed_or_locked_without_duplicate_post(self):
        for result in ["metadata",False]:
            with self.subTest(result=result),tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)
                pdf=folder/"test.pdf";pdf.write_bytes(b"%PDF-")
                state={"files":[]}
                v={"n":1,"title":"Trade contracts","kind":"pdf"}
                chapter={"title":"Chapter 1","videos":[{"n":1,"title":"Trade contracts"},v]}
                page=Mock()
                page.wait_for_url.side_effect=TimeoutError("slow redirect")
                with patch("epg.module_page"),patch("epg.verify_resource",side_effect=[False,result]),patch("epg.chapter_card",return_value=Mock()),patch("epg.chapter_inventory",return_value=["001 - Trade contracts"]),patch("epg.uniq",return_value=Mock()),patch("epg.form_for",return_value=Mock()),patch("epg.fill"),patch("epg.pdf_type_option"),patch("epg.pdf_upload_field",return_value=Mock()),patch("epg.submit",side_effect=TimeoutError("slow upload")) as submit:
                    args=(page,epg.BASE+"/admin/modules/1",sample(),chapter,v,pdf,2,folder,state)
                    if result:
                        self.assertEqual(epg.add_resource(*args),"metadata")
                        self.assertNotIn("pending_resource",core.load(folder))
                    else:
                        with self.assertRaisesRegex(RuntimeError,"aucun second envoi"):
                            epg.add_resource(*args)
                        self.assertEqual(core.load(folder)["pending_resource"],"pdf:1")
                    submit.assert_called_once()

if __name__=="__main__":unittest.main()
