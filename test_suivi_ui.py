"""Compléter un parcours Streamlit sans accès réseau."""
import tempfile, unittest
from unittest.mock import patch
from pathlib import Path
import contextlib
import core
import suivi
from test_suivi import course, assigned, published, REG, STUDENT, FakeTracker, TITLE


@contextlib.contextmanager
def browser(*args,**kwargs):
    yield object()


class Interface(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)/"5. M5 Exemple_Alex - Final"
        self.folder.mkdir()
        core.save(self.folder,course())
        self.at=AppTest.from_file(str(Path(__file__).resolve().with_name("app.py")),default_timeout=15)
        self.enterContext(patch("core.configured_remotes",return_value=["Exemple:"]))
        self.enterContext(patch("diffusion_epg.browser",browser))
        self.enterContext(patch("suivi_sheets.URL", "https://example.org/sheet#gid=0"))
        self.enterContext(patch("suivi_sheets.local_client",return_value=True))
        self.at.run()
        self.at.text_input[0].set_value(str(self.folder)).run()
        self.assertOK()

    def assertOK(self):
        self.assertFalse(list(self.at.exception),[x.message for x in self.at.exception])
        self.assertFalse(list(self.at.error),[x.value for x in self.at.error])

    def labels(self):
        return [b.label for b in self.at.button]

    def press(self,prefix):
        matches=[b for b in self.at.button if b.label.startswith(prefix)]
        self.assertEqual(len(matches),1,(prefix,self.labels()))
        self.assertFalse(matches[0].disabled)
        matches[0].click().run()
        self.assertOK()

    def test_template_and_stages(self):
        self.assertEqual(next(w.value for w in self.at.number_input if "module" in w.label),5)
        self.assertEqual(next(w.value for w in self.at.text_input if "Nom complet" in w.label),"Exemple Alex")
        self.assertIn("Confirmer et publier le module",self.labels())
        self.assertNotIn("Rechercher l’étudiant sur EPG",self.labels())
        self.assertNotIn("after_upload",core.load(self.folder))
        with patch("diffusion_epg.publication",return_value={"published":False}) as check:
            self.press("Vérifier sur EPG")
            self.assertNotIn("confirmed",check.call_args.kwargs)
        def publish(page,folder,state,*,confirmed):
            self.assertTrue(confirmed)
            suivi.begin(folder,state,"published",{},confirmed=confirmed)
            suivi.finish(folder,state,"published",{})
        with patch("diffusion_epg.publication",side_effect=publish):
            self.press("Confirmer et publier")
        self.assertNotIn("Confirmer et publier le module",self.labels())
        with patch("diffusion_epg.students",return_value=[STUDENT]),patch("diffusion_epg.check_target",return_value={"count":0,"found":False,"registrations":[REG]}):
            self.press("Rechercher l’étudiant")
        self.assertNotIn("assigned",suivi.record(core.load(self.folder)))
        with patch("diffusion_epg.check_target",return_value={"count":0,"found":False,"registrations":[REG]}):
            self.press("Actualiser l’inscription")
        self.assertEqual(next(w.value for w in self.at.number_input if w.label=="Ordre"),0)
        self.assertNotIn("Rechercher le contact WhatsApp",self.labels())
        def assign(page,folder,state,data,preview,*,confirmed,absence_checked):
            self.assertTrue(confirmed)
            self.assertEqual(data["number"],5)
            self.assertEqual(data["student"],STUDENT)
            suivi.begin(folder,state,"assigned",data,confirmed=confirmed)
            suivi.finish(folder,state,"assigned",data)
        with patch("diffusion_epg.assign",side_effect=assign):
            self.press("Confirmer et affecter")
        api=FakeTracker()
        with patch("suivi_sheets.connect",return_value=api):
            self.press("Lire la ligne")
            self.assertFalse(api.written)
            self.press("Confirmer l’ajout dans N9")
            self.assertEqual(len(api.written),1)
        msg=next(w.value for w in self.at.text_area if w.label=="Message en français")
        self.assertIn("*Module 5 : "+TITLE+"*",msg)
        contact={"label":"Alex Exemple Licence 2026","query":"Alex Exemple"}
        with patch("avis_whatsapp.find",return_value=[contact]),patch("avis_whatsapp.send") as whatsapp:
            self.press("Rechercher le contact WhatsApp")
            whatsapp.assert_not_called()
            self.assertFalse(any("Confirmer et envoyer" in t for t in self.labels()))
            next(w for w in self.at.selectbox if w.label=="Conversation à vérifier").select(contact["label"]).run()
            self.assertOK()
            whatsapp.assert_not_called()
            self.press("Confirmer et envoyer")
            whatsapp.assert_called_once()
            self.assertTrue(whatsapp.call_args.kwargs["confirmed"])
            self.assertEqual(whatsapp.call_args.args[3:5],(contact,msg))

    def test_translation_blocks_publication(self):
        next(w for w in self.at.selectbox if w.label=="Langue").select("fr").run()
        self.assertOK()
        self.assertNotIn("Confirmer et publier le module",self.labels())
        self.assertIn("PRÉPARER LA TRADUCTION EN FRANÇAIS",self.labels())

    def test_pending_shows_recovery_only(self):
        s=assigned()
        suivi.begin(self.folder,s,"whatsapp",{"contact":"Alex Exemple"},confirmed=True)
        self.at.run()
        self.assertOK()
        self.assertIn("Enregistrer ma vérification",self.labels())
        self.assertNotIn("Rechercher le contact WhatsApp",self.labels())
        self.assertNotIn("Confirmer et publier le module",self.labels())
