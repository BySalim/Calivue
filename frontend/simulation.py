import api
import streamlit as st
from display import FRONTEND, add_profiles, download, money, signed

LABELS = {
    "income": "Revenu médian ($)",
    "age": "Âge médian (ans)",
    "population": "Population",
    "rooms": "Pièces par ménage",
    "bedrooms": "Chambres par ménage",
    "occupancy": "Personnes par ménage",
}


def profile_inputs(defaults, limits, key):
    profile = {}
    columns = st.columns(2)
    for index, (field, label) in enumerate(LABELS.items()):
        original = defaults[field]
        minimum, maximum = limits[field]
        whole = isinstance(original, int)
        value = columns[index % 2].number_input(
            label,
            min_value=int(minimum) if whole else minimum,
            max_value=int(maximum) if whole else maximum,
            value=original,
            step=1 if whole else 0.1,
            format="%d" if whole else "%.3f",
            key=f"{key}-{field}",
        )
        profile[field] = original if value == round(original, 3) else value

    return profile


@st.dialog("Simuler un changement", width="large")
def simulate(item, limits):
    st.write(f"District n° {item['district_id']} près de {item['city']}")
    profile = profile_inputs(
        item["profile"], limits, f"simulation-{item['district_id']}"
    )
    if profile["bedrooms"] > profile["rooms"]:
        st.warning("Le nombre de chambres ne peut pas dépasser le nombre de pièces.")
        return

    changed = profile != item["profile"]
    try:
        result = (
            api.estimate(item["district_id"], item["radius"], profile)
            if changed
            else item
        )
    except api.ApiError as error:
        st.error(str(error))
        return

    before, after, delta = st.columns(3)
    before.metric("Estimation initiale", money(item["expected"]))
    after.metric("Après simulation", money(result["prediction"]))
    delta.metric("Variation", signed(result["prediction"] - item["expected"]) + " $")
    if changed:
        with st.container(horizontal=True):
            add = st.button("Ajouter au comparateur", type="primary")
            if add and add_profiles([item, result]):
                st.switch_page(FRONTEND / "compare.py")
            report = api.study_data(
                [item, result], f"Simulation du district {item['district_id']}", ""
            )
            download(report, "pdf", "simulation_pdf")
    else:
        st.caption("L’estimation se met à jour dès que vous modifiez une valeur.")
