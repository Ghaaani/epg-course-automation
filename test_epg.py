"""Synthetic browser test, no real EPG or Google account accessed."""
import html, json, shutil, tempfile, unittest, os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright
import core,epg
from test_core import sample

BROWSER=os.environ.get("EPG_TEST_CHROMIUM") or ("/usr/lib/chromium/chromium" if Path("/usr/lib/chromium/chromium").is_file() else None)
@unittest.skipUnless(BROWSER,"Set EPG_TEST_CHROMIUM to a working Chrome/Chromium executable")
class TestEPG(unittest.TestCase):
    def test_form_workflow(self):
        plan=sample(); state={"plan":plan,"files":[{"n":1},{"n":2}]}
        data={"chapters":[]}
        module_url=epg.BASE+"/admin/modules/99999"
        def enc(x):return html.escape(str(x),quote=True)
        def form(fields,action):
            return '<form method="post" action="'+action+'">'+fields+'<button type="submit">Enregistrer</button></form>'
        def field(name,label,value=""):
            return f'<div><label for="{name}">{label}</label><input id="{name}" name="{name}" value="{enc(value)}"></div>'
        def module():
            body=f'<h1>{enc(plan["title"])}</h1><p>{enc(plan["code"])}</p><span>Brouillon</span><a href="/chapter/new">Ajouter un chapitre</a>'
            for j,c in enumerate(data["chapters"]):
                body+=f'<section><header><h3>{enc(c["title"])}</h3><p>{enc(c["description"])}</p><a href="/resource/new/{j}">Ajouter une ressource</a><a href="/chapter/edit/{j}">Modifier</a></header>'
                if not c["videos"]:body+='<p>Aucune ressource.</p>'
                for i,v in enumerate(c["videos"]):
                    body+=f'<div><span>Lien externe</span><span>{enc(v["title"])}</span><a href="/resource/edit/{j}/{i}">Modifier</a></div>'
                body+='</section>'
            return body
        def route(r):
            path=urlsplit(r.request.url).path
            if r.request.method=="POST":
                body=parse_qs(r.request.post_data or "")
                if path=="/chapter/save":data["chapters"].append({"title":body["title"][0],"description":body["description"][0],"videos":[]})
                elif path.startswith("/resource/save/"):
                    j=int(path.split("/")[-1]);data["chapters"][j]["videos"].append({k:body[k][0] for k in ("title","url")})
                # Return a simulated landing page without a network redirect.
                r.fulfill(status=200,content_type="text/html; charset=utf-8",body='<script>history.replaceState(null,"",'+json.dumps(module_url)+')</script>'+module());return
            if path=="/admin/modules/create":
                body=form(field("title","Titre")+field("code","Code")+field("description","Description")+field("objectives","Objectifs")+
                    '<select name="trainer_id"><option value="">Choisir</option><option value="1">EPG Équipe pédagogique</option></select><select name="language"><option value="fr">Français</option></select><select name="status"><option value="active">Actif</option></select><input type="file" name="image">',"/module/save")
            elif path=="/admin/modules/99999":body=module()
            elif path=="/chapter/new":body=form(field("title","Titre")+field("description","Description")+field("position","Position"),"/chapter/save")
            elif path.startswith("/resource/new/"):body=form(field("title","Titre")+'<select name="type"><option value="external_link">Lien externe</option></select>'+field("url","URL")+field("position","Position"),"/resource/save/"+path.split("/")[-1])
            elif path.startswith("/resource/edit/"):
                j,i=map(int,path.split("/")[-2:]);v=data["chapters"][j]["videos"][i]
                body=form(field("title","Titre",v["title"])+field("url","URL",v["url"]),"/ignored")
            else: raise AssertionError(path)
            r.fulfill(status=200,content_type="text/html; charset=utf-8",body='<!doctype html><html><body>'+body+'</body></html>')
        with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
            from PIL import Image
            thumb=Path(tmp)/"thumbnail.png";Image.new("RGB",(16,9)).save(thumb)
            browser=pw.chromium.launch(executable_path=BROWSER,headless=True,args=["--no-sandbox"])
            try:
                page=browser.new_page();page.route(epg.BASE+"/**",route)
                self.assertEqual(epg.create_module(page,tmp,state,thumb),module_url)
                c=plan["chapters"][0]
                epg.add_chapter(page,module_url,plan,c,1,tmp,state)
                epg.add_chapter(page,module_url,plan,c,1,tmp,state)
                self.assertEqual(len(data["chapters"]),1)
                self.assertEqual(epg.chapter_card(page,c["title"]).evaluate("(el)=>el.tagName"),"SECTION")
                self.assertEqual(epg.inspect_module(page,module_url,plan)[0]["Ressources reconnues"],0)
                for i,v in enumerate(c["videos"],1):
                    src="https://drive.google.com/file/d/mock"+str(i)+"/preview"
                    epg.add_resource(page,module_url,plan,c,v,src,i,tmp,state)
                    epg.add_resource(page,module_url,plan,c,v,src,i,tmp,state)
                self.assertEqual(len(data["chapters"][0]["videos"]),2)
                self.assertEqual(epg.inspect_module(page,module_url,plan)[0]["Ressources reconnues"],2)
                data["chapters"][0]["videos"].append({"title":"Unexpected resource","url":"https://example.org"})
                with self.assertRaises(RuntimeError):epg.inspect_module(page,module_url,plan)
            finally:browser.close()
if __name__=="__main__":unittest.main()
