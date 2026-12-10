"""Next-day AQI forecast and series summaries, in pure Python.

Forecast method (deliberately simple, explainable, offline):

1. **EWMA base** - exponentially weighted moving average of recent daily
   AQI with ``alpha`` (default 0.50). Yesterday matters most, but one
   freak day cannot dominate.
2. **Damped trend** - least-squares slope over the last up-to-7 days,
   multiplied by ``trend_weight`` (default 0.20) and clamped, so a
   rising smog episode nudges tomorrow up without exploding.
3. **Weather adjustment** - a multiplicative factor from tomorrow's
   expected weather, with documented coefficients:

   - wind: every km/h above 8 disperses pollution (-1.2% per km/h,
     capped at -30%); calm air below 8 km/h traps it (+1.5% per km/h
     of calm, capped at +12%).
   - rain: washout, -4% per mm, capped at -35%.
   - humidity: above 70% particles take up water and smog thickens
     (+0.4% per point above 70, capped at +12%); very dry air below
     30% slightly helps (-0.2% per point, capped at -6%).
   - temperature inversion / cold still mornings: below 12 C adds
     +0.8% per degree (capped +12%); hot afternoons above 38 C add
     ozone/dust pressure (+0.5% per degree, capped +8%).
   - an explicit ``inversion=True`` flag adds +10%.

   The combined factor is clamped to [0.55, 1.45].

4. **Confidence band** - from the spread (mean absolute day-to-day
   change) of the recent series: wider when the recent past was jumpy.

Every forecast returns human-readable ``factors`` explaining *why* it
moved, in English and Roman Urdu. This is a statistical estimate on
whatever series you feed it - not an official forecast.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

from .aqi import category_for_aqi

WEATHER_FACTOR_MIN = 0.55
WEATHER_FACTOR_MAX = 1.45


@dataclass
class Weather:
    """Expected weather for the forecast day (all fields optional)."""

    wind_kmh: float | None = None
    humidity_pct: float | None = None
    temp_c: float | None = None
    rain_mm: float | None = None
    inversion: bool = False

    @classmethod
    def from_dict(cls, data: dict | None) -> "Weather":
        if not data:
            return cls()
        return cls(
            wind_kmh=data.get("wind_kmh"),
            humidity_pct=data.get("humidity_pct"),
            temp_c=data.get("temp_c"),
            rain_mm=data.get("rain_mm"),
            inversion=bool(data.get("inversion", False)),
        )


def weather_adjustment(weather: Weather) -> tuple[float, list[str], list[str]]:
    """Return (multiplicative factor, factors_en, factors_roman_urdu)."""
    factor = 1.0
    factors_en: list[str] = []
    factors_ur: list[str] = []

    if weather.wind_kmh is not None:
        wind = float(weather.wind_kmh)
        if wind > 8:
            effect = -min(0.30, 0.012 * (wind - 8))
            factor += effect
            factors_en.append(
                f"Wind {wind:.0f} km/h disperses pollution ({effect:+.0%})"
            )
            factors_ur.append(
                f"Hawa {wind:.0f} km/h pollution ko bikher degi ({effect:+.0%})"
            )
        elif wind < 8:
            effect = min(0.12, 0.015 * (8 - wind))
            factor += effect
            factors_en.append(
                f"Calm air ({wind:.0f} km/h) traps pollution ({effect:+.0%})"
            )
            factors_ur.append(
                f"Thahri hui hawa ({wind:.0f} km/h) pollution ko rok legi ({effect:+.0%})"
            )

    if weather.rain_mm:
        rain = float(weather.rain_mm)
        effect = -min(0.35, 0.04 * rain)
        factor += effect
        factors_en.append(f"Rain {rain:.1f} mm washes particles out ({effect:+.0%})")
        factors_ur.append(f"Barish {rain:.1f} mm zarraat ko dho degi ({effect:+.0%})")

    if weather.humidity_pct is not None:
        humidity = float(weather.humidity_pct)
        if humidity > 70:
            effect = min(0.12, 0.004 * (humidity - 70))
            factor += effect
            factors_en.append(
                f"High humidity {humidity:.0f}% thickens smog ({effect:+.0%})"
            )
            factors_ur.append(
                f"Zyada nami {humidity:.0f}% smog ko garha karegi ({effect:+.0%})"
            )
        elif humidity < 30:
            effect = -min(0.06, 0.002 * (30 - humidity))
            factor += effect
            factors_en.append(f"Dry air {humidity:.0f}% helps slightly ({effect:+.0%})")
            factors_ur.append(f"Khushk hawa {humidity:.0f}% thodi madad karegi ({effect:+.0%})")

    if weather.temp_c is not None:
        temp = float(weather.temp_c)
        if temp < 12:
            effect = min(0.12, 0.008 * (12 - temp))
            factor += effect
            factors_en.append(
                f"Cold still morning {temp:.0f} C favours inversion ({effect:+.0%})"
            )
            factors_ur.append(
                f"Thandi thahri subah {temp:.0f} C inversion ko barhawa degi ({effect:+.0%})"
            )
        elif temp > 38:
            effect = min(0.08, 0.005 * (temp - 38))
            factor += effect
            factors_en.append(
                f"Extreme heat {temp:.0f} C adds ozone/dust pressure ({effect:+.0%})"
            )
            factors_ur.append(
                f"Shadeed garmi {temp:.0f} C ozone/dhool ka dabao barhayegi ({effect:+.0%})"
            )

    if weather.inversion:
        factor += 0.10
        factors_en.append("Temperature inversion reported (+10%)")
        factors_ur.append("Temperature inversion ki khabar hai (+10%)")

    factor = max(WEATHER_FACTOR_MIN, min(WEATHER_FACTOR_MAX, factor))
    return factor, factors_en, factors_ur


def ewma(series: list[float], alpha: float = 0.50) -> float:
    """Exponentially weighted moving average, oldest to newest."""
    if not series:
        raise ValueError("series must not be empty")
    if not 0 < alpha <= 1:
        raise ValueError("alpha must be in (0, 1]")
    value = float(series[0])
    for item in series[1:]:
        value = alpha * float(item) + (1 - alpha) * value
    return value


def linear_trend(series: list[float]) -> float:
    """Least-squares slope (AQI points per day) of a series."""
    n = len(series)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2
    y_mean = sum(series) / n
    numerator = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(series))
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    return numerator / denominator if denominator else 0.0


@dataclass
class ForecastResult:
    predicted_aqi: int
    low: int
    high: int
    category: str
    colour: str
    base_ewma: float
    trend_per_day: float
    weather_factor: float
    confidence: str
    factors_en: list[str] = field(default_factory=list)
    factors_roman_urdu: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "predicted_aqi": self.predicted_aqi,
            "low": self.low,
            "high": self.high,
            "category": self.category,
            "colour": self.colour,
            "base_ewma": round(self.base_ewma, 1),
            "trend_per_day": round(self.trend_per_day, 2),
            "weather_factor": round(self.weather_factor, 3),
            "confidence": self.confidence,
            "factors_en": list(self.factors_en),
            "factors_roman_urdu": list(self.factors_roman_urdu),
        }


def forecast_next_day(
    history: list[float],
    weather: Weather | dict | None = None,
    alpha: float = 0.50,
    trend_weight: float = 0.20,
) -> ForecastResult:
    """Forecast tomorrow's AQI from recent daily AQI values (oldest first)."""
    if not history:
        raise ValueError("history must contain at least one daily AQI value")
    values = [float(v) for v in history]
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("history values must be finite and non-negative")

    weather_obj = weather if isinstance(weather, Weather) else Weather.from_dict(weather)
    base = ewma(values, alpha=alpha)
    trend = linear_trend(values[-7:])
    damped_trend = max(-25.0, min(25.0, trend_weight * trend))
    factor, factors_en, factors_ur = weather_adjustment(weather_obj)

    raw = (base + damped_trend) * factor
    predicted = int(round(max(0.0, min(500.0, raw))))

    # Confidence band from recent day-to-day jumpiness.
    if len(values) >= 3:
        recent = values[-8:]
        diffs = [abs(b - a) for a, b in zip(recent, recent[1:])]
        spread = statistics.mean(diffs) if diffs else 15.0
    else:
        spread = 25.0
    half_band = max(10.0, min(90.0, 0.9 * spread + 8))
    low = int(max(0, round(predicted - half_band)))
    high = int(min(500, round(predicted + half_band)))
    confidence = "high" if half_band <= 25 else "medium" if half_band <= 50 else "low"

    if abs(trend) >= 3:
        direction_en = "rising" if trend > 0 else "falling"
        direction_ur = "barh raha hai" if trend > 0 else "kam ho raha hai"
        factors_en.insert(
            0, f"Recent trend is {direction_en} ({trend:+.1f} AQI/day, damped)"
        )
        factors_ur.insert(
            0, f"Haal ka rujhan {direction_ur} ({trend:+.1f} AQI/roz, damped)"
        )
    if not factors_en:
        factors_en.append("No weather adjustment supplied; based on recent AQI only")
        factors_ur.append("Mausam ki maloomat nahi di gayi; sirf haal ke AQI par mabni hai")

    category = category_for_aqi(predicted)
    return ForecastResult(
        predicted_aqi=predicted,
        low=low,
        high=high,
        category=category.name,
        colour=category.colour,
        base_ewma=base,
        trend_per_day=trend,
        weather_factor=factor,
        confidence=confidence,
        factors_en=factors_en,
        factors_roman_urdu=factors_ur,
    )


def summarize_series(series: list[float], label: str = "") -> dict:
    """Weekly/period summary: mean, extremes, unhealthy share, streaks."""
    if not series:
        raise ValueError("series must not be empty")
    values = [float(v) for v in series]
    unhealthy = [v for v in values if v > 100]
    very_unhealthy = [v for v in values if v > 200]

    longest_streak = current_streak = 0
    for value in values:
        if value > 100:
            current_streak += 1
            longest_streak = max(longest_streak, current_streak)
        else:
            current_streak = 0
    # Trailing streak (still ongoing at the end of the series).
    trailing_streak = 0
    for value in reversed(values):
        if value > 100:
            trailing_streak += 1
        else:
            break

    category_counts: dict[str, int] = {}
    for value in values:
        name = category_for_aqi(value).name
        category_counts[name] = category_counts.get(name, 0) + 1

    trend = linear_trend(values[-7:]) if len(values) >= 2 else 0.0
    direction = "rising" if trend > 2 else "falling" if trend < -2 else "stable"

    return {
        "label": label,
        "days": len(values),
        "mean_aqi": round(statistics.mean(values), 1),
        "median_aqi": round(statistics.median(values), 1),
        "min_aqi": int(min(values)),
        "max_aqi": int(max(values)),
        "latest_aqi": int(values[-1]),
        "latest_category": category_for_aqi(values[-1]).name,
        "pct_unhealthy_days": round(100 * len(unhealthy) / len(values), 1),
        "pct_very_unhealthy_days": round(100 * len(very_unhealthy) / len(values), 1),
        "longest_unhealthy_streak": longest_streak,
        "current_unhealthy_streak": trailing_streak,
        "category_counts": category_counts,
        "trend_per_day": round(trend, 2),
        "trend_direction": direction,
    }


def rank_cities(city_aqi: dict[str, float]) -> list[dict]:
    """Rank cities worst-first by AQI, with category and colour."""
    ranked = sorted(city_aqi.items(), key=lambda item: item[1], reverse=True)
    rows = []
    for position, (city, aqi) in enumerate(ranked, start=1):
        category = category_for_aqi(aqi)
        rows.append(
            {
                "rank": position,
                "city": city,
                "aqi": int(round(aqi)),
                "category": category.name,
                "colour": category.colour,
                "colour_hex": category.colour_hex,
            }
        )
    return rows
