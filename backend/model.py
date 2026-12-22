from functools import lru_cache

import joblib
import pandas as pd

from .config import DATA, MODELS

INCOME_UNIT = 10_000
PRICE_UNIT = 100_000
COLUMNS = {
    "MedInc": "income",
    "HouseAge": "age",
    "AveRooms": "rooms",
    "AveBedrms": "bedrooms",
    "Population": "population",
    "AveOccup": "occupancy",
    "Latitude": "latitude",
    "Longitude": "longitude",
}


def read_source():
    data = pd.read_csv(DATA / "california.csv")
    districts = data.rename(columns=COLUMNS)
    districts.index = districts.index + 1
    districts.index.name = "id"
    districts["income"] = (districts.income * INCOME_UNIT).round().astype(int)
    districts["observed"] = (
        (districts.pop("MedHouseVal") * PRICE_UNIT).round().astype(int)
    )
    return districts


def features(districts):
    values = districts[list(COLUMNS.values())].copy()
    values["income"] = values.income / INCOME_UNIT
    values["other_rooms"] = values.rooms - values.bedrooms
    values["bedroom_share"] = values.bedrooms / values.rooms
    return values


@lru_cache(maxsize=2)
def load_model(fold):
    return joblib.load(MODELS / f"forest-{fold}.joblib")


def predict(districts, fold):
    prices = load_model(fold).predict(features(districts)) * PRICE_UNIT
    return prices.round().astype(int)
