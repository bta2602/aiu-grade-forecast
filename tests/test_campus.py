"""Defense fixtures and fast weekly inference against the training implementation."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from grade_forecast.campus import EXAMPLES, example
from grade_forecast.engagement import summary
from grade_forecast.examples import FACTORS
from grade_forecast.model import DEFAULT_ARTIFACTS, load_bundle
from grade_forecast.uploads import (
    guess_columns,
    ongoing_courses,
    rating_forecasts,
    read_grade_file,
    transcript_history,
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

DEMO = DATA / "demo"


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
        self.assertEqual(list(EXAMPLES), ["01_early", "02_exam", "03_transcript"])
        self.assertEqual(set(EXAMPLES) | {"04_weekly"}, {p.stem for p in DEMO.glob("*.csv")})
        for key in EXAMPLES:
            builtin = example(key)
            defense = (DEMO / (key + ".csv")).read_bytes()
            self.assertNotEqual(builtin, defense)
            courses = set()
            for payload, count, mean in [(builtin, 4, 74.5), (defense, 6, 81.5)]:
                data = read_grade_file(key + ".csv", payload)
                self.assertTrue(courses.isdisjoint(data["course"]))
                courses.update(data["course"])
                marks = ["mc1", "r1"] if key == "01_early" else ["mc1", "r1", "mc2", "r2"]
                self.assertTrue(data[marks].apply(lambda col: col.astype(float).between(0, 100)).all().all())
                self.assertEqual("r2" in data, key != "01_early")
                self.assertTrue(data[list(FACTORS)].notna().all().all())
                fields = ["course", "r1", "r2", "prior_average", "other_r1"]
                history = None
                if key == "03_transcript":
                    history = transcript_history(data)
                    data = data.loc[ongoing_courses(data)]
                out = rating_forecasts(
                    data, guess_columns(data, [*fields, *FACTORS]), self.model, derived_history=history
                )
                plain = rating_forecasts(
                    data, guess_columns(data, fields), self.model, derived_history=history
                )
                self.assertTrue(np.allclose(plain["Итог"], out["Итог"]))
                self.assertEqual(len(out), count)
                self.assertEqual(out["Итог"].count(), count)
                self.assertTrue(all(d["attendance"] is not None for d in out["_study"]))
                if history is not None:
                    self.assertTrue(out["История учтена"].eq("Да").all())
                    self.assertTrue(np.allclose(out["Средний прошлых семестров"], mean))
                hits = {"01_early": 1488, "02_exam": 1834, "03_transcript": 1858}[key]
                self.assertTrue(out["Точность ±5, %"].eq(round(100 * hits / 2212, 1)).all())

    def test_study_factors(self):
        result = summary({"classes_held": 8, "absences": 2, "tasks_due": 5, "tasks_done": 4, "stress": 1})
        self.assertEqual(result["attendance"], 75)
        self.assertEqual(result["pending"], 1)
        self.assertEqual(result["tips"], ("pending", "missed", "stress"))
        self.assertEqual(summary({}), {})
        self.assertIsNone(summary({"classes_held": 0})["attendance"])
        for inputs in [
            {"stress": 2},
            {"classes_held": 2, "absences": 3},
            {"tasks_due": 1, "tasks_done": 2},
            {"study_hours": "nan"},
        ]:
            self.assertEqual(summary(inputs)["tips"], ("invalid",))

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
