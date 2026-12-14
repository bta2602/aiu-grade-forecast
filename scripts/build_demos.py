"""Rebuild the rating and weekly defense CSV files without reading student records."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from grade_forecast.examples import SCENARIOS, example_bytes, weekly_bytes


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "04_weekly.csv").write_bytes(weekly_bytes(defense=True))
    for scenario in SCENARIOS:
        (folder / f"{scenario}.csv").write_bytes(example_bytes(scenario, defense=True))


if __name__ == "__main__":
    build(ROOT / "datasets" / "demo")
