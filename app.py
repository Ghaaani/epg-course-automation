"""V0.17: local workflow and direct Google Drive Express import."""
from pathlib import Path
import json, hashlib, shutil
import streamlit as st
import core, epg, thumbnail, ai_thumbnail, codex_ai, workflow, language_change
from locks import exclusive
import interface_suivi
import review

st.set_page_config(page_title="EPG Course Automation",page_icon="🎓",layout="wide")
st.sidebar.subheader("Espace de préparation")
mode=st.sidebar.radio("Mode de travail", ["Playlist locale", "Drive → EPG Express", "Démonstration"], index=0)
review.frame(mode)
if mode == "Démonstration":
    review.demo()
    st.stop()
if mode == "Drive → EPG Express":
    import interface_express
    interface_express.render()
    st.stop()
st.subheader("Playlist locale")
folder_text=st.text_input("Dossier du cours",placeholder=r"C:\Cours\Votre playlist - Final")
if not folder_text:
    st.caption("Collez le chemin du dossier contenant les vidéos, puis appuyez sur Entrée.")
    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("**01   ·   Préparer les fichiers**")
        st.write("Numérotez les vidéos dans l’ordre du cours. Utilisez le même nom de base pour le PDF ou un identifiant de cours et de leçon commun, par exemple EPG_DEMO_V01.")
        st.code("001 - Introduction.mp4\n002 - Exercice.mp4\n002 - Exercice.pdf", language=None)
    with right.container(border=True):
        st.markdown("**02   ·   Retrouver un brouillon**")
        st.write("Rouvrez le dossier d’origine. Le journal .epg-course.json indique les étapes déjà effectuées.")
        st.caption("Pour des vidéos déjà en ligne, choisissez Drive → EPG Express. Pour essayer sans compte, choisissez Démonstration.")
    st.stop()
folder=Path(folder_text.strip().strip('"')).expanduser().resolve()
if not folder.is_dir():
    st.error("Dossier introuvable.");st.stop()
key=hashlib.sha256(str(folder).encode()).hexdigest()[:16]
try:
    saved=core.load(folder) if (folder/core.STATE).exists() else None
    rescan=saved is not None and core.needs_pdf_rescan(folder,saved)
    state=core.pdf_rescan_candidate(folder,saved) if rescan else saved if saved is not None else core.scan_course(folder)
except Exception as e:
    st.error(str(e));st.stop()

files=state["files"]
pdfs=state.get("pdfs",[])
paired=state.get("mode")=="video_pdf"
plan=state.get("plan")
# Persist settings in the course journal only when starting an operation.
prev=saved or {}
try:
    aliases=core.configured_remotes()
    remotes_read=True
except Exception:
    aliases=[]
    remotes_read=False
a,b=st.columns([3,1])
root=a.text_input("Destination Google Drive",value=core.suggested_remote(prev,aliases,st.session_state.get("last_remote","")),
                  key="remote_"+key,placeholder="Nom du compte rclone:PlateformeEPG")
if aliases:
    a.caption("Comptes rclone détectés : "+", ".join(aliases))
elif remotes_read:
    a.warning("Aucun compte rclone configuré. Configurez Google Drive avant de lancer.")
remote_valid=bool(root.strip()) and (not remotes_read or core.remote_alias(root.strip()) in aliases)
if remotes_read and root.strip() and not remote_valid:
    a.warning("Ce nom de compte n’existe pas dans rclone. Choisissez un compte détecté.")
legacy_correction=remotes_read and core.legacy_invalid_remote(prev,aliases)
post=state.get("after_upload") or {}
translation_allowed=bool(saved is not None and not rescan and not post.get("published") and not post.get("pending") and language_change.eligible(state))
translation_job=state.get("language_change") or {}
current_language=prev.get("language","fr") if saved is not None and not rescan else prev.get("language","en" if paired else "fr")
selected_language=b.selectbox("Langue",["fr","en"],
                     index=1 if (translation_job.get("target") or current_language)=="en" else 0,
                     format_func=lambda v:"Français" if v=="fr" else "English",
                     disabled=bool(translation_job) or (saved is not None and not rescan and not translation_allowed),
                     key="lang_"+key+"_"+current_language+("_translation" if translation_job else ""))
language=current_language if saved is not None and not rescan else selected_language
if translation_allowed and not translation_job:b.caption("La langue d’un brouillon complet peut être corrigée.")
st.session_state["last_remote"]=root
if rescan:
    st.warning("Le cours était enregistré sans PDF. Le lancement actualisera les associations, sauvegardera l’ancien journal et régénérera le plan. Aucun original n’est supprimé.")
if plan:
    st.subheader(plan["title"])
    st.caption(plan["code"])

expected=len(files)+len(pdfs)
confirmed=len(state.get("epg_verified",{}))
uploaded=sum(bool(f.get("drive_id")) for f in files)
pdf_confirmed=sum(str(k).startswith("pdf:") for k in state.get("epg_verified",{}))
c1,c2,c3,c4=st.columns(4)
c1.metric("Vidéos",len(files));c2.metric("PDF associés",len(pdfs))
c3.metric("Drive",f"{uploaded}/{len(files)}");c4.metric("EPG",f"{confirmed}/{expected}")
st.progress(min(1.0,confirmed/max(1,expected)))
review.checks(state, "local_"+key)
if paired:st.caption(f"{pdf_confirmed}/{len(pdfs)} PDF confirmés · Vidéo puis PDF dans chaque chapitre.")
warning=core.numbering_warning(files)
if warning:st.warning(warning)
if state.get("excluded_pdfs"):
    st.warning("PDF sans correspondance (non importés, aucun fichier supprimé) : "+", ".join(state["excluded_pdfs"]))
with st.expander("Voir les associations et le plan",expanded=False):
    pdf_by_n={p["n"]:p["original"] for p in pdfs}
    labels={f["n"]:core.pair_label(Path(f["original"]),Path(pdf_by_n[f["n"]])) for f in files if f["n"] in pdf_by_n}
    if any(labels.values()):
        st.info("Association par identifiant de cours et de leçon. Vérifiez les paires avant le transfert.")
    st.dataframe([{"N°":f["n"],**({"Identifiant":labels.get(f["n"]) or "Titre"} if any(labels.values()) else {}),"Vidéo":f["original"],"PDF":pdf_by_n.get(f["n"],"")} for f in files],hide_index=True,width="stretch")
    if plan:
        st.write(plan["description"]);st.write(plan["objectives"])
        st.dataframe([{"Chapitre":i,"Titre":c["title"],"Vidéo":v["n"],"Titre vidéo":v["title"]} for i,c,v in core.plan_rows(plan)],hide_index=True,width="stretch")

# Defaults require no settings interaction.
has_probe=bool(shutil.which("ffprobe"))
with st.expander("Réglages avancés",expanded=bool((prev.get("module_attempted") or legacy_correction) and not prev.get("module_url"))):
    module_url=st.text_input("URL du brouillon EPG existant (reprise uniquement)",value=prev.get("module_url",""),key="url_"+key,disabled=bool(prev.get("module_url")))
    x,y,z=st.columns(3)
    batch=x.selectbox("Vidéos par lot",[1,5,10],index=1)
    transfers=y.selectbox("Transferts simultanés",[1,2,3,5],index=1)
    chunk=z.selectbox("Taille des blocs (Mio)",[32,64,128],index=1)
    resolution=st.selectbox("Résolution minimale",[0,480,720,1080],index=1 if has_probe else 0,format_func=lambda n:f"{n}p" if n else "Sans seuil")
    if not has_probe:st.caption("FFprobe indisponible : seuil désactivé par défaut. Aucune conversion ni compression.")
    feedback=st.text_area("Indications pédagogiques (facultatif)",max_chars=1000,key="feedback_"+key)
    visual=st.text_area("Indications visuelles (facultatif)",max_chars=1000,key="visual_"+key)
    a1,a2=st.columns(2)
    if a1.button("Tester Codex"):
        try:codex_ai.status();st.success("Connexion ChatGPT confirmée.")
        except Exception as e:st.error(str(e))
    if a2.button("Tester Google Drive"):
        try:core.run_rclone("lsd",root);st.success("Connexion Drive confirmée.")
        except Exception as e:st.error(str(e))
    if st.button("Se connecter à EPG (première fois / session expirée)"):
        try:epg.login();st.success("Connexion EPG confirmée.")
        except Exception as e:st.error(str(e))

if prev.get("module_attempted") and not (module_url.strip() or prev.get("module_url")):
    st.warning("Une création précédente n’a pas été confirmée. Renseignez son URL dans Réglages avancés avant de reprendre.")
pending=prev.get("pending_resource")
if pending is not None:
    pending_label=str(pending)
    try:
        pending_label=next(epg.resource_title(v) for _,_,v in core.plan_rows(epg.import_plan(prev)) if epg.resource_key(v)==pending)
    except (StopIteration,KeyError,ValueError):pass
    st.info("Enregistrement précédent à confirmer : "+pending_label+". Le bouton Reprendre autorise une seule nouvelle tentative si deux inspections du brouillon confirment que cette ressource est absente. Si elle existe, elle est vérifiée, pas renvoyée.")
elif prev.get("pending_chapter") is not None:
    st.info("Un chapitre précédent reste à confirmer. La reprise vérifie le brouillon avant tout nouvel envoi.")

transfer={"batch_size":batch,"transfers":transfers,"chunk_mb":chunk,"min_resolution":resolution}
def prepare_state():
    """Called under the course lock; do not rely on stale tab state."""
    current=core.load(folder) if (folder/core.STATE).exists() else None
    if current!=saved:
        raise ValueError("Ce dossier a été modifié dans une autre fenêtre. Actualisez la page.")
    if rescan:
        fresh=core.confirm_pdf_rescan(folder,saved,state,language)
    elif saved is None:
        fresh=core.scan_course(folder)
        if fresh!=state:raise ValueError("Les fichiers ont changé. Actualisez la page.")
        fresh["language"]=language
        core.save(folder,fresh)
    else:fresh=current
    # The Drive destination is validated and locked by core.upload, never
    # during plan generation or on a failing connection test.
    return fresh

status=st.empty()
def perform(action):
    try:
        with exclusive(folder/".epg-course.lock"),st.spinner("Traitement en cours…"):
            active=prepare_state()
            action(active,status.write)
        st.session_state.pop("error_"+key,None)
        st.session_state["success_"+key]="Étape terminée."
        st.rerun()
    except Exception as e:
        st.session_state["error_"+key]=str(e)
        st.rerun()

existing_checked=True
if legacy_correction and not prev.get("module_url"):
    st.warning("Ancien compte Drive invalide enregistré sans transfert confirmé. La destination peut être corrigée. Si ce cours possède déjà un brouillon EPG, renseignez son URL dans Réglages avancés pour éviter un doublon.")
    if not module_url.strip():
        existing_checked=st.checkbox("Je confirme qu’aucun brouillon EPG de ce cours n’existe.",key="new_draft_"+key)
completed=bool(state.get("epg_complete") and (not paired or state.get("epg_order_checked")) and confirmed==expected)
if st.session_state.get("error_"+key):
    st.error(st.session_state["error_"+key])
    st.info("Progression conservée. Vérifiez le problème puis relancez le même dossier. Ne supprimez pas .epg-course.json.")
if completed:
    if post.get("published"):
        st.success("Module publié sur EPG.")
    elif post.get("pending"):
        st.warning("Le statut du module doit être vérifié avant de continuer.")
    elif translation_job and translation_job.get("targets"):
        st.warning("Brouillon importé — traduction à terminer avant publication.")
    else:st.success("Brouillon complet — vérifiez la lecture en tant qu’étudiant avant publication.")
    if state.get("module_url"):st.link_button("Ouvrir le module EPG",state["module_url"])
    if not translation_job and selected_language==current_language:
        interface_suivi.render(folder,state,key,perform)
    if translation_allowed:
        if translation_job:
            translated=translation_job["plan"]
            st.subheader("Correction de la langue — "+language_change.LANGUAGES[translation_job["target"]])
            st.write(translated["title"])
            st.write(translated["description"])
            st.write(translated["objectives"])
            st.dataframe([{"Chapitre":i,"Titre":c["title"],"Description":c["description"],"Vidéo":v["n"],"Titre vidéo":v["title"]} for i,c,v in core.plan_rows(translated)],hide_index=True,width="stretch")
            st.download_button("Exporter le plan traduit",json.dumps(translated,ensure_ascii=False,indent=2),"EPG_plan_traduit.json","application/json")
            st.info("Le même brouillon, ses ressources et leurs liens seront conservés. Aucun nouvel import, transfert ou changement du code du module. Les fichiers vidéo et PDF eux-mêmes ne sont pas traduits.")
            if translation_job.get("targets"):
                st.warning("Une traduction existe déjà sur ce brouillon, éventuellement partielle. Reprenez-la ; ne modifiez pas le module en parallèle.")
            if st.button("REPRENDRE LA TRADUCTION" if translation_job.get("targets") else "APPLIQUER LA TRADUCTION AU BROUILLON",type="primary",width="stretch"):
                perform(lambda s,log:language_change.apply(folder,s,log))
            if not translation_job.get("targets"):
                if st.button("Annuler la proposition"):
                    perform(lambda s,log:language_change.discard(folder,s))
        elif selected_language!=current_language:
            st.info("La langue sélectionnée sera appliquée au module existant après validation de la traduction. Les fichiers et les liens restent inchangés.")
            if st.button("PRÉPARER LA TRADUCTION EN "+("FRANÇAIS" if selected_language=="fr" else "ANGLAIS"),type="primary",width="stretch"):
                perform(lambda s,log:language_change.propose(folder,s,selected_language))
            with st.expander("Traduction JSON manuelle (si Codex indisponible)"):
                raw_translation=st.text_area("Plan traduit (JSON, même structure et code)",json.dumps(plan,ensure_ascii=False,indent=2),height=260,key="translation_json_"+key)
                if st.button("Prévisualiser cette traduction"):
                    perform(lambda s,log:language_change.propose(folder,s,selected_language,raw_translation))
        if state.get("remote_thumbnail_needs_update") and not translation_job:
            st.info("Miniature et prompt actualisés dans la nouvelle langue. Remplacez la couverture du brouillon via « Modifier le contenu » dans EPG ; la couverture distante n’a pas été remplacée automatiquement.")

else:
    st.caption("En lançant, vous autorisez Codex à analyser les noms et les extraits de PDF associés, la création de la miniature locale, le partage Drive en lecture par lien et la création/reprise du brouillon. Les fichiers PDF complets ne sont pas envoyés à Codex. Aucune publication automatique.")
    launch_label="LANCER TOUT LE PROCESSUS" if not plan and not state.get("remote") else "REPRENDRE / LANCER TOUT LE PROCESSUS"
    if st.button(launch_label,type="primary",width="stretch",disabled=not remote_valid or not existing_checked or bool(prev.get("module_attempted") and not (module_url.strip() or prev.get("module_url")))):
        perform(lambda s,log:workflow.run(folder,s,root.strip(),module_url,log,feedback=feedback,recover_pending=pending is not None,**transfer))
if st.session_state.pop("success_"+key,None) and not completed:st.success("Étape terminée.")

# Default mode has no other workflow buttons. Advanced users opt in.
step_mode=st.toggle("Mode étape par étape",value=False,key="steps_"+key)
needs_plan=not plan or codex_ai.needs_content_plan(state) or bool(codex_ai.current_proposal(state))
thumb=workflow.selected_thumbnail(folder,state,allow_local=True)
if step_mode and translation_job:
    st.caption("Terminez ou annulez la traduction avant les autres opérations.")
if step_mode and not translation_job:
    st.subheader("Étapes individuelles")
    st.caption("Chaque bouton exécute seulement l’étape indiquée. Le lancement complet reste disponible.")
    if st.button("1 — Générer et valider le plan",disabled=bool(codex_ai.plan_locked(state))):
        def generate(s,log):
            if s.get("plan") and not codex_ai.needs_content_plan(s):
                codex_ai.propose_plan(folder,s,feedback)
            workflow.prepare_plan(folder,s,log,feedback)
        perform(generate)
    if not codex_ai.plan_locked(state):
        with st.expander("Plan JSON manuel (exception)"):
            st.code(core.prompt(files,language,paired),language="text")
            raw=st.text_area("JSON du plan",json.dumps(plan,ensure_ascii=False,indent=2) if plan else "",height=220,key="manual_"+key)
            if st.button("Enregistrer ce JSON",disabled=not bool(raw.strip())):
                def commit_manual(s,log):
                    codex_ai.commit_plan(folder,s,raw)
                    workflow.write_thumbnail_prompt(folder,s)
                perform(commit_manual)
    if st.button("2 — Créer la miniature locale",disabled=needs_plan):
        def make_local(s,log):
            core.make_thumbnail(folder,s)
            if s.pop("ai_thumbnail_pending",None):core.save(folder,s)
        perform(make_local)
    if st.button("3 — Préparer les vidéos",disabled=completed or needs_plan):
        perform(lambda s,log:core.prepare(folder,s))
    if st.button("4 — Transférer les vidéos vers Google Drive",disabled=completed or needs_plan or not all(f.get("prepared") for f in files) or not remote_valid or not existing_checked):
        def individual_upload(s,log):
            url=module_url.strip()
            if url:
                log("Inspection du brouillon existant avant le transfert…")
                epg.inspect_epg(s,url)
            core.upload(folder,s,root.strip(),log,verified_module_url=url,**transfer)
        perform(individual_upload)
    st.caption("Le bouton suivant autorise les liens accessibles en lecture à toute personne disposant du lien.")
    if st.button("5 — Générer les liens SRC",disabled=completed or needs_plan or not all(f.get("drive_id") for f in files)):
        perform(lambda s,log:core.share(folder,s,log))
    st.caption("Création ou reprise du brouillon uniquement, sans publication.")
    if st.button("6 — Importer / reprendre sur EPG",disabled=needs_plan or thumb is None or not all(f.get("src") for f in files) or completed or not existing_checked):
        perform(lambda s,log:epg.import_epg(folder,s,workflow.selected_thumbnail(folder,s,allow_local=True),module_url,log,recover_pending=pending is not None))
    if not post.get("published") and (module_url.strip() or state.get("module_url")):
        if st.button("Inspecter le brouillon (lecture seule)"):
            try:st.dataframe(epg.inspect_epg(state,module_url),hide_index=True,width="stretch")
            except Exception as e:st.error(str(e))

if plan and not translation_job:
    with st.expander("Miniature et prompt premium (facultatif)",expanded=False):
        if thumb:
            st.image(str(thumb),width=600)
            st.caption("Couverture locale automatique" if state.get("thumbnail_origin")=="local" else "Couverture sélectionnée")
            st.download_button("Télécharger la miniature",thumb.read_bytes(),file_name=thumb.name,mime="image/png" if thumb.suffix==".png" else "image/jpeg")
        st.caption("Le processus n'attend pas une image IA. Si vous souhaitez une couverture premium, copiez ce prompt dans ChatGPT.")
        prompt=thumbnail.prompt(plan,len(files),language,visual)
        st.code(prompt,language="text")
        st.download_button("Télécharger le prompt",prompt.encode("utf-8"),file_name="EPG_thumbnail_prompt.txt",mime="text/plain")
        st.link_button("Générer une image dans ChatGPT","https://chatgpt.com/")
        ref=Path(__file__).parent/"exemples"/"EPG_reference_premium.webp"
        if ref.is_file():
            st.download_button("Télécharger la référence EPG",ref.read_bytes(),file_name=ref.name,mime="image/webp")
        logo=Path(__file__).parent/"exemples"/"EPG_logo_officiel.webp"
        if logo.is_file():
            st.download_button("Télécharger le logo EPG officiel",logo.read_bytes(),file_name=logo.name,mime="image/webp")
        image=st.file_uploader("Importer une autre miniature (PNG/JPG/WebP)",type=["png","jpg","jpeg","webp"],key="image_"+key)
        if image is not None:
            preview=None
            try:preview=thumbnail.normalized_jpeg(image.getvalue());st.image(preview,width=600)
            except Exception as e:st.error(str(e))
            if st.button("Enregistrer cette miniature",disabled=preview is None or needs_plan):
                def save_image(s,log):
                    core.import_thumbnail(folder,s,image.getvalue())
                    if s.pop("ai_thumbnail_pending",None):core.save(folder,s)
                perform(save_image)
        if state.get("ai_thumbnail_pending"):
            st.caption("Ancienne proposition non validée : le mode automatique la laisse de côté.")
            try:
                st.image(ai_thumbnail.candidate_bytes(folder,state),width=600)
                if st.button("Utiliser l’ancienne proposition"):perform(lambda s,log:ai_thumbnail.approve(folder,s))
            except Exception as e:st.caption(str(e))
            if st.button("Abandonner l’ancienne proposition"):perform(lambda s,log:ai_thumbnail.discard(folder,s))
        if state.get("module_url") or state.get("module_attempted"):
            st.info("Le module existe déjà : téléchargez la miniature souhaitée et remplacez l’image via « Modifier le contenu » dans EPG. Ne relancez pas l'import uniquement pour cela.")
if saved is not None:
    with st.expander("Journal du cours",expanded=False):
        st.download_button("Exporter le journal",json.dumps(saved,ensure_ascii=False,indent=2),"EPG_progress.json","application/json")
