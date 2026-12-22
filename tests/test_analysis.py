import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from statistics import median
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from backend import config
from backend.main import app


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.enterClassContext(
            patch.object(config, "DATABASE", Path(directory) / "analysis.sqlite3")
        )
        cls.api = cls.enterClassContext(TestClient(app))
        cls.center = cls.api.get("/api/districts/15758").json()["center"]
        cls.custom = {
            "location": {"latitude": 37.7749, "longitude": -122.4194},
            "profile": cls.center["profile"],
        }

    def test_local_errors(self):
        metrics = self.center["reliability"]
        rows = self.api.get("/api/districts/15758").json()["districts"]
        neighbors = [row for row in rows if row["id"] != 15758 and not row["capped"]]
        errors = [abs(row["observed"] - row["expected"]) for row in neighbors]
        self.assertEqual(
            metrics,
            {
                "count": 315,
                "excluded": 82,
                "median_error": median(errors),
                "above_20_percent": sum(
                    abs(row["observed"] / row["expected"] - 1) > 0.2
                    for row in neighbors
                ),
            },
        )
        empty = self.api.get("/api/districts/979").json()["center"]
        self.assertEqual(empty["reliability"]["count"], 0)
        self.assertIsNone(empty["reliability"]["median_error"])

    def test_search_data(self):
        rows = self.api.get("/api/districts").json()
        self.assertEqual(len(rows), 20640)
        self.assertNotIn("fold", rows[0])
        self.assertTrue(all(key in rows[0] for key in self.center["profile"]))

    def test_similar(self):
        rows = self.api.post("/api/similar", json={"district_id": 9022}).json()
        self.assertEqual(
            [row["district"]["district_id"] for row in rows], [11745, 1556, 12935]
        )
        self.assertGreater(rows[0]["distance"], 500)
        at_location = self.api.post("/api/similar", json=self.custom).json()
        self.assertAlmostEqual(at_location[0]["distance"], 1.08, delta=0.08)
        self.assertEqual(at_location[0]["district"]["district_id"], 15758)

    def test_explanations(self):
        for selection in [
            {"district_id": 15758},
            self.custom,
            {
                "district_id": 15758,
                "profile": {**self.center["profile"], "income": 66000},
            },
        ]:
            expected = self.api.post("/api/estimate", json=selection).json()[
                "prediction"
            ]
            result = self.api.post("/api/explain", json=selection).json()
            self.assertEqual(len(result["contributions"]), 10)
            self.assertEqual(
                round(result["reference"] + sum(result["contributions"].values())),
                expected,
            )

    def test_curve(self):
        for selection in [self.custom, {"district_id": 15758}]:
            query = {
                "selection": selection,
                "field": "income",
                "minimum": 20000,
                "maximum": 100000,
            }
            result = self.api.post("/api/curve", json=query).json()
            self.assertIn(44450, result["values"])
            for i in [0, result["values"].index(44450), -1]:
                profile = {**self.center["profile"], "income": result["values"][i]}
                prediction = self.api.post(
                    "/api/estimate", json={**selection, "profile": profile}
                ).json()
                self.assertEqual(result["predictions"][i], prediction["prediction"])

    def test_invalid_curve(self):
        for name, low, high in [
            ("income", 20000, 15000),
            ("bedrooms", 2, 9),
            ("age", 5.5, 20),
            ("latitude", 34, 38),
            ("rooms", 1, 4),
        ]:
            query = {
                "selection": self.custom,
                "field": name,
                "minimum": low,
                "maximum": high,
            }
            self.assertEqual(self.api.post("/api/curve", json=query).status_code, 422)

    def test_custom_location(self):
        item = self.api.post("/api/estimate", json=self.custom).json()
        self.assertIsNone(item["district_id"])
        self.assertIsNone(item["observed"])
        self.assertIsNone(item["gap"])
        self.assertEqual(item["latitude"], 37.7749)
        self.assertEqual(item["city"], "San Francisco")
        self.assertGreater(item["neighbors"], 0)
        self.assertGreater(item["prediction"], 0)
        study = {
            "title": "Point libre",
            "entries": [self.custom, {"district_id": 9025}],
        }
        saved = self.api.post("/api/studies", json=study).json()
        url = f"/api/studies/{saved['id']}"
        self.assertEqual(self.api.get(url).json()["entries"][0], item)
        self.assertTrue(self.api.get(url + "/export/pdf").content.startswith(b"%PDF-"))
        csv = pd.read_csv(BytesIO(self.api.get(url + "/export/csv").content))
        self.assertTrue(csv.Ecart_initial_USD.isna().all())
        self.assertTrue(pd.isna(csv.Observation_USD.iloc[0]))
        self.assertEqual(csv.Estimation_profil_USD.iloc[0], item["prediction"])

    def test_invalid_selections(self):
        for selection in [
            {},
            {"location": self.custom["location"]},
            {**self.custom, "district_id": 1},
            {**self.custom, "prediction": 1000},
            {**self.custom, "location": {"latitude": 35, "longitude": -123}},
        ]:
            self.assertEqual(
                self.api.post("/api/estimate", json=selection).status_code, 422
            )
