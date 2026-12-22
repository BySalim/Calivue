import api
import streamlit as st
from diagnostics import diagnostics
from display import FRONTEND, comparison, download, name, session_notice

state = st.session_state
if "districts" in st.query_params and not state.entries:
    numbers = st.query_params["districts"].split(",")
    del st.query_params["districts"]
    if 1 <= len(numbers) <= 4 and all(n.isdecimal() and len(n) <= 5 for n in numbers):
        ids = dict.fromkeys(int(n) for n in numbers)
        state.entries = [api.estimate(number, state.radius) for number in ids]
    else:
        st.warning("Le lien doit contenir entre un et quatre numéros de district.")
entries = state.entries
st.title("Comparateur")

if not entries:
    st.info(
        "Aucun profil sélectionné. Vous pouvez comparer jusqu’à quatre districts ou simulations."
    )
    st.page_link(
        FRONTEND / "territories.py", label="Choisir un district", icon=":material/map:"
    )
else:
    st.caption("Montants en dollars de 1990.")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.page_link(
            FRONTEND / "territories.py",
            label="Retour à la carte",
            icon=":material/map:",
        )
        index = st.selectbox(
            "Profil à retirer",
            range(len(entries)),
            format_func=lambda i: f"{i + 1}. {name(entries[i])}",
            label_visibility="collapsed",
            width=315,
        )
        if st.button("Retirer", icon=":material/remove:"):
            entries.pop(index)
            st.rerun()

    comparison(entries)
    with st.expander("Analyser un profil", icon=":material/query_stats:"):
        selected = st.selectbox(
            "Profil à analyser",
            range(len(entries)),
            format_func=lambda i: f"{i + 1}. {name(entries[i])}",
        )
        limits = api.area(state.district, state.radius)["limits"]
        diagnostics(entries[selected], limits)
    st.subheader("Nouveau dossier")
    session_notice()
    title = st.text_input("Nom du dossier", max_chars=100)
    notes = st.text_area("Notes", max_chars=1500)
    study = api.study_data(entries, title.strip() or "Comparaison de districts", notes)
    with st.container(horizontal=True):
        if st.button(
            "Enregistrer le dossier",
            type="primary",
            disabled=not title.strip(),
            key="save_study",
        ):
            saved = api.request("POST", "/studies", json=study).json()
            state.study_id = saved["id"]
            state.entries = []
            st.switch_page(FRONTEND / "studies.py")
        download(study, "pdf", "compare_pdf")
        download(study, "csv", "compare_csv")
