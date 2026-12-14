"""Checks for gradebook validation, localized outputs and per-session form values."""

import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from grade_forecast.model import load_bundle
from grade_forecast.uploads import (
    guess_columns,
    rating_forecasts,
    read_grade_file,
    transcript_context,
)


def app():
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=25).run()


class GradebookRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = load_bundle()

    def test_other_r1_validated_even_when_not_used(self):
        data = read_grade_file(
            "cases.csv", b"course;r1;r2;other_r1\na;75;80;abc\nb;75;80;150\nc;75;80;99\nd;75;80;"
        )
        mapping = guess_columns(data, ["course", "r1", "r2", "other_r1"])
        result = rating_forecasts(data, mapping, self.bundle)
        self.assertTrue(result["Итог"].iloc[:2].isna().all())
        self.assertTrue(result["Статус"].iloc[:2].str.contains("других предметов").all())
        self.assertEqual(result["Итог"].iloc[2], result["Итог"].iloc[3])
        self.assertEqual(result["Другие Р1 учтены"].iloc[2], "Нет")

    def test_invalid_transcript_rows_do_not_pollute_other_subjects(self):
        frame = read_grade_file(
            "context.csv",
            b"course;r1;semester;status;final_grade\na;70;2;in_progress;\n;99;2;in_progress;\n;91;2;in_progress;\nb;bad;2;in_progress;\nc;85;2;in_progress;",
        )
        mapping = guess_columns(frame, ["r1", "course"])
        other = transcript_context(frame, mapping)
        self.assertEqual(other.iloc[0], 85)
        self.assertEqual(other.iloc[-1], 70)
        self.assertTrue(other.iloc[1:3].isna().all())
        result = rating_forecasts(
            frame.assign(other=other.fillna("")), dict(mapping, other_r1="other"), self.bundle
        )
        self.assertEqual(result["Итог"].count(), 2)
        self.assertIn("название дисциплины", result["Статус"].iloc[1])

    def test_status_only_filter_and_manual_mapping_precedence(self):
        content = b"course;status;r1;study_hours\na;completed;72;62\nb;in_progress;80;75"
        with patch("grade_forecast.localized_ui.upload_choices", return_value=("data.csv", content, None)):
            ui = app()
            self.assertEqual(ui.dataframe[0].value["Дисциплина"].tolist(), ["b"])
            next(c for c in ui.checkbox if c.key.startswith("current_")).uncheck().run()
            self.assertEqual(len(ui.dataframe[0].value), 2)
            r1 = next(c for c in ui.selectbox if c.key.startswith("map_False_r1_"))
            self.assertNotIn("study_hours", r1.options)
            r1.set_value("study_hours").run()
            self.assertFalse(ui.error)
            self.assertFalse(ui.exception)
            self.assertAlmostEqual(ui.dataframe[0].value["Итог"].iloc[-1], 78, places=1)

    def test_demo_grades_follow_the_selected_period(self):
        ui = app()
        marks = ["РК1", "Р1", "РК2", "Р2"]
        for scenario in ("01_early", "02_exam", "03_transcript"):
            ui.selectbox(key="demo_scenario").set_value(scenario).run()
            table = ui.dataframe[0].value
            expected = marks[:2] if scenario == "01_early" else marks
            self.assertEqual([key for key in marks if key in table], expected)
            self.assertTrue(table[expected].notna().all().all())
        self.assertEqual(table[marks].iloc[0].tolist(), [85, 83, 92, 89])
        self.assertFalse(any(c.key.startswith("derive_context_") for c in ui.checkbox))
        next(c for c in ui.checkbox if c.key.startswith("early_only_")).check().run()
        self.assertNotIn("Р2", ui.dataframe[0].value)
        self.assertTrue(any(c.key.startswith("derive_context_") for c in ui.checkbox))
        next(c for c in ui.checkbox if c.key.startswith("early_only_")).uncheck().run()
        self.assertEqual(ui.dataframe[0].value[marks].iloc[0].tolist(), [85, 83, 92, 89])

    def test_retention_and_scenario_recalculation(self):
        ui = app()
        ui.selectbox(key="demo_scenario").set_value("02_exam").run()
        ui.button(key="nav_manual").click().run()
        ui.number_input(key="intl_r1").set_value(68.0).run()
        self.assertEqual(ui.slider(key="plan_r2").value, 68)
        ui.slider(key="plan_r2").set_value(94).run()
        ui.number_input(key="plan_hours").set_value(0.2).run()
        ui.number_input(key="plan_courses").set_value(100).run()
        self.assertTrue(any("меньше минуты" in m.value for m in ui.markdown))
        ui.button(key="nav_weekly").click().run()
        ui.radio(key="intl_week").set_value(15).run()
        ui.number_input(key="mc2").set_value(83.0).run()
        ui.button(key="nav_upload").click().run()
        self.assertEqual(ui.selectbox(key="demo_scenario").value, "02_exam")
        ui.button(key="nav_manual").click().run()
        self.assertEqual(ui.number_input(key="intl_r1").value, 68)
        self.assertEqual(ui.slider(key="plan_r2").value, 94)
        ui.number_input(key="intl_r1").set_value(77.0).run()
        self.assertEqual(ui.slider(key="plan_r2").value, 77)
        ui.button(key="nav_weekly").click().run()
        self.assertEqual(ui.radio(key="intl_week").value, 15)
        self.assertEqual(ui.number_input(key="mc2").value, 83)
        self.assertFalse(ui.exception)

    def test_journal_survives_horizon_and_language_changes(self):
        ui = app()
        ui.button(key="nav_weekly").click().run()
        ui.session_state["editor_3"] = {
            "edited_rows": {0: {"lecture": "81"}},
            "added_rows": [],
            "deleted_rows": [],
        }
        ui.run()
        self.assertEqual(ui.session_state["_journal"].iloc[0, 0], "81")
        ui.radio(key="intl_week").set_value(7).run()
        ui.selectbox(key="language").set_value("en").run()
        ui.button(key="nav_manual").click().run()
        ui.button(key="nav_weekly").click().run()
        self.assertEqual(ui.session_state["_journal"].iloc[0, 0], "81")
        self.assertFalse(ui.exception)
