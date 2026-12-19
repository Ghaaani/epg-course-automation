"""Minimal guided Drive -> EPG interface. No console scripts needed."""
import hashlib
import json
from pathlib import Path

import streamlit as st
import core
import drive_express as de
import epg
import thumbnail
import workflow
import interface_suivi
import review
from locks import exclusive


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:14]


def render():
    st.header("Drive → EPG Express")
    st.caption("Les vidéos sont déjà dans Google Drive : créez le module, ses chapitres et ses ressources sans nouveau transfert.")
    try:
        remotes = de.drive_remotes()
    except Exception as exc:
        st.error(str(exc))
        st.info("Configurez le compte Google Drive avec rclone config, puis relancez l’application.")
        return
    if not remotes:
        st.warning("Aucun compte Google Drive rclone détecté. Configurez-le une fois avec rclone config.")
        return
    main, small = st.columns([3, 1])
    url = main.text_input("Lien du dossier Google Drive", placeholder="https://drive.google.com/drive/folders/…", key="express_url").strip()
    remote = small.selectbox("Compte Google Drive", remotes, key="express_remote")
    if not url:
        return
    try:
        folder = de.job_folder(url)
        folder_id, resource_key = de.parse_folder_url(url)
    except ValueError as exc:
        st.error(str(exc))
        return
    expected_count = st.number_input("Nombre de vidéos attendu (0 si inconnu)", min_value=0, max_value=10000, value=0, step=1, key="express_expected")
    selected = (remote, folder_id, resource_key)
    key = "exp_" + digest(selected)
    if st.button("Analyser / reprendre la playlist", type="primary", key=key+"_scan"):
        try:
            with exclusive(folder / ".epg-course.lock"), st.spinner("Lecture des noms, numéros et identifiants Drive…"):
                de.open_job(folder, remote, url, expected_count)
            st.session_state["express_active"] = selected
            st.session_state.pop(key+"_error", None)
            st.rerun()
        except Exception as exc:
            st.session_state.pop("express_active", None)
            st.error(str(exc))
            return
    if st.session_state.get("express_active") != selected:
        return
    try:
        state = core.load(folder)
        de.verify_source(state, remote, url, state["files"])
    except Exception as exc:
        st.error(str(exc)); return
    files = state["files"]
    plan = state.get("plan")
    locked = de.locked(state)
    complete = state.get("epg_complete", False)
    count = len(files)
    if expected_count and expected_count != count:
        st.error(f"{count} vidéos détectées, {expected_count} attendues. Corrigez le dossier et relancez l’analyse.")
        return
    confirmed = len(state.get("epg_verified", {}))
    a, b, c = st.columns(3)
    a.metric("Vidéos Drive", count)
    b.metric("Chapitres prévus", count)
    c.metric("Ressources EPG vérifiées", f"{confirmed}/{count}")
    st.progress(min(1.0, confirmed / count))
    review.checks(state, key)
    with st.expander("Vidéos et liens SRC"):
        st.dataframe([{"N°": f["n"], "Fichier Drive": f["original"], "SRC": f["src"]} for f in files], hide_index=True, width="stretch")
    if st.session_state.get(key+"_error"):
        st.error(st.session_state[key+"_error"])
        st.info("Le journal est conservé. N’effacez pas ce dossier de progression ; vérifiez le dernier résultat avant de reprendre.")
    status = st.empty()

    def perform(action):
        try:
            with exclusive(folder / ".epg-course.lock"), st.spinner("Traitement en cours…"):
                active = core.load(folder)
                if active != state:
                    raise ValueError("Le journal a changé dans une autre fenêtre. Actualisez la page.")
                action(active, status.write)
            st.session_state.pop(key+"_error", None)
            st.rerun()
        except Exception as exc:
            st.session_state[key+"_error"] = str(exc)
            st.rerun()

    if not locked:
        st.subheader("Plan pédagogique")
        st.caption("Générez le plan à partir des titres Drive (aucune vidéo n’est envoyée à Codex), ou renseignez-le manuellement. Un chapitre par vidéo.")
        feedback = st.text_input("Indications pour ChatGPT (facultatif)", max_chars=1000, key=key+"_feedback")
        if st.button("Proposer les titres, la description et les objectifs avec ChatGPT", key=key+"_generate"):
            perform(lambda s, out: de.propose(folder, s, feedback))
        try:
            draft = state.get("express_proposal") or plan or de.manual_template(state)
        except Exception as exc:
            st.error(str(exc)); return
        revision = key+"_"+digest(draft)
        with st.expander("Vérifier et modifier le plan", expanded=not bool(plan) or bool(state.get("express_proposal"))):
            with st.form(revision+"_form"):
                title = st.text_input("Titre du module", value=draft["title"], key=revision+"_title")
                x, y = st.columns([2, 1])
                code = x.text_input("Code (automatique si vide)", value=draft["code"], key=revision+"_code")
                hours = y.text_input("Volume horaire (facultatif)", value=str(draft["hours"]) if draft.get("hours") is not None else "", key=revision+"_hours")
                description = st.text_area("Description", value=draft["description"], height=100, key=revision+"_description")
                objectives = st.text_area("Objectifs pédagogiques", value=draft["objectives"], height=130, key=revision+"_objectives")
                rows = [{"N°": f["n"], "Fichier Drive": f["original"], "Chapitre": ch["title"],
                         "Titre vidéo": ch["videos"][0]["title"], "Description du chapitre": ch["description"]}
                        for f, ch in zip(files, draft["chapters"])]
                edited = st.data_editor(rows, disabled=["N°", "Fichier Drive"], num_rows="fixed", hide_index=True,
                                        width="stretch", key=revision+"_rows")
                submitted = st.form_submit_button("Valider le plan et préparer la couverture", type="primary")
            if submitted:
                def commit(s, out):
                    items = edited if isinstance(edited, list) else edited.to_dict("records")
                    p = {"title": title.strip(), "code": code.strip().upper(), "description": description.strip(),
                         "objectives": objectives.strip(), "hours": float(hours.replace(",", ".")) if hours.strip() else None,
                         "chapters": [{"title": row["Chapitre"], "description": row["Description du chapitre"],
                                       "videos": [{"n": int(row["N°"]), "title": row["Titre vidéo"]}]} for row in items]}
                    de.commit(folder, s, p)
                    if workflow.selected_thumbnail(folder, s, allow_local=True) is None:
                        out("Création de la couverture avec le logo EPG officiel…")
                        core.make_thumbnail(folder, s)
                    workflow.write_thumbnail_prompt(folder, s)
                perform(commit)
        if state.get("express_proposal"):
            st.info("Validez la proposition affichée avant l’import EPG.")
            return
    if not plan:
        return
    st.subheader(plan["title"])
    st.caption(plan["code"] + " · Français · " + str(count) + " chapitres")
    with st.expander("Plan validé"):
        st.write(plan["description"])
        st.text(plan["objectives"])
        st.dataframe([{"N°": i, "Chapitre": c["title"], "Vidéo": v["title"]} for i,c,v in core.plan_rows(plan)], hide_index=True, width="stretch")
        st.download_button("Exporter le plan JSON", json.dumps(plan, ensure_ascii=False, indent=2), "EPG_plan.json", "application/json", key=key+"_plan_download")
    if not complete:
        st.subheader("Couverture du module")
        image = workflow.selected_thumbnail(folder, state, allow_local=True)
        if image:
            st.image(str(image), width=640)
            st.caption("Couverture locale générée automatiquement" if state.get("thumbnail_origin") == "local" else "Couverture sélectionnée")
        if not locked:
            if not image and st.button("Générer la couverture EPG", key=key+"_thumbnail"):
                perform(lambda s, out: core.make_thumbnail(folder, s))
            with st.expander("Utiliser une couverture premium (facultatif)"):
                st.caption("Générez une image dans ChatGPT avec ce prompt et le logo officiel, puis importez-la ici.")
                st.code(thumbnail.prompt(plan, count, "fr"), language="text")
                logo = Path(__file__).parent/"exemples"/"EPG_logo_officiel.webp"
                if logo.is_file():
                    st.download_button("Logo officiel EPG", logo.read_bytes(), logo.name, "image/webp", key=key+"_logo")
                st.link_button("Ouvrir ChatGPT", "https://chatgpt.com/")
                upload = st.file_uploader("Couverture (PNG, JPG, WebP)", type=["png", "jpg", "jpeg", "webp"], key=key+"_upload")
                if upload is not None:
                    try:
                        preview = thumbnail.normalized_jpeg(upload.getvalue())
                        st.image(preview, width=640)
                        if st.button("Utiliser cette couverture", key=key+"_save_img"):
                            perform(lambda s, out: core.import_thumbnail(folder, s, upload.getvalue()))
                    except Exception as exc:
                        st.error(str(exc))
        st.subheader("Importer sur EPG")
        if state.get("module_url"):
            existing_url = state["module_url"]
            st.link_button("Ouvrir le brouillon enregistré", existing_url)
        else:
            existing_url = st.text_input("URL du brouillon EPG existant (laisser vide pour un nouveau module)",
                                         key=key+"_module").strip()
        if existing_url:
            st.caption("Le titre, le code et les chapitres existants doivent correspondre exactement au plan validé.")
        new_ok = bool(existing_url or state.get("module_url"))
        if not new_ok:
            new_ok = st.checkbox("Je confirme qu’aucun brouillon EPG de ce cours n’existe déjà.", key=key+"_new")
        if state.get("module_attempted") and not existing_url:
            st.warning("Une création précédente n’a pas été confirmée. Renseignez son URL avant de reprendre.")
        if state.get("pending_resource") is not None or state.get("pending_chapter") is not None:
            st.warning("Une écriture précédente reste à vérifier. La reprise contrôle les éléments existants avant tout nouvel envoi.")
        st.caption("Les droits Google Drive sont conservés. Testez l’accès aux vidéos depuis un compte étudiant ; le lien SRC seul ne garantit pas la lecture.")
        access_ok = st.checkbox("J’ai vérifié que les étudiants ont accès aux vidéos Google Drive.", key=key+"_access")
        if st.button("Se connecter à EPG", key=key+"_login"):
            try:
                epg.login(); st.success("Connexion EPG confirmée.")
            except Exception as exc:
                st.error(str(exc))
        if existing_url and st.button("Inspecter le brouillon sans le modifier", key=key+"_inspect"):
            try:
                st.dataframe(epg.inspect_epg(state, existing_url), hide_index=True, width="stretch")
            except Exception as exc:
                st.error(str(exc))
        cannot_import = not (image and access_ok and new_ok) or bool(state.get("module_attempted") and not existing_url)
        if st.button("CRÉER / REPRENDRE LE BROUILLON EPG", type="primary", width="stretch", key=key+"_run", disabled=cannot_import):
            perform(lambda s, out: de.import_draft(folder, s, existing_url, out, access_confirmed=access_ok, new_confirmed=new_ok))
        st.caption("Cette action crée ou complète le brouillon uniquement. Aucun transfert, aucune publication, aucun message WhatsApp automatique.")
    else:
        st.success(f"Import vérifié : {count} chapitres et {confirmed} ressources.")
        st.link_button("Ouvrir le module EPG", state["module_url"])
        interface_suivi.render(folder, state, key, perform)
    with st.expander("Journal de progression"):
        st.caption(str(folder))
        st.download_button("Exporter le journal", json.dumps(state, ensure_ascii=False, indent=2), "EPG_progress.json", "application/json", key=key+"_journal")
