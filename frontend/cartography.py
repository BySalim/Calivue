import base64
from math import cos, isnan, radians

import api
import folium
import streamlit as st
from display import PUBLIC, money, signed
from streamlit_folium import st_folium

BLUE = "#255eb2"
ORANGE = "#cf5918"
GRAY = "#62646c"
GREEN = "#00634f"
PRICE_COLORS = ["#23497c", "#307ca4", "#46b9af", "#f7be55", "#bf4c2e"]


@st.cache_data(show_spinner=False)
def asset(filename, mime):
    content = (PUBLIC / "leaflet" / filename).read_bytes()
    return f"data:{mime};base64," + base64.b64encode(content).decode()


@st.cache_data(show_spinner=False)
def geography():
    return api.request("GET", "/geography").json()


def basemap(view):
    view.default_js = [("leaflet", asset("leaflet.js", "text/javascript"))]
    view.default_css = [("leaflet", asset("leaflet.css", "text/css"))]
    styles = (PUBLIC / "map.css").read_text(encoding="utf-8")
    view.get_root().header.add_child(folium.Element(f"<style>{styles}</style>"))
    layers = geography()
    colors = {
        "others": "#eeeae1",
        "land": "#d6e8d5",
        "urban": "#f5f3ed",
        "lakes": "#b1d6e5",
    }
    for key, color in colors.items():
        style = {"fillColor": color, "fillOpacity": 1, "stroke": False}
        folium.GeoJson(
            layers[key], style_function=lambda _, s=style: s, interactive=False
        ).add_to(view)
    for key, color, weight in [
        ("rivers", "#a6cddd", 2),
        ("roads", "white", 2),
        ("highways", "#efc988", 2),
    ]:
        style = {"color": color, "weight": weight, "fill": False}
        folium.GeoJson(
            layers[key], style_function=lambda _, s=style: s, interactive=False
        ).add_to(view)


def district_points(rows):
    values = rows.assign(measured=rows.gap.mask(rows.capped))
    return values.groupby(["latitude", "longitude"], as_index=False).agg(
        gap=("measured", "mean"),
        count=("id", "size"),
        first=("id", "first"),
        capped=("capped", "sum"),
        observed=("observed", "first"),
        expected=("expected", "first"),
    )


def base_map(lat, lon, zoom, radius=0, show_center_labels=False):
    view = folium.Map(
        location=[lat, lon],
        tiles=None,
        zoom_start=zoom,
        zoom_snap=0.25,
        min_zoom=5,
        max_zoom=14,
        prefer_canvas=True,
        scroll_wheel_zoom=False,
        control_scale=True,
        min_lat=31,
        max_lat=43,
        min_lon=-126,
        max_lon=-113,
        max_bounds=True,
    )
    basemap(view)
    dy = radius / 111.2
    dx = dy / cos(radians(lat))
    if radius:
        view.fit_bounds([[lat - dy, lon - dx], [lat + dy, lon + dx]], padding=(22, 22))
    if show_center_labels:
        dx = dy = 0
    pixel = 360 / (256 * 2**zoom)
    labels = []
    for city, (y, x) in api.cities().items():
        if (
            radius
            and abs(y - lat) <= dy + pixel * 12
            and abs(x - lon) <= dx + pixel * 50
        ):
            continue
        if abs(y - lat) > pixel * 190 or abs(x - lon) > pixel * 360:
            continue
        if any(abs(x - a) < pixel * 118 and abs(y - b) < pixel * 34 for a, b in labels):
            continue
        labels.append((x, y))
        label = folium.Tooltip(
            city,
            permanent=True,
            sticky=False,
            direction="center",
            class_name="city",
            offset=(0, 0),
        )
        folium.CircleMarker(
            [y, x], radius=0, stroke=False, fill=False, interactive=False, tooltip=label
        ).add_to(view)

    return view


def selected_point(view, lat, lon):
    folium.CircleMarker(
        [lat, lon],
        radius=11,
        color="white",
        weight=3,
        fill=True,
        fill_color=GREEN,
        interactive=False,
        fill_opacity=1,
    ).add_to(view)


def picker(lat, lon, radius, expanded):
    view = local_map(lat, lon, radius, show_center_labels=True)
    selected_point(view, lat, lon)
    result = st_folium(
        view,
        key=f"picker-{lat}-{lon}-{radius}-{expanded}",
        returned_objects=["last_clicked"],
        height=555 if expanded else 360,
        use_container_width=True,
    )
    return result.get("last_clicked")


def point_label(point):
    if point.count == 1:
        observed = "≥ 500 000 $" if point.capped else money(point.observed)
        return f"District n° {point.first}<br>Valeur recensée <b>{observed}</b><br>Valeur estimée <b>{money(point.expected)}</b>"
    if isnan(point.gap):
        return f"{point.count} districts<br>Toutes les valeurs sont plafonnées"
    count = point.count - point.capped
    sample = "1 valeur" if count == 1 else f"{count} valeurs"
    return f"{point.count} districts<br>Écart moyen sur {sample} <b>{signed(round(point.gap))} $</b>"


def plot_districts(view, rows, size):
    points = []
    for point in district_points(rows).itertuples():
        color = GRAY
        if not isnan(point.gap):
            color = ORANGE if point.gap > 0 else BLUE
        points.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [point.longitude, point.latitude],
                },
                "properties": {"label": point_label(point), "color": color},
            }
        )
    folium.GeoJson(
        {"type": "FeatureCollection", "features": points},
        marker=folium.CircleMarker(
            radius=size,
            color="white",
            weight=1.5 if size > 3 else 0,
            fill=True,
            fill_opacity=0.93,
        ),
        style_function=lambda feature: {"fillColor": feature["properties"]["color"]},
        tooltip=folium.GeoJsonTooltip(fields=["label"], labels=False),
    ).add_to(view)


def local_map(lat, lon, radius, show_center_labels=False):
    zoom_levels = {1: 13, 3: 12, 5: 11, 10: 10, 25: 9, 50: 8}
    zoom = next(level for km, level in zoom_levels.items() if radius <= km)
    view = base_map(lat, lon, zoom, radius, show_center_labels)
    folium.Circle(
        [lat, lon],
        radius=radius * 1000,
        color=GREEN,
        interactive=False,
        dash_array="5 4",
        fill=True,
        fill_opacity=0.05,
        weight=2,
    ).add_to(view)
    return view


def study_map(center, statewide):
    if statewide:
        view = base_map(37.2, -119.5, 5)
        view.fit_bounds([[32.5, -124.5], [42.1, -114.1]], padding=(14, 14))
        return view
    return local_map(center["latitude"], center["longitude"], center["radius"])


def show_map(center, rows, statewide, expanded):
    view = study_map(center, statewide)
    if not rows.empty:
        size = 3 if center["radius"] > 10 else 7
        if statewide:
            size = 2 if len(rows) > 1000 else 5
        plot_districts(view, rows, size)
    selected_point(view, center["latitude"], center["longitude"])
    result = st_folium(
        view,
        key=f"map-{center['district_id']}-{center['radius']}-{statewide}-{expanded}",
        returned_objects=["last_clicked"],
        height=555 if expanded else 410,
        use_container_width=True,
    )
    labels = {
        GREEN: "Sélection",
        BLUE: "Sous l’estimation",
        ORANGE: "Au-dessus de l’estimation",
        GRAY: "Plafonnée",
    }
    legend = "".join(
        f'<span><i style="background:{color}"></i>{label}</span>'
        for color, label in labels.items()
    )
    st.html(f'<div class="map-legend">{legend}</div>')
    return result.get("last_clicked")


def heatmap(center, rows, statewide, expanded):
    view = study_map(center, statewide)
    step = 0.1 if statewide else max(0.01, center["radius"] / 1000)
    cells = rows.assign(
        y=(rows.latitude / step).round(), x=(rows.longitude / step).round()
    )
    groups = cells.groupby(["x", "y"], as_index=False).agg(
        price=("observed", "mean"), count=("id", "size")
    )
    squares = []
    for cell in groups.itertuples():
        x, y = cell.x * step, cell.y * step
        half = step / 2
        ring = [
            [x - half, y - half],
            [x + half, y - half],
            [x + half, y + half],
            [x - half, y + half],
            [x - half, y - half],
        ]
        color = PRICE_COLORS[min(4, int(cell.price // 100000))]
        squares.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [ring]},
                "properties": {
                    "color": color,
                    "price": money(round(cell.price)),
                    "count": cell.count,
                },
            }
        )
    folium.GeoJson(
        {"type": "FeatureCollection", "features": squares},
        style_function=lambda feature: {
            "fillColor": feature["properties"]["color"],
            "fillOpacity": 0.94,
            "color": "white",
            "weight": 0 if statewide else 1,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["price", "count"], aliases=["Moyenne", "Districts"]
        ),
    ).add_to(view)
    st_folium(
        view,
        key=f"prices-{expanded}",
        returned_objects=[],
        height=515 if expanded else 410,
        use_container_width=True,
    )
    swatches = "".join(f'<i style="background:{color}"></i>' for color in PRICE_COLORS)
    limits = "".join(
        f"<span>{money(limit)}</span>" for limit in (100000, 200000, 300000, 400000)
    )
    st.html(
        f'<div class="price-scale">{swatches}</div><div class="price-limits">{limits}</div>'
    )
