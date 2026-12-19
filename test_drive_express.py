"""Synthetic express tests: no real EPG / Drive or AI calls."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

import core
import drive_express as de
import epg

URL = "https://drive.google.com/drive/folders/EXAMPLEfolder123456789"
REMOTE = "EPGDrive:"


def item(n, **kw):
    data = {"Name": f"{n:03d} - EP{n:02d}# Thème {n}.mp4", "Size": 1000+n,
            "ID": f"EXAMPLEVideo0000000{n:03d}", "MimeType": "video/mp4",
            "ModTime": "2026-12-19T09:00:00Z", "IsDir": False}
    data.update(kw)
    return data


def plan(files):
    p = de.manual_template({"files":files})
    p.update(title="Électronique de puissance", code="EPG-EXEMPLE", description="Présentation des convertisseurs.", objectives="Analyser les convertisseurs.")
    return p


class ExpressTests(unittest.TestCase):
    def test_url_is_restricted_to_real_drive_folder(self):
        self.assertEqual(de.parse_folder_url(URL+"?resourcekey=abc_123&usp=sharing"),("EXAMPLEfolder123456789","abc_123"))
        for bad in ["https://evil.test/drive/folders/EXAMPLEfolder123456789", "http://drive.google.com/drive/folders/EXAMPLEfolder123456789", "https://drive.google.com/file/d/EXAMPLEfolder123456789/view", "https://drive.google.com@evil.test/drive/folders/EXAMPLEfolder123456789"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):de.parse_folder_url(bad)

    def test_drive_read_only_flags_and_type(self):
        with patch("core.run_rclone",side_effect=["EPGDrive:    drive\nOther:   local",json.dumps([item(2),item(1)])]) as r:
            files=de.list_videos(REMOTE,URL)
        self.assertEqual([f["n"] for f in files],[1,2])
        self.assertEqual(r.call_args_list[0].args,("listremotes","--long"))
        self.assertEqual(r.call_args_list[1].args,("lsjson",REMOTE,"--files-only","--drive-root-folder-id","EXAMPLEfolder123456789","--drive-skip-shortcuts"))
        self.assertEqual(files[0]["src"],"https://drive.google.com/file/d/EXAMPLEVideo0000000001/preview")
        with patch("core.run_rclone",return_value="Other: local") as r:
            with self.assertRaises(ValueError):de.list_videos("Other:",URL)
            self.assertEqual(r.call_count,1)

    def test_full_thirty_video_order_and_key(self):
        rows=[item(n) for n in range(30,0,-1)]+[{"Name":"notes.csv","MimeType":"text/csv","Size":100}]
        rows[0]["ResourceKey"]="example_key"
        files=de.parse_items(rows)
        self.assertEqual([v["n"] for v in files],list(range(1,31)))
        self.assertEqual(len({v["src"] for v in files}),30)
        self.assertTrue(files[-1]["src"].endswith("?resourcekey=example_key"))
        self.assertEqual(de.clean_title(files[0]["original"]),"Thème 1")

    def test_incomplete_duplicate_and_nonvideo_rejected(self):
        for invalid in ([item(1),item(3)], [item(1),item(1)], [item(1,Name="Sans numéro.mp4")], [item(1,Size=0)], [item(1,ID="a" )], [item(1,OrigID="OTHER")], [item(1,MimeType="text/plain")], []):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):de.parse_items(invalid)

    def test_plan_must_be_exactly_one_chapter_per_video(self):
        files=de.parse_items([item(1),item(2)])
        p=plan(files); self.assertEqual(de.validate_plan(p,2),p)
        p["chapters"][0]["videos"].extend(p["chapters"][1]["videos"]);p["chapters"].pop()
        with self.assertRaisesRegex(ValueError,"un chapitre par vidéo"):de.validate_plan(p,2)
        self.assertRegex(de.unique_code("Électricité",URL),r"^EPG-ELECTRICITE-[0-9A-F]{8}$")

    def test_expected_total_catches_missing_last_video(self):
        files=de.parse_items([item(1),item(2)])
        with tempfile.TemporaryDirectory() as td,patch.object(de,"list_videos",return_value=files):
            folder=de.job_folder(URL,td)
            with self.assertRaisesRegex(ValueError,"3 attendues"):de.open_job(folder,REMOTE,URL,3)
            self.assertFalse((folder/core.STATE).exists())

    def test_journal_drift_preserves_previous_state(self):
        files=de.parse_items([item(1),item(2)])
        with tempfile.TemporaryDirectory() as td, patch.object(de,"list_videos",return_value=files):
            folder=de.job_folder(URL,td);s=de.open_job(folder,REMOTE,URL)
            self.assertEqual(core.load(folder),s)
            with patch.object(de,"list_videos",return_value=de.parse_items([item(1),item(2,ID="DIFFERENTVideo000002")])):
                with self.assertRaisesRegex(ValueError,"playlist Drive a changé"):de.open_job(folder,REMOTE,URL)
            self.assertEqual(core.load(folder),s)

    def test_import_never_uploads_or_shares_and_requires_confirmation(self):
        files=de.parse_items([item(1),item(2)])
        with tempfile.TemporaryDirectory() as td, patch.object(de,"list_videos",return_value=files):
            folder=de.job_folder(URL,td);s=de.open_job(folder,REMOTE,URL)
            de.commit(folder,s,plan(files));core.make_thumbnail(folder,s)
            with patch.object(epg,"import_epg",return_value="https://platforme.epg.ma/admin/modules/99") as importer, patch.object(core,"upload") as upload,patch.object(core,"share") as share:
                for flags in ({}, {"new_confirmed":True}, {"access_confirmed":True}):
                    with self.assertRaises(ValueError):de.import_draft(folder,s,"",**flags)
                importer.assert_not_called()
                self.assertEqual(de.import_draft(folder,s,"",access_confirmed=True,new_confirmed=True),"https://platforme.epg.ma/admin/modules/99")
                importer.assert_called_once();upload.assert_not_called();share.assert_not_called()
                self.assertEqual(importer.call_args.args[1]["files"],files)
                self.assertFalse(importer.call_args.kwargs["recover_pending"])
                self.assertEqual(importer.call_args.args[2].name,"EPG_thumbnail.png")
            self.assertTrue((folder/"EPG_thumbnail.png").is_file())
            with Image.open(folder/"EPG_thumbnail.png") as im:self.assertEqual(im.size,(1600,900))

    def test_recheck_existing_id_drift_before_write(self):
        files=de.parse_items([item(1),item(2)])
        with tempfile.TemporaryDirectory() as td,patch.object(de,"list_videos",return_value=files):
            folder=de.job_folder(URL,td);s=de.open_job(folder,REMOTE,URL)
            de.commit(folder,s,plan(files));core.make_thumbnail(folder,s)
            with patch.object(de,"list_videos",return_value=de.parse_items([item(1),item(2,Size=2000)])),patch.object(epg,"import_epg") as importer:
                with self.assertRaisesRegex(ValueError,"playlist Drive a changé"):
                    de.import_draft(folder,s,"",access_confirmed=True,new_confirmed=True)
                importer.assert_not_called()

    def test_plan_locked_after_attempt_and_resume(self):
        files=de.parse_items([item(1),item(2)])
        with tempfile.TemporaryDirectory() as td,patch.object(de,"list_videos",return_value=files):
            folder=de.job_folder(URL,td);s=de.open_job(folder,REMOTE,URL)
            de.commit(folder,s,plan(files));core.make_thumbnail(folder,s)
            s.update(module_attempted=True,pending_resource=1)
            core.save(folder,s)
            with self.assertRaisesRegex(ValueError,"Plan verrouillé"):de.commit(folder,s,plan(files))
            with patch.object(epg,"import_epg") as importer:
                with self.assertRaisesRegex(ValueError,"Retrouvez l’URL"):de.import_draft(folder,s,"",access_confirmed=True,new_confirmed=True)
                url="https://platforme.epg.ma/admin/modules/151"
                de.import_draft(folder,s,url,access_confirmed=True)
                importer.assert_called_once();self.assertTrue(importer.call_args.kwargs["recover_pending"])
                self.assertEqual(importer.call_args.args[3],url)

    def test_ai_request_reviewed_without_external_write(self):
        files=de.parse_items([item(1),item(2)])
        with tempfile.TemporaryDirectory() as td,patch.object(de,"list_videos",return_value=files):
            folder=de.job_folder(URL,td);s=de.open_job(folder,REMOTE,URL)
            with patch("codex_ai.generate_plan",return_value=plan(files)) as gen,patch.object(epg,"import_epg") as importer:
                p=de.propose(folder,s,"Français professionnel")
                self.assertIn("UN chapitre par vidéo",gen.call_args.args[1]);importer.assert_not_called()
                self.assertEqual(core.load(folder)["express_proposal"],p)
                self.assertNotIn("plan",s)

if __name__ == "__main__":unittest.main()
