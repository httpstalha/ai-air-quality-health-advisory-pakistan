"""Pydantic request/response schemas for the FastAPI layer."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PollutantReadings(BaseModel):
    """Pollutant concentrations; at least one must be supplied.

    Units: pm25/pm10 ug/m3 (24h), no2/so2 ppb (1h), co ppm (8h), o3 ppm (8h).
    """

    pm25: float | None = Field(default=None, ge=0, examples=[148.0])
    pm10: float | None = Field(default=None, ge=0, examples=[230.0])
    no2: float | None = Field(default=None, ge=0)
    so2: float | None = Field(default=None, ge=0)
    co: float | None = Field(default=None, ge=0)
    o3: float | None = Field(default=None, ge=0)

    def as_dict(self) -> dict[str, float | None]:
        return self.model_dump()


class WeatherInput(BaseModel):
    wind_kmh: float | None = Field(default=None, ge=0, le=200)
    humidity_pct: float | None = Field(default=None, ge=0, le=100)
    temp_c: float | None = Field(default=None, ge=-20, le=60)
    rain_mm: float | None = Field(default=None, ge=0, le=300)
    inversion: bool = False


class ForecastRequest(BaseModel):
    """Recent daily AQI values, oldest first, plus tomorrow's weather."""

    history: list[float] = Field(min_length=1, examples=[[180, 210, 240, 265]])
    weather: WeatherInput | None = None


class AdvisoryRequest(BaseModel):
    aqi: float = Field(ge=0, le=1000, examples=[265])
    group: str | None = Field(
        default=None,
        description="Optional: general, children, elderly, respiratory, outdoor_workers",
    )


class AQIResponse(BaseModel):
    aqi: int
    category: str
    colour: str
    colour_hex: str
    dominant_pollutant: str
    dominant_pollutant_label: str
    sub_indices: dict[str, int]
    beyond_aqi: bool


class ForecastResponse(BaseModel):
    predicted_aqi: int
    low: int
    high: int
    category: str
    colour: str
    base_ewma: float
    trend_per_day: float
    weather_factor: float
    confidence: str
    factors_en: list[str]
    factors_roman_urdu: list[str]
