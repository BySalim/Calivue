import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold

from .config import MODELS
from .model import PRICE_UNIT, features, read_source

FOLDS = 5
REFERENCE = MODELS / "districts.csv"


def train():
    MODELS.mkdir(exist_ok=True)
    districts = read_source()
    locations = districts.groupby(["latitude", "longitude"]).ngroup()
    inputs = features(districts)
    target = districts.observed / PRICE_UNIT
    districts["fold"] = 0
    districts["expected"] = 0

    groups = GroupKFold(n_splits=FOLDS)
    for fold, (training, validation) in enumerate(
        groups.split(inputs, groups=locations), 1
    ):
        print(f"Entraînement {fold}/{FOLDS}", flush=True)
        forest = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
        forest.fit(inputs.iloc[training], target.iloc[training])
        forest.n_jobs = 1
        prices = forest.predict(inputs.iloc[validation]) * PRICE_UNIT
        ids = districts.index[validation]
        districts.loc[ids, "expected"] = prices.round().astype(int)
        districts.loc[ids, "fold"] = fold
        joblib.dump(forest, MODELS / f"forest-{fold}.joblib", compress=3)

    districts.to_csv(REFERENCE)
    print(
        f"Erreur absolue moyenne = {mean_absolute_error(districts.observed, districts.expected):.0f} $"
    )
    print(f"R² = {r2_score(districts.observed, districts.expected):.4f}")


def reference_data():
    files = [MODELS / f"forest-{fold}.joblib" for fold in range(1, FOLDS + 1)]
    if not REFERENCE.exists() or not all(path.exists() for path in files):
        train()
    return pd.read_csv(REFERENCE, index_col="id")


if __name__ == "__main__":
    train()
