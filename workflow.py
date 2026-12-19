"""One-click workflow with explicit permission in the UI; never publishes."""
import json
from pathlib import Path
import core, epg, codex_ai, thumbnail

THUMBNAIL_REQUIRED = "thumbnail_required"

def selected_thumbnail(folder,state,allow_local=False):
    name=state.get("thumbnail_file")
    if name not in ("EPG_thumbnail.png","EPG_thumbnail_AI.jpg"): return None
    if (name=="EPG_thumbnail.png" or state.get("thumbnail_origin")=="local") and not allow_local: return None
    path=Path(folder)/name
    if not path.is_file() or not 0<path.stat().st_size<=5_000_000: return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            if im.format not in ("JPEG","PNG") or getattr(im,"is_animated",False): return None
            im.verify()
    except (OSError,ValueError): return None
    return path


def run(folder,state,root,module_url,progress,*,allow_local=True,auto_thumbnail=True,feedback="",batch_size=5,transfers=2,chunk_mb=64,min_resolution=0,recover_pending=False):
    if state.get("ai_thumbnail_pending") and not auto_thumbnail:
        raise ValueError("Validez ou abandonnez d'abord la miniature en attente.")
    if state.get("module_attempted") and not (state.get("module_url") or module_url.strip()):
        raise ValueError("Retrouvez l'URL du brouillon précédent avant de reprendre.")
    url=module_url.strip()
    if url and not epg.MODULE.fullmatch(url):raise ValueError("URL de brouillon EPG invalide.")
    if url and state.get("module_url") and url.rstrip("/")!=state["module_url"].rstrip("/"):
        raise ValueError("URL de reprise différente du brouillon enregistré.")
    core.pdf_sources(folder,state)
    if state.get("ai_thumbnail_pending") and auto_thumbnail:
        progress("Ancienne proposition non validée ignorée ; son fichier reste conservé.")
        state.pop("ai_thumbnail_pending");core.save(folder,state)
    prepare_plan(folder,state,progress,feedback)
    if url or state.get("module_url"):
        progress("Inspection du brouillon existant avant tout transfert…")
        epg.inspect_epg(state,url or state["module_url"])
    image=selected_thumbnail(folder,state,allow_local)
    if image is None and auto_thumbnail and allow_local:
        progress("Création automatique de la miniature locale (sans IA)…")
        image=core.make_thumbnail(folder,state)
    if image is None:
        progress("Plan prêt : importez et validez la miniature ChatGPT. Aucun transfert lancé.")
        return THUMBNAIL_REQUIRED
    progress("Préparation et vérification des fichiers…")
    core.prepare(folder,state)
    core.upload(folder,state,root,progress,batch_size=batch_size,transfers=transfers,chunk_mb=chunk_mb,min_resolution=min_resolution,verified_module_url=url)
    core.share(folder,state,progress)
    if recover_pending:
        epg.import_epg(folder,state,image,module_url,progress,recover_pending=True)
    else:
        epg.import_epg(folder,state,image,module_url,progress)
    return "complete"

def prepare_plan(folder,state,progress=lambda s:None,feedback=""):
    core.pdf_sources(folder,state)
    if not state.get("plan") or codex_ai.current_proposal(state) or codex_ai.needs_content_plan(state):
        if codex_ai.plan_locked(state): raise ValueError("Plan verrouillé ou proposition en attente.")
        progress("Génération / validation du plan via ChatGPT (Codex)…")
        p=codex_ai.current_proposal(state) or codex_ai.propose_plan(folder,state,feedback)
        codex_ai.commit_plan(folder,state,json.dumps(p,ensure_ascii=False))
    else:
        core.parse_plan(json.dumps(state["plan"]),len(state["files"]),state.get("mode")=="video_pdf")
    # The optional premium prompt is ready even if an upload later fails.
    write_thumbnail_prompt(folder,state)
    return state["plan"]

def write_thumbnail_prompt(folder,state):
    return thumbnail.atomic_write(Path(folder)/"EPG_thumbnail_prompt.txt",
        thumbnail.prompt(state["plan"],len(state["files"]),state.get("language","fr")).encode("utf-8"))
