import api
import streamlit as st
from cartography import picker
from diagnostics import diagnostics
from display import (
    FRONTEND,
    add_profiles,
    download,
    money,
    number,
    session_notice,
    signed,
)
from simulation import profile_inputs

state = st.session_state
data = api.area(state.district, state.radius)
cities = api.cities()


def start(profile):
    state.point = (profile["latitude"], profile["longitude"])
    state.defaults = profile["profile"]
    state.free_radius = profile["radius"]
    state.free_version = state.get("free_version", 0) + 1
    state.free_result = None
    state.pop("free_city", None)


def select_point():
    if state.free_city:
        state.point = cities[state.free_city]


def coordinates(expanded):
    city, radius_box = st.columns([2, 1])
    city.selectbox(
        "Centrer sur une ville",
        sorted(cities),
        index=None,
        placeholder="Rechercher une ville",
        key="free_city",
        on_change=select_point,
    )
    radii = sorted({1, 3, 5, 10, 25, 50, state.free_radius})
    state.free_radius = radius_box.selectbox(
        "Rayon",
        radii,
        index=radii.index(state.free_radius),
        format_func=lambda km: f"{km} km",
        help="Le rayon détermine les districts retenus pour calculer la moyenne locale.",
    )
    lat, lon = state.point
    clicked = picker(lat, lon, state.free_radius, expanded)
    if clicked:
        chosen = round(clicked["lat"], 6), round(clicked["lng"], 6)
        if chosen != state.point:
            state.point = chosen
            st.rerun()
    first, second = st.columns(2)
    latitude = first.number_input(
        "Latitude", value=float(lat), step=0.001, format="%.6f", key=f"lat-{lat}"
    )
    longitude = second.number_input(
        "Longitude", value=float(lon), step=0.001, format="%.6f", key=f"lon-{lon}"
    )
    if (latitude, longitude) != state.point:
        if 32 <= latitude <= 43 and -125 <= longitude <= -114:
            state.point = latitude, longitude
            st.rerun()
        st.error(
            "Ce point se situe hors de Californie. Vérifiez la latitude et la longitude."
        )
    return {"latitude": latitude, "longitude": longitude}


@st.dialog("Enregistrer l’estimation")
def save_estimate(item):
    session_notice()
    with st.form("save_profile"):
        title = st.text_input(
            "Nom du dossier", value=f"Estimation près de {item['city']}", max_chars=100
        )
        notes = st.text_area("Notes", max_chars=1500)
        if st.form_submit_button("Enregistrer", type="primary"):
            if not title.strip():
                st.error("Donnez un nom au dossier.")
                return
            study = api.study_data([item], title, notes)
            try:
                state.study_id = api.request("POST", "/studies", json=study).json()[
                    "id"
                ]
            except api.ApiError as error:
                st.error(str(error))
                return
            st.switch_page(FRONTEND / "studies.py")


def results(item):
    st.subheader(f"Estimation près de {item['city']}")
    first, second, third = st.columns(3)
    first.metric("Valeur estimée", money(item["prediction"]))
    second.metric("Moyenne locale", money(item["average"]))
    count = item["neighbors"]
    if count:
        third.metric(
            "Écart avec la moyenne", signed(item["prediction"] - item["average"]) + " $"
        )
        districts = "un seul district" if count == 1 else f"{number(count)} districts"
        st.caption(
            f"La moyenne porte sur {districts} dans un rayon de {item['radius']} km."
        )
    else:
        third.metric("Districts dans le rayon", "0")
        st.caption("Élargissez le rayon pour calculer une moyenne locale.")
    distance = item["reference_distance"]
    if distance:
        st.caption(
            f"Le district n° {item['reference_id']} est le plus proche, à {number(distance)} km."
        )
    else:
        st.caption(f"District de référence n° {item['reference_id']}")
    with st.container(horizontal=True):
        if st.button("Ajouter au comparateur", type="primary") and add_profiles([item]):
            st.switch_page(FRONTEND / "compare.py")
        if st.button("Enregistrer l’estimation", icon=":material/folder_open:"):
            save_estimate(item)
        report = api.study_data([item], f"Estimation près de {item['city']}", "")
        download(report, "pdf", "free_report")
    diagnostics(item, data["limits"])


if "load_profile" in state:
    start(state.pop("load_profile"))
elif "point" not in state:
    start(data["center"])

st.title("Nouvelle estimation")
st.caption(
    "Valeur médiane des logements en dollars de 1990, selon l’emplacement et les caractéristiques du district."
)
expanded = st.toggle("Agrandir la carte", key="large_picker")
if expanded:
    left, right = st.container(), st.container()
else:
    left, right = st.columns([1.1, 1])
with left.container(border=True, key="emplacement"):
    st.subheader("Emplacement")
    location = coordinates(expanded)
    st.caption("Un clic sur la carte met à jour les coordonnées.")
with right.container(border=True):
    st.subheader("Caractéristiques du district")
    profile = profile_inputs(
        state.defaults, data["limits"], f"free-{state.free_version}"
    )
    payload = {"location": location, "radius": state.free_radius, "profile": profile}
    if profile["bedrooms"] > profile["rooms"]:
        st.warning("Le nombre de chambres ne peut pas dépasser le nombre de pièces.")
    elif st.button(
        "Calculer l’estimation",
        type="primary",
        width="stretch",
        icon=":material/calculate:",
    ):
        state.free_result = api.request("POST", "/estimate", json=payload).json()
        state.defaults = profile
    if st.button(
        f"Reprendre le district {state.district}",
        icon=":material/restart_alt:",
        help="Rétablir les coordonnées et les caractéristiques du district sélectionné dans Territoires.",
    ):
        state.load_profile = data["center"]
        st.rerun()
if state.free_result and api.selection(state.free_result) == payload:
    results(state.free_result)
