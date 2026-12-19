"""EPG adapter. Uses actual visible forms and a dedicated Chrome profile.
Stops on unrecognized structure; never publishes or deletes anything.
"""
import hashlib, re, time, unicodedata
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit, urljoin, unquote
from core import save, plan_rows, pdf_sources, sha256
from locks import exclusive

BASE="https://platforme.epg.ma"
CREATE=BASE+"/admin/modules/create"
MODULE=re.compile(r"^https://platforme\.epg\.ma/admin/modules/\d+/?$")
def uniq(items, label):
    if items.count()!=1: raise RuntimeError(f"{label}: expected one control, found {items.count()}")
    return items
def text_exact(scope,text):
    return scope.get_by_text(text,exact=True)
def link(scope,text):
    return scope.get_by_role("link",name=text,exact=True)
def form_for(page):
    button=uniq(page.get_by_role("button",name="Enregistrer",exact=True),"Enregistrer")
    return uniq(button.locator("xpath=ancestor::form[1]"),"Form")
def field(form, names, labels, optional=False):
    for name in names:
        x=form.locator(f'[name="{name}"]')
        if x.count()==1:return x
        if x.count()>1:raise RuntimeError("Ambiguous field "+name)
    for label in labels:
        x=form.get_by_label(re.compile(r"^"+re.escape(label)+r"\s*\*?\s*$",re.I))
        if x.count()==1:return x
        y=form.locator("label").filter(has_text=re.compile(r"^\s*"+re.escape(label)+r"\s*\*?\s*$",re.I))
        if y.count()==1:
            z=y.locator("xpath=..").locator("input:not([type=hidden]), textarea, select")
            if z.count()==1:return z
    if optional:return None
    raise RuntimeError("Field not recognized: "+"/".join(labels))
def fill(f,names,labels,value,optional=False):
    x=field(f,names,labels,optional)
    if x is not None:x.fill(str(value))
def select(f,names,labels,value,display):
    x=field(f,names,labels)
    opts=x.locator("option").evaluate_all("(xs)=>xs.map(x=>({value:x.value,text:x.textContent.trim()}))")
    matches=[o for o in opts if value and o["value"]==value]
    if not matches:matches=[o for o in opts if o["text"].casefold()==display.casefold()]
    if len(matches)!=1:raise RuntimeError("Option not recognized: "+display)
    x.select_option(matches[0]["value"])
def go(page,url):
    if urlsplit(url).hostname!="platforme.epg.ma" or urlsplit(url).scheme!="https":raise RuntimeError("Invalid EPG URL")
    page.goto(url,wait_until="domcontentloaded",timeout=120000)
def submit(page,form):
    uniq(form.get_by_role("button",name="Enregistrer",exact=True),"Save").click(timeout=180000)
    page.wait_for_load_state("domcontentloaded",timeout=180000)
def module_page(page,url,plan,require_draft=True):
    if not MODULE.fullmatch(url):raise RuntimeError("Invalid module URL")
    authenticated_go(page,url)
    if not MODULE.fullmatch(page.url):raise RuntimeError("Not on module page; sign in")
    if page.url.rstrip("/")!=url.rstrip("/"):raise RuntimeError("Unexpected module redirect")
    if text_exact(page,plan["title"]).count()<1:raise RuntimeError("Module title not confirmed")
    if text_exact(page,plan["code"]).count()<1:raise RuntimeError("Module code not confirmed")
    if require_draft and text_exact(page,"Brouillon").count()<1:raise RuntimeError("Module must remain a draft")
def authenticated_go(page,url):
    go(page,url)
    if urlsplit(page.url).hostname=="platforme.epg.ma" and "login" in urlsplit(page.url).path.casefold():
        try:
            page.wait_for_url(lambda u: urlsplit(u).hostname=="platforme.epg.ma" and "login" not in urlsplit(u).path.casefold(),timeout=300000)
            go(page,url)
        except Exception as exc:
            raise RuntimeError("Connexion EPG requise. Connectez-vous dans Chrome, puis reprenez.") from exc

def open_create(page):
    authenticated_go(page,CREATE)
    if not page.url.startswith(CREATE):raise RuntimeError("Log in to EPG in Chrome, then retry")
    return form_for(page)
def create_module(page,folder,state,thumbnail):
    p=state["plan"]
    if state.get("module_attempted") and not state.get("module_url"):
        raise RuntimeError("Previous module creation is uncertain. Find its URL in EPG and enter it in the app.")
    f=open_create(page)
    fill(f,["title","titre","name"],["Titre"],p["title"])
    fill(f,["code"],["Code"],p["code"])
    fill(f,["description"],["Description"],p["description"])
    fill(f,["objectives","objectifs"],["Objectifs"],p["objectives"])
    if p.get("hours") is not None:fill(f,["hours","volume_horaire","duration_hours"],["Volume horaire"],p["hours"])
    select(f,["trainer_id","formateur_id","teacher_id"],["Formateur"],"","EPG Équipe pédagogique")
    language=state.get("language","fr")
    if language not in ("fr","en"):raise ValueError("Langue invalide")
    select(f,["language","langue"],["Langue"],language,"Anglais" if language=="en" else "Français")
    select(f,["status","statut"],["Statut"],"active","Actif")
    img=field(f,["image","thumbnail"],["Image"])
    img.set_input_files(str(thumbnail))
    state["module_attempted"]=True;save(folder,state)
    submit(page,f)
    page.wait_for_url(MODULE,timeout=20000)
    url=page.url.rstrip("/")
    module_page(page,url,p)
    state["module_url"]=url;save(folder,state)
    return url
def chapter_card(page,title):
    hits=text_exact(page,title)
    if hits.count()==0:return None
    elem=uniq(hits,"Chapter title "+title)
    # Like the corrected console script, keep the outermost ancestor
    # containing exactly one resource-add link. Never include the module
    # container (especially when the module has only one chapter).
    card=None
    while elem.count()==1:
        tag=elem.evaluate("(el)=>el.tagName.toLowerCase()")
        if tag in ("html","body") or link(elem,"Ajouter un chapitre").count():
            break
        n=link(elem,"Ajouter une ressource").count()
        if n==1:card=elem
        elif n>1:break
        elem=elem.locator("xpath=..")
    if card is None:raise RuntimeError("Chapter card not recognized: "+title)
    return card
def add_chapter(page,url,p,c,index,folder,state):
    module_page(page,url,p)
    if chapter_card(page,c["title"]) is not None:
        if state.get("pending_chapter")==index:
            state.pop("pending_chapter");save(folder,state)
        return
    if state.get("pending_chapter") is not None:
        raise RuntimeError("Previous chapter creation uncertain. Inspect module before retrying.")
    uniq(link(page,"Ajouter un chapitre"),"Add chapter").click()
    f=form_for(page)
    fill(f,["title","titre","name"],["Titre"],c["title"])
    fill(f,["description"],["Description"],c["description"])
    fill(f,["position","order","sort_order","ordre"],["Ordre","Position"],index,True)
    state["pending_chapter"]=index;save(folder,state)
    submit(page,f)
    module_page(page,url,p)
    if chapter_card(page,c["title"]) is None:raise RuntimeError("Chapter creation not confirmed: "+c["title"])
    state.pop("pending_chapter",None);save(folder,state)
def resource_title(v):
    return f'{v["n"]:03d} - '+("PDF - " if v.get("kind")=="pdf" else "")+v["title"]

def resource_key(v):
    return "pdf:"+str(v["n"]) if v.get("kind")=="pdf" else v["n"]

def import_plan(state):
    """Keep the saved pedagogical plan video-only; attach derived PDF resources."""
    p=state["plan"]
    # Resource kind is an internal property, never accepted from pasted JSON.
    if state.get("mode")!="video_pdf":
        if any("kind" in v for _,_,v in plan_rows(p)):
            return dict(p,chapters=[dict(c,videos=[{"n":v["n"],"title":v["title"]} for v in c["videos"]]) for c in p["chapters"]])
        return p
    if len(p["chapters"])!=len(state["files"]) or any(len(c["videos"])!=1 for c in p["chapters"]):
        raise ValueError("Mode vidéo + PDF : un chapitre par vidéo est obligatoire.")
    chapters=[]
    for c in p["chapters"]:
        v=c["videos"][0]; video={"n":v["n"],"title":v["title"]}
        chapters.append(dict(c,videos=[video,dict(video,kind="pdf")]))
    return dict(p,chapters=chapters)

def title_occurrences(page,title):
    # A resource title is rendered as a distinct element or as text next
    # to the "Lien externe" badge. Do not match chapter descriptions.
    hits=text_exact(page,title)
    if hits.count():return hits
    return page.get_by_text(re.compile(r"^\s*(?:Lien externe|PDF|Document PDF|Fichier PDF|Document|Fichier)\s+"+re.escape(title)+r"\s*$",re.I))
def resource_row(page,card,title):
    hits=title_occurrences(page,title)
    if hits.count()==0:return None
    hit=uniq(hits,"Resource title "+title)
    if title_occurrences(card,title).count()!=1:raise RuntimeError("Resource exists in another chapter: "+title)
    for _ in range(9):
        n=link(hit,"Modifier").count()
        if n==1 and link(hit,"Ajouter une ressource").count()==0:return hit
        if n>1 or link(hit,"Ajouter une ressource").count():break
        hit=hit.locator("xpath=..")
    raise RuntimeError("Cannot identify resource edit link: "+title)
def check_inventory(title, expected, present, external_count, empty_count, edit_count):
    """Fail closed when a chapter's visible inventory is inconsistent.
    A chapter may have one extra Modifier link (its own edit control).
    """
    if not set(present).issubset(expected) or external_count!=len(present):
        raise RuntimeError("Ressources inattendues ou ambiguës : "+title)
    if not present:
        if empty_count!=1 or edit_count>1:
            raise RuntimeError(f"Chapitre non confirmé vide : {title} (marqueurs vides : {empty_count}, liens Modifier : {edit_count})")
    elif empty_count or edit_count not in (len(present),len(present)+1):
        raise RuntimeError("Structure des ressources inattendue : "+title)

# EPG renders "Aucune ressource." in its live admin interface.
EMPTY_RESOURCE_LABEL=re.compile(r"^\s*Aucune\s+ressource\s*\.?\s*$")

def verify_pair_order(expected, present, edit_hrefs, actual_hrefs, chapter):
    """Require the actual on-screen video → PDF sequence, not the expected list."""
    if len(expected)!=2: raise RuntimeError("Structure vidéo + PDF invalide : "+chapter)
    video,pdf=expected
    if pdf in present and video not in present:
        raise RuntimeError("Ordre incorrect : PDF présent avant la vidéo. Vérifiez le brouillon "+chapter)
    if len(present)<2:return
    video_href,pdf_href=edit_hrefs[video],edit_hrefs[pdf]
    if not video_href or not pdf_href or video_href==pdf_href or actual_hrefs.count(video_href)!=1 or actual_hrefs.count(pdf_href)!=1:
        raise RuntimeError("Ordre des ressources impossible à vérifier : "+chapter)
    if actual_hrefs.index(video_href)>=actual_hrefs.index(pdf_href):
        raise RuntimeError("Ordre incorrect : la vidéo doit être avant le PDF. Corrigez le brouillon : "+chapter+" (aucune ressource supprimée).")

def chapter_inventory(page,card,c):
    expected=[resource_title(v) for v in c["videos"]]
    present=[]; external_present=0; edit_hrefs={}
    pdf_expected={resource_title(v) for v in c["videos"] if v.get("kind")=="pdf"}
    for title in expected:
        hits=title_occurrences(card,title)
        if hits.count()>1:
            raise RuntimeError("Titre de ressource en double : "+title)
        if hits.count():
            # Confirm the actual resource row, not a description or heading.
            row=resource_row(page,card,title)
            # A PDF cannot be silently accepted as an external link.
            if title in pdf_expected:
                if text_exact(row,"Lien externe").count() or text_exact(row,"PDF").count()!=1: raise RuntimeError("Type PDF natif non confirmé : "+title)
            else: external_present+=1
            if pdf_expected:edit_hrefs[title]=uniq(link(row,"Modifier"),"Resource edit").get_attribute("href")
            present.append(title)
    if text_exact(card,"Lien externe").count()!=external_present:
        raise RuntimeError("Nombre de liens externes inattendu : "+c["title"])
    check_inventory(c["title"],expected,present,
        len(present),
        card.get_by_text(EMPTY_RESOURCE_LABEL).count(),
        link(card,"Modifier").count())
    if pdf_expected:
        actual_hrefs=link(card,"Modifier").evaluate_all("(els)=>els.map(el=>el.getAttribute('href'))")
        verify_pair_order(expected,present,edit_hrefs,actual_hrefs,c["title"])
    return present

def inspect_module(page,url,p):
    """Read-only inspection: no create, edit, publish or delete clicks."""
    module_page(page,url,p)
    report=[]
    found=0
    for c in p["chapters"]:
        card=chapter_card(page,c["title"])
        if card is None:
            report.append({"Chapitre":c["title"],"État":"Absent","Ressources reconnues":0,"Attendues":len(c["videos"])})
            continue
        found+=1
        present=chapter_inventory(page,card,c)
        row={"Chapitre":c["title"],"État":"Présent","Ressources reconnues":len(present),"Attendues":len(c["videos"])}
        if any(v.get("kind")=="pdf" for v in c["videos"]):
            row["Ordre"]="Vidéo → PDF confirmé" if len(present)==2 else "En cours"
        report.append(row)
    if link(page,"Ajouter une ressource").count()!=found:
        raise RuntimeError("Le module contient un chapitre inattendu ou ambigu.")
    return report

def inspect_epg(state,provided_url=""):
    from playwright.sync_api import sync_playwright
    url=state.get("module_url") or provided_url.strip()
    if state.get("module_url") and provided_url.strip() and provided_url.strip().rstrip("/")!=url.rstrip("/"):
        raise RuntimeError("Module URL mismatch")
    if not url:raise ValueError("Renseignez l'URL du module brouillon à inspecter.")
    with exclusive(Path.home()/".epg_course_chrome.lock",wait=True), sync_playwright() as pw:
        ctx=pw.chromium.launch_persistent_context(str(Path.home()/".epg_course_chrome"),channel="chrome",headless=False)
        try:
            return inspect_module(ctx.pages[0] if ctx.pages else ctx.new_page(),url,import_plan(state))
        finally:ctx.close()

PDF_TYPES={"pdf","document_pdf","file_pdf","pdf_file"}
PDF_LABELS={"pdf","document pdf","fichier pdf","pdf (document)","document (pdf)","fichier (pdf)"}

def pdf_type_option(form, select_for_upload=False):
    control=field(form,["type","resource_type"],["Type","Type de ressource"])
    options=control.locator("option").evaluate_all("(xs)=>xs.map(x=>({value:x.value,text:x.textContent.trim()}))")
    matches=[o for o in options if o["value"].casefold() in PDF_TYPES or o["text"].casefold() in PDF_LABELS]
    if len(matches)!=1:
        raise RuntimeError("Type PDF natif non reconnu. Envoyez une capture du formulaire Ajouter une ressource (liste Type). Aucun PDF n’a été enregistré.")
    value=matches[0]["value"]
    if select_for_upload:
        control.select_option(value)
    elif control.input_value()!=value:
        raise RuntimeError("La ressource existante n’est pas de type PDF natif.")
    return value

def pdf_upload_field(form):
    # After selection, dynamic forms may reveal the file input. Do not
    # select a hidden/still-disabled field or an unrelated thumbnail.
    candidates=form.locator('input[type="file"]:visible:not([disabled])')
    try:
        candidates.first.wait_for(state="visible",timeout=4000)
    except Exception:
        raise RuntimeError("Champ de fichier PDF visible non reconnu. Envoyez une capture du formulaire PDF.")
    if candidates.count()!=1:
        raise RuntimeError("Champ de fichier PDF ambigu. Envoyez une capture du formulaire PDF.")
    control=candidates.first
    accept=(control.get_attribute("accept") or "").casefold()
    if accept and not any(x.strip() in (".pdf","application/pdf","application/*","*/*") for x in accept.split(",")):
        raise RuntimeError("Le formulaire ne semble pas accepter les PDF : "+accept)
    return control

def preflight_pdf(page,url,p):
    """Check the live PDF upload controls without saving a resource."""
    module_page(page,url,p)
    card=chapter_card(page,p["chapters"][0]["title"])
    if card is None:raise RuntimeError("Chapitre PDF introuvable")
    uniq(link(card,"Ajouter une ressource"),"Add resource").click()
    form=form_for(page)
    pdf_type_option(form,select_for_upload=True)
    pdf_upload_field(form)
    module_page(page,url,p)

def pdf_file_links(form,page_url):
    """Recognize links to the persisted PDF on its edit form, same origin only."""
    anchors=form.locator("a[href]").evaluate_all("(xs)=>xs.map(x=>({href:x.getAttribute('href'),text:(x.innerText||x.textContent||'').trim(),download:x.hasAttribute('download')}))")
    links=set()
    for a in anchors:
        u=urljoin(page_url,a["href"] or "")
        parts=urlsplit(u); path=unquote(parts.path).casefold()
        label=a["text"].casefold()
        named=bool(re.search(r"\b(?:télécharger|telecharger|download|fichier actuel|document actuel|voir le fichier|voir le pdf|ouvrir le pdf|ouvrir le fichier|voir le document|ouvrir le document)\b",label))
        # Avoid unsafe application actions. No cross-origin requests or redirects.
        if parts.scheme!="https" or parts.netloc.casefold()!="platforme.epg.ma" or parts.username or parts.password or parts.fragment: continue
        if any(segment in ("delete","destroy","publish","supprimer","publier","edit","create","logout") for segment in path.split("/")):continue
        if path.endswith(".pdf") or ("/download" in path and (named or a["download"])) or (a["download"] and named):
            links.add(u)
    return sorted(links)

def confirm_pdf_bytes(page,form,path):
    urls=pdf_file_links(form,page.url)
    if len(urls)!=1:
        raise RuntimeError("PDF enregistré mais lien de fichier actuel non identifiable dans le formulaire. Ne recréez pas la ressource. Envoyez une capture du formulaire Modifier et reprenez ensuite.")
    response=page.request.get(urls[0],timeout=30000,max_redirects=0,fail_on_status_code=False)
    try:
        if response.status!=200:
            raise RuntimeError("Impossible de vérifier le PDF enregistré (HTTP "+str(response.status)+"). Ne recréez pas la ressource.")
        content=response.body()
        if len(content)!=Path(path).stat().st_size or b"%PDF-" not in content[:1024] or hashlib.sha256(content).hexdigest()!=sha256(path):
            raise RuntimeError("Le PDF enregistré ne correspond pas au fichier local. Aucun remplacement automatique.")
    finally:
        response.dispose()

PDF_SIZE_PATTERN=r"(\d+(?:[.,]\d+)?)\s*(octets?|bytes?|[kmg]i?o|[kmg]i?b|[ob])"

def metadata_pattern(filename):
    # The real edit form shows “original filename.pdf (1.9 Mo)” below Fichier.
    return re.compile(r"^\s*"+re.escape(filename)+r"\s*\(\s*"+PDF_SIZE_PATTERN+r"\s*\)\s*$",re.I)

def displayed_size_matches(amount,unit,size):
    raw=amount.replace(",",".")
    value=Decimal(raw); unit=unit.casefold()
    precision=len(raw.split(".",1)[1]) if "." in raw else 0
    if unit in ("o","b","octet","octets","byte","bytes"):
        return value==size
    power={"k":1,"m":2,"g":3}[unit[0]]
    # The EPG display may use base 1000 or 1024 and round to the shown precision.
    # This is metadata, not a hash; allow one displayed unit of rounding/truncation.
    quantum=Decimal(10)**(-precision)
    bases=(1024,) if "i" in unit else (1000,1024)
    return value>0 and any(abs(Decimal(size)/Decimal(base**power)-value)<=quantum for base in bases)

def confirm_pdf_metadata(form,path):
    path=Path(path)
    pattern=metadata_pattern(path.name)
    matches=form.get_by_text(pattern)
    if matches.count()!=1:
        raise RuntimeError("Nom et taille du PDF enregistré non confirmés : "+path.name+". Ne recréez pas la ressource ; vérifiez le formulaire Modifier.")
    value=unicodedata.normalize("NFC",matches.inner_text()).strip()
    match=metadata_pattern(unicodedata.normalize("NFC",path.name)).fullmatch(value)
    if not match or not displayed_size_matches(match.group(1),match.group(2),path.stat().st_size):
        raise RuntimeError("Taille du PDF enregistré différente : "+path.name+". Aucun remplacement automatique.")
    return "metadata"

def confirm_pdf_saved(page,form,path):
    urls=pdf_file_links(form,page.url)
    if len(urls)>1:
        raise RuntimeError("Liens de PDF ambiguës ; aucun fichier remplacé.")
    if urls:
        confirm_pdf_bytes(page,form,path)
        return "sha256"
    # Screenshots show no download link, only the saved filename and rounded size.
    return confirm_pdf_metadata(form,path)

def verify_resource(page,url,p,c,v,src):
    card=chapter_card(page,c["title"])
    if card is None:raise RuntimeError("Chapter missing")
    row=resource_row(page,card,resource_title(v))
    if row is None:return False
    uniq(link(row,"Modifier"),"Edit resource").click()
    f=form_for(page)
    verified=True
    if v.get("kind")=="pdf":
        pdf_type_option(f)
        actual_title=field(f,["title","titre","name"],["Titre"]).input_value().strip()
        if actual_title!=resource_title(v):raise RuntimeError("Titre PDF enregistré différent.")
        verified=confirm_pdf_saved(page,f,src)
    else:
        x=field(f,["url","external_url","source_url","src","link"],["URL","Lien","Lien externe","Source","URL externe"])
        actual=x.input_value().strip()
        if actual!=src:raise RuntimeError("Existing SRC differs: "+resource_title(v))
    module_page(page,url,p)
    return verified

def clear_pending_resource(folder,state):
    state.pop("pending_resource",None)
    state.pop("pending_resource_at",None)
    save(folder,state)

def absent_resource_inventory(page,url,p,c,v):
    """Require an inventory compatible with the plan and no unrecognized edit link."""
    inspect_module(page,url,p)
    card=chapter_card(page,c["title"])
    if card is None:
        raise RuntimeError("Chapitre absent : aucune nouvelle tentative.")
    present=chapter_inventory(page,card,c)
    title=resource_title(v)
    if title in present or title_occurrences(page,title).count():
        return False
    expected_hrefs=[]
    for name in present:
        row=resource_row(page,card,name)
        href=uniq(link(row,"Modifier"),"Resource edit").get_attribute("href")
        if not href:
            raise RuntimeError("Lien de modification non reconnu : reprise bloquée.")
        expected_hrefs.append(href)
    all_hrefs=link(card,"Modifier").evaluate_all("(els)=>els.map(el=>el.getAttribute('href'))")
    if any(all_hrefs.count(href)!=1 for href in expected_hrefs):
        raise RuntimeError("Inventaire des ressources ambigu : reprise bloquée.")
    extras=[href for href in all_hrefs if href not in expected_hrefs]
    # The sole permitted extra edit control belongs to the chapter itself.
    if len(extras)>1 or any(not href or not re.search(r"/(?:chapters?|chapitres?)/",urlsplit(href).path,re.I)
                              or re.search(r"/(?:resources?|ressources?)/",urlsplit(href).path,re.I) for href in extras):
        raise RuntimeError("Lien Modifier non identifié dans le chapitre : aucun nouvel envoi.")
    return True

def reconcile_pending(page,url,p,c,v,src,folder,state,progress):
    """Only an explicit new launch may retry its exact pending resource, once."""
    key=resource_key(v)
    if state.get("pending_resource")!=key:
        raise RuntimeError("Une autre ressource reste à confirmer : aucun nouvel envoi.")
    if str(key) in state.get("epg_verified",{}):
        raise RuntimeError("Ressource autrefois confirmée mais absente : aucun nouvel envoi.")
    progress("Reprise de l’enregistrement précédent — vérification du brouillon : "+resource_title(v))
    if not absent_resource_inventory(page,url,p,c,v):
        verified=verify_resource(page,url,p,c,v,src)
        if not verified:raise RuntimeError("Ressource présente mais non vérifiée : aucun nouvel envoi.")
        clear_pending_resource(folder,state)
        return verified
    # Allow any previous request to settle; legacy journals have no POST timestamp.
    stamp=state.get("pending_resource_at")
    elapsed=time.time()-stamp if isinstance(stamp,(int,float)) and not isinstance(stamp,bool) else None
    if elapsed is not None and elapsed<0:
        raise RuntimeError("Horloge du PC incohérente avec le journal : aucun nouvel envoi.")
    delay=max(20,180-elapsed) if elapsed is not None else 30
    progress(f"Ressource absente — seconde vérification dans {int(delay+0.999)} s…")
    time.sleep(delay)
    if not absent_resource_inventory(page,url,p,c,v):
        verified=verify_resource(page,url,p,c,v,src)
        if not verified:raise RuntimeError("Ressource présente mais non vérifiée : aucun nouvel envoi.")
        clear_pending_resource(folder,state)
        return verified
    # Keep the old guard on disk until the next submission is journaled.
    progress("Deux contrôles concordants : nouvelle tentative unique pour "+resource_title(v))
    return False

def form_error_details(page,url):
    """Keep useful validation feedback before returning to the module."""
    try:
        current=page.url
        if not isinstance(current,str) or current.rstrip("/")==url.rstrip("/"):return ""
        if urlsplit(current).hostname!="platforme.epg.ma":return ""
        messages=page.locator('[role="alert"]:visible, .alert-danger:visible, .text-red-600:visible, .text-red-500:visible').all_inner_texts()
        invalid=page.locator('form input:invalid, form select:invalid, form textarea:invalid').evaluate_all("(xs)=>xs.map(e=>e.validationMessage)")
        return " ; ".join(dict.fromkeys(x.strip() for x in messages+invalid if isinstance(x,str) and x.strip()))[:600]
    except Exception:
        return ""

def add_resource(page,url,p,c,v,src,position,folder,state,*,retry_pending=False,progress=lambda s:None):
    key=resource_key(v)
    module_page(page,url,p)
    verified=verify_resource(page,url,p,c,v,src)
    if verified:
        if v.get("kind")=="pdf":
            chapter_inventory(page,chapter_card(page,c["title"]),c)
        if state.get("pending_resource")==key:
            clear_pending_resource(folder,state)
        return verified
    if state.get("pending_resource") is not None:
        if not retry_pending or state.get("pending_resource")!=key:
            raise RuntimeError("Previous resource creation uncertain. Inspect module before retrying.")
        recovered=reconcile_pending(page,url,p,c,v,src,folder,state,progress)
        if recovered:
            return recovered
    card=chapter_card(page,c["title"])
    if card is None:raise RuntimeError("Chapter not recognized: "+c["title"])
    present=chapter_inventory(page,card,c)
    if v.get("kind")=="pdf":
        video_titles=[resource_title(x) for x in c["videos"] if x.get("kind")!="pdf"]
        if len(video_titles)!=1 or video_titles[0] not in present:
            raise RuntimeError("La vidéo doit être enregistrée avant son PDF.")
    uniq(link(card,"Ajouter une ressource"),"Add resource").click()
    f=form_for(page)
    fill(f,["title","titre","name"],["Titre"],resource_title(v))
    if v.get("kind")=="pdf":
        pdf_type_option(f,select_for_upload=True)
        pdf_upload_field(f).set_input_files(str(src))
    else:
        select(f,["type","resource_type"],["Type","Type de ressource"],"external_link","Lien externe")
        fill(f,["url","external_url","source_url","src","link"],["URL","Lien","Lien externe","Source","URL externe"],src)
    fill(f,["position","order","sort_order","ordre"],["Ordre","Position"],position,True)
    state["pending_resource"]=key;state["pending_resource_at"]=time.time();save(folder,state)
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    timed_out=False
    try:
        submit(page,f)
    except PlaywrightTimeout:
        # The POST may already have succeeded. Never submit a second time.
        timed_out=True
        try: page.wait_for_url(MODULE,timeout=30000)
        except PlaywrightTimeout: pass
    details=form_error_details(page,url)
    module_page(page,url,p)
    verified=verify_resource(page,url,p,c,v,src)
    if not verified:
        message=("Le délai d’enregistrement a expiré" if timed_out else "EPG n’a pas confirmé l’enregistrement")
        raise RuntimeError(message+" ; aucun second envoi automatique durant ce lancement : "+resource_title(v)+
                           (". Détail EPG : "+details if details else ". Relancez pour vérifier la ressource précédente."))
    if v.get("kind")=="pdf":
        chapter_inventory(page,chapter_card(page,c["title"]),c)
    clear_pending_resource(folder,state)
    return verified
def import_epg(folder,state,thumbnail,provided_url="",progress=lambda s:None,*,recover_pending=False):
    from playwright.sync_api import sync_playwright
    retry_key=state.get("pending_resource") if recover_pending else None
    pdfs=pdf_sources(folder,state)
    pdf_hashes={f["n"]:f["sha256"] for f in state.get("pdfs",[])}
    p=import_plan(state)
    if not all(f.get("src") for f in state["files"]):raise ValueError("All Drive links must be generated first")
    if not Path(thumbnail).is_file() or Path(thumbnail).stat().st_size>5*1024*1024:raise ValueError("Thumbnail missing or exceeds 5 MB")
    state.pop("epg_complete",None);state.pop("epg_order_checked",None);save(folder,state)
    profile=Path.home()/".epg_course_chrome"
    with exclusive(Path.home()/".epg_course_chrome.lock",wait=True,progress=progress), sync_playwright() as pw:
        context=pw.chromium.launch_persistent_context(str(profile),channel="chrome",headless=False,viewport={"width":1400,"height":900})
        try:
            page=context.pages[0] if context.pages else context.new_page()
            url=state.get("module_url") or provided_url.strip()
            if state.get("module_url") and provided_url.strip() and provided_url.strip().rstrip("/")!=state["module_url"].rstrip("/"):raise RuntimeError("Module URL mismatch")
            if url:
                inspect_module(page,url,p)
                state["module_url"]=url;save(folder,state)
            else:
                progress("Creating module draft")
                url=create_module(page,folder,state,thumbnail)
            for i,c in enumerate(p["chapters"],1):
                progress(f'Chapter {i}: {c["title"]}')
                add_chapter(page,url,p,c,i,folder,state)
            inspect_module(page,url,p)
            if pdfs:
                progress("Vérification du formulaire PDF natif (aucun enregistrement)")
                preflight_pdf(page,url,p)
            state.pop("epg_complete",None);save(folder,state)
            lookup={f["n"]:f["src"] for f in state["files"]}
            rows=plan_rows(p)
            for index,(i,c,v) in enumerate(rows,1):
                is_pdf=v.get("kind")=="pdf"
                src=pdfs[v["n"]] if is_pdf else lookup[v["n"]]
                progress(f'Resource {index}/{len(rows)} — '+resource_title(v))
                if is_pdf and sha256(src)!=pdf_hashes[v["n"]]:
                    raise ValueError("PDF modifié pendant l’import : "+str(src))
                args=(page,url,p,c,v,src,c["videos"].index(v)+1,folder,state)
                if retry_key is not None and resource_key(v)==retry_key:
                    verification=add_resource(*args,retry_pending=True,progress=progress)
                    retry_key=None
                else:
                    verification=add_resource(*args)
                if is_pdf and sha256(src)!=pdf_hashes[v["n"]]:
                    raise ValueError("PDF modifié pendant l’import : "+str(src))
                if is_pdf:
                    if verification not in ("sha256","metadata"):raise RuntimeError("Mode de vérification PDF non confirmé")
                    state.setdefault("pdf_verification",{})[str(v["n"])]=verification
                    value=("sha256:" if verification=="sha256" else "metadata; sha256 local:")+pdf_hashes[v["n"]]
                else:value=src
                state.setdefault("epg_verified",{})[str(resource_key(v))]=value
                save(folder,state)
            inspect_module(page,url,p)
            actual=link(page,"Ajouter une ressource").count()
            if actual!=len(p["chapters"]):raise RuntimeError("Unexpected chapter count: "+str(actual))
            actual_videos=text_exact(page,"Lien externe").count()
            if actual_videos!=len(state["files"]):raise RuntimeError("Unexpected number of external resources: "+str(actual_videos))
            report=inspect_module(page,url,p)
            if any(r["Ressources reconnues"]!=r["Attendues"] for r in report) or sum(r["Ressources reconnues"] for r in report)!=len(rows):
                raise RuntimeError("Nombre total de ressources non confirmé.")
            if pdfs:state["epg_order_checked"]=True
            state["epg_complete"]=True;save(folder,state)
            progress("EPG draft verified: "+url)
            return url
        finally:
            context.close()
def login():
    from playwright.sync_api import sync_playwright
    with exclusive(Path.home()/".epg_course_chrome.lock",wait=True), sync_playwright() as pw:
        ctx=pw.chromium.launch_persistent_context(str(Path.home()/".epg_course_chrome"),channel="chrome",headless=False)
        try:
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            open_create(page)
        finally:ctx.close()
