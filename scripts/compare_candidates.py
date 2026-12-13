"""Compare extra CatBoost configurations on validation rows without refitting the release."""
import json
import sys
from pathlib import Path

import numpy as np

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import train
from grade_forecast.model import DEFAULT_ARTIFACTS, FEATURES, load_bundle

CONFIGS = [
    {"depth": 3, "iterations": 500, "loss_function": "MAE"},
    {"depth": 4, "iterations": 500, "loss_function": "MAE"},
    {"depth": 5, "iterations": 500, "loss_function": "MAE"},
    {"depth": 4, "iterations": 250, "loss_function": "RMSE"},
]


def compare():
    data, _, _ = train.load_data(train.PUBLIC)
    bundle = load_bundle()
    results = []
    for stage, cols in FEATURES.items():
        target = "final" if stage == "early" else "exam"
        x = data["train"][cols].to_numpy()
        y = data["train"][target].to_numpy()
        validation = data["validation"][cols].to_numpy()
        actual = data["validation"][target]
        reference = train.predict_scored(bundle["stages"][stage], validation)
        for config in CONFIGS:
            model = train.fit_model("catboost", x, y, config)
            prediction = train.predict_scored(model, validation)
            results.append({
                "stage": stage,
                "parameters": config,
                "validation_mae": float(np.abs(prediction - actual).mean()),
                "reference_mae": float(np.abs(reference - actual).mean()),
            })
    return results


if __name__ == "__main__":
    report = {
        "selection_data": "validation only",
        "decision": "Retain released models pending independent prospective AIU validation. Existing test has already been inspected.",
        "trials": compare(),
    }
    output = DEFAULT_ARTIFACTS / "improvement_trials.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["trials"], indent=2))
