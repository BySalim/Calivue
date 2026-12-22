import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend import config
from backend.main import app

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = cls.enterClassContext(tempfile.TemporaryDirectory())
        database = Path(directory) / "test.sqlite3"
        cls.enterClassContext(patch.object(config, "DATABASE", database))
        client = cls.enterClassContext(
            TestClient(app, base_url="http://testserver/api/")
        )
        cls.enterClassContext(patch.object(sys, "path", [str(FRONTEND), *sys.path]))
        cls.enterClassContext(patch("api.request", client.request))
        cls.client = client

    def setUp(self):
        self.page = AppTest.from_file(FRONTEND / "app.py", default_timeout=15).run()
        self.assertFalse(self.page.exception)

    def test_district(self):
        district = self.client.get("/districts/15758").json()["center"]
        self.assertEqual(self.page.metric[0].value, "400 000 $")
        price = f"{district['expected']:,} $".replace(",", " ")
        self.assertEqual(self.page.metric[1].value, price)
        self.assertEqual(len(self.page.dataframe[0].value), 398)
        self.page.number_input[0].set_value(979).run()
        self.assertFalse(self.page.exception)
        self.assertEqual(len(self.page.dataframe[0].value), 1)

    def test_diagnostics(self):
        panel = self.page.segmented_control[0]
        for option in panel.options:
            self.page.segmented_control[0].set_value(option).run()
            self.assertFalse(self.page.exception)
            self.assertFalse(self.page.error)
            if option == "Fiabilité locale":
                self.assertIn("315", [metric.value for metric in self.page.metric])
            if option == "Districts similaires":
                self.assertEqual(self.page.dataframe[0].value.shape[1], 4)
            if option == "Courbe de simulation":
                self.assertEqual(
                    self.page.number_input(key="minimum-income").value, 20000
                )

    def test_district_gap(self):
        cases = {
            15758: "26 865 $ de moins",
            9022: "111 476 $ de plus",
            9025: "L’écart exact est inconnu",
        }
        for district, expected in cases.items():
            with self.subTest(district=district):
                self.page.number_input[0].set_value(district).run()
                self.assertFalse(self.page.exception)
                text = " ".join(block.value for block in self.page.markdown)
                self.assertIn(expected, text)

    def test_csv_preview(self):
        self.page.switch_page("batch.py").run()
        example = FRONTEND / "public" / "districts.csv"
        self.page.file_uploader[0].upload(
            example.name, example.read_bytes(), "text/csv"
        ).run()
        button = next(
            b for b in self.page.button if b.label == "Calculer les estimations"
        )
        button.click().run()
        self.assertFalse(self.page.exception)
        rows = self.page.dataframe[0].value
        self.assertEqual(rows.columns[0], "Valeur estimée ($)")
        self.assertEqual(len(rows), 5)

    def test_overview(self):
        self.page.switch_page("overview.py").run()
        self.assertFalse(self.page.exception)
        self.assertEqual(self.page.metric[0].value, "398")
        self.page.toggle(key="large_overview").set_value(True).run()
        for field in self.page.segmented_control[1].options:
            self.page.segmented_control[1].set_value(field).run()
            self.assertFalse(self.page.exception)
            self.assertEqual(self.page.metric[0].value, "398")
        self.page.segmented_control[0].set_value("Toute la Californie").run()
        self.assertFalse(self.page.exception)
        self.assertEqual(self.page.metric[0].value, "20 640")
        self.assertEqual(len(self.page.dataframe), 2)

    def test_large_map_keeps_district_and_profile(self):
        self.page.number_input[0].set_value(9022).run()
        self.page.toggle(key="large_district_map").set_value(True).run()
        self.assertFalse(self.page.exception)
        self.assertEqual(self.page.metric[0].value, "346 100 $")
        self.page.switch_page("estimate.py").run()
        self.page.number_input(key="free-1-income").set_value(72000).run()
        self.page.toggle(key="large_picker").set_value(True).run()
        self.assertFalse(self.page.exception)
        self.assertEqual(self.page.number_input(key="free-1-income").value, 72000)

    def test_map_labels(self):
        import pandas as pd
        from cartography import district_points, point_label

        rows = pd.DataFrame(self.client.get("/districts/15758").json()["districts"])
        capped = rows[rows.capped].iloc[0]
        simple = rows[~rows.capped].iloc[0]
        data = pd.DataFrame([simple, capped]).assign(latitude=37.77, longitude=-122.43)
        point = next(district_points(data).itertuples())
        self.assertEqual(point.gap, simple.gap)
        self.assertIn("2 districts", point_label(point))
        self.assertIn("sur 1", point_label(point))
        single = next(district_points(data[data.capped]).itertuples())
        self.assertIn("≥ 500 000 $", point_label(single))
        self.assertNotIn("500 001", point_label(single))

    def test_custom_estimate(self):
        self.page.switch_page("estimate.py").run()
        self.assertFalse(self.page.exception)
        self.page.number_input(key="free-1-income").set_value(66000)
        button = next(b for b in self.page.button if b.label == "Calculer l’estimation")
        button.click().run()
        self.assertFalse(self.page.exception)
        result = self.page.session_state["free_result"]
        self.assertEqual(result["profile"]["income"], 66000)
        self.assertIsNone(result["district_id"])
        self.assertTrue(self.page.metric)
        button = next(
            b for b in self.page.button if b.label == "Enregistrer l’estimation"
        )
        button.click().run()
        button = next(b for b in self.page.button if b.label == "Enregistrer")
        button.click().run()
        self.assertFalse(self.page.exception)
        study = self.client.get(
            f"/studies/{self.page.session_state['study_id']}"
        ).json()
        self.assertEqual(study["entries"], [result])

    def test_comparison_link(self):
        self.page.switch_page("compare.py")
        self.page.query_params["districts"] = "9022,11745,1556,12935"
        self.page.run()
        self.assertFalse(self.page.exception)
        self.assertEqual(self.page.dataframe[0].value.shape[1], 4)

    def test_filters(self):
        for field in self.page.number_input:
            if field.label == "Revenu médian ($) minimum":
                field.set_value(40000)
            if field.label == "Âge médian (ans) maximum":
                field.set_value(20)
        self.page.checkbox[0].check()
        button = next(
            b for b in self.page.button if b.label == "Appliquer les critères"
        )
        button.click().run()
        self.assertFalse(self.page.exception)
        rows = self.page.dataframe[0].value
        self.assertTrue((rows["Revenu ($)"] >= 40000).all())
        districts = app.state.market.districts
        count = ((districts.income >= 40000) & (districts.age <= 20)).sum()
        self.assertEqual(len(rows), count)

    def test_comparison(self):
        self.page.button(key="toggle_profile").click().run()
        self.page.switch_page("compare.py").run()
        self.assertFalse(self.page.exception)
        self.assertEqual(self.page.dataframe[0].value.shape[1], 1)
        self.page.text_input[0].set_value("Secteur de San Francisco").run()
        self.page.text_area[0].set_value("Étude du centre").run()
        self.page.button(key="save_study").click().run()
        self.assertFalse(self.page.exception)
        studies = self.client.get("/studies").json()
        self.assertEqual(studies[0]["notes"], "Étude du centre")
        self.assertEqual(studies[0]["size"], 1)
