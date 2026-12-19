"""Read-only course checks. No remote calls, filenames, URLs or student data in the report."""

import csv
import io
import shutil
import streamlit as st


def resources(state):
    verified = state.get("epg_verified", {})
    pending = str(state.get("pending_resource"))
    result = []
    attachments = {item["n"] for item in state.get("pdfs", [])}
    for source in state["files"]:
        n = int(source["n"])
        for key, kind in [(str(n), "Vidéo"), (f"pdf:{n}", "PDF")]:
            if kind == "PDF" and n not in attachments:
                continue
            if key == pending:
                status = "À contrôler"
            elif verified.get(key):
                status = "Vérifié"
            elif kind == "Vidéo" and not source.get("src"):
                status = "Lien à préparer"
            else:
                status = "À importer"
            result.append({"N°": n, "Type": kind, "État": status})
    return result


def report(rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=["N°", "Type", "État"], delimiter=";")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def checks(state, key):
    rows = resources(state)
    remaining = [row for row in rows if row["État"] != "Vérifié"]
    title = f"Contrôle des ressources  ·  {len(remaining)} sur {len(rows)} à traiter"
    with st.expander(title, expanded=bool(state.get("pending_resource"))):
        if any(row["État"] == "À contrôler" for row in rows):
            st.warning(
                "Une écriture reste à confirmer. Inspectez le brouillon avant de reprendre."
            )
        st.caption(
            "État du journal local. Vérifiez la lecture vidéo avec un compte étudiant autorisé."
        )
        only = st.checkbox(
            "Afficher uniquement les éléments à traiter",
            value=bool(remaining),
            key=key + "_incomplete",
        )
        if only and not remaining:
            st.success(
                "Toutes les ressources de cette liste ont été vérifiées dans le journal."
            )
        else:
            st.dataframe(remaining if only else rows, hide_index=True, width="stretch")
        st.download_button(
            "Télécharger le bilan complet",
            report(rows),
            "bilan-ressources.csv",
            "text/csv",
            key=key + "_report",
        )
        st.caption(
            "Le bilan contient seulement les numéros, les types de ressources et leur état."
        )


def frame(mode):
    st.html("""<style>
    .stMainBlockContainer{max-width:1160px;padding-top:3.8rem}
    [data-testid="stMetric"]{border:1px solid #869db952;border-radius:14px;padding:14px 18px}
    [data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;font-weight:650}
    .epgIntro{border-radius:18px;background:linear-gradient(115deg,#092641,#113e60 80%,#135674);
        color:#fff;padding:clamp(18px,2.5vw,28px);position:relative;overflow:hidden}
    .epgIntro:after{content:"";position:absolute;width:300px;height:300px;right:-130px;top:-142px;
        border:32px solid #ffffff0d;border-radius:50%;box-shadow:0 0 0 32px #ffffff08}
    .epgIntro .k{letter-spacing:2px;color:#ffc174;font-weight:700;font-size:12px}
    .epgIntro h1{font-size:clamp(1.5rem,3.1vw,2.25rem);margin:0;padding:10px 0 6px;color:#fff;letter-spacing:-1px}
    .epgIntro p{color:#e1edf6;margin:0;max-width:650px;line-height:1.5}
    div[data-testid="stSidebarContent"] h2{font-size:1.05rem}
    div[data-testid="stButton"] button[kind="primary"]{background:#096653;border-color:#096653;color:white}
    div[data-testid="stButton"] button[kind="primary"]:disabled{opacity:.55}
    </style>""")
    intro = {
        "Playlist locale": "Associez les vidéos et leurs PDF, préparez le plan et contrôlez le brouillon avant diffusion.",
        "Drive → EPG Express": "Transformez un dossier Drive en chapitres sans transférer les vidéos une deuxième fois.",
        "Démonstration": "Explorez un exemple fictif et repérez les ressources qui restent à contrôler.",
    }[mode]
    st.html(
        f'<div class="epgIntro"><div class="k">EPG &nbsp; / &nbsp; E-LEARNING &nbsp; · &nbsp; 0.17</div>'
        f"<h1>EPG Course Automation</h1><p>{intro}</p></div>"
    )
    with st.sidebar:
        st.divider()
        st.subheader("Sur ce poste")
        for tool, label in [
            ("rclone", "Google Drive"),
            ("ffprobe", "Contrôle vidéo"),
            ("codex", "Plan assisté"),
        ]:
            found = bool(shutil.which(tool))
            st.caption(f"{label}  ·  {tool} {'détecté' if found else 'absent du PATH'}")
        st.caption("La détection locale ne vérifie pas la connexion aux comptes.")
        st.divider()
        st.caption(
            "École Polytechnique des Génies (EPG)\n\nLa publication et l’affectation restent des étapes distinctes."
        )


def demo():
    st.subheader("Initiation au dessin technique")
    st.caption("Exemple local  ·  Aucun compte, transfert ou brouillon réel")
    phase = st.radio(
        "Situation simulée", ["Import interrompu", "Import terminé"], horizontal=True
    )
    done = phase == "Import terminé"
    state = {
        "files": [{"n": i, "src": "example"} for i in range(1, 4)],
        "pdfs": [{"n": 2}],
        "epg_verified": {"1": True, "2": True},
    }
    if done:
        state["epg_verified"].update({"pdf:2": True, "3": True})
    else:
        state["pending_resource"] = "pdf:2"
    a, b, c = st.columns(3)
    a.metric("Chapitres", 3)
    b.metric("PDF associé", 1)
    c.metric("Ressources vérifiées", "4/4" if done else "2/4")
    st.progress(1.0 if done else 0.5)
    if done:
        st.success(
            "Brouillon complet. Contrôlez la lecture des trois vidéos et du PDF avant publication."
        )
    else:
        st.info(
            "Le PDF n° 2 attend une vérification. La vidéo n° 3 reste à importer. Changez de situation pour voir le résultat après reprise."
        )
    checks(state, "demo_" + str(done))
