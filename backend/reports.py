from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK = "#142f31"
GREEN = "#086b58"
MUTED = "#536866"


def number(value):
    return f"{value:,.3f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def money(value):
    return number(value) + " $" if value is not None else "Aucun voisin"


def comparison_csv(entries):
    records = []
    for item in entries:
        reliability = item.get("reliability", {})
        records.append(
            {
                "District": item["district_id"],
                "Profil_libre": item["district_id"] is None,
                "Ville_proche": item["city"],
                "Latitude": item["latitude"],
                "Longitude": item["longitude"],
                "Rayon_km": item["radius"],
                "Voisins": item["neighbors"],
                "Moyenne_voisins_USD": item["average"],
                "Observation_USD": item["observed"],
                "Plafond_atteint": item["capped"],
                "Estimation_initiale_USD": item["expected"],
                "Ecart_initial_USD": None if item["capped"] else item["gap"],
                "Simulation": item["simulated"],
                "Estimation_profil_USD": item["prediction"],
                "Variation_USD": item["prediction"] - item["expected"]
                if item["expected"] is not None
                else None,
                "Voisins_non_plafonnes": reliability.get("count"),
                "Erreur_absolue_mediane_USD": reliability.get("median_error"),
                "Ecarts_superieurs_a_20_pct": reliability.get("above_20_percent"),
                **item["profile"],
            }
        )
    return pd.DataFrame(records).to_csv(index=False)


def paragraph(text, size=10, color=INK, bold=False):
    style = ParagraphStyle(
        "text",
        fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size,
        leading=size * 1.35,
        textColor=colors.HexColor(color),
    )
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def comparison_table(entries):
    columns = [
        [
            "District",
            "Valeur recensée",
            "Estimation initiale",
            "Écart initial",
            "Moyenne locale",
            "Rayon",
            "Revenu médian",
            "Âge médian",
            "Population",
            "Pièces / ménage",
            "Chambres / ménage",
            "Personnes / ménage",
            "Estimation du profil",
            "Variation simulée",
            "Voisins non plafonnés",
            "Erreur médiane locale",
        ]
    ]
    for item in entries:
        profile = item["profile"]
        custom = item["district_id"] is None
        title = "Profil libre" if custom else f"N° {item['district_id']}"
        reliability = item.get("reliability", {})
        if item["simulated"]:
            title += " (S)"
        columns.append(
            [
                title,
                "-"
                if custom
                else ("500 000 $ *" if item["capped"] else money(item["observed"])),
                "-" if custom else money(item["expected"]),
                "-" if custom or item["capped"] else money(item["gap"]),
                money(item["average"]),
                f"{item['radius']} km",
                money(profile["income"]),
                "1 an" if profile["age"] == 1 else number(profile["age"]) + " ans",
                number(profile["population"]),
                number(profile["rooms"]),
                number(profile["bedrooms"]),
                number(profile["occupancy"]),
                money(item["prediction"]),
                money(item["prediction"] - item["expected"])
                if item["simulated"]
                else "-",
                str(reliability.get("count", "-")),
                money(reliability["median_error"])
                if reliability.get("median_error") is not None
                else "-",
            ]
        )
    widths = [118] + [390 / len(entries)] * len(entries)
    table = Table(list(zip(*columns)), colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f0f5f3")],
                ),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(GREEN)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 12), (-1, 12), "Helvetica-Bold"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def report_pdf(title, notes, entries):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        title=title,
        author="Calivue",
        leftMargin=42,
        rightMargin=42,
        topMargin=38,
        bottomMargin=42,
    )
    blocks = [
        paragraph(
            "CALIVUE    /    CALIFORNIE    /    DOLLARS DE 1990", 10, GREEN, True
        ),
        Spacer(1, 14),
        paragraph(title, 21, INK, True),
        Spacer(1, 12),
    ]
    for index, item in enumerate(entries, 1):
        location = f"{item['latitude']:.4f}° N, {abs(item['longitude']):.4f}° O"
        origin = (
            f"District {item['district_id']}" if item["district_id"] else "Profil libre"
        )
        label = f"{index}. {origin} · {item['city']} ({location})"
        blocks.append(paragraph(label + f" · {item['neighbors']} voisins", 10, MUTED))
    blocks.extend([Spacer(1, 16), comparison_table(entries), Spacer(1, 14)])
    if any(item["simulated"] for item in entries):
        blocks.append(
            paragraph(
                "(S) Profil simulé. La variation est mesurée par rapport à l’estimation initiale.",
                9,
            )
        )
    if any(item["capped"] for item in entries):
        blocks.append(
            paragraph(
                "* La valeur recensée atteint le plafond. L’écart exact est inconnu.",
                9,
            )
        )
    if notes:
        blocks.extend(
            [
                Spacer(1, 14),
                paragraph("Notes de l’étude", 13, GREEN, True),
                Spacer(1, 5),
                paragraph(notes),
            ]
        )
    blocks.extend(
        [
            Spacer(1, 16),
            paragraph(
                "L’écart initial est la médiane recensée moins l’estimation du profil d’origine. "
                "La moyenne locale exclut le district étudié. L’erreur locale est la médiane des écarts absolus "
                "des voisins non plafonnés. Un profil libre n’a pas de valeur recensée. Les simulations ne prouvent pas de causalité.",
                9,
                MUTED,
            ),
            Spacer(1, 6),
            paragraph(
                "California Housing, recensement américain de 1990. Les valeurs sont plafonnées autour "
                "de 500 000 $. Ces montants ne décrivent pas le prix actuel d’un logement.",
                9,
                MUTED,
            ),
        ]
    )
    document.build(blocks)
    return output.getvalue()
