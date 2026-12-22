import api
import pandas as pd
import streamlit as st
from display import number
from simulation import LABELS

FIELDS = {"observed": "Valeur recensée ($)", "expected": "Valeur estimée ($)", **LABELS}


def filtered_rows(rows, label, bounds):
    if label == "Sous l’estimation":
        rows = rows[(rows.gap < 0) & ~rows.capped]
    elif label == "Au-dessus de l’estimation":
        rows = rows[(rows.gap > 0) & ~rows.capped]
    elif label == "Plafonnée":
        rows = rows[rows.capped]
    for field, (minimum, maximum) in bounds.items():
        if field == "observed":
            rows = rows[~rows.capped]
        if minimum is not None:
            rows = rows[rows[field] >= minimum]
        if maximum is not None:
            rows = rows[rows[field] <= maximum]
    return rows


def active_filters(bounds):
    descriptions = []
    for field, (minimum, maximum) in bounds.items():
        if minimum is None:
            interval = f"≤ {number(maximum)}"
        elif maximum is None:
            interval = f"≥ {number(minimum)}"
        else:
            interval = f"de {number(minimum)} à {number(maximum)}"
        descriptions.append(f"{FIELDS[field]} {interval}")
    return descriptions


def reset_filters():
    state = st.session_state
    state.bounds = {}
    state.statewide = False
    state.filter_version += 1


def criteria():
    state = st.session_state
    state.setdefault("bounds", {})
    state.setdefault("statewide", False)
    state.setdefault("filter_version", 0)
    with st.expander("Recherche multicritère", icon=":material/tune:"):
        st.caption(
            "Un filtre sur la valeur recensée exclut les districts dont la valeur est plafonnée."
        )
        with st.form(f"filters-{state.filter_version}"):
            statewide = st.checkbox(
                "Rechercher dans toute la Californie", value=state.statewide
            )
            columns = st.columns(2)
            bounds = {}
            for i, (field, label) in enumerate(FIELDS.items()):
                with columns[i % 2]:
                    st.write(label)
                    left, right = st.columns(2, wrap=False)
                    minimum, maximum = state.bounds.get(field, (None, None))
                    zero = 0.0 if field in ("rooms", "bedrooms", "occupancy") else 0
                    low = left.number_input(
                        f"{label} minimum",
                        min_value=zero,
                        value=minimum,
                        label_visibility="collapsed",
                        placeholder="Minimum",
                    )
                    high = right.number_input(
                        f"{label} maximum",
                        min_value=zero,
                        value=maximum,
                        label_visibility="collapsed",
                        placeholder="Maximum",
                    )
                    if low is not None or high is not None:
                        bounds[field] = (low, high)
            if st.form_submit_button("Appliquer les critères", type="primary"):
                for field, (low, high) in bounds.items():
                    if low is not None and high is not None and low > high:
                        st.error(
                            f"Pour le critère « {FIELDS[field]} », le minimum dépasse le maximum."
                        )
                        st.stop()
                state.bounds = bounds
                state.statewide = statewide
                state.filter_version += 1
    if state.statewide or state.bounds:
        with st.container(horizontal=True, vertical_alignment="center"):
            scope = (
                "Toute la Californie"
                if state.statewide
                else f"Rayon de {state.radius} km"
            )
            st.text(", ".join([scope, *active_filters(state.bounds)]))
            st.button(
                "Effacer les critères", on_click=reset_filters, icon=":material/close:"
            )


def search_results(area, label):
    rows = (
        api.california()
        if st.session_state.statewide
        else pd.DataFrame(area["districts"])
    )
    return filtered_rows(rows, label, st.session_state.bounds)
