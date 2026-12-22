import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DATABASE = Path(os.getenv("CALIVUE_DB", DATA / "calivue.sqlite3"))
MODELS = ROOT / "models"
