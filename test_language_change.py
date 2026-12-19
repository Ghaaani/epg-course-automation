"""Offline regression tests, including synthetic Laravel EPG edit pages."""
import copy, html, json, tempfile, unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from playwright.sync_api import sync_playwright

import core, epg, language_change as lc
from test_epg import BROWSER

def plan(fr=False):
    return {"title":"Machines électriques" if fr else "Electrical Machines","code":"EPG-M02-DRIVES",
            "description":"Étude des machines." if fr else "Study of machines.",
            "objectives":"Analyser les moteurs." if fr else "Analyze motors.","hours":3,
            "chapters":[{"title":t,"description":d,"videos":[{"n":i,"title":v}]}
                for i,(t,d,v) in enumerate(
                    [("Moteurs CC","Principes.","Commande CC"),("Moteurs CA","Applications.","Commande CA")] if fr
                    else [("DC Motors","Principles.","DC Control"),("AC Motors","Applications.","AC Control")],1)]}

class ValidationTests(unittest.TestCase):
    def test_structure_and_code(self):
        state={"plan":plan(),"files":[{"n":1},{"n":2}],"mode":"video_pdf"}
        self.assertEqual(lc.validate(state,json.dumps(plan(True))),plan(True))
        for prop,value in [("code","OTHER"),("hours",4)]:
            p=plan(True);p[prop]=value
            with self.assertRaises(ValueError):lc.validate(state,json.dumps(p))
        p=plan(True);p["chapters"].reverse()
        with self.assertRaises(ValueError):lc.validate(state,json.dumps(p))
    def test_reject_non_edit_urls(self):
        mod=epg.BASE+"/admin/modules/1"
        for bad in ["https://example.org/admin/modules/1/edit","/admin/modules/create","/admin/modules/1/delete","/admin/modules/1/edit?publish=1"]:
            with self.assertRaises(RuntimeError):lc.safe_edit_url(mod,bad)
        self.assertEqual(lc.safe_edit_url(mod,"/admin/modules/1/edit"),mod+"/edit")

class UpdateTests(unittest.TestCase):
    def test_apply_form_recognizes_already_translated(self):
        item={"kind":"video","old":{"title":"001 - English"},"new":{"title":"001 - Français"}}
        state={"module_url":epg.BASE+"/admin/modules/42"}
        with patch("language_change.open_edit",return_value=object()),patch("language_change.form_values",return_value=item["new"]),patch("epg.submit") as submit:
            lc.apply_form(object(),state,item,{})
            submit.assert_not_called()
    def test_apply_form_refuses_unknown_current_value(self):
        item={"kind":"video","old":{"title":"001 - English"},"new":{"title":"001 - Français"}}
        with patch("language_change.open_edit",return_value=object()),patch("language_change.form_values",return_value={"title":"Unknown"}),patch("epg.submit") as submit:
            with self.assertRaisesRegex(RuntimeError,"Valeur inattendue"):
                lc.apply_form(object(),{"module_url":epg.BASE+"/admin/modules/42"},item,{})
            submit.assert_not_called()
    def test_journal_checkpoint_and_resume(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);p=plan()
            st={"plan":p,"files":[{"n":n,"drive_id":str(n),"src":str(n)} for n in (1,2)],
                "language":"en","module_url":epg.BASE+"/admin/modules/42","epg_complete":True,
                "epg_verified":{"1":"1","2":"2"},"remote":"Drive:English"}
            core.save(folder,st)
            lc.propose(folder,st,"fr",json.dumps(plan(True)))
            item={"kind":"video","edit":epg.BASE+"/admin/resources/1/edit","old":{"title":"Old"},"new":{"title":"New"}}
            current=item["old"].copy()
            def values(*args):return current.copy()
            def update(*args):
                current.update(item["new"])
                raise RuntimeError("interruption")
            report=[{"Ressources reconnues":2,"Attendues":2}]
            with patch("language_change.validate_module_identity"),patch("language_change.discover",return_value=[item]) as discovery,patch("language_change.current_values",side_effect=values),patch("language_change.apply_form",side_effect=update),patch("epg.inspect_module",return_value=report):
                with self.assertRaisesRegex(RuntimeError,"interruption"):lc.apply_on_page(object(),folder,st)
            self.assertEqual(core.load(folder)["language_change"]["targets"],[item])
            self.assertEqual(core.load(folder)["language"],"en")
            st=core.load(folder)
            with patch("language_change.validate_module_identity"),patch("language_change.discover") as discovery,patch("language_change.current_values",side_effect=values),patch("language_change.apply_form"),patch("epg.inspect_module",return_value=report):
                lc.apply_on_page(object(),folder,st)
                discovery.assert_not_called()
            self.assertEqual(core.load(folder)["language"],"fr")
            self.assertEqual(core.load(folder)["remote"],"Drive:English")
            self.assertNotIn("language_change",core.load(folder))

@unittest.skipUnless(BROWSER,"Chrome/Chromium unavailable")
class TranslationBrowserTests(unittest.TestCase):
    def test_translate_existing_with_resume_and_preserve_pdf(self):
        with tempfile.TemporaryDirectory() as td,sync_playwright() as pw:
            folder=Path(td)
            (folder/"videos").mkdir();(folder/"pdfs").mkdir()
            for n in (1,2):
                (folder/"videos"/f"{n:03d} - source.mp4").write_bytes(b"video")
                (folder/"pdfs"/f"{n:03d} - source.pdf").write_bytes(b"%PDF-1.7 fake")
            state=core.scan_course(folder);state.update(plan=plan(),language="en",module_url=epg.BASE+"/admin/modules/42",epg_complete=True,epg_order_checked=True,remote="Drive:Old English Folder")
            for f in state["files"]:
                f.update(drive_id=str(f["n"]),src=f'https://drive.google.com/file/d/{f["n"]}/preview',prepared=f'{f["n"]} - English.mp4')
            state["epg_verified"]={str(epg.resource_key(v)):"verified" for _,_,v in core.plan_rows(epg.import_plan(state))}
            original=copy.deepcopy(state)
            core.save(folder,state)
            lc.propose(folder,state,"fr",json.dumps(plan(True)))
            module=dict(plan(),language="en",status="active")
            chapters=copy.deepcopy(epg.import_plan(state)["chapters"])
            resources={}
            for i,c in enumerate(chapters,1):
                for j,v in enumerate(c["videos"],1):
                    id_=i*10+j
                    resources[id_]={"title":epg.resource_title(v),"kind":"pdf" if v.get("kind")=="pdf" else "video",
                                    "n":v["n"],"url":state["files"][v["n"]-1]["src"]}
            src_copy=copy.deepcopy(resources)
            posts=[]; failure={"once":True}
            def enc(x):return html.escape(str(x),quote=True)
            def inp(name,value):
                return f'<input name="{name}" value="{enc(value)}">'
            def textarea(name,value):return f'<textarea name="{name}">{enc(value)}</textarea>'
            def select(name,opts,current):
                return f'<select name="{name}">'+''.join(f'<option value="{v}"{" selected" if v==current else ""}>{t}</option>' for v,t in opts)+'</select>'
            def form(path,body):
                return f'<form method="post" action="{path}"><input type="hidden" name="_method" value="PUT">{body}<button>Enregistrer</button></form>'
            module_path="/admin/modules/42"
            def module_html():
                body=f'<h1>{enc(module["title"])}</h1><p>{module["code"]}</p><span>Brouillon</span><a href="{module_path}/edit">Modifier le contenu</a><a href="/unused">Ajouter un chapitre</a>'
                for i,c in enumerate(chapters,1):
                    body+=f'<section><header><h3>{enc(c["title"])}</h3><p>{enc(c["description"])}</p><a href="/unused">Ajouter une ressource</a><a href="/admin/chapters/{i}/edit">Modifier</a></header>'
                    for j in (1,2):
                        id_=i*10+j;r=resources[id_]
                        body+=f'<div><span>{"PDF" if r["kind"]=="pdf" else "Lien externe"}</span><span>{enc(r["title"])}</span><a href="/admin/resources/{id_}/edit">Modifier</a></div>'
                    body+='</section>'
                return body
            def route(r):
                path=urlsplit(r.request.url).path
                if r.request.method=="POST":
                    fields={k:v[0] for k,v in parse_qs(r.request.post_data or "").items()}
                    posts.append(path)
                    self.assertEqual(fields["_method"],"PUT")
                    if path==module_path:
                        for k in ("title","description","objectives","language"):module[k]=fields[k]
                        self.assertEqual(fields["code"],module["code"])
                        self.assertEqual(fields["status"],"active")
                    elif path.startswith("/admin/chapters/"):
                        c=chapters[int(path.split("/")[-1])-1]
                        for k in ("title","description"):c[k]=fields[k]
                    elif path.startswith("/admin/resources/"):
                        id_=int(path.split("/")[-1]);item=resources[id_]
                        if id_==21 and failure["once"]:
                            failure["once"]=False
                            # Simulate an unconfirmed save; no duplicate creation.
                            r.fulfill(status=200,body="Temporary failure");return
                        item["title"]=fields["title"]
                        if item["kind"]=="video":self.assertEqual(fields["url"],item["url"])
                        else:self.assertEqual(fields["type"],"pdf")
                    else:raise AssertionError("Unexpected POST: "+path)
                    # Return a simulated landing page without a network redirect.
                    r.fulfill(status=200,content_type="text/html; charset=utf-8",body='<script>history.replaceState(null,"",'+json.dumps(module_path)+')</script>'+module_html());return
                if path==module_path:body=module_html()
                elif path==module_path+"/edit":
                    body=form(module_path,inp("title",module["title"])+inp("code",module["code"])+textarea("description",module["description"])+textarea("objectives",module["objectives"])+select("language",[("en","Anglais"),("fr","Français")],module["language"])+inp("status","active"))
                elif path.startswith("/admin/chapters/") and path.endswith("/edit"):
                    c=chapters[int(path.split("/")[-2])-1];body=form(path[:-5],inp("title",c["title"])+textarea("description",c["description"]))
                elif path.startswith("/admin/resources/") and path.endswith("/edit"):
                    item=resources[int(path.split("/")[-2])]
                    body=inp("title",item["title"])
                    if item["kind"]=="pdf":
                        body+=select("type",[("pdf","PDF"),("external_link","Lien externe")],"pdf")
                        p=folder/"pdfs"/f'{item["n"]:03d} - source.pdf'
                        body+=f'<p>{p.name} ({p.stat().st_size} octets)</p><input type="file" name="file">'
                    else:body+=inp("url",item["url"])
                    body=form(path[:-5],body)
                else:raise AssertionError(path)
                r.fulfill(status=200,content_type="text/html; charset=utf-8",body="<!doctype html><html><body>"+body+"</body></html>")
            browser=pw.chromium.launch(executable_path=BROWSER,headless=True,args=["--no-sandbox"])
            try:
                page=browser.new_page();page.route(epg.BASE+"/**",route)
                with patch("core.upload") as upload,patch("epg.import_epg") as import_epg:
                    with self.assertRaisesRegex(RuntimeError,"Modification non confirmée"):
                        lc.apply_on_page(page,folder,state)
                    self.assertEqual(state["language"],"en")
                    state=core.load(folder)
                    self.assertTrue(state["language_change"]["targets"])
                    lc.apply_on_page(page,folder,state)
                    upload.assert_not_called();import_epg.assert_not_called()
                self.assertEqual(module["title"],plan(True)["title"])
                self.assertEqual(module["language"],"fr")
                self.assertEqual(state["plan"],plan(True))
                self.assertEqual(state["language"],"fr")
                self.assertEqual(state["module_url"],original["module_url"])
                for k in ("files","pdfs","epg_verified","remote","epg_complete","epg_order_checked"):
                    self.assertEqual(state[k],original[k])
                self.assertEqual(len(resources),4)
                self.assertEqual([r["url"] for r in resources.values()],[r["url"] for r in src_copy.values()])
                self.assertEqual(posts.count("/admin/resources/11"),1)
                self.assertEqual(posts.count("/admin/resources/21"),2)
                self.assertNotIn("language_change",state)
                self.assertTrue((folder/"EPG_thumbnail.png").is_file())
                self.assertTrue((folder/"EPG_thumbnail_prompt.txt").is_file())
                self.assertTrue(list(folder.glob(".epg-course.before-language-*.json")))
            finally:browser.close()

if __name__=="__main__":unittest.main()
