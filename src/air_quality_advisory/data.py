"""Seeded synthetic air-quality dataset for Pakistani cities.

The data is **synthetic and template-generated** - it imitates the shape
of Pakistan's smog problem (winter episodes in Punjab, monsoon washout,
coastal Karachi dust, cleaner Islamabad) so the AQI/forecast/advisory
logic can be demonstrated and evaluated offline. It is NOT measured
data and must never be presented as official monitoring.

Generation model per city/day:
    pm25 = city_base * seasonal_factor(month) * exp(AR(1) state)
           * weather_factor(wind, rain, humidity, temperature)
Other pollutants are correlated with PM2.5 plus noise. The same seed
always produces byte-identical rows (deterministic).
"""

from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

from .aqi import compute_aqi
from .forecast import rank_cities, summarize_series

# city -> (base PM2.5 ug/m3, note)
CITY_PROFILES: dict[str, dict] = {
    "Lahore": {"base_pm25": 95.0, "province": "Punjab", "note": "Severe winter smog episodes"},
    "Faisalabad": {"base_pm25": 85.0, "province": "Punjab", "note": "Industrial + winter smog"},
    "Multan": {"base_pm25": 78.0, "province": "Punjab", "note": "Dust + winter smog"},
    "Bahawalpur": {"base_pm25": 68.0, "province": "Punjab", "note": "Dust, crop-residue smoke drift"},
    "Peshawar": {"base_pm25": 72.0, "province": "Khyber Pakhtunkhwa", "note": "Valley inversions, brick kilns"},
    "Karachi": {"base_pm25": 62.0, "province": "Sindh", "note": "Coastal dust, traffic, sea breeze relief"},
    "Rawalpindi": {"base_pm25": 58.0, "province": "Punjab", "note": "Traffic + winter episodes"},
    "Islamabad": {"base_pm25": 42.0, "province": "ICT", "note": "Greener, cleaner baseline"},
}

# Winter smog season (Nov-Feb) is far worse; monsoon (Jul-Aug) washes out.
SEASONAL_FACTOR: dict[int, float] = {
    1: 1.55, 2: 1.35, 3: 1.05, 4: 0.85, 5: 0.80, 6: 0.85,
    7: 0.70, 8: 0.72, 9: 0.90, 10: 1.20, 11: 1.65, 12: 1.75,
}

# Rough monthly mean temperature (C) for the Punjab plain; coastal and
# northern cities get a small offset in the generator.
MONTHLY_TEMP_C: dict[int, float] = {
    1: 12, 2: 16, 3: 22, 4: 29, 5: 35, 6: 38,
    7: 36, 8: 35, 9: 32, 10: 27, 11: 20, 12: 14,
}

CSV_FIELDS = [
    "date", "city", "pm25", "pm10", "no2", "so2", "co", "o3",
    "wind_kmh", "humidity_pct", "temp_c", "rain_mm",
    "aqi", "category", "dominant_pollutant",
]


def _weather_factor(wind: float, rain: float, humidity: float, temp: float) -> float:
    """True weather effect baked into the synthetic series.

    The forecast module approximates this from first principles; it does
    not read these coefficients.
    """
    factor = 1.0
    factor *= math.exp(-0.028 * max(0.0, wind - 8.0))      # dispersion
    factor *= math.exp(0.020 * max(0.0, 8.0 - wind))       # calm trapping
    factor *= math.exp(-0.07 * min(rain, 12.0))            # washout
    factor *= math.exp(0.005 * max(0.0, humidity - 70.0))  # hygroscopic growth
    factor *= math.exp(0.010 * max(0.0, 12.0 - temp))      # cold inversion
    return max(0.35, min(1.9, factor))


def generate_dataset(
    days: int = 180,
    seed: int = 42,
    start_date: date = date(2025, 8, 1),
    cities: list[str] | None = None,
) -> list[dict]:
    """Generate deterministic synthetic daily rows for the given cities."""
    if days < 1:
        raise ValueError("days must be at least 1")
    selected = cities or list(CITY_PROFILES)
    unknown = [c for c in selected if c not in CITY_PROFILES]
    if unknown:
        raise ValueError(f"Unknown cities {unknown}; known: {sorted(CITY_PROFILES)}")

    rows: list[dict] = []
    for city_index, city in enumerate(selected):
        profile = CITY_PROFILES[city]
        rng = random.Random(seed * 1000 + city_index)
        temp_offset = {"Karachi": 4.0, "Islamabad": -3.0, "Peshawar": -1.0}.get(city, 0.0)
        state = 0.0  # AR(1) latent smog state
        for offset in range(days):
            day = start_date + timedelta(days=offset)
            month = day.month
            temp = MONTHLY_TEMP_C[month] + temp_offset + rng.gauss(0, 2.5)
            wind = max(0.5, rng.gauss(11 if city == "Karachi" else 8.5, 4.0))
            humidity = max(15.0, min(95.0, rng.gauss(68 if month in (7, 8) else 55, 14)))
            rain_prob = 0.28 if month in (7, 8) else 0.10 if month in (12, 1, 2) else 0.06
            rain = round(rng.expovariate(1 / 6.0), 1) if rng.random() < rain_prob else 0.0

            state = 0.72 * state + rng.gauss(0, 0.30)
            pm25 = (
                profile["base_pm25"]
                * SEASONAL_FACTOR[month]
                * math.exp(state)
                * _weather_factor(wind, rain, humidity, temp)
            )
            pm25 = max(4.0, pm25)
            pm10 = max(pm25, pm25 * rng.uniform(1.35, 1.95) + rng.gauss(0, 6))
            no2 = max(3.0, pm25 * rng.uniform(0.35, 0.65) + rng.gauss(0, 5))
            so2 = max(1.0, pm25 * rng.uniform(0.08, 0.22) + rng.gauss(0, 2))
            co = max(0.2, pm25 / 55.0 * rng.uniform(0.7, 1.3))
            # Ozone peaks with heat/sun, opposite season to smog.
            o3 = max(0.005, 0.030 + 0.0012 * max(0.0, temp - 20) + rng.gauss(0, 0.008))

            readings = {
                "pm25": round(pm25, 1),
                "pm10": round(pm10),
                "no2": round(no2),
                "so2": round(so2),
                "co": round(co, 1),
                "o3": round(o3, 3),
            }
            result = compute_aqi(readings)
            rows.append(
                {
                    "date": day.isoformat(),
                    "city": city,
                    **readings,
                    "wind_kmh": round(wind, 1),
                    "humidity_pct": round(humidity),
                    "temp_c": round(temp, 1),
                    "rain_mm": rain,
                    "aqi": result.aqi,
                    "category": result.category,
                    "dominant_pollutant": result.dominant_pollutant,
                }
            )
    rows.sort(key=lambda r: (r["date"], r["city"]))
    return rows


def write_csv(rows: list[dict], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows({field: row[field] for field in CSV_FIELDS} for row in rows)
    return path


def load_csv(path: str | Path) -> list[dict]:
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for field in ("pm25", "co", "o3", "wind_kmh", "temp_c", "rain_mm"):
            row[field] = float(row[field])
        for field in ("pm10", "no2", "so2", "humidity_pct", "aqi"):
            row[field] = int(float(row[field]))
    return rows


def city_rows(rows: list[dict], city: str) -> list[dict]:
    """Rows for one city (case-insensitive), oldest first."""
    matched = [r for r in rows if r["city"].lower() == city.strip().lower()]
    if not matched:
        raise ValueError(f"No data for city {city!r}; known: {sorted(CITY_PROFILES)}")
    return sorted(matched, key=lambda r: r["date"])


def city_series(rows: list[dict], city: str) -> list[float]:
    return [float(r["aqi"]) for r in city_rows(rows, city)]


def latest_by_city(rows: list[dict]) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for row in sorted(rows, key=lambda r: r["date"]):
        latest[row["city"]] = row
    return latest


def compare_cities(rows: list[dict]) -> list[dict]:
    """Rank cities by their latest AQI, worst first, with period summary."""
    latest = latest_by_city(rows)
    ranked = rank_cities({city: float(row["aqi"]) for city, row in latest.items()})
    for entry in ranked:
        summary = summarize_series(city_series(rows, entry["city"]), label=entry["city"])
        entry["mean_aqi"] = summary["mean_aqi"]
        entry["pct_unhealthy_days"] = summary["pct_unhealthy_days"]
        entry["date"] = latest[entry["city"]]["date"]
    return ranked
