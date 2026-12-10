"""Command-line interface.

Examples:
    python -m air_quality_advisory.cli aqi --pm25 148 --pm10 230
    python -m air_quality_advisory.cli advise --aqi 265 --group children
    python -m air_quality_advisory.cli forecast --history 180,210,240,265 --wind 4 --humidity 82
    python -m air_quality_advisory.cli cities
    python -m air_quality_advisory.cli summary --city Lahore --days 30

Add ``--json`` to any subcommand for machine-readable output.
City data is the bundled synthetic dataset, not official monitoring.
"""

from __future__ import annotations

import argparse
import json
import sys

from .advisory import get_advisory, guidance_for_group
from .aqi import compute_aqi
from .config import get_settings
from .data import city_series, compare_cities, generate_dataset
from .forecast import Weather, forecast_next_day, summarize_series


def _emit(payload: dict, as_json: bool, human_lines: list[str]) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("\n".join(human_lines))


def _cmd_aqi(args: argparse.Namespace) -> int:
    readings = {
        "pm25": args.pm25, "pm10": args.pm10, "no2": args.no2,
        "so2": args.so2, "co": args.co, "o3": args.o3,
    }
    try:
        result = compute_aqi(readings)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    advisory = get_advisory(result.aqi)
    payload = {**result.to_dict(), "advisory": advisory.to_dict()}
    _emit(
        payload,
        args.json,
        [
            f"AQI: {result.aqi} ({result.category}, {result.colour})",
            f"Dominant pollutant: {result.dominant_pollutant.upper()}",
            f"Sub-indices: {result.sub_indices}",
            f"Advice: {advisory.headline_en}",
            f"Mashwara: {advisory.headline_roman_urdu}",
            f"Mask: {advisory.mask_en}",
        ],
    )
    return 0


def _cmd_advise(args: argparse.Namespace) -> int:
    advisory = get_advisory(args.aqi)
    payload = advisory.to_dict()
    lines = [
        f"AQI {advisory.aqi}: {advisory.category} ({advisory.colour})",
        f"EN: {advisory.headline_en}",
        f"Roman Urdu: {advisory.headline_roman_urdu}",
        f"Mask: {advisory.mask_en}",
        f"Indoor: {advisory.indoor_en}",
        f"School: {advisory.school_en}",
    ]
    if args.group:
        try:
            selected = guidance_for_group(args.aqi, args.group)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        payload["group"] = args.group
        payload["group_guidance_selected"] = selected
        lines.append(f"{args.group}: {selected}")
    else:
        for group, text in advisory.group_guidance.items():
            lines.append(f"- {group}: {text}")
    _emit(payload, args.json, lines)
    return 0


def _cmd_forecast(args: argparse.Namespace) -> int:
    try:
        history = [float(part) for part in args.history.split(",") if part.strip()]
    except ValueError:
        print("Error: --history must be comma-separated numbers", file=sys.stderr)
        return 2
    settings = get_settings()
    weather = Weather(
        wind_kmh=args.wind,
        humidity_pct=args.humidity,
        temp_c=args.temp,
        rain_mm=args.rain,
        inversion=args.inversion,
    )
    try:
        result = forecast_next_day(
            history,
            weather=weather,
            alpha=settings.ewma_alpha,
            trend_weight=settings.trend_weight,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    _emit(
        result.to_dict(),
        args.json,
        [
            f"Tomorrow's forecast AQI: {result.predicted_aqi} "
            f"({result.category}, {result.colour})",
            f"Likely range: {result.low}-{result.high} "
            f"(confidence: {result.confidence})",
            "Why / Kyun:",
            *[f"- {factor}" for factor in result.factors_en],
            *[f"- {factor}" for factor in result.factors_roman_urdu],
        ],
    )
    return 0


def _dataset() -> list[dict]:
    settings = get_settings()
    return generate_dataset(days=settings.dataset_days, seed=settings.random_seed)


def _cmd_cities(args: argparse.Namespace) -> int:
    ranking = compare_cities(_dataset())
    payload = {
        "data_note": "Synthetic demo data, not official monitoring.",
        "ranking": ranking,
    }
    lines = ["City ranking by latest AQI (synthetic demo data, worst first):"]
    for entry in ranking:
        lines.append(
            f"{entry['rank']}. {entry['city']}: AQI {entry['aqi']} "
            f"({entry['category']}) on {entry['date']}, "
            f"mean {entry['mean_aqi']}, {entry['pct_unhealthy_days']}% unhealthy days"
        )
    _emit(payload, args.json, lines)
    return 0


def _cmd_summary(args: argparse.Namespace) -> int:
    try:
        series = city_series(_dataset(), args.city)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    summary = summarize_series(series[-args.days:], label=args.city)
    payload = {
        "data_note": "Synthetic demo data, not official monitoring.",
        "summary": summary,
    }
    _emit(
        payload,
        args.json,
        [
            f"{args.city} - last {summary['days']} days (synthetic demo data)",
            f"Mean AQI {summary['mean_aqi']}, median {summary['median_aqi']}, "
            f"min {summary['min_aqi']}, max {summary['max_aqi']}",
            f"Latest: {summary['latest_aqi']} ({summary['latest_category']})",
            f"Unhealthy days: {summary['pct_unhealthy_days']}%, "
            f"longest unhealthy streak: {summary['longest_unhealthy_streak']} days, "
            f"current streak: {summary['current_unhealthy_streak']} days",
            f"Trend: {summary['trend_direction']} ({summary['trend_per_day']:+} AQI/day)",
        ],
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="air-quality-advisory",
        description="Offline AQI calculator, health advisory and forecast for Pakistan.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_aqi = sub.add_parser("aqi", help="Compute AQI from pollutant concentrations")
    p_aqi.add_argument("--pm25", type=float, help="PM2.5 ug/m3 (24h)")
    p_aqi.add_argument("--pm10", type=float, help="PM10 ug/m3 (24h)")
    p_aqi.add_argument("--no2", type=float, help="NO2 ppb (1h)")
    p_aqi.add_argument("--so2", type=float, help="SO2 ppb (1h)")
    p_aqi.add_argument("--co", type=float, help="CO ppm (8h)")
    p_aqi.add_argument("--o3", type=float, help="O3 ppm (8h)")
    p_aqi.add_argument("--json", action="store_true")
    p_aqi.set_defaults(func=_cmd_aqi)

    p_advise = sub.add_parser("advise", help="Health advisory for an AQI value")
    p_advise.add_argument("--aqi", type=float, required=True)
    p_advise.add_argument(
        "--group",
        help="general, children, elderly, respiratory, outdoor_workers",
    )
    p_advise.add_argument("--json", action="store_true")
    p_advise.set_defaults(func=_cmd_advise)

    p_forecast = sub.add_parser("forecast", help="Forecast tomorrow's AQI")
    p_forecast.add_argument(
        "--history", required=True, help="Comma-separated daily AQI, oldest first"
    )
    p_forecast.add_argument("--wind", type=float, help="Tomorrow's wind km/h")
    p_forecast.add_argument("--humidity", type=float, help="Tomorrow's humidity %")
    p_forecast.add_argument("--temp", type=float, help="Tomorrow's temperature C")
    p_forecast.add_argument("--rain", type=float, help="Tomorrow's rain mm")
    p_forecast.add_argument("--inversion", action="store_true")
    p_forecast.add_argument("--json", action="store_true")
    p_forecast.set_defaults(func=_cmd_forecast)

    p_cities = sub.add_parser("cities", help="Rank cities by latest AQI (synthetic)")
    p_cities.add_argument("--json", action="store_true")
    p_cities.set_defaults(func=_cmd_cities)

    p_summary = sub.add_parser("summary", help="Period summary for one city (synthetic)")
    p_summary.add_argument("--city", required=True)
    p_summary.add_argument("--days", type=int, default=30)
    p_summary.add_argument("--json", action="store_true")
    p_summary.set_defaults(func=_cmd_summary)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
