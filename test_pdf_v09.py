"""Offline testing for paired courses and safe direct PDF import."""
import hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch

import core, epg
from test_core import sample


class PairedCourseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        self.videos=self.folder/"videos";self.videos.mkdir()
        self.pdfs=self.folder/"pdfs";self.pdfs.mkdir()
        self.names=["Chapter 01 - Trade contracts","Chapter 02 - Transport documents","Chapter 03 - International carriage"]
        for n in reversed(self.names):
            (self.videos/(n+".mp4")).write_bytes(n.encode())
            (self.pdfs/(n+".pdf")).write_bytes(b"%PDF-1.7\n"+n.encode())
        (self.pdfs/"Unrelated fleet management.pdf").write_bytes(b"%PDF-1.7\nextra")
    def tearDown(self):self.tmp.cleanup()

    def paired_state(self):
        state=core.scan_course(self.folder);state["language"]="en"
        p=sample()
        p["chapters"]=[{"title":name,"description":"Description","videos":[{"n":i,"title":name.split(" - ",1)[1]}]} for i,name in enumerate(self.names,1)]
        state["plan"]=core.parse_plan(json.dumps(p),len(self.names),paired=True)
        return state

    def test_exact_matching_order_and_extra(self):
        state=self.paired_state()
        self.assertEqual(state["mode"],"video_pdf")
        self.assertEqual([f["original"] for f in state["files"]],["videos/"+n+".mp4" for n in self.names])
        self.assertEqual([f["original"] for f in state["pdfs"]],["pdfs/"+n+".pdf" for n in self.names])
        self.assertEqual(state["excluded_pdfs"],["pdfs/Unrelated fleet management.pdf"])
        self.assertEqual(list(core.pdf_sources(self.folder,state)),[1,2,3])
        self.assertIsNone(core.numbering_warning(state["files"]))

    def test_three_digits_and_case_insensitive(self):
        (self.pdfs/(self.names[0]+".pdf")).rename(self.pdfs/(self.names[0].upper()+".PDF"))
        self.assertEqual(len(core.scan_course(self.folder)["pdfs"]),3)

    def test_same_number_different_title_is_not_accepted(self):
        (self.pdfs/(self.names[0]+".pdf")).rename(self.pdfs/"Chapter 01 - Different topic.pdf")
        with self.assertRaisesRegex(ValueError,"introuvable"):core.scan_course(self.folder)

    def test_duplicate_pdf_is_rejected(self):
        # On Windows the case-insensitive filesystem cannot represent these
        # distinct entries; Linux regression test verifies fail-closed behavior.
        path=self.pdfs/(self.names[0].upper()+".PDF")
        if path.exists():self.skipTest("Case-insensitive filesystem")
        path.write_bytes(b"%PDF-1.7\nother")
        with self.assertRaisesRegex(ValueError,"Plusieurs PDF"):core.scan_course(self.folder)

    def test_invalid_pdf_rejected(self):
        (self.pdfs/(self.names[0]+".pdf")).write_bytes(b"not a pdf")
        with self.assertRaisesRegex(ValueError,"non reconnu"):core.scan_course(self.folder)

    def test_changed_pdf_same_size_rejected(self):
        state=self.paired_state()
        path=self.pdfs/(self.names[1]+".pdf")
        data=path.read_bytes();path.write_bytes(data[:-1]+b"!")
        with self.assertRaisesRegex(ValueError,"modifié"):core.pdf_sources(self.folder,state)

    def test_path_traversal_rejected(self):
        state=self.paired_state();state["pdfs"][0]["original"]="../"+self.names[0]+".pdf"
        with self.assertRaises(ValueError):core.pdf_sources(self.folder,state)

    def test_plan_requires_single_video_per_chapter(self):
        p=sample()
        p["chapters"][0]["videos"].append({"n":3,"title":"Another"})
        with self.assertRaisesRegex(ValueError,"un chapitre par vidéo"):
            core.parse_plan(json.dumps(p),3,paired=True)

    def test_english_paired_prompt(self):
        state=self.paired_state()
        prompt=core.prompt(state["files"],"en",True)
        self.assertIn("exactly one chapter per video",prompt)
        self.assertIn("All generated content must be in English",prompt)
        self.assertNotIn("Write concise natural French",prompt)

    def test_no_pdf_copied_to_drive_preparation(self):
        state=self.paired_state()
        out=core.prepare(self.folder,state)
        self.assertEqual(len(list(out.iterdir())),3)
        self.assertTrue(all(p.suffix==".mp4" for p in out.iterdir()))
        self.assertEqual(len(list(self.pdfs.iterdir())),4)
        self.assertEqual(len(list(self.videos.iterdir())),3)
        self.assertEqual(core.load(self.folder)["mode"],"video_pdf")

    def test_epg_plan_pairs_and_keys(self):
        state=self.paired_state();p=epg.import_plan(state)
        self.assertEqual([len(c["videos"]) for c in p["chapters"]],[2,2,2])
        self.assertEqual([epg.resource_key(v) for _,_,v in core.plan_rows(p)],[1,"pdf:1",2,"pdf:2",3,"pdf:3"])
        self.assertEqual(epg.resource_title(p["chapters"][0]["videos"][1]),"001 - PDF - Trade contracts")
        self.assertEqual(len(state["plan"]["chapters"][0]["videos"]),1)

    def test_end_to_end_import_sequence_simulated(self):
        state=self.paired_state()
        url=epg.BASE+"/admin/modules/42";state["module_url"]=url
        for f in state["files"]:f["src"]="https://drive.google.com/file/d/mock"+str(f["n"])+"/preview"
        thumb=self.folder/"thumb.png";thumb.write_bytes(b"mock")
        counts=Mock();counts.count.return_value=3
        reports=[{"Ressources reconnues":2,"Attendues":2} for _ in self.names]
        with patch("playwright.sync_api.sync_playwright"),patch("epg.inspect_module",return_value=reports),patch("epg.add_chapter") as add_chapter,patch("epg.preflight_pdf") as preflight,patch("epg.add_resource",side_effect=lambda page,url,p,c,v,*args: "metadata" if v.get("kind")=="pdf" else True) as add_resource,patch("epg.link",return_value=counts),patch("epg.text_exact",return_value=counts):
            self.assertEqual(epg.import_epg(self.folder,state,thumb),url)
        self.assertEqual(add_chapter.call_count,3)
        preflight.assert_called_once()
        self.assertEqual(add_resource.call_count,6)
        for i,call in enumerate(add_resource.call_args_list):
            v,src,position=call.args[4:7]
            if i%2:
                self.assertEqual(v["kind"],"pdf");self.assertEqual(Path(src).suffix,".pdf");self.assertEqual(position,2)
            else:
                self.assertNotIn("kind",v);self.assertTrue(src.endswith("/preview"));self.assertEqual(position,1)
        self.assertEqual(len(state["epg_verified"]),6)
        self.assertTrue(state["epg_complete"])
        self.assertEqual(state["pdf_verification"],{"1":"metadata","2":"metadata","3":"metadata"})
        self.assertTrue(state["epg_verified"]["pdf:1"].startswith("metadata; sha256 local:"))

    def test_cannot_inject_pdf_kind_from_plan(self):
        state=self.paired_state()
        state["plan"]["chapters"][0]["videos"][0]["kind"]="pdf"
        self.assertNotIn("kind",epg.import_plan(state)["chapters"][0]["videos"][0])

    def test_flat_video_only_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/"001 - video.mp4").write_bytes(b"video")
            state=core.scan_course(folder)
            self.assertNotIn("pdfs",state)
            self.assertEqual(core.pdf_sources(folder,state),{})
            state["plan"]=sample()
            self.assertIs(epg.import_plan(state),state["plan"])


class NativePDFTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"chapter.pdf";self.path.write_bytes(b"%PDF-1.7\nexample")
    def tearDown(self):self.tmp.cleanup()
    def make_form(self, options, selected="pdf"):
        form=Mock();control=Mock();control.locator.return_value.evaluate_all.return_value=options
        control.input_value.return_value=selected
        return form,control

    def test_native_option_only(self):
        form,control=self.make_form([{"value":"external_link","text":"Lien externe"},{"value":"pdf","text":"PDF"}])
        with patch("epg.field",return_value=control):
            self.assertEqual(epg.pdf_type_option(form,True),"pdf")
            control.select_option.assert_called_once_with("pdf")
            epg.pdf_type_option(form)
            control.input_value.return_value="external_link"
            with self.assertRaisesRegex(RuntimeError,"type PDF natif"):epg.pdf_type_option(form)

    def test_unknown_type_stops(self):
        form,control=self.make_form([{"value":"external_link","text":"Lien externe"},{"value":"image","text":"Image"}])
        with patch("epg.field",return_value=control):
            with self.assertRaisesRegex(RuntimeError,"non reconnu"):epg.pdf_type_option(form,True)
        control.select_option.assert_not_called()

    def test_link_allowlist(self):
        form=Mock();form.locator.return_value.evaluate_all.return_value=[
            {"href":"/storage/resources/chapter.pdf","text":"Fichier actuel","download":False},
            {"href":"https://other.example/evil.pdf","text":"Fichier actuel","download":True},
            {"href":"/admin/modules/1/publish/evil.pdf","text":"Fichier actuel","download":True},
            {"href":"/admin/modules/1","text":"Retour","download":False}]
        self.assertEqual(epg.pdf_file_links(form,epg.BASE+"/admin/resources/7/edit"),[epg.BASE+"/storage/resources/chapter.pdf"])

    def test_byte_verification_and_wrong_bytes(self):
        page=Mock();page.url=epg.BASE+"/admin/resources/7/edit"
        response=page.request.get.return_value;response.status=200
        response.body.return_value=self.path.read_bytes()
        with patch("epg.pdf_file_links",return_value=[epg.BASE+"/storage/chapter.pdf"]):
            epg.confirm_pdf_bytes(page,Mock(),self.path)
            response.dispose.assert_called_once()
            response.body.return_value=b"%PDF-1.7\nEXAMPLE"
            with self.assertRaisesRegex(RuntimeError,"ne correspond pas"):epg.confirm_pdf_bytes(page,Mock(),self.path)

    def test_missing_file_link_stops_without_fetch(self):
        page=Mock();page.url=epg.BASE+"/admin/resources/7/edit"
        with patch("epg.pdf_file_links",return_value=[]):
            with self.assertRaisesRegex(RuntimeError,"non identifiable"):epg.confirm_pdf_bytes(page,Mock(),self.path)
        page.request.get.assert_not_called()

    def test_native_upload_uses_file_and_pending_key(self):
        folder=self.path.parent;state={"files":[]}
        v={"n":1,"title":"Trade contracts","kind":"pdf"};chapter={"title":"Chapter 1","videos":[{"n":1,"title":"Trade contracts"},v]}
        file_input=Mock();page=Mock();form=Mock();submit=Mock()
        def check_submit(*_):
            self.assertEqual(core.load(folder)["pending_resource"],"pdf:1")
        submit.side_effect=check_submit
        with patch("epg.module_page"),patch("epg.verify_resource",side_effect=[False,True]),patch("epg.chapter_card",return_value=Mock()),patch("epg.chapter_inventory",return_value=["001 - Trade contracts"]),patch("epg.uniq",return_value=Mock()),patch("epg.form_for",return_value=form),patch("epg.fill") as fill,patch("epg.pdf_type_option"),patch("epg.pdf_upload_field",return_value=file_input),patch("epg.submit",submit),patch("epg.select") as select:
            epg.add_resource(page,epg.BASE+"/admin/modules/1",sample(),chapter,v,self.path,2,folder,state)
        file_input.set_input_files.assert_called_once_with(str(self.path))
        select.assert_not_called()
        self.assertNotIn("pending_resource",state)
        self.assertEqual(fill.call_args_list[-1].args[-2],2)

    def test_uncertain_pdf_is_not_recreated(self):
        folder=self.path.parent;state={"pending_resource":"pdf:1"}
        v={"n":1,"title":"Trade contracts","kind":"pdf"}
        with patch("epg.module_page"),patch("epg.verify_resource",return_value=False),patch("epg.submit") as submit:
            with self.assertRaisesRegex(RuntimeError,"uncertain"):
                epg.add_resource(Mock(),epg.BASE+"/admin/modules/1",sample(),{"title":"Chapter 1","videos":[v]},v,self.path,2,folder,state)
        submit.assert_not_called()

if __name__=="__main__":unittest.main()
