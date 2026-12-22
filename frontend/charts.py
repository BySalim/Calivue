import altair as alt
import streamlit as st

GREEN = "#00745f"
ORANGE = "#bf501b"
INK = "#183336"
FRENCH = alt.NumberLocale(decimal=",", thousands=" ", grouping=[3], currency=["", " $"])
HORIZONTAL_TICKS = alt.ExprRef(expr="width < 350 ? 3 : width < 700 ? 6 : 10")


def draw(chart, height):
    chart = (
        chart.properties(height=height)
        .configure(locale=alt.Locale(number=FRENCH))
        .configure_view(stroke=None)
        .configure_axis(
            labelFontSize=14,
            labelColor="#374f53",
            labelPadding=8,
            labelOverlap="greedy",
            labelSeparation=10,
            titleFontSize=15,
            titleColor=INK,
            titlePadding=14,
            gridColor="#dce7e4",
            domain=False,
            ticks=False,
        )
    )
    st.altair_chart(chart, width="stretch", theme=None)


def scatter(values, expanded):
    dense = len(values) > 1000
    data = values[["id", "city", "income", "observed", "capped"]]
    chart = (
        alt.Chart(data)
        .mark_circle(
            size=16 if dense else 65, opacity=0.22 if dense else 0.64, clip=True
        )
        .encode(
            x=alt.X(
                "income:Q",
                title="Revenu médian ($)",
                axis=alt.Axis(format=",.0f", tickCount=HORIZONTAL_TICKS),
            ),
            y=alt.Y(
                "observed:Q",
                title="Valeur recensée ($)",
                axis=alt.Axis(format=",.0f", tickCount=6),
                scale=alt.Scale(padding=12),
            ),
            color=alt.condition(alt.datum.capped, alt.value(ORANGE), alt.value(GREEN)),
            tooltip=[
                alt.Tooltip("id:O", title="District"),
                alt.Tooltip("city:N", title="Ville proche"),
                alt.Tooltip("income:Q", title="Revenu", format="$,.0f"),
                alt.Tooltip("price:N", title="Valeur recensée"),
            ],
        )
        .transform_calculate(
            price="datum.capped ? '≥ 500 000 $' : format(datum.observed, '$,.0f')"
        )
        .interactive()
    )
    draw(chart, 515 if expanded else 410)


def histogram(values, field, title, color):
    bins = (
        alt.Chart(values[[field]])
        .transform_bin(
            ["start", "end"], field=field, bin=alt.Bin(maxbins=15, minstep=1)
        )
        .transform_aggregate(count="count()", groupby=["start", "end"])
        .transform_calculate(middle="(datum.start + datum.end) / 2")
        .encode(
            y=alt.Y(
                "count:Q",
                title="Districts",
                axis=alt.Axis(tickMinStep=1, format=",.0f"),
                scale=alt.Scale(domainMin=0),
            ),
            tooltip=[
                alt.Tooltip("start:Q", title="De", format=",.0f"),
                alt.Tooltip("end:Q", title="À", format=",.0f"),
                alt.Tooltip("count:Q", title="Districts", format=",.0f"),
            ],
        )
    )
    bars = bins.mark_rect(
        color=color,
        cornerRadiusTopLeft=4,
        cornerRadiusTopRight=4,
        stroke="white",
        strokeWidth=1,
    ).encode(
        x=alt.X(
            "start:Q",
            title=title,
            axis=alt.Axis(
                format=",.0f", tickCount=HORIZONTAL_TICKS, grid=False, tickMinStep=1
            ),
            scale=alt.Scale(zero=False),
        ),
        x2="end:Q",
        y2=alt.datum(0),
    )
    counts = bins.mark_text(dy=-12, fontSize=14, fontWeight="bold", color=INK).encode(
        x=alt.X("middle:Q", title=title, scale=alt.Scale(zero=False)),
        text=alt.Text("count:Q", format=",.0f"),
        opacity=alt.condition("width > 540", alt.value(1), alt.value(0)),
    )
    draw(bars + counts, 320)


def contributions(data):
    base = alt.Chart(data).encode(
        y=alt.Y(
            "Variable:N",
            sort=alt.SortField(field="Contribution", order="descending"),
            axis=None,
        ),
        color=alt.condition(
            alt.datum.Contribution >= 0, alt.value(GREEN), alt.value(ORANGE)
        ),
        tooltip=["Variable", "Montant"],
    )
    bars = base.mark_bar(size=13, cornerRadiusEnd=3, yOffset=10).encode(
        x=alt.X("Contribution:Q", axis=None, title=None)
    )
    labels = base.mark_text(align="left", dy=-9, fontSize=14).encode(
        x=alt.value(0), text="Variable", color=alt.value(INK)
    )
    amounts = base.mark_text(
        align="right", dy=-9, fontSize=15, fontWeight="bold"
    ).encode(x=alt.value("width"), text="Montant")
    zero = base.mark_tick(orient="vertical", size=19, yOffset=10).encode(
        x=alt.XDatum(0, type="quantitative", axis=None, title=None),
        color=alt.value(INK),
    )
    draw(bars + zero + labels + amounts, 46 * len(data))


def simulation_curve(data, title, current):
    base = alt.Chart(data).encode(
        x=alt.X(
            "values:Q",
            title=title,
            scale=alt.Scale(zero=False, padding=9, nice=False),
            axis=alt.Axis(format=",.3~f", tickCount=HORIZONTAL_TICKS),
        ),
        y=alt.Y(
            "predictions:Q",
            title="Estimation ($)",
            scale=alt.Scale(zero=False, padding=20),
            axis=alt.Axis(format=",.0f", tickCount=6, tickMinStep=1),
        ),
    )
    line = base.mark_line(color=GREEN, strokeWidth=3)
    profile = base.transform_filter(alt.datum.values == current)
    guide = profile.mark_rule(color=ORANGE, strokeDash=[5, 4], strokeWidth=2).encode(
        y=alt.value(0), y2=alt.value("height")
    )
    points = base.mark_circle(color=GREEN, opacity=1, size=48).encode(
        tooltip=[
            alt.Tooltip("values:Q", title=title, format=",.3~f"),
            alt.Tooltip("predictions:Q", title="Estimation", format="$,.0f"),
        ]
    )
    selected = profile.mark_circle(
        color=ORANGE, size=220, opacity=1, stroke="white", strokeWidth=2
    )
    hover = alt.selection_point(
        nearest=True,
        on="pointerover",
        fields=["values"],
        empty=False,
        clear="pointerout",
    )
    targets = points.mark_point(opacity=0).add_params(hover)
    focus = points.mark_circle(size=135, color=INK).transform_filter(hover)
    draw(guide + line + points + selected + focus + targets, 380)
