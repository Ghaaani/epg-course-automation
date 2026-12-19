"""Regression tests for screenshot-calibrated PDF confirmation and ordering."""
import tempfile, unittest
from pathlib import Path
from unittest.mock import Mock,patch
import core,epg
from test_core import sample

class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"02_Compresseurs_frigorifiques.pdf"
        with self.path.open("wb") as f:
            f.write(b"%PDF-1.7\n")
            f.truncate(1_900_000)
    def tearDown(self):self.tmp.cleanup()
    def form(self,value,count=1):
        f=Mock();hits=f.get_by_text.return_value
        hits.count.return_value=count;hits.inner_text.return_value=value
        return f
    def test_visible_filename_and_size(self):
        f=self.form(self.path.name+" (1.9 Mo)")
        self.assertEqual(epg.confirm_pdf_metadata(f,self.path),"metadata")
        self.assertIsNotNone(f.get_by_text.call_args.args[0].fullmatch(self.path.name+" (1.9 Mo)"))
    def test_french_decimal_and_binary(self):
        for size,amount,unit in [(124*1024,"124","Ko"),(124000,"124","Ko"),(1992294,"1,9","Mo"),(1024,"1","Kio"),(14,"14","octets")]:
            self.assertTrue(epg.displayed_size_matches(amount,unit,size))
    def test_wrong_file_rejected(self):
        f=self.form("different.pdf (1.9 Mo)",count=0)
        with self.assertRaisesRegex(RuntimeError,"non confirmés"):epg.confirm_pdf_metadata(f,self.path)
    def test_duplicate_label_rejected(self):
        f=self.form(self.path.name+" (1.9 Mo)",count=2)
        with self.assertRaisesRegex(RuntimeError,"non confirmés"):epg.confirm_pdf_metadata(f,self.path)
    def test_wrong_size_rejected(self):
        f=self.form(self.path.name+" (3.5 Mo)")
        with self.assertRaisesRegex(RuntimeError,"différente"):epg.confirm_pdf_metadata(f,self.path)
    def test_no_link_uses_metadata_not_hash(self):
        page=Mock();page.url=epg.BASE+"/admin/resources/2/edit"
        f=self.form(self.path.name+" (1.9 Mo)")
        with patch("epg.pdf_file_links",return_value=[]):
            self.assertEqual(epg.confirm_pdf_saved(page,f,self.path),"metadata")
        page.request.get.assert_not_called()
    def test_failed_hash_does_not_fall_back_to_metadata(self):
        page=Mock();page.url=epg.BASE+"/admin/resources/2/edit"
        with patch("epg.pdf_file_links",return_value=[epg.BASE+"/storage/x.pdf"]),patch("epg.confirm_pdf_bytes",side_effect=RuntimeError("bad hash")),patch("epg.confirm_pdf_metadata") as meta:
            with self.assertRaisesRegex(RuntimeError,"bad hash"):epg.confirm_pdf_saved(page,Mock(),self.path)
        meta.assert_not_called()

class OrderTests(unittest.TestCase):
    def test_video_first(self):
        epg.verify_pair_order(["v","p"],["v","p"],{"v":"/video/edit","p":"/pdf/edit"},["/chapter/edit","/video/edit","/pdf/edit"],"Chapter")
    def test_pdf_first_stops(self):
        with self.assertRaisesRegex(RuntimeError,"Ordre incorrect"):
            epg.verify_pair_order(["v","p"],["v","p"],{"v":"/video/edit","p":"/pdf/edit"},["/chapter/edit","/pdf/edit","/video/edit"],"Chapter")
    def test_existing_pdf_without_video_stops(self):
        with self.assertRaisesRegex(RuntimeError,"PDF présent avant"):
            epg.verify_pair_order(["v","p"],["p"],{"p":"/pdf/edit"},["/chapter/edit","/pdf/edit"],"Chapter")
    def test_video_only_intermediate_ok(self):
        epg.verify_pair_order(["v","p"],["v"],{"v":"/video/edit"},["/chapter/edit","/video/edit"],"Chapter")
    def test_ambiguous_order_stops(self):
        with self.assertRaisesRegex(RuntimeError,"impossible"):
            epg.verify_pair_order(["v","p"],["v","p"],{"v":"/x","p":"/x"},["/x","/x"],"Chapter")
    def test_never_submit_pdf_before_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            v={"n":1,"title":"Trade","kind":"pdf"}
            c={"title":"Chapter 1","videos":[{"n":1,"title":"Trade"},v]}
            with patch("epg.module_page"),patch("epg.verify_resource",return_value=False),patch("epg.chapter_card",return_value=Mock()),patch("epg.chapter_inventory",return_value=[]),patch("epg.submit") as submit:
                with self.assertRaisesRegex(RuntimeError,"vidéo doit être enregistrée"):
                    epg.add_resource(Mock(),epg.BASE+"/admin/modules/1",sample(),c,v,Path(tmp)/"chapter.pdf",2,tmp,{})
            submit.assert_not_called()
    def test_import_stops_after_pdf_if_visible_order_wrong(self):
        with tempfile.TemporaryDirectory() as tmp:
            v={"n":1,"title":"Trade","kind":"pdf"}
            c={"title":"Chapter 1","videos":[{"n":1,"title":"Trade"},v]}
            state={}
            with patch("epg.module_page"),patch("epg.verify_resource",side_effect=[False,"metadata"]),patch("epg.chapter_card",return_value=Mock()),patch("epg.chapter_inventory",side_effect=[["001 - Trade"],RuntimeError("Ordre incorrect")]),patch("epg.uniq",return_value=Mock()),patch("epg.form_for"),patch("epg.fill"),patch("epg.pdf_type_option"),patch("epg.pdf_upload_field"),patch("epg.submit"):
                with self.assertRaisesRegex(RuntimeError,"Ordre incorrect"):
                    epg.add_resource(Mock(),epg.BASE+"/admin/modules/1",sample(),c,v,Path(tmp)/"chapter.pdf",2,tmp,state)
            self.assertEqual(state["pending_resource"],"pdf:1")
    def test_oversize_pdf_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/"videos").mkdir();(folder/"pdfs").mkdir()
            (folder/"videos"/"Chapter 01 - Trade.mp4").write_bytes(b"video")
            with (folder/"pdfs"/"Chapter 01 - Trade.pdf").open("wb") as f:
                f.write(b"%PDF-1.7\n");f.truncate(core.PDF_MAX_BYTES+1)
            with self.assertRaisesRegex(ValueError,"20 Mo"):core.scan_course(folder)
if __name__=="__main__":unittest.main()
