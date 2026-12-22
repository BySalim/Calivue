import sys
from pathlib import Path

import streamlit as st

from backend.cloud import Session, load_market

FRONTEND = str(Path(__file__).resolve().parent / "frontend")
if FRONTEND not in sys.path:
    sys.path.insert(0, FRONTEND)


@st.cache_resource(show_spinner="Préparation des estimations de Californie…")
def market():
    return load_market()


def main():
    from frontend.app import main as show_app

    market()
    if "cloud" not in st.session_state:
        st.session_state.cloud = Session()
    show_app()


if __name__ == "__main__":
    main()
