"""Optional first-period context, empirical residual ranges and a low-grade screening experiment."""

import math

import numpy as np
from catboost import CatBoostRegressor
from sklearn.linear_model import LogisticRegression

from grade_forecast.model import FEATURES, formula_grade, score_matrix


def other_ratings(frame):
    """Same student and term, other courses only. Source records lack posting timestamps."""
    if frame.duplicated(["student", "semester", "course"]).any():
        raise ValueError("Duplicate course in the same term")
    group = frame.groupby(["student", "semester"]).r1
    n = group.transform("count") - frame.r1.notna().astype(int)
    return (group.transform("sum") - frame.r1.fillna(0)) / n.replace(0, np.nan)


def screen(train, validation, test, fields):
    # Ranking by logit uses the same intercept for all rows, so it cancels at the threshold.
    fit = LogisticRegression(C=1.0, max_iter=1000).fit(train[fields], train.final.lt(50))
    weights = fit.coef_[0]

    def scores(rows):
        return sum(rows[k].to_numpy() * float(w) for k, w in zip(fields, weights, strict=True))

    cutoff = float(np.quantile(scores(validation), 0.95, method="higher"))
    flag = scores(test) >= cutoff
    low = test.final.to_numpy() < 50
    return dict(
        weights=weights.tolist(),
        cutoff=cutoff,
        train_low=int(train.final.lt(50).sum()),
        test_n=len(test),
        test_low=int(low.sum()),
        hits=int((flag & low).sum()),
        false_alerts=int((flag & ~low).sum()),
        missed=int((~flag & low).sum()),
    )


def assess(model, rows, fields, stage):
    pred = np.clip(score_matrix(model, rows[fields].to_numpy(dtype=float)), 0, 100)
    shown = np.ones(len(rows), dtype=bool)
    if stage == "late":
        r1, r2 = rows.r1.to_numpy(), rows.r2.to_numpy()
        shown = ((r1 + r2) >= 100) & (pred >= 50)
        pred = formula_grade(r1, r2, pred)
    return np.abs(rows.final.to_numpy() - pred), shown


def fit_guidance(data, bundle, export):
    training, validation, test = (data[k].copy() for k in ("train", "validation", "test"))
    for frame in (training, validation, test):
        frame["other_r1"] = other_ratings(frame)
    context = training.dropna(subset=["other_r1"])
    params = {"depth": 4, "iterations": 250, "loss_function": "MAE"}
    cb = CatBoostRegressor(
        **params,
        random_seed=716,
        learning_rate=0.07,
        thread_count=2,
        allow_writing_files=False,
        verbose=False,
    )
    cb.fit(context[["r1", "other_r1"]].to_numpy(), context.final.to_numpy())
    context_model = {"name": "catboost", "estimator": cb, "parameters": params}
    report = {"nominal_coverage": 0.90, "context_training_rows": len(context), "models": {}}
    combined = context.dropna(subset=["prior_average"])
    combined_fields = ["r1", "prior_average", "other_r1"]
    combined_params = {"depth": 5, "iterations": 160, "loss_function": "MAE"}
    joint = None
    if "early" in bundle.get("history_stages", {}) and not combined.empty:
        estimator = CatBoostRegressor(
            **combined_params,
            random_seed=716,
            learning_rate=0.07,
            thread_count=2,
            allow_writing_files=False,
            verbose=False,
        ).fit(combined[combined_fields].to_numpy(), combined.final.to_numpy())
        joint = {"name": "catboost", "estimator": estimator, "parameters": combined_params}
        report["combined_training_rows"] = len(combined)
    for stage, rating_fields in FEATURES.items():
        alert = screen(training, validation, test, rating_fields)
        variants = [("base", bundle["stages"][stage], rating_fields)]
        if stage in bundle.get("history_stages", {}):
            variants.append(("history", bundle["history_stages"][stage], rating_fields + ["prior_average"]))
        if stage == "early":
            variants.append(("context", context_model, ["r1", "other_r1"]))
            if joint is not None:
                variants.append(("combined", joint, combined_fields))
        for variant, model, fields in variants:
            v = validation.dropna(subset=fields)
            t = test.dropna(subset=fields)
            errors, shown = assess(model, v, fields, stage)
            sample = errors[shown]
            k = min(len(sample), math.ceil((len(sample) + 1) * 0.90))
            if not k:
                raise ValueError("Missing validation grades")
            radius = float(np.sort(sample)[k - 1])
            test_error, display = assess(model, t, fields, stage)
            visible = test_error[display]
            low = t.final.to_numpy() < 50
            stats = dict(
                radius=radius,
                calibration_n=len(sample),
                test_n=len(t),
                shown_n=len(visible),
                coverage=float((visible <= radius).mean()),
                mae=float(test_error.mean()),
                validation_mae=float(errors.mean()),
                within5=int((test_error <= 5).sum()),
                low_mae=float(test_error[low].mean()) if low.any() else None,
                screen=alert,
            )
            report["models"][stage + "_" + variant] = stats
            model["guidance"] = stats
    bundle["context_early"] = {**export(context_model), "guidance": context_model["guidance"]}
    if joint is not None:
        bundle["combined_early"] = {**export(joint), "guidance": joint["guidance"]}
    return report
