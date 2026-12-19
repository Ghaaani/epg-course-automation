"""Test Sheets destination handling without OAuth or production data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import suivi_sheets as gs


class LocalTargetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sheets.json"

    def test_no_target_or_unedited_example(self):
        self.assertEqual(gs.read_target(self.path), ("", None))
        sample = Path(__file__).with_name("sheets.example.json")
        self.assertTrue(sample.is_file())
        self.assertEqual(gs.read_target(sample), ("", None))

    def test_malformed_file(self):
        for text in ("", "[]", "null", "{}", "invalid", '{"gid":'):
            with self.subTest(text=text):
                self.path.write_text(text, encoding="utf-8")
                self.assertEqual(gs.read_target(self.path), ("", None))

    def test_invalid_ids(self):
        for book, gid in [("BookExample/extra", 1), ("tiny", 0), (0, 0),
                          ("BookExample", True), ("BookExample", -1),
                          ("BookExample", "1"), ("BookExample", 2**31)]:
            with self.subTest(book=book, gid=gid):
                self.path.write_text(json.dumps({"spreadsheet_id": book, "gid": gid}))
                self.assertEqual(gs.read_target(self.path), ("", None))

    def test_zero_gid_and_windows_utf8_bom(self):
        for gid in (0, 123456):
            book = "Book_Example-123"
            self.path.write_text(json.dumps({"spreadsheet_id": book, "gid": gid}),
                                 encoding="utf-8-sig")
            self.assertEqual(gs.read_target(self.path), (book, gid))

    def test_no_config_no_auth_or_request(self):
        with patch.object(gs, "BASE", ""), patch("requests.request") as request, \
                patch.object(gs, "local_client") as oauth:
            with self.assertRaisesRegex(ValueError, "sheets.json"):
                gs.connect()
            with self.assertRaisesRegex(ValueError, "sheets.json"):
                gs.Tracker("test").request()
            request.assert_not_called()
            oauth.assert_not_called()
