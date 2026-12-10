"""US EPA-style Air Quality Index (AQI) calculation.

Implements the standard breakpoint interpolation used by the US EPA:

    I = ((I_high - I_low) / (BP_high - BP_low)) * (C - BP_low) + I_low

where ``C`` is the (truncated) pollutant concentration, ``BP`` are the
concentration breakpoints bracketing ``C`` and ``I`` are the matching AQI
breakpoints. The overall AQI is the maximum sub-index across pollutants;
that pollutant is reported as the *dominant pollutant*.

Concentrations are truncated (not rounded) to the precision the EPA
specifies before lookup: PM2.5 and CO to 1 decimal, O3 to 3 decimals,
PM10 / NO2 / SO2 to whole numbers.

Units / averaging periods (as per the EPA breakpoint table):
    pm25  ug/m3, 24-hour
    pm10  ug/m3, 24-hour
    no2   ppb,   1-hour
    so2   ppb,   1-hour
    co    ppm,   8-hour
    o3    ppm,   8-hour (the two highest bands use the EPA 1-hour O3
          breakpoints, because 8-hour O3 has no breakpoints above 0.200 ppm)

This module is pure standard-library Python: no downloads, no APIs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# (conc_low, conc_high, aqi_low, aqi_high) per band, EPA breakpoint tables.
BREAKPOINTS: dict[str, list[tuple[float, float, int, int]]] = {
    "pm25": [
        (0.0, 12.0, 0, 50),
        (12.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 150.4, 151, 200),
        (150.5, 250.4, 201, 300),
        (250.5, 350.4, 301, 400),
        (350.5, 500.4, 401, 500),
    ],
    "pm10": [
        (0, 54, 0, 50),
        (55, 154, 51, 100),
        (155, 254, 101, 150),
        (255, 354, 151, 200),
        (355, 424, 201, 300),
        (425, 504, 301, 400),
        (505, 604, 401, 500),
    ],
    "no2": [
        (0, 53, 0, 50),
        (54, 100, 51, 100),
        (101, 360, 101, 150),
        (361, 649, 151, 200),
        (650, 1249, 201, 300),
        (1250, 1649, 301, 400),
        (1650, 2049, 401, 500),
    ],
    "so2": [
        (0, 35, 0, 50),
        (36, 75, 51, 100),
        (76, 185, 101, 150),
        (186, 304, 151, 200),
        (305, 604, 201, 300),
        (605, 804, 301, 400),
        (805, 1004, 401, 500),
    ],
    "co": [
        (0.0, 4.4, 0, 50),
        (4.5, 9.4, 51, 100),
        (9.5, 12.4, 101, 150),
        (12.5, 15.4, 151, 200),
        (15.5, 30.4, 201, 300),
        (30.5, 40.4, 301, 400),
        (40.5, 50.4, 401, 500),
    ],
    "o3": [
        (0.000, 0.054, 0, 50),
        (0.055, 0.070, 51, 100),
        (0.071, 0.085, 101, 150),
        (0.086, 0.105, 151, 200),
        (0.106, 0.200, 201, 300),
        (0.201, 0.404, 301, 400),
        (0.405, 0.604, 401, 500),
    ],
}

POLLUTANT_LABELS: dict[str, str] = {
    "pm25": "PM2.5",
    "pm10": "PM10",
    "no2": "NO2",
    "so2": "SO2",
    "co": "CO",
    "o3": "O3",
}

POLLUTANT_UNITS: dict[str, str] = {
    "pm25": "ug/m3 (24h)",
    "pm10": "ug/m3 (24h)",
    "no2": "ppb (1h)",
    "so2": "ppb (1h)",
    "co": "ppm (8h)",
    "o3": "ppm (8h)",
}

# Decimal places each concentration is truncated to before breakpoint lookup.
_TRUNCATE_DECIMALS: dict[str, int] = {
    "pm25": 1,
    "pm10": 0,
    "no2": 0,
    "so2": 0,
    "co": 1,
    "o3": 3,
}

AQI_CAP = 500


@dataclass(frozen=True)
class Category:
    name: str
    low: int
    high: int
    colour: str
    colour_hex: str
    roman_urdu_name: str


CATEGORIES: list[Category] = [
    Category("Good", 0, 50, "Green", "#00E400", "Achi hawa"),
    Category("Moderate", 51, 100, "Yellow", "#FFFF00", "Darmiyani hawa"),
    Category(
        "Unhealthy for Sensitive Groups", 101, 150, "Orange", "#FF7E00",
        "Hassas logon ke liye nuqsan deh",
    ),
    Category("Unhealthy", 151, 200, "Red", "#FF0000", "Sehat ke liye nuqsan deh"),
    Category(
        "Very Unhealthy", 201, 300, "Purple", "#8F3F97",
        "Bohat zyada nuqsan deh",
    ),
    Category("Hazardous", 301, 500, "Maroon", "#7E0023", "Khatarnak hawa"),
]


def category_for_aqi(aqi: float) -> Category:
    """Return the EPA category band for an AQI value (clamped to 0-500)."""
    value = max(0, min(AQI_CAP, int(round(aqi))))
    for category in CATEGORIES:
        if category.low <= value <= category.high:
            return category
    return CATEGORIES[-1]  # pragma: no cover - clamp makes this unreachable


def truncate_concentration(pollutant: str, concentration: float) -> float:
    """Truncate a concentration to the EPA-specified precision."""
    decimals = _TRUNCATE_DECIMALS[pollutant]
    factor = 10**decimals
    return math.floor(concentration * factor) / factor


def sub_index(pollutant: str, concentration: float) -> int:
    """AQI sub-index for one pollutant concentration.

    Raises ``ValueError`` for an unknown pollutant or a negative /
    non-finite concentration. Values above the top breakpoint are
    capped at 500 (the EPA reports these as "beyond the AQI").
    """
    key = pollutant.lower().replace(".", "").replace("_", "")
    if key not in BREAKPOINTS:
        raise ValueError(
            f"Unknown pollutant {pollutant!r}; expected one of {sorted(BREAKPOINTS)}"
        )
    if concentration is None or not math.isfinite(float(concentration)):
        raise ValueError(f"Concentration for {key} must be a finite number")
    if concentration < 0:
        raise ValueError(f"Concentration for {key} cannot be negative")

    conc = truncate_concentration(key, float(concentration))
    for conc_low, conc_high, aqi_low, aqi_high in BREAKPOINTS[key]:
        if conc_low <= conc <= conc_high:
            value = ((aqi_high - aqi_low) / (conc_high - conc_low)) * (
                conc - conc_low
            ) + aqi_low
            return int(round(value))
    # Above the highest breakpoint: cap at 500.
    return AQI_CAP


@dataclass
class AQIResult:
    aqi: int
    category: str
    colour: str
    colour_hex: str
    dominant_pollutant: str
    sub_indices: dict[str, int] = field(default_factory=dict)
    beyond_aqi: bool = False

    def to_dict(self) -> dict:
        return {
            "aqi": self.aqi,
            "category": self.category,
            "colour": self.colour,
            "colour_hex": self.colour_hex,
            "dominant_pollutant": self.dominant_pollutant,
            "dominant_pollutant_label": POLLUTANT_LABELS[self.dominant_pollutant],
            "sub_indices": dict(self.sub_indices),
            "beyond_aqi": self.beyond_aqi,
        }


def compute_aqi(readings: dict[str, float | None]) -> AQIResult:
    """Overall AQI from a dict of pollutant concentrations.

    ``None`` values are ignored (missing sensor). At least one real
    reading is required. The overall AQI is the maximum sub-index.
    """
    sub_indices: dict[str, int] = {}
    beyond = False
    for pollutant, concentration in readings.items():
        if concentration is None:
            continue
        key = pollutant.lower().replace(".", "").replace("_", "")
        if key not in BREAKPOINTS:
            raise ValueError(
                f"Unknown pollutant {pollutant!r}; expected one of {sorted(BREAKPOINTS)}"
            )
        sub_indices[key] = sub_index(key, float(concentration))
        if truncate_concentration(key, float(concentration)) > BREAKPOINTS[key][-1][1]:
            beyond = True

    if not sub_indices:
        raise ValueError("At least one pollutant reading is required")

    dominant = max(sub_indices, key=lambda p: sub_indices[p])
    aqi = sub_indices[dominant]
    category = category_for_aqi(aqi)
    return AQIResult(
        aqi=aqi,
        category=category.name,
        colour=category.colour,
        colour_hex=category.colour_hex,
        dominant_pollutant=dominant,
        sub_indices=sub_indices,
        beyond_aqi=beyond,
    )
