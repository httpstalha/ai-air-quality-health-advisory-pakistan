"""Holdout evaluation of the next-day AQI forecast on synthetic data.

Rolling-origin evaluation: for each city, for each of the last
``HOLDOUT_DAYS`` days, forecast that day from the preceding history
(plus that day's weather, as a weather forecast would provide) and
compare against a naive persistence baseline ("tomorrow = today").

Writes eval/results.json (generated artifact, git-ignored) and prints
a summary. Numbers describe behaviour on the synthetic series only -
they are NOT real-world forecast accuracy.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from air_quality_advisory.aqi import category_for_aqi  # noqa: E402
from air_quality_advisory.config import get_settings  # noqa: E402
from air_quality_advisory.data import CITY_PROFILES, city_rows, generate_dataset  # noqa: E402
from air_quality_advisory.forecast import Weather, forecast_next_day  # noqa: E402

HOLDOUT_DAYS = 60
HISTORY_WINDOW = 21


def _metrics(errors: list[float]) -> dict:
    mae = sum(abs(e) for e in errors) / len(errors)
    rmse = math.sqrt(sum(e * e for e in errors) / len(errors))
    return {"mae": round(mae, 2), "rmse": round(rmse, 2)}


def run() -> dict:
    settings = get_settings()
    rows = generate_dataset(days=settings.dataset_days, seed=settings.random_seed)

    model_errors: list[float] = []
    persistence_errors: list[float] = []
    category_hits = persistence_category_hits = total = 0
    band_hits = 0
    per_city: dict[str, dict] = {}

    for city in CITY_PROFILES:
        city_data = city_rows(rows, city)
        city_model: list[float] = []
        city_persistence: list[float] = []
        for index in range(len(city_data) - HOLDOUT_DAYS, len(city_data)):
            history = [
                float(r["aqi"])
                for r in city_data[max(0, index - HISTORY_WINDOW):index]
            ]
            target_row = city_data[index]
            actual = float(target_row["aqi"])
            forecast = forecast_next_day(
                history,
                weather=Weather(
                    wind_kmh=target_row["wind_kmh"],
                    humidity_pct=target_row["humidity_pct"],
                    temp_c=target_row["temp_c"],
                    rain_mm=target_row["rain_mm"],
                ),
                alpha=settings.ewma_alpha,
                trend_weight=settings.trend_weight,
            )
            persistence = history[-1]

            model_errors.append(forecast.predicted_aqi - actual)
            persistence_errors.append(persistence - actual)
            city_model.append(forecast.predicted_aqi - actual)
            city_persistence.append(persistence - actual)
            if forecast.category == category_for_aqi(actual).name:
                category_hits += 1
            if category_for_aqi(persistence).name == category_for_aqi(actual).name:
                persistence_category_hits += 1
            if forecast.low <= actual <= forecast.high:
                band_hits += 1
            total += 1
        per_city[city] = {
            "model": _metrics(city_model),
            "persistence": _metrics(city_persistence),
        }

    model = _metrics(model_errors)
    persistence = _metrics(persistence_errors)
    results = {
        "note": (
            "Synthetic data only. Rolling-origin holdout; forecast uses "
            "the target day's weather as a weather forecast would. Not "
            "real-world forecast accuracy."
        ),
        "cities": list(CITY_PROFILES),
        "holdout_days_per_city": HOLDOUT_DAYS,
        "forecasts_evaluated": total,
        "model": model,
        "persistence_baseline": persistence,
        "mae_improvement_pct": round(
            100 * (persistence["mae"] - model["mae"]) / persistence["mae"], 1
        ),
        "rmse_improvement_pct": round(
            100 * (persistence["rmse"] - model["rmse"]) / persistence["rmse"], 1
        ),
        "category_accuracy_pct": round(100 * category_hits / total, 1),
        "persistence_category_accuracy_pct": round(
            100 * persistence_category_hits / total, 1
        ),
        "confidence_band_coverage_pct": round(100 * band_hits / total, 1),
        "per_city": per_city,
    }
    out = Path(__file__).resolve().parent / "results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main() -> int:
    results = run()
    print("Next-day AQI forecast evaluation (synthetic data, rolling holdout)")
    print(f"  Forecasts evaluated : {results['forecasts_evaluated']} "
          f"({results['holdout_days_per_city']} days x {len(results['cities'])} cities)")
    print(f"  Model       MAE {results['model']['mae']}  RMSE {results['model']['rmse']}")
    print(f"  Persistence MAE {results['persistence_baseline']['mae']}  "
          f"RMSE {results['persistence_baseline']['rmse']}")
    print(f"  MAE improvement     : {results['mae_improvement_pct']}%")
    print(f"  RMSE improvement    : {results['rmse_improvement_pct']}%")
    print(f"  Category accuracy   : {results['category_accuracy_pct']}% "
          f"(persistence {results['persistence_category_accuracy_pct']}%)")
    print(f"  Band coverage       : {results['confidence_band_coverage_pct']}%")
    print("  Wrote eval/results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
