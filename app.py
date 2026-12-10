"""Streamlit UI: AQI calculator, advisory, forecast and city ranking.

Run:  streamlit run app.py
City data shown here is the bundled synthetic dataset, not live monitoring.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st  # noqa: E402

from air_quality_advisory.advisory import GROUPS, get_advisory  # noqa: E402
from air_quality_advisory.aqi import compute_aqi  # noqa: E402
from air_quality_advisory.data import (  # noqa: E402
    CITY_PROFILES,
    city_rows,
    city_series,
    compare_cities,
    generate_dataset,
)
from air_quality_advisory.forecast import (  # noqa: E402
    Weather,
    forecast_next_day,
    summarize_series,
)

st.set_page_config(page_title="Air Quality Advisory - Pakistan", page_icon="🌫️")
st.title("🌫️ AI Air Quality Health Advisory — Pakistan")
st.caption(
    "Offline EPA-style AQI + health advice in English and Roman Urdu. "
    "City data below is synthetic demo data, not official monitoring, "
    "and this is general guidance, not medical advice."
)


@st.cache_data
def load_dataset() -> list[dict]:
    return generate_dataset()


rows = load_dataset()

tab_calc, tab_city, tab_forecast = st.tabs(
    ["AQI calculator", "City dashboard (synthetic)", "Tomorrow's forecast"]
)

with tab_calc:
    st.subheader("Enter pollutant concentrations")
    col1, col2, col3 = st.columns(3)
    pm25 = col1.number_input("PM2.5 (ug/m3, 24h)", 0.0, 600.0, 148.0)
    pm10 = col2.number_input("PM10 (ug/m3, 24h)", 0.0, 700.0, 230.0)
    no2 = col3.number_input("NO2 (ppb, 1h)", 0.0, 2100.0, 65.0)
    so2 = col1.number_input("SO2 (ppb, 1h)", 0.0, 1100.0, 22.0)
    co = col2.number_input("CO (ppm, 8h)", 0.0, 55.0, 2.4)
    o3 = col3.number_input("O3 (ppm, 8h)", 0.0, 0.65, 0.045, format="%.3f")
    group = st.selectbox("I am asking for:", list(GROUPS), format_func=GROUPS.get)

    result = compute_aqi(
        {"pm25": pm25, "pm10": pm10, "no2": no2, "so2": so2, "co": co, "o3": o3}
    )
    advisory = get_advisory(result.aqi)
    st.metric(
        "AQI",
        f"{result.aqi} — {result.category}",
        help=f"Dominant pollutant: {result.dominant_pollutant.upper()}",
    )
    st.write(f"**Sub-indices:** {result.sub_indices}")
    st.success(f"**Advice:** {advisory.headline_en}")
    st.info(f"**Mashwara (Roman Urdu):** {advisory.headline_roman_urdu}")
    st.write(f"**{GROUPS[group]}:** {advisory.group_guidance[group]}")
    st.write(f"**Mask:** {advisory.mask_en}")
    st.write(f"**Indoor:** {advisory.indoor_en}")
    st.write(f"**School:** {advisory.school_en}")

with tab_city:
    st.subheader("City ranking by latest AQI (synthetic demo data)")
    st.dataframe(compare_cities(rows), use_container_width=True)
    city = st.selectbox("City detail:", list(CITY_PROFILES))
    series = city_series(rows, city)
    st.line_chart({"Daily AQI": series[-60:]})
    summary = summarize_series(series[-30:], label=city)
    st.write(
        f"Last 30 days: mean AQI **{summary['mean_aqi']}**, "
        f"max **{summary['max_aqi']}**, "
        f"**{summary['pct_unhealthy_days']}%** unhealthy days, "
        f"longest unhealthy streak **{summary['longest_unhealthy_streak']} days**, "
        f"trend **{summary['trend_direction']}**."
    )
    latest = city_rows(rows, city)[-1]
    st.write(f"Latest synthetic reading ({latest['date']}): {latest}")

with tab_forecast:
    st.subheader("Forecast tomorrow from recent days")
    history_text = st.text_input(
        "Recent daily AQI (oldest first, comma-separated)",
        "180, 205, 230, 255, 265",
    )
    col1, col2 = st.columns(2)
    wind = col1.slider("Tomorrow's wind (km/h)", 0, 60, 5)
    humidity = col2.slider("Tomorrow's humidity (%)", 0, 100, 80)
    temp = col1.slider("Tomorrow's temperature (C)", -5, 50, 10)
    rain = col2.slider("Tomorrow's rain (mm)", 0.0, 40.0, 0.0)
    inversion = st.checkbox("Temperature inversion expected")
    try:
        history = [float(part) for part in history_text.split(",") if part.strip()]
        forecast = forecast_next_day(
            history,
            weather=Weather(
                wind_kmh=wind,
                humidity_pct=humidity,
                temp_c=temp,
                rain_mm=rain,
                inversion=inversion,
            ),
        )
        st.metric(
            "Tomorrow's forecast AQI",
            f"{forecast.predicted_aqi} — {forecast.category}",
            help=f"Likely range {forecast.low}-{forecast.high}, "
            f"confidence {forecast.confidence}",
        )
        st.write("**Why / Kyun:**")
        for factor in forecast.factors_en:
            st.write(f"- {factor}")
        for factor in forecast.factors_roman_urdu:
            st.write(f"- {factor}")
    except ValueError as exc:
        st.error(str(exc))
