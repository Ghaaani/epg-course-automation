"""Import a numbered, existing Google Drive video folder directly into a draft.

The Drive reader never changes sharing or downloads video bytes. The existing
EPG adapter performs and verifies all module/chapter/resource writes.
"""
import hashlib
import json
import math
import re
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode

import core
import codex_ai
import epg
import workflow

ID = re.compile(r"[A-Za-z0-9_-]{10,200}")


def parse_folder_url(url):
    try:
        u = urlsplit(str(url).strip())
        match = re.fullmatch(r"/drive/(?:u/\d+/)?folders/([A-Za-z0-9_-]{10,200})/?", u.path)
        if u.scheme != "https" or u.netloc != "drive.google.com" or not match:
            raise ValueError
        keys = parse_qs(u.query).get("resourcekey", [])
        if len(keys) > 1 or (keys and not re.fullmatch(r"[A-Za-z0-9_-]{1,300}", keys[0])):
            raise ValueError
        return match.group(1), keys[0] if keys else ""
    except (TypeError, ValueError):
        raise ValueError("Collez un lien de dossier Google Drive https://drive.google.com/drive/folders/…") from None


def drive_remotes():
    """List names/types only: do not inspect rclone credentials."""
    result = []
    for line in core.run_rclone("listremotes", "--long").splitlines():
        match = re.fullmatch(r"\s*([^:\r\n]+:)\s+drive\s*", line, re.I)
        if match and match.group(1) not in result:
            result.append(match.group(1))
    return result


def make_src(file_id, resource_key=""):
    if not isinstance(file_id, str) or not ID.fullmatch(file_id):
        raise ValueError("Identifiant vidéo Drive invalide.")
    result = f"https://drive.google.com/file/d/{file_id}/preview"
    if resource_key:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,300}", resource_key):
            raise ValueError("Clé de ressource Drive invalide.")
        result += "?" + urlencode({"resourcekey": resource_key})
    return result


def parse_items(items):
    """Validate strict 1..N order; never infer the missing video or reorder by title."""
    if not isinstance(items, list):
        raise ValueError("Liste Google Drive invalide.")
    videos = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Entrée Drive invalide.")
        name = item.get("Name")
        mime = str(item.get("MimeType", ""))
        if item.get("IsDir") or not isinstance(name, str):
            continue
        if Path(name).suffix.lower() not in core.EXTS:
            if mime.startswith("video/"):
                raise ValueError("Extension vidéo non reconnue : " + name)
            continue
        if not mime.startswith("video/") and mime not in ("", "application/octet-stream"):
            raise ValueError("Type de fichier inattendu : " + name)
        if "/" in name or "\\" in name or name in (".", ".."):
            raise ValueError("Nom vidéo non pris en charge : " + name)
        n = core.number(Path(name))
        if n is None or n < 1:
            raise ValueError("Numéro absent : " + name + " (numérotez les vidéos 001, 002, …)")
        file_id = item.get("ID")
        if item.get("OrigID") and item["OrigID"] != file_id:
            raise ValueError("Raccourci Drive ambigu : " + name)
        size = item.get("Size")
        if type(size) is not int or size <= 0:
            raise ValueError("Vidéo vide ou taille inconnue : " + name)
        resource_key = item.get("ResourceKey") or ""
        videos.append({"n": n, "original": name, "size": size,
                       "drive_id": file_id, "src": make_src(file_id, resource_key),
                       "modified": str(item.get("ModTime") or "")})
    if not videos:
        raise ValueError("Aucune vidéo directement dans ce dossier Drive.")
    videos.sort(key=lambda v: v["n"])
    if [v["n"] for v in videos] != list(range(1, len(videos) + 1)):
        raise ValueError("Numérotation incomplète ou en double. Vérifiez les vidéos 001 à " + str(len(videos)) + ". Aucun import lancé.")
    if len({v["drive_id"] for v in videos}) != len(videos):
        raise ValueError("Un identifiant Drive correspond à plusieurs vidéos.")
    if len({v["original"].casefold() for v in videos}) != len(videos):
        raise ValueError("Noms Drive en double.")
    return videos


def list_videos(remote, url):
    folder_id, resource_key = parse_folder_url(url)
    if remote not in drive_remotes():
        raise ValueError("Sélectionnez un compte Google Drive rclone configuré.")
    args = ["lsjson", remote, "--files-only", "--drive-root-folder-id", folder_id, "--drive-skip-shortcuts"]
    if resource_key:
        args += ["--drive-resource-key", resource_key]
    return parse_items(json.loads(core.run_rclone(*args)))


def job_folder(url, base=None):
    folder_id, _ = parse_folder_url(url)
    return (Path(base) if base is not None else Path.home() / ".epg_course" / "express") / folder_id


def source_fields(files):
    return [(f["n"], f["original"], f["size"], f["drive_id"], f["src"], f.get("modified", "")) for f in files]


def verify_source(state, remote, url, files):
    if state.get("mode") != "drive_express" or state.get("express_remote") != remote or parse_folder_url(state["express_url"]) != parse_folder_url(url):
        raise ValueError("Cette progression appartient à un autre dossier ou compte Drive. Utilisez le compte et le lien d’origine.")
    if source_fields(state["files"]) != source_fields(files):
        raise ValueError("La playlist Drive a changé depuis sa première validation. Le journal est conservé ; vérifiez le dossier au lieu de réimporter automatiquement.")


def open_job(folder, remote, url, expected_count=0):
    """Read and persist a manifest only after validation; caller holds job lock."""
    files = list_videos(remote, url)
    if expected_count and expected_count != len(files):
        raise ValueError(f"{len(files)} vidéos détectées, {expected_count} attendues. Aucun import lancé.")
    folder = Path(folder)
    if (folder / core.STATE).is_file():
        state = core.load(folder)
        verify_source(state, remote, url, files)
        return state
    state = {"mode": "drive_express", "language": "fr", "express_remote": remote,
             "express_url": url.strip(), "files": files}
    folder.mkdir(parents=True, exist_ok=True)
    core.save(folder, state)
    return state


def clean_title(filename):
    title = Path(filename).stem
    title = re.sub(r"^\s*(?:(?:chapitre|chapter)\s+)?\d+\s*[-_.–— :]+", "", title, flags=re.I)
    title = re.sub(r"^\s*EP\s*\d+\s*[#:\-–— ]+", "", title, flags=re.I)
    title = re.sub(r"\s+", " ", title).strip(" -–—#")
    if not title:
        raise ValueError("Titre à renseigner pour " + filename)
    return title


def manual_template(state):
    return {"title": "", "code": "", "description": "", "objectives": "", "hours": None,
            "chapters": [{"title": clean_title(f["original"]),
                          "description": "Séquence consacrée à : " + clean_title(f["original"]) + ".",
                          "videos": [{"n": f["n"], "title": clean_title(f["original"])}]}
                         for f in state["files"]]}


def unique_code(title, url):
    slug = re.sub(r"[^A-Z0-9]+", "-", core.slug(title).upper()).strip("-")[:30].rstrip("-") or "COURS"
    suffix = hashlib.sha256(parse_folder_url(url)[0].encode()).hexdigest()[:8].upper()
    return f"EPG-{slug}-{suffix}"


def validate_plan(plan, count):
    p = core.parse_plan(json.dumps(plan, ensure_ascii=False), count)
    if len(p["chapters"]) != count or any(len(c["videos"]) != 1 for c in p["chapters"]):
        raise ValueError("Le mode Express exige exactement un chapitre par vidéo.")
    if p.get("hours") is not None and not math.isfinite(p["hours"]):
        raise ValueError("Volume horaire invalide.")
    return p


def locked(state):
    return bool(state.get("module_attempted") or state.get("module_url") or state.get("epg_verified") or state.get("pending_chapter") is not None or state.get("pending_resource") is not None)


def propose(folder, state, feedback=""):
    if locked(state):
        raise ValueError("Le brouillon a déjà été engagé ; le plan est verrouillé.")
    instructions = ("EXIGENCE ABSOLUE : créer exactement UN chapitre par vidéo, avec les vidéos n=1 à N, "
                    "sans regroupement. Donner le même titre professionnel au chapitre et à sa vidéo, "
                    "mais conserver les numéros de parties, les normes et les distinctions techniques. "
                    "Ne pas inventer le contenu, le volume horaire ni des qualifications. " + feedback.strip())
    p = validate_plan(codex_ai.generate_plan(state, instructions), len(state["files"]))
    # Stable folder-specific code prevents reusing a generic AI-proposed code.
    p["code"] = unique_code(p["title"], state["express_url"])
    state["express_proposal"] = p
    core.save(folder, state)
    return p


def commit(folder, state, plan):
    if locked(state):
        raise ValueError("Plan verrouillé après le début de l’import.")
    if not plan.get("code", "").strip():
        plan = dict(plan, code=unique_code(plan.get("title", ""), state["express_url"]))
    p = validate_plan(plan, len(state["files"]))
    if p != state.get("plan"):
        for key in ("thumbnail_file", "thumbnail_origin", "ai_thumbnail_approved"):
            state.pop(key, None)
    state["plan"] = p
    state.pop("express_proposal", None)
    core.save(folder, state)
    return p


def import_draft(folder, state, module_url, progress=lambda s: None, *, access_confirmed=False, new_confirmed=False):
    if not access_confirmed:
        raise ValueError("Vérifiez l’accès Drive avec un compte étudiant avant d’importer.")
    if state.get("epg_complete"):
        raise ValueError("Ce brouillon a déjà été importé et vérifié.")
    if not state.get("plan"):
        raise ValueError("Validez d’abord le plan pédagogique.")
    validate_plan(state["plan"], len(state["files"]))
    url = str(module_url or "").strip()
    saved_url = state.get("module_url", "")
    if url and not epg.MODULE.fullmatch(url):
        raise ValueError("URL du module EPG invalide.")
    if saved_url and url and saved_url.rstrip("/") != url.rstrip("/"):
        raise ValueError("L’URL choisie diffère du brouillon enregistré.")
    if state.get("module_attempted") and not (url or saved_url):
        raise ValueError("Retrouvez l’URL du brouillon précédent avant de reprendre.")
    if not (url or saved_url) and not new_confirmed:
        raise ValueError("Confirmez qu’aucun brouillon de ce cours n’existe déjà.")
    image = workflow.selected_thumbnail(folder, state, allow_local=True)
    if image is None:
        raise ValueError("Sélectionnez une couverture valide avant de lancer l’import.")
    progress("Relecture de la playlist Drive, sans téléchargement ni changement de partage…")
    files = list_videos(state["express_remote"], state["express_url"])
    verify_source(state, state["express_remote"], state["express_url"], files)
    # Bind the chosen existing URL only when the existing adapter has inspected
    # the title, code and chapter inventory. Its own journal handles uncertain writes.
    progress("Import du brouillon EPG et contrôle des ressources…")
    return epg.import_epg(folder, state, image, url, progress,
                          recover_pending=state.get("pending_resource") is not None)
