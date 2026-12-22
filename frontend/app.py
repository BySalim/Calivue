import api
import streamlit as st
from display import FRONTEND, PUBLIC


def navigation():
    return st.navigation(
        [
            st.Page(
                FRONTEND / "overview.py",
                title="Vue d’ensemble",
                icon=":material/dashboard:",
                url_path="synthese",
            ),
            st.Page(
                FRONTEND / "territories.py",
                title="Territoires",
                icon=":material/map:",
                default=True,
            ),
            st.Page(
                FRONTEND / "estimate.py",
                title="Estimation",
                icon=":material/calculate:",
                url_path="estimation",
            ),
            st.Page(
                FRONTEND / "compare.py",
                title="Comparateur",
                icon=":material/view_column:",
                url_path="comparateur",
            ),
            st.Page(
                FRONTEND / "studies.py",
                title="Dossiers",
                icon=":material/folder_open:",
                url_path="dossiers",
            ),
            st.Page(
                FRONTEND / "batch.py",
                title="Importer un CSV",
                icon=":material/upload_file:",
                url_path="import",
            ),
        ],
        position="top",
    )


def sources(page):
    with st.expander("Méthode et sources", icon=":material/info:"):
        st.write(
            "Un **district** regroupe plusieurs îlots de recensement. La ville la plus proche sert de repère géographique."
        )
        st.write(
            "La **valeur recensée** est la valeur médiane des logements du district en 1990. "
            "Au-delà de 500 000 $, le recensement ne précise pas le montant exact."
        )
        if page.url_path == "synthese":
            st.write(
                "Chaque district compte autant dans les calculs, quelle que soit sa population. Les valeurs plafonnées sont comptées à 500 000 $."
            )
        elif page.url_path == "estimation":
            st.write(
                "Le calcul utilise les coordonnées choisies et le modèle du district le plus proche. "
                "Pour ce profil, l’écart compare l’estimation à la **moyenne locale** de tous les districts du rayon."
            )
        else:
            st.write(
                "Un **écart positif** signifie que la valeur recensée dépasse l’estimation. "
                "Pour estimer un district, le modèle a été entraîné sans les données des districts situés aux mêmes coordonnées."
            )
            if page.url_path != "import":
                st.write(
                    "Pour un district recensé, le pourcentage d’écart se rapporte à l’estimation initiale. "
                    "La **moyenne locale** exclut ce district."
                )
        if page.url_path == "":
            st.write(
                "Quand plusieurs districts partagent les mêmes coordonnées, la couleur du point dépend de leur écart moyen. "
                "Les valeurs plafonnées sont exclues de cette moyenne. Le point est gris si toutes les valeurs sont plafonnées."
            )
        st.markdown(
            "[California Housing](https://scikit-learn.org/stable/datasets/real_world.html#california-housing-dataset), [Census Bureau](https://www.census.gov/geographies/mapping-files.html), [Natural Earth](https://www.naturalearthdata.com/) et [GeoNames](https://www.geonames.org/)"
        )


def main():
    st.set_page_config(page_title="Calivue", layout="wide")
    st.html(PUBLIC / "style.css")

    state = st.session_state
    state.setdefault("district", 15758)
    state.setdefault("radius", 5)
    state.setdefault("entries", [])
    state.setdefault("study_id", None)

    page = navigation()
    try:
        page.run()
    except api.ApiError as error:
        st.error(str(error))
        if st.button("Réessayer"):
            st.rerun()

    sources(page)


if __name__ == "__main__":
    main()
