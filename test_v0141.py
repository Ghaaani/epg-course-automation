"""Regression tests for the previously blocked resume of an uncertain PDF."""
import tempfile
import unittest
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import Mock, patch
import core, epg
from test_core import sample

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        self.pdf=self.folder/"test.pdf";self.pdf.write_bytes(b"%PDF-test")
        self.v={"n":1,"title":"Trade contracts","kind":"pdf"}
        self.c={"title":"Chapter 1","videos":[{"n":1,"title":"Trade contracts"},self.v]}
        self.url=epg.BASE+"/admin/modules/1"
        self.page=Mock()
        self.state={"pending_resource":"pdf:1","epg_verified":{"1":"existing-video"}}
        self.args=(self.page,self.url,sample(),self.c,self.v,self.pdf,2,self.folder,self.state)
    def tearDown(self):self.tmp.cleanup()

    def mocks(self, stack, verification, inventories, submit=None):
        stack.enter_context(patch("epg.module_page"))
        stack.enter_context(patch("epg.verify_resource",side_effect=verification))
        absence=stack.enter_context(patch("epg.absent_resource_inventory",side_effect=inventories))
        stack.enter_context(patch("epg.chapter_card",return_value=Mock()))
        stack.enter_context(patch("epg.chapter_inventory",return_value=["001 - Trade contracts"]))
        stack.enter_context(patch("epg.uniq",return_value=Mock()))
        stack.enter_context(patch("epg.form_for",return_value=Mock()))
        stack.enter_context(patch("epg.fill"))
        stack.enter_context(patch("epg.pdf_type_option"))
        stack.enter_context(patch("epg.pdf_upload_field",return_value=Mock()))
        post=stack.enter_context(patch("epg.submit",side_effect=submit))
        sleep=stack.enter_context(patch("epg.time.sleep"))
        return absence,post,sleep

    def test_legacy_pending_missing_retries_once_after_two_checks(self):
        def on_submit(*args):
            stored=core.load(self.folder)
            self.assertEqual(stored["pending_resource"],"pdf:1")
            self.assertIsInstance(stored["pending_resource_at"],float)
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False,"metadata"],[True,True],on_submit)
            self.assertEqual(epg.add_resource(*self.args,retry_pending=True),"metadata")
            self.assertEqual(absent.call_count,2)
            sleep.assert_called_once_with(30)
            post.assert_called_once()
        self.assertNotIn("pending_resource",core.load(self.folder))
        self.assertNotIn("pending_resource_at",self.state)

    def test_late_appearance_is_reconciled_without_post(self):
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False,"metadata"],[True,False])
            self.assertEqual(epg.add_resource(*self.args,retry_pending=True),"metadata")
            self.assertEqual(absent.call_count,2)
            post.assert_not_called()
        self.assertNotIn("pending_resource",self.state)

    def test_failed_retry_is_not_resent_again(self):
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False,False],[True,True])
            with self.assertRaisesRegex(RuntimeError,"aucun second envoi"):
                epg.add_resource(*self.args,retry_pending=True)
            post.assert_called_once()
        self.assertEqual(core.load(self.folder)["pending_resource"],"pdf:1")

    def test_unknown_inventory_stops_and_keeps_guard(self):
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False],[True,RuntimeError("Inventaire ambigu")])
            with self.assertRaisesRegex(RuntimeError,"Inventaire ambigu"):
                epg.add_resource(*self.args,retry_pending=True)
            post.assert_not_called()
        self.assertEqual(self.state["pending_resource"],"pdf:1")

    def test_different_pending_key_not_retried(self):
        self.state["pending_resource"]="pdf:2"
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False],[])
            with self.assertRaisesRegex(RuntimeError,"uncertain"):
                epg.add_resource(*self.args,retry_pending=True)
            absent.assert_not_called();post.assert_not_called()

    def test_previously_confirmed_but_missing_not_recreated(self):
        self.state["epg_verified"]["pdf:1"]="metadata:old"
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False],[])
            with self.assertRaisesRegex(RuntimeError,"autrefois confirmée"):
                epg.add_resource(*self.args,retry_pending=True)
            absent.assert_not_called();post.assert_not_called()

    def test_recent_pending_honors_cooldown(self):
        self.state["pending_resource_at"]=1000.0
        with ExitStack() as stack:
            absent,post,sleep=self.mocks(stack,[False,"metadata"],[True,False])
            stack.enter_context(patch("epg.time.time",return_value=1030.0))
            self.assertEqual(epg.add_resource(*self.args,retry_pending=True),"metadata")
            sleep.assert_called_once_with(150)
            post.assert_not_called()

    def test_inventory_rejects_unknown_resource_edit_link(self):
        card=Mock();row=Mock();control=Mock()
        control.get_attribute.return_value="/admin/resources/11/edit"
        editlinks=Mock()
        with patch("epg.inspect_module"),patch("epg.chapter_card",return_value=card),patch("epg.chapter_inventory",return_value=["001 - Trade contracts"]),patch("epg.title_occurrences") as occurrences,patch("epg.resource_row",return_value=row),patch("epg.uniq",return_value=control),patch("epg.link",return_value=editlinks):
            occurrences.return_value.count.return_value=0
            editlinks.evaluate_all.return_value=["/admin/chapters/2/edit","/admin/resources/11/edit"]
            self.assertTrue(epg.absent_resource_inventory(self.page,self.url,sample(),self.c,self.v))
            editlinks.evaluate_all.return_value=["/admin/resources/11/edit","/admin/resources/12/edit"]
            with self.assertRaisesRegex(RuntimeError,"non identifié"):
                epg.absent_resource_inventory(self.page,self.url,sample(),self.c,self.v)

if __name__=="__main__":unittest.main()
