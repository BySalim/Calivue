import os

import pandas as pd
import requests
import streamlit as st

URL = os.getenv("API_URL", "http://127.0.0.1:8001/api").rstrip("/")


class ApiError(Exception):
    pass


def request(method, path, **options):
    return send(st.session_state.get("cloud"), method, path, **options)


def send(session, method, path, **options):
    try:
        if session is not None:
            response = session.request(method, path, **options)
        else:
            response = requests.request(method, URL + path, timeout=(5, 60), **options)
    except requests.RequestException as error:
        raise ApiError(
            "Impossible de joindre le serveur. Réessayez dans un instant."
        ) from error
    if response.status_code >= 400:
        if response.status_code >= 500:
            raise ApiError(
                "Le serveur n’a pas pu traiter la demande. Réessayez dans un instant."
            )
        detail = response.json().get("detail")
        if isinstance(detail, str):
            raise ApiError(detail)
        raise ApiError("Vérifiez les valeurs saisies.")
    return response


@st.cache_data(ttl=3600, show_spinner=False)
def cities():
    rows = request("GET", "/cities").json()
    return {name: (lat, lon) for name, lat, lon in rows}


def nearest(lat, lon):
    return request("GET", "/nearest", params={"latitude": lat, "longitude": lon}).json()


@st.cache_data(max_entries=24, ttl=300, show_spinner=False)
def area(number, radius):
    return request("GET", f"/districts/{number}", params={"radius": radius}).json()


def estimate(number, radius, profile=None):
    data = {"district_id": number, "radius": radius, "profile": profile}
    return request("POST", "/estimate", json=data).json()


@st.cache_data(ttl=900, show_spinner="Chargement des districts…")
def california():
    return pd.DataFrame(request("GET", "/districts").json())


def selection(item):
    if item["district_id"] is None:
        return {
            "location": {"latitude": item["latitude"], "longitude": item["longitude"]},
            "radius": item["radius"],
            "profile": item["profile"],
        }
    return {
        "district_id": item["district_id"],
        "radius": item["radius"],
        "profile": item["profile"] if item["simulated"] else None,
    }


@st.cache_data(max_entries=64, ttl=300, show_spinner=False)
def analysis(path, payload):
    return request("POST", path, json=payload).json()


def study_data(entries, title, notes):
    selections = [selection(item) for item in entries]
    return {"title": title.strip(), "notes": notes.strip(), "entries": selections}


def export(session, study, extension):
    if "id" in study:
        return send(
            session, "GET", f"/studies/{study['id']}/export/{extension}"
        ).content
    return send(session, "POST", f"/studies/export/{extension}", json=study).content
