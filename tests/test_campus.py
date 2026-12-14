"""Defense fixtures and fast weekly inference against the training implementation."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from grade_forecast.campus import DEMO, EXAMPLES, example
from grade_forecast.model import DEFAULT_ARTIFACTS, load_bundle
from grade_forecast.uploads import (
    guess_columns,
    rating_forecasts,
    read_grade_file,
    transcript_history,
    weekly_forecasts,
)
from grade_forecast.validation import (
    COMPONENT_WEIGHTS,
    DATA,
    compare_transcript,
    fitted_scores,
    mark_features,
    predict_weekly,
)
from scripts.build_demos import build


class CampusTests(unittest.TestCase):
    def test_optional_transcript_context(self):
        from grade_forecast.uploads import transcript_context

        f = read_grade_file(
            "test.csv",
            b"course;semester;r1;status;final_grade\na;1;70;completed;81\nb;1;80;completed;83\nc;2;90;in_progress;\nd;2;bad;in_progress;",
        )
        mapping = guess_columns(f, ["course", "r1"])
        grades = transcript_context(f, mapping)
        self.assertEqual(grades.iloc[:2].tolist(), [80, 70])
        self.assertTrue(pd.isna(grades.iloc[2]))
        with self.assertRaises(ValueError):
            transcript_context(f.assign(student_id=["x", "y", "x", "x"]), mapping)
        with self.assertRaises(ValueError):
            transcript_context(f.assign(course=["a", "a", "c", "d"]), mapping)

    @classmethod
    def setUpClass(cls):
        cls.model = load_bundle()
        cls.weekly = json.loads((DEFAULT_ARTIFACTS / "weekly.json").read_text("utf8"))

    def test_weekly_parity_all_horizons(self):
        data = pd.read_csv(DATA / "kz_java_15_weeks.csv").merge(
            pd.read_csv(DATA / "kz_java_assignments.csv"), on="student_id"
        )
        for horizon in self.weekly["horizons"]:
            week = horizon["week"]
            data.loc[0, "lecture_week_01"] = np.nan
            data.loc[1, "lab_week_01"] = 0
            features, _, n = mark_features(data, week)
            expected = fitted_scores(horizon["predictor"], features)
            for i, row in data.iterrows():
                marks = {
                    key: [row[f"{key}_week_{j:02}"] for j in range(1, week + 1)] for key in COMPONENT_WEIGHTS
                }
                result = predict_weekly(
                    self.weekly, week, marks, row.MC1 if week >= 7 else None, row.MC2 if week >= 15 else None
                )
                self.assertEqual(result["observations"], n[i])
                if n[i]:
                    self.assertAlmostEqual(expected[i], result["prediction"], places=10)
                else:
                    self.assertIsNone(result["prediction"])

    def test_demo_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            for name in EXAMPLES:
                self.assertEqual(
                    (Path(tmp) / (name + ".csv")).read_bytes(), (DEMO / (name + ".csv")).read_bytes()
                )

    def test_demo_uploads(self):
        for key, size, ready in zip(EXAMPLES, [6, 6, 18, 4, 8, 5000], [6, 6, 18, 4, 4, 4796], strict=True):
            data = read_grade_file(key + ".csv", example(key))
            if key == "04_weekly":
                fields = ["course", "week", *COMPONENT_WEIGHTS, "mc1", "mc2"]
                for week in (3, 7, 15):
                    out = weekly_forecasts(data, guess_columns(data, fields), self.weekly, week)
                    self.assertEqual(out["Итог"].count(), 4)
            else:
                fields = ["course", "r1", "r2", "prior_average", "other_r1"]
                hist = transcript_history(data) if key == "03_transcript" else None
                out = rating_forecasts(data, guess_columns(data, fields), self.model, derived_history=hist)
                if hist is not None:
                    self.assertTrue(out["История учтена"].tail(6).eq("Да").all())
                    self.assertTrue(out["Другие Р1 учтены"].tail(6).eq("Да").all())
                    self.assertTrue(np.allclose(out["Средний прошлых семестров"].tail(6), 81.5))
                if key == "05_checks":
                    self.assertEqual(out["Дисциплина"].iloc[:2].tolist(), ["001", "1E3"])
            self.assertEqual(len(out), size)
            if ready is not None:
                self.assertEqual(out["Итог"].count(), ready, key)

    def test_transcript_excludes_future_terms_and_current_answers(self):
        columns = ["course_id", "semester", "r1", "r2", "exam_score", "final_grade"]
        df = pd.DataFrame(
            [[1, 1, 70, 80, 90, 81], [2, 1, 72, 80, 83, 79], [3, 2, 83, 90, 95, 90], [4, 2, 70, 72, 68, 70]],
            columns=columns,
        )
        df["status"] = "completed"
        before = compare_transcript(df, self.model)["early"]
        df.loc[2:, ["r2", "exam_score", "final_grade"]] = 0
        after = compare_transcript(df, self.model)["early"]
        self.assertEqual(before["semesters"]["1"], after["semesters"]["1"])
        self.assertEqual(before["with_both_inputs"]["current"]["n"], 2)
        self.assertAlmostEqual(
            after["semesters"]["2"]["current"]["bias"] - before["semesters"]["2"]["current"]["bias"],
            80,
            places=3,
        )
