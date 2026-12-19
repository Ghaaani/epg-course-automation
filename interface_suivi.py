"""Interface Streamlit de fin de cours. Chaque action est déclenchée séparément."""
import streamlit as st
import suivi
import diffusion_epg as ep
import suivi_sheets as gs
import avis_whatsapp as wa


def options(label,items,formatter,key):
    if not items:
        return None
    idx=st.selectbox(label,range(len(items)),index=0 if len(items)==1 else None,
                     format_func=lambda i:formatter(items[i]),placeholder="Choisir après vérification",key=key)
    return None if idx is None else items[idx]


def via_browser(operation,log,whatsapp=False):
    with ep.browser(log,whatsapp=whatsapp) as page:
        return operation(page)


def pending_panel(folder,state,job,perform,prefix):
    step=job["step"]
    title={"published":"Publication","assigned":"Affectation","sheet":"Mise à jour du suivi","whatsapp":"Envoi WhatsApp"}[step]
    st.warning(title+" à vérifier. L’application ne relancera pas l’opération automatiquement.")
    if step=="published":
        if st.button("Vérifier la publication sur EPG",key=prefix+"check_pub"):
            perform(lambda s,log:via_browser(lambda p:ep.publication(p,folder,s),log))
        return
    data=job["data"]
    if step=="assigned":
        student=data["student"]
        st.text(student["name"]+" · "+student["matricule"]+" · M"+str(data["number"]))
        st.link_button("Consulter les affectations",ep.ASSIGN)
        if st.button("Rechercher cette affectation sur EPG",key=prefix+"find_assignment"):
            def recheck(s,log):
                def verify(p):
                    if not ep.search_assignment(p,s,student):
                        raise RuntimeError("Aucune ligne certaine détectée. Vérifiez la fiche de l’étudiant dans EPG.")
                    suivi.finish(folder,s,"assigned",dict(data,verification="EPG · ligne retrouvée"))
                via_browser(verify,log)
            perform(recheck)
    elif step=="sheet" and gs.URL:
        st.link_button("Contrôler la cellule "+data.get("cell",""),gs.URL+"&range="+data.get("cell","N1"))
    elif step=="sheet":
        st.info("Contrôlez manuellement la cellule "+data.get("cell","")+" dans le classeur de suivi.")
    else:
        st.text("Conversation à contrôler · "+data.get("contact","WhatsApp"))
        st.link_button("Consulter WhatsApp Web",wa.HOME)
    check=st.radio("Résultat de votre vérification",["L’opération est terminée","Je confirme que l’opération n’a pas eu lieu"],
                   index=None,key=prefix+"outcome")
    if st.button("Enregistrer ma vérification",key=prefix+"resolve",disabled=check is None):
        perform(lambda s,log:suivi.resolve(folder,s,step,happened=check=="L’opération est terminée",checked=True))


def assignment_panel(folder,state,name,number,perform,prefix):
    st.markdown("**Affectation individuelle**")
    if not name or not number:
        st.info("Renseignez le numéro du module et le nom complet de l’étudiant.")
        return
    ek=prefix+suivi.digest([name,number])[:16]
    result_key=ek+"matches"
    if st.button("Rechercher l’étudiant sur EPG",key=ek+"search",type="primary"):
        def fetch(s,log):
            st.session_state.pop(result_key,None)
            for k in list(st.session_state):
                if k.startswith(ek+"preview_"):
                    st.session_state.pop(k,None)
            with ep.browser(log) as page:
                students=ep.students(page,s,name)
                st.session_state[result_key]=students
                if len(students)==1:
                    student=students[0]
                    log("Étudiant trouvé. Vérification de son inscription et du module publié…")
                    pk=ek+"preview_"+ek+suivi.digest(student)[:14]
                    st.session_state[pk]=ep.check_target(page,s,student)
        perform(fetch)
    found=st.session_state.get(result_key)
    if not found:
        return
    student=options("Étudiant EPG",found,lambda r:r["name"]+" · "+r["matricule"],ek+"student")
    if not student:
        return
    sk=ek+suivi.digest(student)[:14]
    preview_key=ek+"preview_"+sk
    if st.button("Actualiser l’inscription et le module" if st.session_state.get(preview_key) else "Vérifier l’inscription et le module",key=sk+"verify"):
        def read_form(s,log):
            st.session_state.pop(preview_key,None)
            st.session_state[preview_key]=via_browser(lambda p:ep.check_target(p,s,student),log)
        perform(read_form)
    preview=st.session_state.get(preview_key)
    if not preview:
        return
    if preview["found"]:
        st.info("Une affectation existe déjà. Vérifiez les dates et la visibilité dans EPG.")
        st.link_button("Consulter les affectations",ep.ASSIGN)
        if st.button("Je confirme que cet étudiant a déjà accès à ce module",key=sk+"exists"):
            perform(lambda s,log:ep.existing(folder,s,student,number,checked=True))
        return
    enrol=options("Inscription",preview["registrations"],lambda e:e["label"],sk+"enrol")
    if not enrol:
        return
    a,b,c=st.columns([2,2,1])
    opening=a.date_input("Date d’ouverture",value=suivi.today(),format="DD/MM/YYYY",key=sk+"start")
    closing=b.date_input("Fin prévue",value=None,format="DD/MM/YYYY",key=sk+"end")
    order=c.number_input("Ordre",value=0,min_value=0,step=1,key=sk+"order",help="Valeur du champ Ordre dans EPG. Le numéro du module est lu séparément dans le nom du dossier.")
    st.text(f'{student["name"]} · {student["matricule"]} · Module {number} · {state["plan"]["title"]}')
    st.caption("Module visible dès la date d’ouverture. L’option « Masquer » restera décochée.")
    no_duplicate=True
    if preview["count"]!=0:
        st.warning("EPG indique des affectations existantes ou un compteur illisible. La recherche ne suffit pas à exclure un doublon.")
        st.link_button("Contrôler la liste EPG",ep.ASSIGN)
        existing=st.radio("Après vérification",["L’étudiant a déjà accès au module","Ce module n’est pas encore affecté à cet étudiant"],
                          key=sk+"dup",index=None)
        if existing=="L’étudiant a déjà accès au module":
            if st.button("Conserver l’affectation existante",key=sk+"existing"):
                perform(lambda s,log:ep.existing(folder,s,student,number,checked=True))
            return
        no_duplicate=bool(existing)
    if not opening or (closing and closing<opening):
        st.error("La fin prévue doit suivre la date d’ouverture.")
        return
    data=suivi.assignment_data(student,enrol,number,opening.isoformat(),closing.isoformat() if closing else "",order)
    if st.button("Confirmer et affecter à "+student["name"],type="primary",
                 disabled=not no_duplicate,key=sk+"assign_"+suivi.digest([data,preview])[:16]):
        perform(lambda s,log:via_browser(lambda p:ep.assign(p,folder,s,data,preview,confirmed=True,absence_checked=no_duplicate),log))


def sheet_panel(folder,state,assigned,perform,prefix):
    title=state["plan"]["title"]
    number=assigned["number"]
    st.markdown("**Suivi dans Google Sheets**")
    st.caption("À distance plateforme · Recherche en C · Ajout en N")
    if gs.URL:
        st.link_button("Ouvrir le tableau de suivi",gs.URL)
    preview_key=prefix+"sheetpreview"
    if not gs.URL:
        st.info("Pour activer le suivi automatique, configurez ~/.epg_course/sheets.json puis relancez l’application. Voir DEMARRAGE_FR.txt. Le suivi manuel reste disponible.")
    elif gs.local_client():
        if st.button("Lire la ligne et préparer l’ajout",key=prefix+"readsheet",type="primary"):
            def read(s,log):
                st.session_state.pop(preview_key,None)
                log("Connexion à Google Sheets et recherche du nom complet…")
                st.session_state[preview_key]=gs.connect().preview(s)
            perform(read)
        if st.button("Reconnecter Google Sheets",key=prefix+"oauth"):
            def auth(s,log):
                st.session_state.pop(preview_key,None)
                st.session_state[preview_key]=gs.connect(reauth=True).preview(s)
            perform(auth)
    else:
        st.info("Pour l’ajout automatique, placez le fichier OAuth Google credentials.json dans ~/.epg_course. Vous pouvez aussi compléter le suivi manuellement.")
        with st.expander("Configurer la connexion Google Sheets"):
            st.write("Utilisez le compte Google qui peut modifier le tableau de suivi. Dans Google Cloud, activez Google Sheets API, configurez le consentement et créez un client OAuth de type Application de bureau.")
            st.link_button("Ouvrir le guide Google pour ordinateur", "https://developers.google.com/workspace/sheets/api/quickstart/python?hl=fr")
            st.write("Téléchargez le JSON et renommez-le credentials.json. Copiez-le dans ~/.epg_course, puis cliquez sur le bouton ci-dessous. Les étapes sont détaillées dans DEMARRAGE_FR.txt.")

        if st.button("Vérifier la configuration Google",key=prefix+"credentials"):
            st.rerun()
    previews=st.session_state.get(preview_key) if gs.URL else None
    if previews:
        selected=options("Ligne du suivi",previews,lambda v:f'Ligne {v["row"]} · {v["name"]} · {v["program"]}',preview_key+"row")
        if selected:
            cell=selected["cell"]
            row=selected["row"]
            st.link_button("Contrôler N"+str(row),gs.URL+"&range=N"+str(row))
            with st.expander("Historique actuel · N"+str(row)):
                st.text(gs.cell_text(cell) or "(vide)")
            try:
                mode,new=gs.inspect_cell(cell,number,title)
            except ValueError as exc:
                st.warning(str(exc))
                mode="conflict"
            if mode=="conflict":
                st.warning("Aucun ajout automatique. Vérifiez le numéro du module et la cellule existante avant de valider le suivi manuellement.")
            else:
                if mode=="append":
                    st.caption("Texte à ajouter en fin de cellule")
                    st.code(new[len(gs.cell_text(cell)):].strip(),language=None)
                    label="Confirmer l’ajout dans N"+str(row)
                else:
                    st.info("Ce module est déjà inscrit à l’identique. Aucun doublon ne sera ajouté.")
                    label="Valider l’entrée existante"
                if st.button(label,key=prefix+"write_"+suivi.digest(selected)[:16],type="primary"):
                    perform(lambda s,log:gs.connect().apply(folder,s,selected,confirmed=True))
    with st.expander("Suivi manuel dans le même tableau"):
        st.caption("Si nécessaire, ajoutez uniquement les lignes manquantes dans la cellule existante. Conservez les anciens liens.")
        st.code(gs.block(number,title),language=None)
        if st.button("J’ai vérifié le suivi dans Google Sheets",key=prefix+"manualtracker"):
            perform(lambda s,log:gs.manual(folder,s,checked=True))


def whatsapp_panel(folder,state,assigned,perform,prefix):
    name=assigned["student"]["name"]
    st.markdown("**Notification WhatsApp**")
    st.text(name+" · "+assigned["student"]["matricule"])
    if assigned.get("opening") and assigned["opening"]>suivi.today().isoformat():
        st.warning("L’ouverture est prévue le "+assigned["opening"]+". Vérifiez la date dans le message avant l’envoi.")
    template=suivi.message(assigned["number"],state["plan"]["title"])
    if assigned.get("opening") and assigned["opening"]>suivi.today().isoformat():
        template=template.replace("est désormais disponible","sera disponible à partir du "+"/".join(reversed(assigned["opening"].split("-"))))
    msg=st.text_area("Message en français",value=template,
                     height=215,max_chars=3500,key=prefix+"message")
    if not msg.strip():
        return
    st.caption("Au premier lancement, associez le compte WhatsApp de l’école dans la fenêtre Chrome. Vérifiez que le contact correspond à une conversation individuelle.")
    found_key=prefix+"waresults"
    if st.button("Rechercher le contact WhatsApp",key=prefix+"wasearch"):
        def search(s,log):
            st.session_state.pop(found_key,None)
            log("Recherche dans WhatsApp Web…")
            st.session_state[found_key]=via_browser(lambda p:wa.find(p,name),log,True)
        perform(search)
    if found_key in st.session_state:
        found=st.session_state[found_key]
        if not found:
            st.warning("Aucun contact unique avec ce nom complet. Vérifiez le nom enregistré dans WhatsApp puis relancez la recherche.")
        else:
            choice=st.selectbox("Conversation à vérifier",[c["label"] for c in found],index=None,
                                placeholder="Sélectionnez le contact de l’étudiant",key=prefix+"wachoice")
            if choice:
                contact=next(c for c in found if c["label"]==choice)
                label="Confirmer et envoyer à "+choice
                if st.button(label,type="primary",key=prefix+"send_"+suivi.digest([contact,msg])[:16]):
                    perform(lambda s,log:via_browser(lambda p:wa.send(p,folder,s,contact,msg,confirmed=True),log,True))
    with st.expander("Message déjà envoyé ou envoyé manuellement"):
        if st.button("Je confirme avoir envoyé ce message à "+name,key=prefix+"manualwa_"+suivi.digest(msg)[:12]):
            perform(lambda s,log:wa.manual(folder,s,msg,checked=True))


def render(folder,state,key,perform):
    try:
        log=suivi.record(state)
    except ValueError as exc:
        st.warning(str(exc))
        return
    prefix="suivi_"+key+"_"+log["identity"][:12]+"_"
    st.subheader("Après l’import")
    if log.get("pending"):
        with st.container(border=True):
            pending_panel(folder,state,log["pending"],perform,prefix+suivi.digest(log["pending"])[:10])
        return
    assigned=log.get("assigned")
    if not assigned:
        parsed_number,parsed_name=suivi.folder_info(folder)
        a,b=st.columns([1,3])
        number=a.number_input("N° du module",min_value=1,max_value=999,value=parsed_number,step=1,
                              key=prefix+"num",placeholder="Ex. 5")
        name=suivi.compact(b.text_input("Nom complet de l’étudiant",value=parsed_name,key=prefix+"name"))
    if not log.get("published"):
        with st.container(border=True):
            st.markdown("**Publication sur EPG**")
            st.text(state["plan"]["title"]+" · "+state["plan"]["code"])
            st.caption("Vérifiez la couverture et la lecture en tant qu’étudiant avant de publier. L’affectation viendra ensuite.")
            a,b=st.columns(2)
            if a.button("Vérifier sur EPG",key=prefix+"status"):
                def check(s,out):
                    st.session_state[prefix+"checked"]=via_browser(lambda p:ep.publication(p,folder,s),out)
                perform(check)
            if b.button("Confirmer et publier le module",type="primary",key=prefix+"publish"):
                perform(lambda s,out:via_browser(lambda p:ep.publication(p,folder,s,confirmed=True),out))
            if st.session_state.get(prefix+"checked",{}).get("published") is False:
                st.caption("Dernière vérification sur EPG · brouillon actif")
        return
    if not assigned:
        with st.container(border=True):
            assignment_panel(folder,state,name,number,perform,prefix)
        return
    student=assigned["student"]
    st.success(f'Module {assigned["number"]} affecté à {student["name"]} · {student["matricule"]}')
    prefix+=suivi.digest(assigned)[:12]
    if log.get("sheet"):
        st.caption("Suivi Google Sheets validé · "+log["sheet"].get("cell","vérification manuelle"))
    else:
        with st.container(border=True):
            sheet_panel(folder,state,assigned,perform,prefix)
    if log.get("whatsapp"):
        st.success("Notification WhatsApp enregistrée · "+log["whatsapp"]["verification"])
    else:
        with st.container(border=True):
            whatsapp_panel(folder,state,assigned,perform,prefix)
