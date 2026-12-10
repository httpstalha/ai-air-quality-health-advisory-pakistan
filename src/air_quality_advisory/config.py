"""Runtime configuration, read from environment variables with safe defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    """Tunable knobs for the advisory/forecast engine.

    ``ewma_alpha`` controls how fast the forecast reacts to recent days
    (higher = more weight on yesterday). ``trend_weight`` damps the
    short-term linear trend so one spike cannot explode the forecast.
    """

    random_seed: int = 42
    ewma_alpha: float = 0.50
    trend_weight: float = 0.20
    dataset_days: int = 180

    @classmethod
    def from_env(cls) -> "Settings":
        alpha = min(0.95, max(0.05, _float_env("EWMA_ALPHA", 0.50)))
        trend = min(1.0, max(0.0, _float_env("TREND_WEIGHT", 0.20)))
        return cls(
            random_seed=_int_env("RANDOM_SEED", 42),
            ewma_alpha=alpha,
            trend_weight=trend,
            dataset_days=max(30, _int_env("DATASET_DAYS", 180)),
        )


def get_settings() -> Settings:
    return Settings.from_env()
