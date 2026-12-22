from datetime import datetime

import api
import streamlit as st
from diagnostics import diagnostics
from display import FRONTEND, comparison, download, name, session_notice

state = st.session_state


@st.dialog("Supprimer ce dossier ?")
def confirm_delete(study):
    st.text(study["title"])
    st.write("Le dossier et ses notes seront définitivement supprimés.")
    with st.container(horizontal=True):
        if st.button("Supprimer le dossier", type="primary"):
            api.request("DELETE", f"/studies/{study['id']}")
            state.study_id = None
            st.rerun()
        if st.button("Annuler"):
            st.rerun()


def list_studies():
    st.title("Dossiers")
    session_notice()
    studies = api.request("GET", "/studies").json()
    if not studies:
        st.info("Aucun dossier enregistré.")
        st.page_link(
            FRONTEND / "compare.py",
            label="Aller au comparateur",
            icon=":material/view_column:",
        )
        return
    query = st.text_input(
        "Rechercher par nom ou dans les notes", icon=":material/search:"
    )
    matches = [
        s
        for s in studies
        if query.strip().casefold() in (s["title"] + " " + s["notes"]).casefold()
    ]
    if not matches:
        st.info("Aucun dossier ne correspond à cette recherche.")
    for study in matches:
        with st.container(border=True):
            summary, action = st.columns([5, 1], vertical_alignment="center")
            date = datetime.fromisoformat(study["created_at"]).strftime("%d/%m/%Y")
            summary.text(study["title"])
            summary.caption(
                f"{date}, {study['size']} profil" + ("s" if study["size"] > 1 else "")
            )
            if study["notes"]:
                summary.text(study["notes"])
            if action.button("Ouvrir", key=f"open-{study['id']}"):
                state.study_id = study["id"]
                st.rerun()


def details():
    if st.button("Tous les dossiers", icon=":material/arrow_back:"):
        state.study_id = None
        st.rerun()
    path = f"/studies/{state.study_id}"
    study = api.request("GET", path).json()
    entries = study["entries"]
    st.title(study["title"])
    session_notice()
    if study["notes"]:
        st.text(study["notes"])
    with st.container(horizontal=True):
        download(study, "pdf", "saved_pdf")
        download(study, "csv", "saved_csv")
        if st.button("Supprimer", icon=":material/delete:"):
            confirm_delete(study)
    comparison(entries)
    with st.container(horizontal=True, vertical_alignment="bottom"):
        index = st.selectbox(
            "Profil à analyser",
            range(len(entries)),
            format_func=lambda i: f"{i + 1}. {name(entries[i])}",
            width=320,
        )
        entry = entries[index]
        label = (
            "Reprendre le profil"
            if entry["district_id"] is None
            else "Voir sur la carte"
        )
        if st.button(label, icon=":material/map:"):
            if entry["district_id"] is None:
                state.load_profile = entry
                st.switch_page(FRONTEND / "estimate.py")
            state.district = entry["district_id"]
            state.radius = entry["radius"]
            st.switch_page(FRONTEND / "territories.py")
    if "reliability" in entry:
        diagnostics(entry, api.area(state.district, state.radius)["limits"])
    editor = st.expander("Modifier le nom ou les notes", icon=":material/edit:")
    with editor.form("edit"):
        title = st.text_input("Nom du dossier", study["title"], max_chars=100)
        notes = st.text_area("Notes", study["notes"], max_chars=1500)
        if st.form_submit_button("Enregistrer les modifications", type="primary"):
            if title.strip():
                api.request("PATCH", path, json={"title": title, "notes": notes})
                st.rerun()
            else:
                st.error("Donnez un nom au dossier.")


if state.study_id is None:
    list_studies()
else:
    details()
