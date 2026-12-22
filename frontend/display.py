from io import BytesIO
from pathlib import Path

import api
import pandas as pd
import streamlit as st

FRONTEND = Path(__file__).resolve().parent
PUBLIC = FRONTEND / "public"


def session_notice():
    if "cloud" in st.session_state:
        st.caption(
            "Les dossiers sont temporaires. Téléchargez vos résultats avant de fermer ou d’actualiser la page."
        )


def number(value):
    return f"{value:,.3f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def money(value):
    return number(value) + " $" if value is not None else "Aucun district"


def signed(value):
    return ("+" if value > 0 else "") + number(value)


def years(age):
    return f"{number(age)} ans" if age >= 2 else f"{number(age)} an"


def observed(item):
    if item["observed"] is None:
        return "Non recensé"
    return "≥ 500 000 $" if item["capped"] else money(item["observed"])


def gap(item):
    if item["gap"] is None:
        return "Sans objet"
    if item["capped"]:
        return "Valeur plafonnée"
    return f"{signed(item['gap'])} $ ({signed(item['gap_percent'])} %)"


def name(item):
    if item["district_id"] is None:
        return f"Profil libre ({item['city']})"
    if item["simulated"]:
        return f"Simulation du district {item['district_id']} ({item['city']})"
    return f"N° {item['district_id']} ({item['city']})"


def add_profiles(items):
    entries = st.session_state.entries
    additions = [item for item in items if item not in entries]
    if not additions:
        st.toast("Ce profil figure déjà dans le comparateur.")
        return False
    if len(entries) + len(additions) > 4:
        st.warning(
            "La comparaison est limitée à quatre profils. Réduisez la sélection ou retirez un profil du comparateur."
        )
        return False
    entries.extend(additions)
    st.toast("Sélection ajoutée au comparateur.", icon=":material/check:")
    return True


def download(study, extension, key):
    filename = f"calivue-{study.get('id', 'selection')}.{extension}"
    session = st.session_state.get("cloud")
    st.download_button(
        "Exporter en PDF" if extension == "pdf" else "Exporter en CSV",
        data=lambda: BytesIO(api.export(session, study, extension)),
        file_name=filename,
        mime="application/pdf" if extension == "pdf" else "text/csv",
        key=key,
        icon=":material/download:",
        on_click="ignore",
    )


def comparison(entries, distances=None):
    columns = {}
    for index, item in enumerate(entries, 1):
        profile = item["profile"]
        values = {
            "Valeur recensée": observed(item),
            "Estimation initiale": money(item["expected"])
            if item["expected"] is not None
            else "Sans objet",
            "Écart initial": gap(item),
            "Moyenne locale": money(item["average"]),
            "Districts voisins": f"{number(item['neighbors'])} (rayon de {item['radius']} km)",
            "Revenu médian": money(profile["income"]),
            "Âge des logements": years(profile["age"]),
            "Population": number(profile["population"]),
            "Pièces par ménage": number(profile["rooms"]),
            "Chambres par ménage": number(profile["bedrooms"]),
            "Personnes par ménage": number(profile["occupancy"]),
            "Estimation du profil": money(item["prediction"]),
            "Variation simulée": signed(item["prediction"] - item["expected"]) + " $"
            if item["simulated"]
            else "Sans objet",
            "Coordonnées": f"{item['latitude']:.4f}° N, {-item['longitude']:.4f}° O".replace(
                ".", ","
            ),
        }
        if distances is not None:
            values = {"Distance (km)": number(distances[index - 1]), **values}
        columns[f"{index}. {name(item)}"] = values
    st.dataframe(
        pd.DataFrame(columns),
        height="content",
        width="stretch",
        column_config={"_index": st.column_config.Column("Indicateur", width=185)},
    )
