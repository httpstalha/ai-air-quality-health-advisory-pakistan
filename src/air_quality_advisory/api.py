"""FastAPI application.

Run locally:
    PYTHONPATH=src uvicorn air_quality_advisory.api:app --reload

City endpoints serve the bundled *synthetic* dataset (generated in
memory, seeded) - they demonstrate the workflow and are not live
monitoring data.
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException

from . import __version__
from .advisory import all_categories, get_advisory, guidance_for_group
from .aqi import compute_aqi
from .config import get_settings
from .data import CITY_PROFILES, city_rows, city_series, compare_cities, generate_dataset
from .forecast import Weather, forecast_next_day, summarize_series
from .schemas import (
    AdvisoryRequest,
    AQIResponse,
    ForecastRequest,
    ForecastResponse,
    PollutantReadings,
)

app = FastAPI(
    title="AI Air Quality Health Advisory - Pakistan",
    description=(
        "Offline EPA-style AQI calculation, English + Roman Urdu health "
        "advisory, and next-day forecast. Synthetic demo data only; not "
        "official monitoring and not medical advice."
    ),
    version=__version__,
)


@lru_cache(maxsize=1)
def _dataset() -> list[dict]:
    settings = get_settings()
    return generate_dataset(days=settings.dataset_days, seed=settings.random_seed)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "data": "synthetic"}


@app.get("/categories")
def categories() -> list[dict]:
    return all_categories()


@app.post("/aqi", response_model=AQIResponse)
def aqi(readings: PollutantReadings) -> dict:
    try:
        return compute_aqi(readings.as_dict()).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/advise")
def advise(request: AdvisoryRequest) -> dict:
    result = get_advisory(request.aqi).to_dict()
    if request.group:
        try:
            result["group"] = request.group
            result["group_guidance_selected"] = guidance_for_group(
                request.aqi, request.group
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


@app.post("/forecast", response_model=ForecastResponse)
def forecast(request: ForecastRequest) -> dict:
    settings = get_settings()
    weather = Weather.from_dict(
        request.weather.model_dump() if request.weather else None
    )
    try:
        result = forecast_next_day(
            request.history,
            weather=weather,
            alpha=settings.ewma_alpha,
            trend_weight=settings.trend_weight,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result.to_dict()


@app.get("/cities")
def cities() -> list[dict]:
    return [
        {"city": city, "province": profile["province"], "note": profile["note"]}
        for city, profile in CITY_PROFILES.items()
    ]


@app.get("/cities/ranking")
def cities_ranking() -> dict:
    return {
        "data_note": "Synthetic demo data, not official monitoring.",
        "ranking": compare_cities(_dataset()),
    }


@app.get("/cities/{city}/latest")
def city_latest(city: str) -> dict:
    try:
        rows = city_rows(_dataset(), city)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    latest = rows[-1]
    return {
        "data_note": "Synthetic demo data, not official monitoring.",
        "latest": latest,
        "advisory": get_advisory(latest["aqi"]).to_dict(),
    }


@app.get("/cities/{city}/summary")
def city_summary(city: str, days: int = 30) -> dict:
    if days < 1 or days > 365:
        raise HTTPException(status_code=422, detail="days must be between 1 and 365")
    try:
        series = city_series(_dataset(), city)
        rows = city_rows(_dataset(), city)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    window = series[-days:]
    settings = get_settings()
    # Tomorrow's forecast from the full recent history + latest weather
    # as a stand-in for tomorrow's expected weather (demo only).
    latest = rows[-1]
    forecast = forecast_next_day(
        series[-14:],
        weather=Weather(
            wind_kmh=latest["wind_kmh"],
            humidity_pct=latest["humidity_pct"],
            temp_c=latest["temp_c"],
            rain_mm=latest["rain_mm"],
        ),
        alpha=settings.ewma_alpha,
        trend_weight=settings.trend_weight,
    )
    return {
        "data_note": "Synthetic demo data, not official monitoring.",
        "city": rows[-1]["city"],
        "summary": summarize_series(window, label=rows[-1]["city"]),
        "tomorrow_forecast": forecast.to_dict(),
    }
