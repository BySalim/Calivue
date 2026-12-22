import tempfile
import unittest
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from backend import config, database
from backend.main import app
from backend.model import features


class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.addClassCleanup(setattr, config, "DATABASE", config.DATABASE)
        config.DATABASE = Path(directory) / "calivue.sqlite3"
        cls.api = cls.enterClassContext(TestClient(app))
        cls.districts = app.state.market.districts

    def test_local_database(self):
        self.assertEqual(self.api.get("/api/health").json()["districts"], 20640)
        self.assertTrue(config.DATABASE.exists())
        self.assertEqual(len(self.districts), 20640)

    def test_distinct_locations(self):
        groups = self.districts.groupby(["latitude", "longitude"]).fold
        self.assertEqual(len(groups), 12590)
        self.assertEqual(groups.nunique().max(), 1)
        self.assertEqual(self.districts.fold.nunique(), 5)
        self.assertTrue((self.districts.expected > 0).all())

    def test_inputs(self):
        data = features(self.districts)
        self.assertEqual(data.shape, (20640, 10))
        self.assertNotIn("observed", data)
        self.assertNotIn("expected", data)
        self.assertAlmostEqual(data.loc[15758, "income"], 4.445)
        row = data.loc[1]
        self.assertAlmostEqual(row.bedroom_share, row.bedrooms / row.rooms)

    def test_geography(self):
        location = self.api.get("/api/nearest?latitude=37.77&longitude=-122.43").json()
        self.assertEqual(location["distance"], 0)
        zone = self.api.get("/api/districts/15758?radius=5").json()
        center = zone["center"]
        self.assertEqual(center["city"], "San Francisco")
        self.assertEqual(center["neighbors"], 397)
        self.assertEqual(center["average"], 361479)
        self.assertEqual(center["observed"], 400000)
        self.assertEqual(center["gap"], center["observed"] - center["expected"])
        self.assertEqual(len(zone["districts"]), 398)
        self.assertIsNone(
            self.api.get("/api/districts/979").json()["center"]["average"]
        )

    def test_validation(self):
        self.assertEqual(self.api.get("/api/districts/0").status_code, 404)
        self.assertEqual(self.api.get("/api/districts/1?radius=55").status_code, 422)
        self.assertEqual(
            self.api.get("/api/nearest?latitude=95&longitude=30").status_code, 422
        )
        profile = self.api.get("/api/districts/1").json()["center"]["profile"]
        for changes in [
            {"age": 53},
            {"income": 0},
            {"rooms": 2, "bedrooms": 3},
            {"observed": 25},
        ]:
            payload = {"district_id": 1, "profile": {**profile, **changes}}
            self.assertEqual(
                self.api.post("/api/estimate", json=payload).status_code, 422
            )

    def test_simulation(self):
        original = self.api.get("/api/districts/15758").json()["center"]
        payload = {"district_id": 15758, "profile": original["profile"]}
        same = self.api.post("/api/estimate", json=payload).json()
        self.assertEqual(same, original)
        payload["profile"]["income"] = 80000
        result = self.api.post("/api/estimate", json=payload).json()
        self.assertTrue(result["simulated"])
        self.assertNotEqual(result["prediction"], result["expected"])
        self.assertEqual(result["expected"], original["expected"])
        self.assertEqual(result["observed"], original["observed"])
        self.assertEqual(result["average"], original["average"])

    def test_study_lifecycle(self):
        draft = {
            "title": "Baie",
            "notes": "A & B",
            "entries": [{"district_id": 1}, {"district_id": 979}],
        }
        created = self.api.post("/api/studies", json=draft)
        self.assertEqual(created.status_code, 201)
        url = "/api/studies/" + str(created.json()["id"])
        study = self.api.get(url).json()
        self.assertEqual(len(study["entries"]), 2)
        database.initialize()
        self.assertEqual(self.api.get(url).json(), study)
        self.assertTrue(self.api.get(url + "/export/pdf").content.startswith(b"%PDF-"))
        records = pd.read_csv(BytesIO(self.api.get(url + "/export/csv").content))
        self.assertEqual(records.District.tolist(), [1, 979])
        self.assertEqual(
            records.income.iloc[0], study["entries"][0]["profile"]["income"]
        )
        change = {"title": "Étude régionale", "notes": "Contrôle de la médiane"}
        edited = self.api.patch(url, json=change).json()
        self.assertEqual(edited["entries"], study["entries"])
        self.assertEqual(
            self.api.get("/api/studies").json()[0]["title"], change["title"]
        )
        self.assertEqual(self.api.delete(url).status_code, 204)
        self.assertEqual(self.api.get(url).status_code, 404)

    def test_cannot_submit_fake_prices(self):
        for entries in [
            [],
            [{"district_id": 1}] * 5,
            [{"district_id": 1, "prediction": 12}],
        ]:
            response = self.api.post(
                "/api/studies", json={"title": "Sélection", "entries": entries}
            )
            self.assertEqual(response.status_code, 422)

    def test_example_csv(self):
        example = config.ROOT / "frontend" / "public" / "districts.csv"
        response = self.api.post("/api/batch", files={"file": example.read_bytes()})
        self.assertEqual(response.status_code, 200)
        rows = pd.read_csv(BytesIO(response.content))
        self.assertEqual(len(rows), 5)
        self.assertTrue(rows.Estimation_USD_1990.notna().all())
        pd.testing.assert_frame_equal(
            rows.drop(columns="Estimation_USD_1990"), pd.read_csv(example)
        )

    def test_batch_matches_all_districts(self):
        data = (config.DATA / "california.csv").read_bytes()
        response = self.api.post("/api/batch", files={"file": data})
        self.assertEqual(response.status_code, 200, response.content[:100])
        rows = pd.read_csv(BytesIO(response.content))
        self.assertEqual(
            rows.Estimation_USD_1990.tolist(), self.districts.expected.tolist()
        )
        self.assertEqual(rows.Ecart_USD_1990.tolist(), self.districts.gap.tolist())

    def test_invalid_batch(self):
        for content in [b"", b"District\n6", b"bad" * 2000000]:
            response = self.api.post("/api/batch", files={"file": content})
            self.assertEqual(response.status_code, 422)
