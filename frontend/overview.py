import api
import charts
import pandas as pd
import streamlit as st
from cartography import heatmap
from display import FRONTEND, money, number, years
from filters import active_filters, filtered_rows

state = st.session_state
area = api.area(state.district, state.radius)
center = area["center"]
sector = f"{center['city']} ({state.radius} km)"
st.title("Vue d’ensemble")
st.caption(
    "Recensement de 1990 en Californie. Les montants sont en dollars de l’époque."
)
with st.container(horizontal=True, vertical_alignment="center"):
    scope = st.segmented_control(
        "Zone",
        [sector, "Toute la Californie"],
        default="Toute la Californie" if state.get("statewide") else sector,
        selection_mode="single",
        label_visibility="collapsed",
    )
    st.page_link(
        FRONTEND / "territories.py", label="Changer de secteur", icon=":material/map:"
    )
statewide = scope == "Toute la Californie"
rows = api.california() if statewide else pd.DataFrame(area["districts"])
label = state.get("price_filter", "Tous les districts")
bounds = state.get("bounds", {})
has_filters = bounds or label != "Tous les districts"
if has_filters and st.checkbox("Reprendre les filtres de Territoires"):
    filters = active_filters(bounds)
    if label != "Tous les districts":
        filters.insert(0, label)
    st.caption(", ".join(filters))
    rows = filtered_rows(rows, label, bounds)
if rows.empty:
    st.info(
        "Aucun district ne correspond aux filtres. Changez de secteur ou retirez les filtres."
    )
    st.stop()


def ranking(highest):
    order = rows.sort_values("observed", ascending=not highest)
    selected = order.head(5)[["id", "city", "observed"]].copy()
    selected["observed"] = selected.observed.map(
        lambda value: "≥ 500 000 $" if value >= 500001 else money(value)
    )
    selected.columns = ["District", "Ville proche", "Médiane"]
    st.dataframe(selected, hide_index=True, height="content")


values = rows.copy()
values["observed"] = values.observed.clip(upper=500000)
a, b, c, d = st.columns(4)
a.metric("Districts", number(len(rows)), border=True)
b.metric(
    "Valeur médiane des logements",
    money(round(values.observed.median())),
    border=True,
    help="Médiane des valeurs recensées par district. Chaque district compte autant, quelle que soit sa population.",
)
c.metric(
    "Revenu médian",
    money(round(rows.income.median())),
    border=True,
    help="Médiane des revenus médians des districts sélectionnés.",
)
d.metric("Âge médian des logements", years(rows.age.median()), border=True)
expanded = st.toggle("Agrandir la carte et le graphique", key="large_overview")
if expanded:
    left, right = st.container(), st.container()
else:
    left, right = st.columns(2)
with left.container(border=True, key="prix"):
    st.subheader("Carte des valeurs recensées")
    st.caption("La couleur indique la moyenne des valeurs recensées dans chaque case.")
    heatmap(center, values, statewide, expanded)
with right.container(border=True):
    st.subheader("Revenu et valeur des logements")
    st.caption("Chaque point correspond à un district.")
    charts.scatter(values, expanded)
    count = rows.capped.sum()
    if count:
        label = (
            "1 district atteint"
            if count == 1
            else f"{number(count)} districts atteignent"
        )
        st.caption(f"{label} le plafond de 500 000 $ (en orange).")

with st.container(border=True):
    st.subheader("Répartition des districts")
    fields = {
        "Valeur recensée": ("observed", "Valeur recensée ($)", charts.GREEN),
        "Revenu médian": ("income", "Revenu médian ($)", "#2968a5"),
        "Âge des logements": ("age", "Âge médian (ans)", "#a75b23"),
    }
    metric = st.segmented_control(
        "Indicateur",
        list(fields),
        default="Valeur recensée",
        label_visibility="collapsed",
        required=True,
    )
    charts.histogram(values, *fields[metric])

lower, upper = st.columns(2)
with lower:
    st.subheader("Valeurs les plus basses")
    ranking(False)
with upper:
    st.subheader("Valeurs les plus élevées")
    ranking(True)
if count > 1:
    st.caption(
        "Le recensement ne permet pas de classer les districts au-delà de 500 000 $."
    )
