"""Lecture et actions explicites sur le module existant et l’affectation individuelle."""
import re
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urljoin, urlsplit, parse_qs, urlencode

import epg
import suivi
from locks import exclusive
from suivi import compact, same_person

ASSIGN = epg.BASE + "/admin/module-assignments"
CREATE = ASSIGN + "/create"
NUMBER = r"EPG-\d{4}-\d+"

@contextmanager
def browser(log=lambda m: None, *, whatsapp=False):
    from playwright.sync_api import sync_playwright
    path = Path.home() / (".epg_course_whatsapp" if whatsapp else ".epg_course_chrome")
    with exclusive(path.with_name(path.name + ".lock"), wait=True, progress=log), sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(path), channel="chrome", headless=False,
            viewport={"width":1380, "height":900})
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(15000)
            yield page
        finally:
            ctx.close()


def module_status(page, state):
    suivi.identity(state)
    epg.module_page(page, state["module_url"], state["plan"], require_draft=False)
    draft = epg.text_exact(page, "Brouillon").count()
    public = epg.text_exact(page, "Publié").count()
    if (draft, public) not in ((1, 0), (0, 1)):
        raise RuntimeError("État Brouillon / Publié ambigu. Vérifiez le module dans EPG.")
    if epg.text_exact(page, "Actif").count() != 1:
        raise RuntimeError("L’état Actif du module n’est pas confirmé.")
    counts = re.findall(r"\bAffectations\s*:\s*(\d+)\b", page.locator("body").inner_text(), re.I)
    return {"published": bool(public), "count": int(counts[0]) if len(counts) == 1 else None}


def publication(page, folder, state, *, confirmed=False):
    """No click on a read-only status check, including recovery after a timeout."""
    log = suivi.record(state)
    pending = log.get("pending", {}).get("step")
    if pending and pending != "published":
        raise ValueError("Terminez d’abord la vérification en cours.")
    current = module_status(page, state)
    if current["published"]:
        if pending:
            suivi.finish(folder, state, "published", {"verification":"EPG"})
        elif not log.get("published"):
            log["published"] = {"verification":"EPG", "at":suivi.stamp()}
            suivi.save(folder, state, log)
        return current
    if log.get("published"):
        raise RuntimeError("Le module marqué publié est à nouveau en brouillon. Vérifiez-le sur EPG.")
    if pending:
        # No retry in this action. A later publication needs another explicit click.
        log.pop("pending")
        suivi.save(folder, state, log)
        return current
    if confirmed is not True:
        return current
    plan = epg.import_plan(state)
    reports = epg.inspect_module(page, state["module_url"], plan)
    if not reports or any(r["Ressources reconnues"] != r["Attendues"] for r in reports):
        raise RuntimeError("L’inventaire du brouillon a changé. Publication interrompue.")
    button = epg.uniq(page.get_by_role("button", name="Publier", exact=True), "Publier")
    form = epg.uniq(button.locator("xpath=ancestor::form[1]"), "Formulaire de publication")
    target = urljoin(page.url, button.get_attribute("formaction") or form.get_attribute("action") or "")
    method = (button.get_attribute("formmethod") or form.get_attribute("method") or "GET").upper()
    if method != "POST" or target.rstrip("/") not in {state["module_url"].rstrip("/") + "/"+end for end in ("publish","publier")}:
        raise RuntimeError("Formulaire de publication non reconnu. Publiez depuis EPG puis utilisez « Vérifier sur EPG ».")
    if form.locator('input[name="_method"][value="DELETE" i]').count():
        raise RuntimeError("Action de formulaire incompatible.")
    def dialog(d):
        if d.type == "confirm" and re.search(r"publi", d.message, re.I) and not re.search(r"supprim|effac|désactiv",d.message,re.I):
            d.accept()
        else:
            d.dismiss()
    suivi.begin(folder, state, "published", {"module":suivi.module_id(state)}, confirmed=confirmed)
    page.on("dialog", dialog)
    try:
        button.click(timeout=60000)
        page.wait_for_load_state("domcontentloaded", timeout=60000)
    finally:
        page.remove_listener("dialog", dialog)
    after = module_status(page, state)
    if not after["published"]:
        raise RuntimeError("Publication non confirmée. Vérifiez sur EPG avant toute nouvelle tentative.")
    suivi.finish(folder, state, "published", {"verification":"EPG"})
    return after


def read_page(page, url):
    epg.authenticated_go(page, url)
    parts = urlsplit(page.url)
    if parts.scheme != "https" or parts.netloc != "platforme.epg.ma" or parts.path.rstrip("/") != urlsplit(url).path.rstrip("/"):
        raise RuntimeError("Page EPG inattendue. Vérifiez la connexion et les droits du compte.")


def candidate(href, text, name):
    parts = urlsplit(urljoin(CREATE, href or ""))
    if (parts.scheme, parts.netloc, parts.path.rstrip("/")) != ("https","platforme.epg.ma","/admin/module-assignments/create"):
        return None
    ids = parse_qs(parts.query).get("student_id", [])
    match = re.fullmatch(r"("+NUMBER+r")\s*[—–-]\s*(.+)", compact(text), re.I)
    if len(ids)!=1 or not re.fullmatch(r"[1-9]\d*", ids[0]) or not match or not same_person(name, match[2]):
        return None
    return {"id":ids[0], "matricule":match[1], "name":match[2]}


def students(page, state, name):
    suivi.need(state, "published")
    tokens = compact(name).split()
    if not tokens:
        raise ValueError("Renseignez le nom de l’étudiant.")
    # A platform may index first and last names in separate fields.
    result = {}
    for query in dict.fromkeys([compact(name), " ".join(reversed(tokens)), *sorted(tokens,key=len,reverse=True)]):
        read_page(page, CREATE + "?" + urlencode({"search":query}))
        for link in page.locator('a[href*="student_id="]').all():
            if not link.is_visible():
                continue
            info = candidate(link.get_attribute("href"), link.inner_text(), name)
            if info:
                result[info["id"]] = info
        if result:
            break
    if not result:
        raise ValueError("Aucun étudiant correspondant au nom complet. Corrigez l’orthographe puis relancez la recherche.")
    return list(result.values())


def options(control):
    return control.locator("option").evaluate_all(
        """els => els.filter(e=>!e.disabled && e.value.trim()).map(e=>({value:e.value,label:e.textContent.trim().replace(/\\s+/g,' ')}))""")


def assignment_controls(page, state, student):
    if not re.fullmatch(r"[1-9]\d*",student["id"]):
        raise ValueError("Identifiant EPG incorrect.")
    read_page(page, CREATE + "?" + urlencode({"student_id":student["id"]}))
    if parse_qs(urlsplit(page.url).query).get("student_id") != [student["id"]]:
        raise ValueError("L’identifiant de l’étudiant a changé.")
    header = re.compile(r"^\s*" + re.escape(student["name"]) + r"\s*[—–-]\s*" + re.escape(student["matricule"])+r"\s*$",re.I)
    epg.uniq(page.get_by_text(header), "Nom et matricule de l’étudiant")
    f = epg.form_for(page)
    button = epg.uniq(f.get_by_role("button", name="Enregistrer", exact=True), "Enregistrer")
    url = urljoin(page.url,button.get_attribute("formaction") or f.get_attribute("action") or "")
    method = (button.get_attribute("formmethod") or f.get_attribute("method") or "").upper()
    if url.rstrip("/") != ASSIGN or method!="POST" or f.locator('input[name="_method"]').count():
        raise RuntimeError("Le formulaire d’affectation individuelle n’est pas reconnu.")
    ids = f.locator('[name="student_id"]')
    if ids.count() and (ids.count()!=1 or ids.input_value()!=student["id"]):
        raise RuntimeError("L’étudiant du formulaire ne correspond pas au choix confirmé.")
    inputs = {
        "registration":epg.field(f,["enrollment_id","inscription_id","registration_id","student_enrollment_id"],["Inscription"]),
        "module":epg.field(f,["module_id"],["Module"]),
        "opening":epg.field(f,["opens_at","open_date","start_date","opened_at","available_from","starts_at"],["Date d'ouverture","Date d’ouverture"]),
        "closing":epg.field(f,["expected_end_at","expected_end_date","end_date","ends_at","due_at","available_until"],["Fin prévue"]),
        "order":epg.field(f,["sort_order","order","position","ordre"],["Ordre"]),
        "hidden":epg.field(f,[],["Masquer"],optional=True)
    }
    if inputs["hidden"] is None:
        inputs["hidden"]=epg.uniq(f.locator('input[type="checkbox"]'),"Masquer")
    if inputs["hidden"].get_attribute("type")!="checkbox":
        raise RuntimeError("Le contrôle Masquer n’est pas reconnu.")
    mid = suivi.module_id(state)
    candidates = [o for o in options(inputs["module"]) if o["value"] == mid]
    if len(candidates)!=1 or candidates[0]["label"]!=compact(state["plan"]["title"]):
        raise RuntimeError("Le titre et l’identifiant du module publié ne correspondent pas à la liste EPG.")
    return f,inputs


def search_assignment(page, state, student):
    """Require the same student's ID or matricule and the same module in one visible row."""
    read_page(page, ASSIGN)
    search = page.locator('form input[name="search"]:visible')
    if search.count()==1:
        read_page(page, ASSIGN+"?"+urlencode({"search":student["matricule"]}))
    mid = suivi.module_id(state)
    rows=page.locator('table tbody tr:visible, [data-assignment-id]:visible')
    for row in rows.all():
        text=compact(row.inner_text())
        links=row.locator("a[href]").evaluate_all("xs=>xs.map(x=>x.pathname.replace(/\\/$/,''))")
        who = bool(re.search(r"(?<![\w-])"+re.escape(student["matricule"])+r"(?![\w-])",text,re.I)) or "/admin/students/"+student["id"] in links
        which = "/admin/modules/"+mid in links or bool(re.search(r"(?<![\w-])"+re.escape(state["plan"]["code"])+r"(?![\w-])",text))
        if who and which:
            return True
    return False


def check_target(page, state, student):
    status=module_status(page,state)
    if not status["published"]:
        raise ValueError("Le module doit être publié avant l’affectation.")
    if status["count"] != 0 and search_assignment(page,state,student):
        return {"found":True, "count":status["count"],"registrations":[]}
    _,fields=assignment_controls(page,state,student)
    enrollments=options(fields["registration"])
    if not enrollments:
        raise ValueError("Aucune inscription active proposée par EPG.")
    return {"found":False,"count":status["count"],"registrations":enrollments}


def assign(page, folder, state, data, preview, *, confirmed=False, absence_checked=False):
    log=suivi.need(state,"published")
    if not confirmed or log.get("assigned") or log.get("pending"):
        raise ValueError("Affectation sans confirmation ou déjà traitée.")
    student=data["student"]
    fresh=check_target(page,state,student)
    if fresh!=preview:
        raise RuntimeError("Les affectations ou les inscriptions ont changé. Actualisez la vérification.")
    if fresh["found"]:
        raise RuntimeError("Le module est déjà affecté à cet étudiant.")
    if fresh["count"]!=0 and not absence_checked:
        raise ValueError("Vérifiez les affectations existantes avant de continuer.")
    if data["registration"] not in fresh["registrations"]:
        raise ValueError("Inscription non reconnue.")
    f,fields=assignment_controls(page,state,student)
    values={"module":suivi.module_id(state), "registration":data["registration"]["value"],
            "opening":data["opening"], "closing":data["closing"], "order":str(data["order"])}
    for k,v in values.items():
        if k in ("registration","module"):
            fields[k].select_option(value=v)
        else:
            fields[k].fill(v)
    fields["hidden"].uncheck()
    if (any(fields[k].input_value()!=v for k,v in values.items()) or fields["hidden"].is_checked()
            or not f.evaluate("f=>f.checkValidity()")):
        raise RuntimeError("Contrôlez les dates, l’inscription, le module et leur visibilité.")
    suivi.begin(folder,state,"assigned",data,confirmed=confirmed)
    epg.submit(page,f)
    if not page.url.startswith(ASSIGN) or urlsplit(page.url).netloc!="platforme.epg.ma":
        raise RuntimeError("Affectation à vérifier dans EPG. Aucun nouvel envoi automatique.")
    text=compact(page.locator("body").inner_text())
    success=bool(re.search(r"(?:affectation\s+(?:du module\s+)?(?:créée|enregistrée|ajoutée|effectuée|réussie)|module\s+(?:a été\s+)?affecté)(?:\s|[.!]|$)",text,re.I))
    if search_assignment(page,state,student):
        verified="EPG · matricule et module"
    elif success and preview["count"] is not None and module_status(page,state)["count"]==preview["count"]+1:
        verified="EPG · confirmation et compteur"
    else:
        raise RuntimeError("EPG n’a pas confirmé l’affectation de façon certaine. Contrôlez la liste, sans cliquer une deuxième fois sur Enregistrer.")
    suivi.finish(folder,state,"assigned",dict(data,verification=verified))


def existing(folder,state,student,number,*,checked=False):
    if not checked:
        raise ValueError("Vérifiez d’abord l’affectation existante.")
    data={"student":student,"number":number,"verification":"affectation existante confirmée par l’administrateur"}
    suivi.begin(folder,state,"assigned",data,confirmed=checked)
    suivi.finish(folder,state,"assigned",data)
