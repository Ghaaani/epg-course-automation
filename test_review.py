import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from review import resources, report


class ReviewTests(unittest.TestCase):
    def test_pending_is_never_reported_as_verified(self):
        state = {
            "files": [{"n": 1, "src": "private"}],
            "pdfs": [{"n": 1}],
            "epg_verified": {"1": "private", "pdf:1": "hash"},
            "pending_resource": "pdf:1",
        }
        self.assertEqual(
            [r["État"] for r in resources(state)], ["Vérifié", "À contrôler"]
        )

    def test_only_expected_rows_are_counted(self):
        state = {
            "files": [{"n": 2}, {"n": 3, "src": "private"}],
            "epg_verified": {"8": "old"},
        }
        self.assertEqual(
            [r["État"] for r in resources(state)], ["Lien à préparer", "À importer"]
        )

    def test_export_has_only_public_fields(self):
        state = {
            "files": [{"n": 2, "original": "=private", "src": "sensitive"}],
            "student": "confidential",
        }
        text = report(resources(state)).decode("utf-8-sig")
        self.assertEqual(text.splitlines(), ["N°;Type;État", "2;Vidéo;À importer"])

    def test_demo_has_no_remote_work(self):
        with (
            patch("core.configured_remotes") as remotes,
            patch("epg.import_epg") as importer,
        ):
            at = AppTest.from_file(
                str(Path(__file__).with_name("app.py")), default_timeout=15
            ).run()
            at.sidebar.radio[0].set_value("Démonstration").run()
            self.assertFalse(at.exception)
            self.assertEqual(at.metric[-1].value, "2/4")
            next(r for r in at.radio if r.label == "Situation simulée").set_value(
                "Import terminé"
            ).run()
            self.assertFalse(at.exception)
            self.assertEqual(at.metric[-1].value, "4/4")
            remotes.assert_not_called()
            importer.assert_not_called()
