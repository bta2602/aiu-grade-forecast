"""Inference shared by the dashboard, public evaluation and local AIU check."""

import base64
import json
import math
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor, Pool

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARTIFACTS = ROOT / "artifacts"
FEATURES = {"early": ["r1"], "late": ["r1", "r2"]}


def load_bundle(path=DEFAULT_ARTIFACTS):
    """Read one self-contained model file, without deserializing Python objects."""
    return decode_bundle((Path(path) / "forecast.json").read_bytes())


def decode_bundle(content: bytes):
    bundle = json.loads(content)
    if bundle["version"] != 1:
        raise ValueError("Неподдерживаемая версия обученной модели")
    models = [*bundle["stages"].values(), *bundle.get("history_stages", {}).values()]
    models.extend(bundle[k] for k in ("context_early", "combined_early") if k in bundle)
    for model in models:
        if model["name"] == "catboost":
            model["estimator"] = CatBoostRegressor().load_model(blob=base64.b64decode(model.pop("cbm")))
    return bundle


def score_matrix(model, x):
    """Raw predictions for a rectangular numeric array in FEATURES order."""
    if model["name"] == "catboost":
        return np.asarray(model["estimator"].predict(x, thread_count=1), dtype=float)
    return np.asarray(x) @ np.asarray(model["weights"]) + model["intercept"]


def formula_grade(r1, r2, exam):
    return 0.30 * r1 + 0.30 * r2 + 0.40 * exam


def _validate_grade(value):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("Балл должен быть числом от 0 до 100")
    try:
        grade = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Балл должен быть числом от 0 до 100") from exc
    if not math.isfinite(grade) or not 0 <= grade <= 100:
        raise ValueError("Балл должен быть числом от 0 до 100")
    return grade


def _inputs(bundle, r1, r2, prior_average, other_r1=None):
    stage = "early" if r2 is None else "late"
    values = [_validate_grade(r1)]
    if r2 is not None:
        values.append(_validate_grade(r2))
    history_used = prior_average is not None and stage in bundle.get("history_stages", {})
    if prior_average is not None:
        prior_average = _validate_grade(prior_average)
    if history_used:
        values.append(prior_average)
    if other_r1 is not None:
        value = _validate_grade(other_r1)
        variant = "combined" if history_used else "context"
        if r2 is None and f"{variant}_early" in bundle:
            values.append(value)
            return stage, variant, values
    return stage, "history" if history_used else "base", values


def _model(bundle, stage, variant):
    if variant in ("context", "combined"):
        return bundle[f"{variant}_early"]
    return bundle["history_stages" if variant == "history" else "stages"][stage]


def _outcome(stage, variant, model, values, raw):
    estimate = min(max(float(raw), 0.0), 100.0)
    exam, formula, final = None, None, estimate
    status = "estimated"
    if stage == "late":
        exam = estimate
        formula = formula_grade(values[0], values[1], exam)
        if (values[0] + values[1]) / 2 < 50:
            status = "rating_below_50"
        elif exam < 50:
            status = "exam_below_50"
        final = formula if status == "estimated" else None
    interval = None
    guidance = model.get("guidance")
    if guidance and final is not None:
        radius = guidance["radius"]
        interval = [max(0.0, final - radius), min(100.0, final + radius)]
    flag = None
    if guidance:
        risk = guidance["screen"]
        ratings = values[: len(FEATURES[stage])]
        score = sum(a * b for a, b in zip(risk["weights"], ratings, strict=True))
        flag = score >= risk["cutoff"]
    return {
        "stage": stage,
        "model": model["name"],
        "status": status,
        "history_used": variant in ("history", "combined"),
        "context_used": variant in ("context", "combined"),
        "interval": interval,
        "review_flag": flag,
        "guidance": guidance,
        "final_grade": final,
        "exam_score": exam,
        "formula_grade": formula,
    }


def predict_batch(bundle, records):
    """Score (r1, r2, prior_average[, other_r1]) rows in order without computing SHAP."""
    groups = {}
    results = []
    for record in records:
        stage, variant, values = _inputs(bundle, *record)
        groups.setdefault((stage, variant), []).append((len(results), values))
        results.append(None)
    for (stage, variant), rows in groups.items():
        model = _model(bundle, stage, variant)
        scores = score_matrix(model, np.asarray([values for _, values in rows], dtype=float))
        for (index, values), raw in zip(rows, scores, strict=True):
            results[index] = _outcome(stage, variant, model, values, raw)
    return results


def predict(bundle, r1, r2=None, *, prior_average=None, other_r1=None):
    """Explain the raw final grade at the early stage and the raw exam score at the late stage."""
    stage, variant, values = _inputs(bundle, r1, r2, prior_average, other_r1)
    names = (
        FEATURES[stage]
        + {
            "history": ["prior_average"],
            "context": ["other_r1"],
            "combined": ["prior_average", "other_r1"],
            "base": [],
        }[variant]
    )
    x = np.array([values], dtype=float)
    model = _model(bundle, stage, variant)
    raw = float(score_matrix(model, x)[0])
    if model["name"] == "catboost":
        shap = model["estimator"].get_feature_importance(Pool(x), type="ShapValues", thread_count=1)[0]
        base, effects = float(shap[-1]), shap[:-1]
    else:
        weights = np.array(model["weights"])
        center = np.array(model["center"])
        base = float(model["intercept"] + weights @ center)
        effects = weights * (x[0] - center)
    return {
        **_outcome(stage, variant, model, values, raw),
        "explanation": {
            "target": "final_grade" if stage == "early" else "exam_score",
            "base": base,
            "contributions": dict(zip(names, map(float, effects))),
            "raw_prediction": raw,
        },
    }
