"""Formulaires simulés d’après les captures. Toutes les requêtes du navigateur sont interceptées."""
import html
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright
from test_epg import BROWSER
from test_suivi import course, assigned, data, STUDENT, TITLE, REG
import core, epg, suivi, diffusion_epg as ep, avis_whatsapp as wa


@unittest.skipUnless(BROWSER,"Définissez EPG_TEST_CHROMIUM pour tester le navigateur")
class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        cls.browser=cls.pw.chromium.launch(executable_path=BROWSER,headless=True,args=["--no-sandbox"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.page=self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(4000)
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.state=course()
        core.save(self.folder,self.state)
        self.posts=[]
        self.published=False
        self.assigned=False
        self.unexpected=False
        self.unknown=False
        self.bad_action=False
        self.contact="Alex Exemple Licence Professionnelle Logistique"
        self.duplicate=False
        self.page.route("**/*",self.route)

    def module(self):
        route="delete" if self.bad_action else "publish"
        button='' if self.published else f'<form action="/admin/modules/139/{route}" method="post" onsubmit="return confirm(\'Publier ce module ?\')"><button>Publier</button></form>'
        return f"""<h1>{TITLE}</h1><p>EPG-EXAMPLE</p>
        <span>Actif</span><span>{'Publié' if self.published else 'Brouillon'}</span>
        <span>Affectations : {int(self.assigned)}</span>
        {button}<button>Supprimer le module</button>
        <a href="/admin/chapter/create">Ajouter un chapitre</a>
        <section><header><h3>Chapter 1</h3><a href="/admin/chapters/1/edit">Modifier</a><a href="/admin/new">Ajouter une ressource</a></header>
        <div><span>Lien externe</span><span>001 - Transport</span><a href="/admin/res/1/edit">Modifier</a></div></section>"""

    def whatsapp(self):
        title=html.escape(self.contact)
        dupe='<span dir="auto" title="'+title+'">bis</span>' if self.duplicate else ''
        return f"""<div id="side"><div id="search" role="textbox" contenteditable="true"></div></div>
        <div id="pane-side">
          <div role="row"><span dir="auto" title="EXEMPLETYPE AUTRE">Autre</span></div>
          <div role="row"><span dir="auto" title="{title}" onclick="document.getElementById('main').hidden=false">{title}</span></div>{dupe}</div>
        <div id="main" hidden><header><span title="{title}">{title}</span></header>
        <div id="messages"></div><footer><div id="draft" contenteditable="true" role="textbox" style="white-space:pre-wrap"></div>
        <button aria-label="Send" onclick="sendMock()"><span data-icon="send">Envoyer</span></button></footer></div>
        <script>function sendMock(){{
        const row=document.createElement('div');row.className='message-out';
        row.innerHTML='<span class="selectable-text" style="white-space:pre-wrap"></span><span data-icon="msg-check"></span>';
        row.firstChild.innerText=document.getElementById('draft').innerText;
        document.getElementById('messages').appendChild(row);
        document.getElementById('draft').innerText='';}}</script>"""

    def route(self,r):
        parts=urlsplit(r.request.url)
        path=parts.path
        if parts.netloc=="web.whatsapp.com":
            body=self.whatsapp()
        elif parts.netloc!="platforme.epg.ma":
            r.abort();return
        elif r.request.method=="POST":
            self.posts.append((path,parse_qs(r.request.post_data or "",keep_blank_values=True)))
            if path=="/admin/modules/139/publish":
                self.published=True
                body=self.module()
            elif path=="/admin/module-assignments":
                self.assigned=True
                body="<div>Affectation enregistrée avec succès.</div>" if not self.unknown else "<div>Réponse manquante</div>"
            else:
                r.abort();return
        elif path=="/admin/modules/139":
            body=self.module()
        elif path=="/admin/module-assignments/create":
            if "search" in parse_qs(parts.query):
                body="""<a href="?student_id=6">EPG-2099-9006 — Alex Exemple</a>
                        <a href="?student_id=7">EPG-2099-9007 — Alex Exempleberg</a>"""
            else:
                body=f"""<h3>Alex Exemple — EPG-2099-9006</h3>
                 <form action="/admin/module-assignments" method="post">
                 <input type="hidden" name="student_id" value="6">
                 <div><label>Inscription *</label><select name="enrollment_id"><option value="">Sélectionnez</option><option value="53">{REG["label"]}</option></select></div>
                 <label>Module * <select name="module_id"><option value="55">{TITLE}</option>
                 <option value="139">{'Mauvais module' if self.unexpected else TITLE}</option></select></label>
                 <div><label>Date d'ouverture *</label><input type="date" name="date_ouverture" required></div>
                 <div><label>Fin prévue</label><input type="date" name="date_fin"></div>
                 <label>Ordre <input type="number" name="sort_order" value="99"></label>
                 <input type="hidden" name="is_hidden" value="0"><label><input type="checkbox" checked name="is_hidden" value="1">Masquer</label>
                 <button>Enregistrer</button></form>"""
        elif path=="/admin/module-assignments":
            row='<tr><td>EPG-2099-9006</td><td><a href="/admin/modules/139">'+TITLE+'</a></td></tr>' if self.assigned and not self.unknown else ""
            body="<table><tbody>"+row+"</tbody></table>"
        else:
            r.abort();return
        r.fulfill(status=200,content_type="text/html; charset=utf-8",body="<!doctype html><html><body>"+body+"</body></html>")

    def test_pipeline(self):
        p=self.page
        self.assertFalse(ep.publication(p,self.folder,self.state)["published"])
        self.assertFalse(self.posts)
        ep.publication(p,self.folder,self.state,confirmed=True)
        self.assertTrue(self.published)
        ep.publication(p,self.folder,self.state,confirmed=True)
        self.assertEqual(len(self.posts),1)
        self.assertEqual(ep.students(p,self.state,"Exemple Alex"),[STUDENT])
        preview=ep.check_target(p,self.state,STUDENT)
        self.assertEqual(preview,{"count":0,"found":False,"registrations":[REG]})
        with self.assertRaises(ValueError):ep.assign(p,self.folder,self.state,data(),preview)
        self.assertEqual(len(self.posts),1)
        ep.assign(p,self.folder,self.state,data(),preview,confirmed=True)
        self.assertEqual(len(self.posts),2)
        payload=self.posts[-1][1]
        self.assertEqual(payload,{"student_id":["6"],"enrollment_id":["53"],"module_id":["139"],
            "date_ouverture":["2026-12-16"],"date_fin":[""],"sort_order":["0"],"is_hidden":["0"]})
        self.assertTrue(ep.check_target(p,self.state,STUDENT)["found"])
        self.assertIn("assigned",suivi.record(core.load(self.folder)))
        with self.assertRaises(ValueError):ep.assign(p,self.folder,self.state,data(),preview,confirmed=True)
        self.assertEqual(len(self.posts),2)

    def test_unexpected_publish_action(self):
        self.bad_action=True
        with self.assertRaises(RuntimeError):ep.publication(self.page,self.folder,self.state,confirmed=True)
        self.assertFalse(self.posts)

    def test_changed_title(self):
        self.published=True
        ep.publication(self.page,self.folder,self.state)
        before=ep.check_target(self.page,self.state,STUDENT)
        self.unexpected=True
        with self.assertRaises(RuntimeError):ep.assign(self.page,self.folder,self.state,data(),before,confirmed=True)
        self.assertFalse(self.posts)

    def test_uncertain_save(self):
        self.published=True
        self.unknown=True
        ep.publication(self.page,self.folder,self.state)
        before=ep.check_target(self.page,self.state,STUDENT)
        with self.assertRaises(RuntimeError):ep.assign(self.page,self.folder,self.state,data(),before,confirmed=True)
        with self.assertRaises(ValueError):ep.assign(self.page,self.folder,self.state,data(),before,confirmed=True)
        self.assertEqual(len(self.posts),1)
        self.assertEqual(suivi.record(core.load(self.folder))["pending"]["step"],"assigned")

    def test_whatsapp_ui(self):
        state=assigned()
        choices=wa.find(self.page,"Alex Exemple")
        self.assertEqual(choices,[{"label":self.contact,"query":"Alex Exemple"}])
        msg=suivi.message(5,TITLE)
        self.assertEqual(self.page.locator(wa.OUT).count(),0)
        with self.assertRaises(ValueError):wa.send(self.page,self.folder,state,choices[0],msg,confirmed=False)
        wa.send(self.page,self.folder,state,choices[0],msg,confirmed=True)
        self.assertEqual(self.page.locator(wa.OUT).count(),1)
        self.assertIn("whatsapp",suivi.record(core.load(self.folder)))
        with self.assertRaises(ValueError):wa.send(self.page,self.folder,state,choices[0],msg,confirmed=True)

    def test_whatsapp_identical_contacts(self):
        self.duplicate=True
        self.assertEqual(wa.find(self.page,"Alex Exemple"),[])


if __name__=="__main__":unittest.main()
