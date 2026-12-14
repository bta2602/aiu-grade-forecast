"""Regression tests for optional context, uncertainty and the exam simulator."""

import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from grade_forecast.model import load_bundle, predict, predict_batch
from grade_forecast.personalization import other_ratings
from grade_forecast.planner import simulate, study_actions, journal_summary
from grade_forecast.uploads import read_grade_file, rating_forecasts, guess_columns


class PlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = load_bundle()

    def test_other_ratings_exclude_current_subject_and_other_terms(self):
        df = pd.DataFrame(
            [(1, 1, 10, 70), (1, 1, 11, 80), (1, 1, 12, 90), (1, 2, 10, 1), (2, 1, 10, 100)],
            columns=["student", "semester", "course", "r1"],
        )
        other = other_ratings(df)
        self.assertEqual(other[:3].tolist(), [85, 80, 75])
        self.assertTrue(other[3:].isna().all())
        df.at[0, "r1"] = 100
        self.assertEqual(other_ratings(df)[0], 85)
        with self.assertRaises(ValueError):
            other_ratings(pd.concat([df, df.iloc[:1]]))

    def test_context_only_early_with_or_without_prior(self):
        p = predict(self.bundle, 75, other_r1=85)
        self.assertTrue(p["context_used"])
        self.assertAlmostEqual(p["final_grade"], 78.35, places=2)
        self.assertIn("other_r1", p["explanation"]["contributions"])
        e = p["explanation"]
        self.assertAlmostEqual(e["base"] + sum(e["contributions"].values()), e["raw_prediction"])
        joint = predict(self.bundle, 75, prior_average=80, other_r1=85)
        self.assertTrue(joint["history_used"] and joint["context_used"])
        explanation = joint["explanation"]
        self.assertEqual(set(explanation["contributions"]), {"r1", "prior_average", "other_r1"})
        self.assertAlmostEqual(
            explanation["base"] + sum(explanation["contributions"].values()), joint["final_grade"]
        )
        self.assertEqual(
            predict_batch(self.bundle, [(75, None, 80, 85)])[0]["final_grade"], joint["final_grade"]
        )
        for r2, prior in [(80, None), (80, 85)]:
            self.assertEqual(
                predict(self.bundle, 75, r2, prior_average=prior, other_r1=85),
                predict(self.bundle, 75, r2, prior_average=prior),
            )
        for v in [-1, 101, float("nan"), True]:
            with self.assertRaises(ValueError):
                predict(self.bundle, 75, other_r1=v)

    def test_batch_and_file_context(self):
        df = read_grade_file("marks.csv", b"Course;R1;other_r1\n001;75;85\n002;75;bad\n003;75;\n")
        out = rating_forecasts(df, guess_columns(df, ["course", "r1", "other_r1"]), self.bundle)
        self.assertEqual(out.at[0, "Другие Р1 учтены"], "Да")
        self.assertIn("должен", out.at[1, "Статус"])
        self.assertEqual(out.at[2, "Другие Р1 учтены"], "Нет")
        self.assertAlmostEqual(out.at[0, "Итог"], predict(self.bundle, 75, other_r1=85)["final_grade"])
        self.assertEqual(out.at[2, "Итог"], predict(self.bundle, 75)["final_grade"])

    def test_range_and_screening(self):
        for row in [(0, None, None), (100, 100, 100), (75, 80, None), (75, None, None, 85)]:
            r = predict_batch(self.bundle, [row])[0]
            lo, hi = r["interval"]
            self.assertTrue(0 <= lo <= r["final_grade"] <= hi <= 100)
            self.assertTrue(0 < r["guidance"]["coverage"] <= 1)
        self.assertTrue(predict(self.bundle, 25)["review_flag"])
        self.assertFalse(predict(self.bundle, 98)["review_flag"])
        self.assertIsNone(predict(self.bundle, 35, 40)["interval"])

    def test_scenario_thresholds_and_target_rounding(self):
        self.assertEqual(simulate(75, 80, 75, 80), dict(status="estimated", final=76.5, required=83.75))
        self.assertEqual(simulate(75, 80, 83.75, 80)["final"], 80)
        self.assertEqual(simulate(50, 50, 50, 50)["required"], 50)
        self.assertIsNone(simulate(50, 50, 100, 80)["required"])
        self.assertIsNone(simulate(50, 49.99, 100, 60)["final"])
        self.assertIsNone(simulate(70, 80, 49.99, 70)["final"])
        self.assertEqual(simulate(70.01, 80, 70, 75)["required"], 75)
        with self.assertRaises(ValueError):
            simulate(75, 80, 101, 70)

    def test_weekly_summary_omits_future_and_unassessed(self):
        m = {"lab": ["90", "н.п.", "70", "н"], "lecture": ["н", "", "80", "bad"]}
        s = journal_summary(m, 3)
        self.assertEqual(s["absences"], 1)
        self.assertEqual(s["change"], 30)
        self.assertIsNone(journal_summary({"lab": ["", "", "75"]}, 3)["change"])

    def test_recommendations(self):
        tips = study_actions(
            r1=90, r2=60, missed=2, late=1, hours=3, courses=5, stress=True, motivation=True, flag=False
        )
        self.assertEqual(set(tips), {"trend", "absence", "tasks", "time", "load", "practice", "start"})

    def test_past_exam_comparison(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.selectbox(key="language").set_value("kk").run()
        app.radio(key="intl_stage").set_value("late").run()
        before = [m.value for m in app.metric]
        app.checkbox(key="plan_compare").set_value(True).run()
        app.number_input(key="plan_gap").set_value(-5.0).run()
        self.assertIn("75.50", [m.value for m in app.metric])
        app.number_input(key="plan_gap").set_value(40.0).run()
        self.assertEqual(before, [m.value for m in app.metric])
        app.number_input(key="plan_gap").set_value(-30.0).run()
        self.assertEqual(before, [m.value for m in app.metric])
        self.assertFalse(app.exception)

    def test_plan_answers_never_change_predictions(self):
        for lang in ("ru", "kk", "en"):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
            ).run()
            if lang == "ru":
                app.radio(key="section_nav").set_value("Ручной ввод").run()
            else:
                app.selectbox(key="language").set_value(lang).run()
            app.number_input(key="other_r1").set_value(85.0).run()
            before = [m.value for m in app.metric]
            self.assertTrue(before)
            app.checkbox(key="plan_stress").set_value(True).run()
            app.checkbox(key="plan_fatigue").set_value(True).run()
            app.number_input(key="plan_missed").set_value(2).run()
            self.assertEqual(before, [m.value for m in app.metric])
            self.assertFalse(app.exception)
            app.slider(key="plan_exam").set_value(30).run()
            self.assertFalse(app.exception)
            self.assertIn("—", [m.value for m in app.metric])
