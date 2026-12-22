import api
import pandas as pd
import streamlit as st
from cartography import show_map
from diagnostics import diagnostics
from display import FRONTEND, add_profiles, download, money, number, observed, years
from filters import criteria, search_results
from simulation import LABELS, simulate

state = st.session_state
cities = api.cities()


def choose(district):
    if district != state.district:
        state.district = district
        st.rerun()


def locate(lat, lon):
    point = api.nearest(lat, lon)
    if point["distance"] > 1:
        st.toast(
            f"Le district le plus proche se trouve à {number(point['distance'])} km."
        )
    choose(point["id"])


def search():
    city_box, id_box, radius_box, filter_box = st.columns([3, 2, 2, 3])
    city = city_box.selectbox(
        "Ville",
        sorted(cities),
        index=None,
        icon=":material/search:",
        placeholder="Rechercher une ville",
        key=f"city-{state.district}",
    )
    if city:
        locate(*cities[city])
    district = id_box.number_input(
        "N° de district", 1, 20640, state.district, key=f"id-{state.district}"
    )
    choose(district)
    radii = sorted({1, 3, 5, 10, 25, 50, state.radius})
    state.radius = radius_box.selectbox(
        "Rayon",
        radii,
        index=radii.index(state.radius),
        format_func=lambda km: f"{km} km",
        key="radius_filter",
    )
    choices = [
        "Tous les districts",
        "Sous l’estimation",
        "Au-dessus de l’estimation",
        "Plafonnée",
    ]
    return filter_box.selectbox(
        "Valeur recensée",
        choices,
        index=choices.index(state.get("price_filter", choices[0])),
        key="price_option",
        help="Le filtre compare la valeur recensée des logements à celle que le modèle estime pour le même district.",
    )


def district_gap(item):
    if item["capped"]:
        return "La valeur recensée est plafonnée. L’écart exact est inconnu."
    if item["gap"] == 0:
        return "L’estimation correspond à la valeur recensée."
    difference = money(abs(item["gap"]))
    direction = "de plus" if item["gap"] > 0 else "de moins"
    percent = number(abs(item["gap_percent"]))
    return f"**{difference} {direction}** que l’estimation ({percent} %)"


def district_card(item, neighbors, limits):
    colocated = neighbors[
        (neighbors.latitude == item["latitude"])
        & (neighbors.longitude == item["longitude"])
    ].id.tolist()
    heading, pick = st.columns([3, 2], vertical_alignment="center")
    heading.caption("Ville la plus proche")
    heading.subheader(item["city"])
    selected = pick.selectbox(
        "District à ces coordonnées",
        colocated,
        index=colocated.index(state.district),
        format_func=lambda n: f"District {n}",
        key=f"local-{state.district}",
        label_visibility="collapsed",
        disabled=len(colocated) == 1,
    )
    choose(selected)
    st.caption(f"{number(item['latitude'])}° N, {number(-item['longitude'])}° O")

    left, right = st.columns(2, wrap=False)
    left.metric("Valeur recensée", observed(item))
    with right.container(key="estime"):
        st.metric("Valeur estimée", money(item["expected"]))
    with st.container(key="ecart"):
        st.write(district_gap(item))
    if item["neighbors"]:
        count = item["neighbors"]
        neighbors_label = "1 district" if count == 1 else f"{number(count)} districts"
        st.write(
            f"Moyenne locale **{money(item['average'])}** ({neighbors_label} dans un rayon de {item['radius']} km)"
        )
    else:
        st.caption("Aucun autre district dans ce rayon.")
    profile = item["profile"]
    left, right = st.columns(2, wrap=False)
    left.caption("Revenu médian")
    left.write(money(profile["income"]))
    right.caption("Âge des logements")
    right.write(years(profile["age"]))
    with st.container(horizontal=True):
        if st.button("Simuler", type="primary", icon=":material/tune:"):
            simulate(item, limits)
        included = item in state.entries
        if st.button(
            "Retirer" if included else "Comparer",
            icon=":material/compare_arrows:",
            key="toggle_profile",
        ):
            if included:
                state.entries.remove(item)
                st.rerun()
            elif add_profiles([item]):
                st.rerun()
        report = api.study_data([item], f"District {state.district}", "")
        download(report, "pdf", "district_pdf")


@st.fragment
def district_table(rows, label):
    source = "Districts de Californie" if state.statewide else "Districts du secteur"
    st.subheader(f"{source} ({number(len(rows))})")
    if rows.empty:
        st.info(
            "Aucun district ne correspond aux filtres. Élargissez la zone ou retirez un critère."
        )
        return
    rows = rows.assign(absolute_gap=rows.gap.abs())
    rows = rows.sort_values(["capped", "absolute_gap"], ascending=[True, False])
    columns = {
        "id": "District",
        "city": "Ville proche",
        "distance": "Distance (km)",
        "income": "Revenu ($)",
        "observed": "Recensé ($)",
        "expected": "Estimé ($)",
        "gap": "Écart ($)",
        "gap_percent": "Écart (%)",
        "capped": "Valeur plafonnée",
    }
    if state.statewide:
        del columns["distance"]
    for field in state.bounds:
        if field not in columns:
            columns[field] = LABELS[field]
    display = rows[list(columns)].copy()
    display["gap"] = display.gap.astype("Int64")
    display.loc[display.capped, ["gap", "gap_percent"]] = None
    display = display.rename(columns=columns)
    tools = st.container(horizontal=True)
    selection = st.dataframe(
        display,
        hide_index=True,
        height=min(355, 39 + 35 * len(display)),
        on_select="rerun",
        selection_mode="multi-row",
        key=f"list-{state.district}-{state.radius}-{label}-{state.filter_version}",
    )
    ids = display.iloc[selection.selection.rows]["District"].tolist()
    with tools:
        if st.button(
            "Ouvrir la fiche", disabled=len(ids) != 1, icon=":material/pin_drop:"
        ):
            choose(ids[0])
        if st.button(
            "Comparer la sélection",
            disabled=not 1 <= len(ids) <= 4,
            icon=":material/add:",
        ):
            added = add_profiles([api.estimate(i, state.radius) for i in ids])
            if added:
                st.switch_page(FRONTEND / "compare.py")
        st.download_button(
            "Exporter les résultats" if state.statewide else "Exporter le secteur",
            display.to_csv(index=False).encode("utf-8-sig"),
            "secteur.csv",
            "text/csv",
            icon=":material/download:",
            on_click="ignore",
        )
    if len(ids) > 4:
        st.warning("Sélectionnez quatre districts au maximum.")


title, compare = st.columns([4, 1], vertical_alignment="center")
title.title("Analyse territoriale")
title.caption("Valeur médiane des logements en Californie, en dollars de 1990.")
if state.entries:
    compare.page_link(
        FRONTEND / "compare.py",
        label=f"Comparateur ({len(state.entries)})",
        icon=":material/view_column:",
    )

label = search()
state.price_filter = label
criteria()
data = api.area(state.district, state.radius)
item = data["center"]
districts = pd.DataFrame(data["districts"])
rows = search_results(data, label)
if not rows.id.eq(state.district).any():
    st.caption(
        f"Le district {state.district}, en vert sur la carte, ne correspond pas aux filtres."
    )
expanded = st.toggle("Agrandir la carte", key="large_district_map")
if expanded:
    map_box, card = st.container(), st.container()
else:
    map_box, card = st.columns([1.4, 1])
with map_box.container(border=True, key="carte"):
    clicked = show_map(item, rows, state.statewide, expanded)
    if clicked:
        locate(clicked["lat"], clicked["lng"])
with card.container(border=True, key="fiche"):
    district_card(item, districts, data["limits"])
diagnostics(item, data["limits"])
district_table(rows, label)
