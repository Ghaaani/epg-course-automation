"""UI integration with an entirely synthetic Drive playlist and EPG importer."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import core, drive_express as de
from test_drive_express import URL, REMOTE, item, plan

class ExpressUI(unittest.TestCase):
    def test_drive_to_draft_review_and_confirmation(self):
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as td:
            job = de.job_folder(URL,td)
            files = de.parse_items([item(n) for n in reversed(range(1,31))])
            def fake_import(folder,state,thumbnail,module_url,progress,**kwargs):
                self.assertEqual(len(state["plan"]["chapters"]),30)
                self.assertEqual([f["src"] for f in state["files"]],[f["src"] for f in files])
                self.assertTrue(Path(thumbnail).is_file())
                state["module_url"]="https://platforme.epg.ma/admin/modules/151"
                state["epg_complete"]=True
                state["epg_verified"]={str(f["n"]):f["src"] for f in files}
                core.save(folder,state)
                return state["module_url"]
            with patch("drive_express.drive_remotes",return_value=[REMOTE]), patch("drive_express.job_folder",return_value=job), patch("drive_express.list_videos",return_value=files), patch("epg.import_epg",side_effect=fake_import) as importer:
                at = AppTest.from_file(str(Path(__file__).resolve().with_name("app.py")),default_timeout=30).run()
                at.sidebar.radio[0].set_value("Drive → EPG Express").run()
                self.assertFalse(at.exception)
                next(w for w in at.text_input if w.label=="Lien du dossier Google Drive").set_value(URL).run()
                next(w for w in at.button if w.label.startswith("Analyser / reprendre")).click().run()
                self.assertFalse(at.exception,[e.message for e in at.exception]);self.assertFalse(at.error,[e.value for e in at.error])
                self.assertEqual(len(core.load(job)["files"]),30)
                next(w for w in at.text_input if w.label=="Titre du module").set_value("Électronique de puissance")
                next(w for w in at.text_area if w.label=="Description").set_value("Étude des convertisseurs statiques.")
                next(w for w in at.text_area if w.label=="Objectifs pédagogiques").set_value("Analyser les convertisseurs.")
                next(w for w in at.button if w.label.startswith("Valider le plan")).click().run()
                self.assertFalse(at.exception,[e.message for e in at.exception]);self.assertFalse(at.error,[e.value for e in at.error])
                self.assertEqual(len(core.load(job)["plan"]["chapters"]),30)
                importer.assert_not_called()
                run = next(w for w in at.button if w.label=="CRÉER / REPRENDRE LE BROUILLON EPG")
                self.assertTrue(run.disabled)
                next(w for w in at.checkbox if w.label.startswith("Je confirme qu’aucun")).set_value(True).run()
                next(w for w in at.checkbox if w.label.startswith("J’ai vérifié")).set_value(True).run()
                run = next(w for w in at.button if w.label=="CRÉER / REPRENDRE LE BROUILLON EPG")
                self.assertFalse(run.disabled)
                run.click().run()
                self.assertFalse(at.exception,[e.message for e in at.exception]);self.assertFalse(at.error,[e.value for e in at.error])
                importer.assert_called_once()
                self.assertTrue(core.load(job)["epg_complete"])
                self.assertEqual(len(core.load(job)["epg_verified"]),30)

if __name__=="__main__": unittest.main()
