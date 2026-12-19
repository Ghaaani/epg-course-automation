"""Étapes de fin de cours. Les aperçus restent en mémoire, les opérations sont journalisées."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import core
import epg
import language_change


def compact(value):
    return " ".join(str(value).split())


def words(value):
    value = unicodedata.normalize("NFKD", str(value).casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.findall(r"[^\W_]+", value, re.UNICODE)


def same_person(a, b):
    return bool(words(a)) and Counter(words(a)) == Counter(words(b))


def folder_info(path):
    leaf = re.split(r"[/\\]", str(path).strip().rstrip("/\\"))[-1]
    leaf = re.sub(r"^\s*\d+\s*[.)_-]\s*", "", leaf)
    leaf = re.sub(r"[\s._–—-]+final\s*$", "", leaf, flags=re.I)
    matches = list(re.finditer(r"(?<![^\W_])m(?:odule)?[ _.-]*0*(\d{1,3})(?![^\W_])", leaf, re.I))
    if len(matches) != 1 or not int(matches[0][1]):
        return None, ""
    m = matches[0]
    raw = (leaf[:m.start()] + " " + leaf[m.end():]).strip(" ._–—-")
    name = compact(re.sub(r"_+|\s+[–—-]\s+", " ", raw))
    return int(m[1]), name


def today():
    return datetime.now(ZoneInfo("Africa/Casablanca")).date()


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def identity(state):
    if state.get("language_change") or not language_change.eligible(state):
        raise ValueError("Terminez l’import et la correction de langue avant la mise en ligne.")
    return digest([state["module_url"].rstrip("/"), state["plan"], state.get("language","fr"),
                   sorted(state["epg_verified"].items())])


def record(state):
    ident = identity(state)
    log = state.get("after_upload", {"identity": ident})
    if log.get("identity") != ident:
        raise ValueError("Le module ou son plan a changé depuis la dernière confirmation. Vérifiez le journal de ce cours.")
    return log


def save(folder, state, log):
    if log["identity"] != identity(state):
        raise ValueError("Le module a changé. Actualisez le dossier.")
    state["after_upload"] = log
    core.save(folder, state)


def need(state, prerequisite=None):
    log = record(state)
    if prerequisite and not log.get(prerequisite):
        raise ValueError("L’étape précédente doit être confirmée.")
    return log


def begin(folder, state, step, data, *, confirmed=False):
    if confirmed is not True:
        raise ValueError("Votre confirmation est nécessaire pour cette opération.")
    requires = {"published":None, "assigned":"published", "sheet":"assigned", "whatsapp":"assigned"}
    log = need(state, requires[step])
    if step in log or log.get("pending"):
        raise ValueError("Opération déjà enregistrée ou en attente de vérification.")
    log["pending"] = {"step":step, "at":stamp(), "data":data}
    save(folder, state, log)


def finish(folder, state, step, data):
    log = record(state)
    if log.get("pending", {}).get("step") != step:
        raise ValueError("Aucune opération correspondante à confirmer.")
    log.pop("pending")
    log[step] = dict(data, at=stamp())
    save(folder, state, log)


def resolve(folder, state, step, *, happened, checked=False):
    """After a lost response, only a fresh, explicit human decision can clear the pending flag."""
    log = record(state)
    pending = log.get("pending", {})
    if not checked or step != pending.get("step") or step not in ("assigned", "sheet", "whatsapp"):
        raise ValueError("Vérification manuelle explicite requise.")
    if happened:
        finish(folder, state, step, dict(pending["data"], verification="manuelle"))
    else:
        log.setdefault("history", []).append({"step":step,"result":"absence vérifiée manuellement","at":stamp()})
        log.pop("pending")
        save(folder, state, log)


def assignment_data(student, registration, number, opening, closing, order):
    if type(number) is not int or not 1 <= number <= 999:
        raise ValueError("Numéro de module incorrect.")
    if type(order) is not int or order < 0:
        raise ValueError("Ordre incorrect.")
    if not opening or (closing and date.fromisoformat(closing) < date.fromisoformat(opening)):
        raise ValueError("Vérifiez la date d’ouverture et la fin prévue.")
    date.fromisoformat(opening)
    if not student.get("name") or not re.fullmatch(r"[1-9]\d*", student["id"]) or not registration.get("value"):
        raise ValueError("Étudiant et inscription requis.")
    return {"student":student,"registration":registration,"number":number,
            "opening":opening,"closing":closing or "","order":order}


def message(number, title):
    return ("Bonjour,\n\nNous vous informons que votre *Module "+str(number)+" : "+compact(title)+
            "* est désormais disponible sur votre plateforme EPG E-Learning.\n\n"
            "Nous vous souhaitons un excellent apprentissage.\n\nCordialement,\nLa Direction – EPG")


def module_id(state):
    url = state["module_url"]
    if not epg.MODULE.fullmatch(url):
        raise ValueError("Adresse du module EPG incorrecte.")
    return url.rstrip("/").split("/")[-1]
