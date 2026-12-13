"""What-if calculations are kept separate from the fitted grade models."""

from decimal import ROUND_CEILING, Decimal
from statistics import mean, pstdev

import pandas as pd

from grade_forecast.model import _validate_grade
from grade_forecast.validation import weekly_scores


def journal_summary(marks, week):
    """Descriptive only. Compare each activity with itself across two time windows."""
    frame = pd.DataFrame(marks).iloc[:week]
    absent = sum(str(v).strip().lower() == "н" for v in frame.to_numpy().flat)
    scores = weekly_scores(frame)
    observations = scores.stack().tolist()
    changes = []
    for column in scores:
        first = scores[column].iloc[: week // 2].dropna()
        last = scores[column].iloc[week // 2 :].dropna()
        if len(first) and len(last):
            changes.append(float(last.mean() - first.mean()))
    return {
        "absences": absent,
        "spread": pstdev(observations) if len(observations) > 1 else None,
        "change": mean(changes) if changes else None,
    }


def simulate(r1, r2, exam, goal):
    """Return the minimum exam score in hundredths and a conditional final score."""
    a, b, e, g = [Decimal(str(_validate_grade(x))) for x in (r1, r2, exam, goal)]
    if a + b < 100:
        return {"status": "rating_below_50", "final": None, "required": None}
    base = (a + b) * Decimal("0.30")
    weight = Decimal("0.40")
    required = max(Decimal(50), (g - base) / weight).quantize(Decimal(".01"), rounding=ROUND_CEILING)
    return {
        "status": "exam_below_50" if e < 50 else "estimated",
        "final": float(base + e * weight) if e >= 50 else None,
        "required": float(required) if required <= 100 else None,
    }


def study_actions(*, r1, r2, missed, late, hours, courses, stress, motivation, flag, fatigue=False):
    """Transparent planning rules. Never feed self-reported circumstances into inference."""
    tips = []
    if flag or r1 < 50 or (r2 is not None and (r1 + r2) < 100):
        tips.append("check")
    if r2 is not None and r2 < r1:
        tips.append("trend")
    if missed:
        tips.append("absence")
    if late:
        tips.append("tasks")
    if stress:
        tips.append("practice")
    if motivation:
        tips.append("start")
    if fatigue:
        tips.append("break")
    if hours is not None:
        tips.append("time" if hours > 0 else "busy")
    if courses is not None and courses > 1:
        tips.append("load")
    if not tips:
        tips.append("review")
    return tips
