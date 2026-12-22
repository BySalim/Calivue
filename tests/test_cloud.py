import unittest
from io import BytesIO

import pandas as pd
from streamlit.testing.v1 import AppTest

from backend import config, database
from backend.cloud import Session, load_market


class CloudTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        load_market()

    def setUp(self):
        self.first = Session()
        self.second = Session()
        self.addCleanup(self.first.close)
        self.addCleanup(self.second.close)

    def test_private_studies(self):
        draft = {"title": "Oak Park", "entries": [{"district_id": 9022}]}
        saved = self.first.request("POST", "/studies", json=draft)
        self.assertEqual(saved.status_code, 201)
        path = f"/studies/{saved.json()['id']}"
        self.assertEqual(self.second.request("GET", "/studies").json(), [])
        for suffix in ["", "/export/pdf", "/export/csv"]:
            self.assertEqual(self.second.request("GET", path + suffix).status_code, 404)
        edit = self.second.request("PATCH", path, json={"title": "Autre étude"})
        self.assertEqual(edit.status_code, 404)
        self.assertEqual(self.second.request("DELETE", path).status_code, 404)
        self.assertEqual(self.first.request("GET", path).json()["title"], "Oak Park")
        pdf = self.first.request("GET", path + "/export/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        self.assertIsNone(database.study_file.get())
        self.first.close()
        self.assertFalse(self.first.path.exists())

    def test_csv(self):
        example = config.ROOT / "frontend" / "public" / "districts.csv"
        files = {"file": ("districts.csv", example.read_bytes(), "text/csv")}
        response = self.first.request("POST", "/batch", files=files)
        self.assertEqual(response.status_code, 200)
        rows = pd.read_csv(BytesIO(response.content))
        self.assertEqual(len(rows), 5)
        self.assertTrue(rows.Estimation_USD_1990.notna().all())

    def test_cloud_navigation(self):
        page = AppTest.from_file(config.ROOT / "streamlit_app.py", default_timeout=60)
        page.run()
        self.assertFalse(page.exception)
        self.addCleanup(page.session_state["cloud"].close)
        page.button(key="toggle_profile").click().run()
        page.switch_page("frontend/compare.py").run()
        page.text_input[0].set_value("San Francisco").run()
        page.button(key="save_study").click().run()
        self.assertFalse(page.exception)
        page.switch_page("frontend/studies.py").run()
        self.assertEqual(page.title[0].value, "San Francisco")
        visitor = AppTest.from_file(
            config.ROOT / "streamlit_app.py", default_timeout=60
        )
        visitor.run().switch_page("frontend/studies.py").run()
        self.assertFalse(visitor.exception)
        self.addCleanup(visitor.session_state["cloud"].close)
        self.assertEqual(visitor.info[0].value, "Aucun dossier enregistré.")
