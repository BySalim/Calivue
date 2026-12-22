from io import BytesIO

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from .market import LOCATION
from .model import COLUMNS, INCOME_UNIT, PRICE_UNIT, predict

MAX_BYTES = 5_000_000


def predict_csv(content, market):
    if len(content) > MAX_BYTES:
        raise ValueError(
            "Le fichier dépasse 5 Mo. Répartissez les districts dans plusieurs fichiers."
        )
    try:
        rows = pd.read_csv(BytesIO(content), encoding="utf-8-sig", dtype=float)
    except (ValueError, pd.errors.ParserError):
        raise ValueError(
            "Fichier illisible. Vérifiez l’encodage UTF-8, les virgules entre les colonnes et le point décimal."
        )

    supplied = set(rows.columns) - {"MedHouseVal"}
    if supplied != set(COLUMNS) or not isinstance(rows.index, pd.RangeIndex):
        raise ValueError(
            "Les colonnes ne correspondent pas au modèle. Reprenez les huit en-têtes du fichier fourni. Seule la colonne MedHouseVal peut être ajoutée."
        )
    if not 1 <= len(rows) <= len(market.districts):
        raise ValueError("Le fichier doit contenir entre 1 et 20 640 districts.")

    profiles = rows[list(COLUMNS)].rename(columns=COLUMNS)
    profiles["income"] = (profiles.income * INCOME_UNIT).round(6)
    invalid = ~np.isfinite(rows).all(axis=1)
    for column in profiles:
        reference = market.districts[column]
        invalid |= ~profiles[column].between(reference.min(), reference.max())
    invalid |= profiles.bedrooms > profiles.rooms
    invalid |= (profiles.age % 1 != 0) | (profiles.population % 1 != 0)
    if "MedHouseVal" in rows:
        invalid |= ~rows.MedHouseVal.between(
            0, market.districts.observed.max() / PRICE_UNIT
        )
    if invalid.any():
        raise ValueError(
            f"Vérifiez les valeurs et les unités de la ligne {invalid.idxmax() + 2}."
        )

    tree = BallTree(market.coordinates, metric="haversine")
    nearest = tree.query(np.radians(profiles[LOCATION]), return_distance=False).ravel()
    folds = market.districts.fold.to_numpy()[nearest]
    prices = np.empty(len(profiles), dtype=int)
    for fold in np.unique(folds):
        selected = folds == fold
        prices[selected] = predict(profiles.loc[selected], int(fold))
    rows["Estimation_USD_1990"] = prices
    if "MedHouseVal" in rows:
        observed = (rows.MedHouseVal * PRICE_UNIT).round().astype(int)
        rows["Ecart_USD_1990"] = observed - prices
    return rows.to_csv(index=False)
