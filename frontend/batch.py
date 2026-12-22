from io import BytesIO

import api
import pandas as pd
import streamlit as st
from display import PUBLIC, number

st.title("Importer un CSV")
with st.container(key="cadre"):
    st.write("Utilisez les huit colonnes du modèle, avec une ligne par district.")
    st.download_button(
        "Télécharger le modèle CSV",
        (PUBLIC / "districts.csv").read_bytes(),
        "districts.csv",
        "text/csv",
        icon=":material/download:",
        on_click="ignore",
    )
    st.write(
        "**MedInc** contient le revenu médian divisé par 10 000. Pour 44 450 $, saisissez `4.445`."
    )
    st.write(
        "Pour obtenir les écarts, ajoutez **MedHouseVal** avec la valeur recensée divisée par 100 000."
    )
    st.caption(
        "Le fichier doit être en UTF-8, avec des virgules entre les colonnes et un point pour les décimales. Maximum 20 640 districts."
    )
    file = st.file_uploader("Fichier CSV", type="csv")
    if file and st.button("Calculer les estimations", type="primary"):
        files = {"file": ("districts.csv", file.getvalue(), "text/csv")}
        with st.spinner("Calcul des estimations…"):
            result = api.request("POST", "/batch", files=files).content
        rows = pd.read_csv(BytesIO(result))
        st.success(
            "Une estimation calculée."
            if len(rows) == 1
            else f"{number(len(rows))} estimations calculées."
        )
        st.download_button(
            "Télécharger les estimations",
            result,
            "estimations.csv",
            "text/csv",
            icon=":material/download:",
            on_click="ignore",
        )
        labels = {
            "Estimation_USD_1990": "Valeur estimée ($)",
            "Ecart_USD_1990": "Écart ($)",
            "MedHouseVal": "Valeur recensée (× 100 000 $)",
            "MedInc": "Revenu médian (× 10 000 $)",
            "HouseAge": "Âge médian (ans)",
            "AveRooms": "Pièces par ménage",
            "AveBedrms": "Chambres par ménage",
            "Population": "Population",
            "AveOccup": "Personnes par ménage",
            "Latitude": "Latitude",
            "Longitude": "Longitude",
        }
        columns = [field for field in labels if field in rows]
        st.caption("Montants en dollars de 1990.")
        st.dataframe(rows[columns].rename(columns=labels), hide_index=True)
