# 🌫️ AI Air Quality Health Advisory — Pakistan

[![CI](https://github.com/httpstalha/ai-air-quality-health-advisory-pakistan/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/ai-air-quality-health-advisory-pakistan/actions/workflows/ci.yml)

An **offline, explainable air-quality advisory tool** for Pakistani cities facing winter smog. Enter pollutant concentrations (PM2.5, PM10, NO2, SO2, CO, O3) and get the **US EPA-style AQI** with the dominant pollutant, the health category and colour, and practical guidance — mask, indoor air, school, exercise — in **English and Roman Urdu**, tailored for the general public, children, elderly people, asthma/respiratory patients, and outdoor workers. It also **forecasts tomorrow's AQI** from recent days plus expected weather, ranks cities, and summarises unhealthy-day streaks.

The core is **pure Python (standard library only)**: EPA breakpoint interpolation, an EWMA + damped-trend + weather-adjustment forecast, and a seeded synthetic dataset. No external APIs, no API keys, no downloads — it runs on modest hardware, fully offline.

> ⚠️ **Honesty first:** the bundled city dataset is **synthetic and template-generated** — it imitates the shape of Pakistan's smog problem so the logic can be demonstrated and evaluated offline. It is **not official monitoring data**, and the forecast numbers below measure behaviour on that synthetic data only. The health guidance is **general public-health information, not medical advice**: consult a doctor for personal health decisions and follow official local advisories (provincial EPA / PDMA smog alerts).

## Table of contents

- [The problem](#the-problem)
- [Features](#features)
- [How it works](#how-it-works)
- [Quickstart](#quickstart)
- [API](#api)
- [CLI](#cli)
- [Evaluation](#evaluation)
- [Project structure](#project-structure)
- [Tech stack](#tech-stack)
- [Limitations and roadmap](#limitations-and-roadmap)
- [Author](#author)

## The problem

Every winter, Lahore, Faisalabad, Multan, Peshawar and other cities disappear into smog. AQI numbers circulate on social media — "AQI 320 today" — but most people don't know what the number means, whether children should go to school, whether a morning walk or cricket match is safe, whether a surgical mask helps (for PM2.5, barely), or whether tomorrow will be better or worse. Sensitive people — children, elderly parents, asthma patients, rickshaw drivers and labourers who work outdoors all day — carry the highest risk and usually get the least usable guidance.

This project turns a raw number into a decision:

- **What is the AQI?** Computed properly from pollutant concentrations using the standard EPA breakpoint tables, with the dominant pollutant identified.
- **What should I do?** Category guidance in English + Roman Urdu, per group, covering masks (N95/KN95 fit), indoor air, school/PE, and outdoor work.
- **What about tomorrow?** An explainable next-day forecast — recent trend plus wind, rain, humidity, cold/inversion effects — with a confidence band and the reasons spelled out.
- **How bad has it been?** City comparison/ranking and period summaries: mean AQI, % unhealthy days, longest unhealthy streak.

## Features

| Feature | Detail |
|---|---|
| EPA AQI engine | Sub-indices for PM2.5, PM10, NO2, SO2, CO, O3 via standard breakpoint interpolation, EPA truncation rules, 500 cap with "beyond AQI" flag, dominant pollutant |
| Health advisory | All 6 EPA categories (Good → Hazardous) with colour, headline, mask/indoor/school guidance in English + Roman Urdu |
| Per-group guidance | General public, children, elderly, asthma/respiratory patients, outdoor workers |
| Next-day forecast | EWMA base + damped linear trend + documented weather adjustment (wind dispersion, rain washout, humidity, cold inversion, heat), confidence band, explanation factors in English + Roman Urdu |
| City ranking & summaries | Rank 8 Pakistani cities worst-first; mean/median/max, % unhealthy and very-unhealthy days, unhealthy streaks, trend direction |
| Synthetic dataset | Seeded, deterministic generator: 8 cities × 180 days with winter smog seasonality, monsoon washout, AR(1) episodes (`data/air_quality_daily.csv`, 1,440 rows) |
| Three interfaces | FastAPI REST API, Streamlit dashboard, argparse CLI with `--json` output |
| Tested & evaluated | 113 automated tests; rolling-origin holdout evaluation vs a persistence baseline |

## How it works

```mermaid
flowchart LR
    A["Pollutant readings<br/>PM2.5 PM10 NO2 SO2 CO O3"] --> B["EPA sub-index<br/>breakpoint interpolation"]
    B --> C["Overall AQI<br/>max sub-index + dominant pollutant"]
    C --> D["Category + colour<br/>Good to Hazardous"]
    D --> E["Health advisory<br/>English + Roman Urdu, per group"]
    F["Recent daily AQI<br/>+ tomorrow weather"] --> G["EWMA + damped trend<br/>+ weather adjustment"]
    G --> H["Tomorrow forecast<br/>range + reasons"]
```

### AQI calculation

For each pollutant, the concentration is truncated to the EPA-specified precision (PM2.5/CO to 1 decimal, O3 to 3 decimals, PM10/NO2/SO2 to whole numbers), then linearly interpolated inside its breakpoint band:

```text
I = ((I_high - I_low) / (BP_high - BP_low)) * (C - BP_low) + I_low
```

The overall AQI is the **maximum** sub-index; that pollutant is the dominant pollutant. Example: PM2.5 = 148 µg/m³ and PM10 = 230 µg/m³ gives sub-indices 199 and 138, so **AQI 199 (Unhealthy, Red), dominant pollutant PM2.5**.

| AQI | Category | Colour | Roman Urdu |
|---|---|---|---|
| 0–50 | Good | Green | Achi hawa |
| 51–100 | Moderate | Yellow | Darmiyani hawa |
| 101–150 | Unhealthy for Sensitive Groups | Orange | Hassas logon ke liye nuqsan deh |
| 151–200 | Unhealthy | Red | Sehat ke liye nuqsan deh |
| 201–300 | Very Unhealthy | Purple | Bohat zyada nuqsan deh |
| 301–500 | Hazardous | Maroon | Khatarnak hawa |

Units/averaging: PM2.5 and PM10 in µg/m³ (24h), NO2 and SO2 in ppb (1h), CO in ppm (8h), O3 in ppm (8h; the two highest bands use the EPA 1h O3 breakpoints, as 8h O3 has none above 0.200 ppm).

### Forecast

Tomorrow's AQI = `(EWMA of recent days + damped trend) × weather factor`, where:

- **EWMA** (α = 0.50) weights yesterday most without letting one freak day dominate.
- **Trend** is the least-squares slope over the last 7 days, damped by 0.20 and clamped.
- **Weather factor** (clamped to 0.55–1.45) uses documented coefficients: wind above 8 km/h disperses (−1.2%/km/h, max −30%), calm air traps (+1.5%/km/h of calm, max +12%), rain washes out (−4%/mm, max −35%), humidity above 70% thickens smog (+0.4%/point, max +12%), cold still mornings below 12 °C favour inversion (+0.8%/°C, max +12%), extreme heat adds ozone/dust pressure, and a reported inversion adds +10%.
- **Confidence band** widens with recent day-to-day jumpiness.

Every forecast lists its reasons, e.g. *"Calm air (4 km/h) traps pollution (+6%)"* / *"Thahri hui hawa (4 km/h) pollution ko rok legi (+6%)"*.

## Quickstart

```bash
git clone https://github.com/httpstalha/ai-air-quality-health-advisory-pakistan.git
cd ai-air-quality-health-advisory-pakistan
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Tests (plain pytest from the repo root, exactly like CI)
python -m pytest -q

# Regenerate the synthetic dataset
python scripts/generate_data.py

# API  -> http://localhost:8000/docs
PYTHONPATH=src uvicorn air_quality_advisory.api:app --reload

# Streamlit dashboard -> http://localhost:8501
streamlit run app.py

# Or with Docker
docker compose up --build
```

Configuration is via environment variables (see `.env.example`): `RANDOM_SEED`, `EWMA_ALPHA`, `TREND_WEIGHT`, `DATASET_DAYS`. All have safe defaults; no API keys are needed.

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Service status |
| `GET /categories` | The 6 AQI bands with colours and headlines |
| `POST /aqi` | AQI + sub-indices + dominant pollutant from concentrations |
| `POST /advise` | Health advisory for an AQI value (optional `group`) |
| `POST /forecast` | Next-day forecast from `history` + optional `weather` |
| `GET /cities` | Supported cities |
| `GET /cities/ranking` | Cities ranked worst-first by latest AQI (synthetic) |
| `GET /cities/{city}/latest` | Latest synthetic reading + advisory |
| `GET /cities/{city}/summary?days=30` | Period summary + tomorrow's forecast (synthetic) |

```bash
curl -X POST http://localhost:8000/aqi \
  -H "Content-Type: application/json" \
  -d '{"pm25": 148, "pm10": 230, "no2": 65}'
# {"aqi": 199, "category": "Unhealthy", "colour": "Red",
#  "dominant_pollutant": "pm25", "sub_indices": {"pm25": 199, "pm10": 138, "no2": 63}, ...}

curl -X POST http://localhost:8000/forecast \
  -H "Content-Type: application/json" \
  -d '{"history": [180, 210, 240, 265],
       "weather": {"wind_kmh": 4, "humidity_pct": 82, "temp_c": 9}}'
```

## CLI

```bash
PYTHONPATH=src python -m air_quality_advisory.cli aqi --pm25 148 --pm10 230
# AQI: 199 (Unhealthy, Red)
# Dominant pollutant: PM25
# Advice: Everyone may begin to feel health effects...
# Mashwara: Har kisi ko sehat par asar mehsoos ho sakta hai...

PYTHONPATH=src python -m air_quality_advisory.cli advise --aqi 265 --group children
PYTHONPATH=src python -m air_quality_advisory.cli forecast \
  --history 180,210,240,265 --wind 4 --humidity 82 --temp 9
PYTHONPATH=src python -m air_quality_advisory.cli cities
PYTHONPATH=src python -m air_quality_advisory.cli summary --city Lahore --days 30
```

Add `--json` to any subcommand for machine-readable output.

## Evaluation

`python eval/run_eval.py` runs a **rolling-origin holdout** on the synthetic series: for each of the 8 cities, each of the last 60 days is forecast from the preceding 21 days plus that day's weather (as a weather forecast would provide), and compared with a naive **persistence baseline** ("tomorrow = today"). Results (480 forecasts):

| Metric | This model | Persistence baseline |
|---|---|---|
| MAE (AQI points) | **28.97** | 31.11 |
| RMSE (AQI points) | **43.83** | 48.86 |
| Category accuracy | 59.0% | 61.0% |
| Confidence-band coverage | 71.2% | — |

That is a **6.9% MAE and 10.3% RMSE improvement** over persistence. Honestly noted: exact category accuracy is slightly *below* persistence on this synthetic series — the model moves toward the expected value, which helps average error but sometimes crosses a category boundary that persistence happens to stay inside. These numbers describe behaviour on synthetic data only; they are **not real-world forecast accuracy**, and real deployment would need real monitoring data and local validation.

## Project structure

```text
ai-air-quality-health-advisory-pakistan/
├── app.py                          # Streamlit dashboard
├── data/air_quality_daily.csv      # Synthetic dataset (8 cities x 180 days)
├── eval/run_eval.py                # Rolling-origin holdout evaluation
├── scripts/generate_data.py        # Regenerate the synthetic dataset
├── src/air_quality_advisory/
│   ├── aqi.py                      # EPA breakpoints + sub-index interpolation
│   ├── advisory.py                 # Health guidance, English + Roman Urdu
│   ├── forecast.py                 # EWMA + trend + weather forecast, summaries
│   ├── data.py                     # Seeded synthetic data generator
│   ├── schemas.py                  # Pydantic request/response models
│   ├── config.py                   # Environment-based settings
│   ├── api.py                      # FastAPI app
│   └── cli.py                      # Command-line interface
├── tests/                          # 113 tests (aqi, advisory, forecast, data, api, cli)
├── Dockerfile / docker-compose.yml
├── pyproject.toml / requirements.txt
└── .github/workflows/ci.yml
```

## Tech stack

- **Core:** Python 3.12, standard library only (no scikit-learn, no external APIs)
- **API:** FastAPI + Pydantic, served by Uvicorn
- **UI:** Streamlit
- **Tests:** pytest (113 tests), GitHub Actions CI
- **Packaging:** Docker + docker-compose

## Limitations and roadmap

- **Synthetic data only.** City readings, rankings and summaries demonstrate the workflow; they are not measurements. A real deployment needs a feed from official monitors or calibrated low-cost sensors, with quality control.
- **Not medical advice.** Guidance follows general EPA category descriptions. Personal decisions (medication, school closure, work stoppage) belong to doctors, schools, employers and official advisories.
- **Forecast is deliberately simple.** EWMA + trend + hand-set weather coefficients will not capture emission changes, crop-burning events, or frontal systems. Roadmap: train on real multi-year data (gradient boosting / sequence models), ingest a weather forecast API, and add hourly NowCast-style AQI.
- **Pakistan-specific AQI?** This uses US EPA breakpoints for familiarity and comparability; adding Pakistan NEQS-based bands as an option is a natural extension.
- **Roadmap ideas:** WhatsApp/SMS morning advisory in Roman Urdu, school-closure decision helper, indoor-vs-outdoor purifier sizing, Urdu-script and Sindhi/Pashto translations.

## Author

**Muhammad Talha Mazhar** — building AI & automation projects with Python.
GitHub: [@httpstalha](https://github.com/httpstalha)

## License

MIT — see [LICENSE](LICENSE).
