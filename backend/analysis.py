from functools import lru_cache

import numpy as np
import pandas as pd
from fastapi import HTTPException
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import RobustScaler

from .model import PRICE_UNIT, features, load_model, predict
from .schemas import Profile


def local_errors(neighbors):
    usable = neighbors[~neighbors.capped]
    errors = usable.gap.abs()
    return {
        "count": len(usable),
        "excluded": len(neighbors) - len(usable),
        "median_error": float(errors.median()) if len(usable) else None,
        "above_20_percent": int((errors > usable.expected * 0.2).sum()),
    }


class SimilarProfiles:
    def __init__(self, districts):
        self.ids = districts.index
        self.columns = list(Profile.model_fields)
        self.scaler = RobustScaler()
        values = self.scaler.fit_transform(districts[self.columns])
        self.search = NearestNeighbors(n_neighbors=4).fit(values)

    def find(self, item):
        profile = pd.DataFrame([item["profile"]], columns=self.columns)
        values = self.scaler.transform(profile)
        indices = self.search.kneighbors(values, return_distance=False)[0]
        return [int(i) for i in self.ids[indices] if i != item["district_id"]][:3]


def model_input(item):
    return {
        **item["profile"],
        "latitude": item["latitude"],
        "longitude": item["longitude"],
    }


@lru_cache(maxsize=1)
def explainer(fold):
    import shap

    return shap.TreeExplainer(
        load_model(fold), feature_perturbation="tree_path_dependent"
    )


def explain(item, fold):
    inputs = features(pd.DataFrame([model_input(item)]))
    result = explainer(fold)(inputs)
    reference = float(result.base_values[0] * PRICE_UNIT)
    values = result.values[0] * PRICE_UNIT
    return {
        "reference": reference,
        "contributions": dict(zip(inputs.columns, values.tolist(), strict=True)),
        "prediction": item["prediction"],
    }


def curve(item, fold, limits, request):
    field = request.field
    low, high = request.minimum, request.maximum
    minimum, maximum = limits[field]
    if field == "rooms":
        minimum = max(minimum, item["profile"]["bedrooms"])
    if field == "bedrooms":
        maximum = min(maximum, item["profile"]["rooms"])
    if not minimum <= low < high <= maximum:
        raise HTTPException(
            422,
            "Vérifiez le minimum et le maximum. Le nombre de chambres ne peut pas dépasser le nombre de pièces.",
        )

    values = np.linspace(low, high, 41)
    if field in ("age", "population", "income"):
        if not low.is_integer() or not high.is_integer():
            raise HTTPException(
                422, "Saisissez des nombres entiers pour le minimum et le maximum."
            )
        values = values.round().astype(int)

    current = item["profile"][field]
    if low <= current <= high:
        values = np.append(values, current)
    values = np.unique(values)
    inputs = pd.DataFrame([model_input(item)] * len(values))
    inputs[field] = values
    prices = predict(inputs, fold)
    return {"values": values.tolist(), "predictions": prices.tolist()}
