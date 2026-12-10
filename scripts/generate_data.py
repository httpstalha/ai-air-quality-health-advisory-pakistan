"""Regenerate the bundled synthetic dataset: data/air_quality_daily.csv."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from air_quality_advisory.config import get_settings  # noqa: E402
from air_quality_advisory.data import generate_dataset, write_csv  # noqa: E402


def main() -> int:
    settings = get_settings()
    rows = generate_dataset(days=settings.dataset_days, seed=settings.random_seed)
    out = Path(__file__).resolve().parents[1] / "data" / "air_quality_daily.csv"
    write_csv(rows, out)
    print(f"Wrote {len(rows)} synthetic rows to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
