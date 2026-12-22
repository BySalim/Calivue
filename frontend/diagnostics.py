import api
import charts
import pandas as pd
import streamlit as st
from display import FRONTEND, add_profiles, comparison, money, number, years
from simulation import LABELS

FEATURES = {
    **LABELS,
    "latitude": "Latitude",
    "longitude": "Longitude",
    "other_rooms": "Pièces hors chambres",
    "bedroom_share": "Part des chambres",
}


def similar(item):
    with st.spinner("Recherche de districts similaires…"):
        matches = api.analysis("/similar", api.selection(item))
    entries = [item] + [match["district"] for match in matches]
    distances = [0] + [match["distance"] for match in matches]
    st.caption(
        "La recherche compare les revenus, la population et les caractéristiques des logements. Elle ignore les prix et la distance."
    )
    comparison(entries, distances)
    choices = {entry["district_id"]: entry for entry in entries[1:]}
    with st.container(horizontal=True, vertical_alignment="bottom"):
        selected = st.selectbox(
            "District à consulter",
            list(choices),
            format_func=lambda i: f"N° {i} ({choices[i]['city']})",
            width=260,
        )
        if st.button("Ouvrir la fiche", icon=":material/map:", key="open_similar"):
            st.session_state.district = selected
            st.session_state.radius = item["radius"]
            st.switch_page(FRONTEND / "territories.py")
        if st.button("Comparer les quatre profils", type="primary") and add_profiles(
            entries
        ):
            st.switch_page(FRONTEND / "compare.py")


def reliability(item):
    scores = item["reliability"]
    count = scores["count"]
    if count == 0:
        if scores["excluded"]:
            st.info(
                "Les valeurs recensées dans les districts voisins sont toutes plafonnées. Essayez un rayon plus grand."
            )
        else:
            st.info("Élargissez le rayon pour inclure des districts voisins.")
        return
    first, second, third = st.columns(3)
    first.metric("Districts retenus", number(count))
    second.metric(
        "Erreur médiane",
        money(scores["median_error"]),
        help="Médiane des écarts en dollars, sans tenir compte du signe.",
    )
    third.metric(
        "Écart supérieur à 20 %",
        f"{number(scores['above_20_percent'])} sur {number(count)}",
        help="Le pourcentage est calculé par rapport à l’estimation de chaque district.",
    )
    if count > 1:
        st.write(
            f"Dans un rayon de {item['radius']} km, l’écart ne dépasse pas **{money(scores['median_error'])}** "
            "pour au moins la moitié des districts retenus."
        )
    if scores["excluded"]:
        excluded = scores["excluded"]
        if excluded == 1:
            st.caption("Un district a été écarté car sa valeur est plafonnée.")
        else:
            st.caption(
                f"{number(excluded)} districts ont été écartés car leur valeur est plafonnée."
            )


def explanation(item):
    with st.spinner("Calcul des contributions…"):
        result = api.analysis("/explain", api.selection(item))
    if result["prediction"] != item["prediction"]:
        st.warning(
            "L’estimation a changé depuis l’enregistrement du dossier. Les montants ci-dessous expliquent la nouvelle estimation."
        )
    left, right = st.columns(2)
    left.metric(
        "Valeur de référence",
        money(round(result["reference"])),
        help="Estimation moyenne avant prise en compte du profil. La méthode SHAP répartit l’écart entre les caractéristiques du district.",
    )
    right.metric("Valeur estimée", money(result["prediction"]))
    st.caption(
        "Les montants en vert augmentent l’estimation. Ceux en orange la réduisent."
    )
    rows = [
        {"Variable": FEATURES[field], "Contribution": value}
        for field, value in result["contributions"].items()
    ]
    data = pd.DataFrame(rows)
    data["Montant"] = data.Contribution.map(lambda v: f"{v:+,.0f} $".replace(",", " "))
    charts.contributions(data)
    st.caption(
        "Ces montants expliquent le calcul du modèle. Ils ne mesurent pas l’effet réel d’un changement dans le district."
    )


def profile_description(field, value):
    if field == "income":
        return f"un revenu médian de {money(value)}"
    if field == "age":
        return f"un âge médian de {years(value)}"
    if field == "population":
        return f"{number(value)} habitants"
    units = {"rooms": "pièce", "bedrooms": "chambre", "occupancy": "personne"}
    unit = units[field] + ("s" if value >= 2 else "")
    return f"{number(value)} {unit} par ménage"


def show_curve(item, limits):
    field = st.selectbox(
        "Caractéristique à faire varier", list(LABELS), format_func=LABELS.get
    )
    profile = item["profile"]
    low, high = limits[field]
    if field == "rooms":
        low = max(low, profile["bedrooms"])
    if field == "bedrooms":
        high = min(high, profile["rooms"])
    whole = isinstance(profile[field], int)
    if whole:
        low, high = int(low), int(high)
    defaults = {
        "income": (20000, 100000),
        "rooms": (2.0, 10.0),
        "bedrooms": (1.0, 5.0),
        "occupancy": (1.0, 8.0),
        "population": (100, 5000),
    }
    start, stop = defaults.get(field, (low, high))
    start = max(low, min(profile[field], start))
    stop = min(high, max(profile[field], stop))
    if low >= high:
        st.info(
            "Cette caractéristique ne peut pas varier pour ce profil. Choisissez-en une autre."
        )
        return
    left, right = st.columns(2)
    minimum = left.number_input("Minimum", low, high, start, key=f"minimum-{field}")
    maximum = right.number_input("Maximum", low, high, stop, key=f"maximum-{field}")
    if minimum >= maximum:
        st.warning("Le maximum doit dépasser le minimum.")
        return
    payload = {
        "selection": api.selection(item),
        "field": field,
        "minimum": minimum,
        "maximum": maximum,
    }
    data = pd.DataFrame(api.analysis("/curve", payload))
    charts.simulation_curve(data, LABELS[field], profile[field])
    current = data[data["values"] == profile[field]]
    if current.empty:
        st.caption("La valeur de départ est en dehors de l’intervalle choisi.")
    else:
        amount = money(current.predictions.iloc[0]).replace(" ", " ")
        context = profile_description(field, profile[field])
        st.write(f"Avec {context}, l’estimation est de **{amount}** (point orange).")
    csv = data.rename(columns={"values": field, "predictions": "Estimation_USD_1990"})
    st.download_button(
        "Exporter les points",
        csv.to_csv(index=False).encode("utf-8-sig"),
        "courbe.csv",
        "text/csv",
        on_click="ignore",
    )


@st.fragment
def diagnostics(item, limits):
    options = {
        "Districts similaires": similar,
        "Comprendre l’estimation": explanation,
        "Fiabilité locale": reliability,
    }
    graph = "Courbe de simulation"
    choice = st.segmented_control(
        "Analyser le profil",
        [*options, graph],
        label_visibility="collapsed",
        width="stretch",
    )
    if choice:
        with st.container(border=True):
            try:
                if choice == graph:
                    show_curve(item, limits)
                else:
                    options[choice](item)
            except api.ApiError as error:
                st.error(str(error))
