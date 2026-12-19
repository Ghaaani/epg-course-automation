"""Regression tests: invalid rclone destination before first successful read."""
import copy, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import core
from test_core import sample

class DestinationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        for i in range(1,3): (self.folder/f"{i:03d} - source.mp4").write_bytes(str(i).encode())
        self.state={"files":core.scan(self.folder),"plan":core.parse_plan(json.dumps(sample()),2)}
        core.prepare(self.folder,self.state)
        self.old_root="epgdrive:PlateformeEPG"
        self.root="Cours 2:PlateformeEPG"
        self.old_target=core.remote_join(self.old_root,core.clean(self.state["plan"]["title"],120))
        self.target=core.remote_join(self.root,core.clean(self.state["plan"]["title"],120))
        self.existing=[]
        for f in self.state["files"]:
            path=self.folder/"EPG_PREPARED"/f["prepared"]
            self.existing.append({"Name":f["prepared"],"Size":path.stat().st_size,"ID":str(f["n"]),"Hashes":{"MD5":core.digest(path)}})
    def tearDown(self):self.tmp.cleanup()
    def legacy(self):
        self.state["remote"]=self.old_target
        self.state["remote_root"]=self.old_root
        core.save(self.folder,self.state)
    def command(self,*args):
        if args==("listremotes",):return "Cours 2:\n"
        if args[0]=="lsjson" and args[1]==self.old_root:
            raise RuntimeError("didn't find section in config file")
        if args==("lsjson",self.root,"--dirs-only"):
            return json.dumps([{"Name":core.clean(self.state["plan"]["title"],120)}])
        if args==("mkdir",self.target):return ""
        if args==("lsjson",self.target,"--files-only","--hash"):
            return json.dumps(self.existing)
        raise AssertionError(args)

    def test_failed_preflight_does_not_record_destination(self):
        old=core.load(self.folder)
        with patch("core.run_rclone",side_effect=self.command) as command,patch("core.copy_batch") as batch:
            with self.assertRaisesRegex(RuntimeError,"section"):
                core.upload(self.folder,self.state,self.old_root)
            batch.assert_not_called()
            command.assert_called_once_with("lsjson",self.old_root,"--dirs-only")
        self.assertEqual(core.load(self.folder),old)
        self.assertNotIn("remote_root",self.state)
        self.assertNotIn("remote_write_started",self.state)

    def test_legacy_invalid_destination_can_reconcile_existing_videos(self):
        self.legacy()
        original=copy.deepcopy(self.state)
        with patch("core.run_rclone",side_effect=self.command),patch("core.copy_batch") as batch:
            self.assertEqual(core.upload(self.folder,self.state,self.root),self.target)
            batch.assert_not_called()
        self.assertEqual(self.state["remote_root"],self.root)
        self.assertEqual(self.state["remote"],self.target)
        self.assertTrue(self.state["remote_write_started"])
        self.assertEqual([f["drive_id"] for f in core.load(self.folder)["files"]],["1","2"])
        backups=list(self.folder.glob(".epg-course.before-drive-correction-*.json"))
        self.assertEqual(len(backups),1)
        self.assertEqual(json.loads(backups[0].read_text(encoding="utf-8")),original)

    def test_wrong_new_destination_does_not_replace_legacy(self):
        self.legacy()
        old=copy.deepcopy(self.state)
        def bad(*args):
            if args==("listremotes",):return "Cours 2:"
            raise RuntimeError("new connection unavailable")
        with patch("core.run_rclone",side_effect=bad),patch("core.copy_batch") as batch:
            with self.assertRaisesRegex(RuntimeError,"unavailable"):
                core.upload(self.folder,self.state,self.root)
            batch.assert_not_called()
        self.assertEqual(core.load(self.folder),old)
        self.assertEqual(list(self.folder.glob(".epg-course.before-drive-correction-*.json")),[])

    def test_transfer_attempt_locks_before_mkdir(self):
        def failure(*args):
            if args[0]=="mkdir":raise RuntimeError("network")
            return self.command(*args)
        with patch("core.run_rclone",side_effect=failure):
            with self.assertRaisesRegex(RuntimeError,"network"):
                core.upload(self.folder,self.state,self.root)
        self.assertTrue(core.load(self.folder)["remote_write_started"])
        with patch("core.run_rclone") as r:
            with self.assertRaisesRegex(ValueError,"Conservez"):
                core.upload(self.folder,self.state,self.old_root)
            r.assert_not_called()

    def test_recovery_url_saved_before_possible_write(self):
        self.legacy()
        url="https://platforme.epg.ma/admin/modules/99"
        def failure(*args):
            if args[0]=="mkdir":raise RuntimeError("network")
            return self.command(*args)
        with patch("core.run_rclone",side_effect=failure):
            with self.assertRaisesRegex(RuntimeError,"network"):
                core.upload(self.folder,self.state,self.root,verified_module_url=url)
        self.assertEqual(core.load(self.folder)["module_url"],url)
        self.assertEqual(core.load(self.folder)["remote_root"],self.root)

    def test_known_resource_evidence_prevents_remote_change(self):
        for evidence in ({"module_url":"https://platforme.epg.ma/admin/modules/99"},
                         {"module_attempted":True},{"epg_verified":{"1":"link"}},
                         {"pending_resource":"pdf:1"},{"remote_write_started":True}):
            with self.subTest(evidence=evidence):
                state=dict(self.state,remote=self.old_target,remote_root=self.old_root,**evidence)
                with patch("core.run_rclone") as r:
                    with self.assertRaisesRegex(ValueError,"Conservez"):
                        core.validate_destination_change(state,self.target)
                    r.assert_not_called()
        state=dict(self.state,remote=self.old_target,remote_root=self.old_root)
        state["files"][0]["drive_id"]="confirmed"
        with self.assertRaisesRegex(ValueError,"Conservez"):
            core.validate_destination_change(state,self.target)

    def test_legacy_configured_account_stays_locked(self):
        self.legacy()
        with patch("core.configured_remotes",return_value=["epgdrive:","Cours 2:"]):
            with self.assertRaisesRegex(ValueError,"ancien compte"):
                core.validate_destination_change(self.state,self.target)

    def test_read_aliases_and_suggestion(self):
        with patch("core.run_rclone",return_value="Cours 2:\r\nCours 2:\nExemple:\n"):
            self.assertEqual(core.configured_remotes(),["Cours 2:","Exemple:"])
        self.assertEqual(core.suggested_remote({},["Cours 2:"]),self.root)
        self.assertEqual(core.suggested_remote({},["Cours 2:","Exemple:"]),"")
        self.legacy()
        self.assertEqual(core.suggested_remote(self.state,["Cours 2:"]),self.root)
        self.state["remote_write_started"]=True
        self.assertEqual(core.suggested_remote(self.state,["Cours 2:"]),self.old_root)

if __name__=="__main__":unittest.main()
