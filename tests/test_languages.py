"""End-to-end checks of both localized interfaces and Kazakh gradebook columns."""

import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from grade_forecast import localized_ui
from grade_forecast.uploads import guess_columns, results_csv


class LanguageTests(unittest.TestCase):
    def test_localized_forecasts_and_uploads(self):
        for language, week, attendance in [
            ("ru", "Неделя", "Посещаемость, %"),
            ("kk", "Апта", "Қатысу, %"),
            ("en", "Week", "Attendance, %"),
        ]:
            with self.subTest(language=language):
                app = AppTest.from_file(
                    str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
                ).run()
                app.selectbox(key="language").set_value(language).run()
                app.button(key="nav_manual").click().run()
                app.radio(key="intl_stage").set_value("late").run()
                self.assertFalse(app.exception)
                self.assertTrue(
                    any(("78.44" if language == "en" else "78,44") in m.value for m in app.metric)
                )
                app.button(key="nav_upload").click().run()
                for scenario in ("01_early", "02_exam", "03_transcript"):
                    app.selectbox(key="demo_scenario").set_value(scenario).run()
                    self.assertFalse(app.exception)
                    self.assertFalse(app.error)
                    self.assertEqual(len(app.dataframe[0].value), 4)
                    self.assertIn(attendance, app.dataframe[0].value)
                app.button(key="nav_weekly").click().run()
                self.assertFalse(app.exception)
                app.button(key="nav_quality").click().run()
                app.radio(key="intl_eval_stage").set_value("late").run()
                self.assertFalse(app.exception)
                self.assertTrue(any(week in table.value for table in app.dataframe))

    def test_language_switch_preserves_values(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.button(key="nav_manual").click().run()
        app.radio(key="intl_stage").set_value("late").run()
        app.number_input(key="intl_r1").set_value(63.0).run()
        app.number_input(key="intl_r2").set_value(91.0).run()
        for lang in ("kk", "en", "ru"):
            app.selectbox(key="language").set_value(lang).run()
            self.assertEqual(app.radio(key="intl_stage").value, "late")
            self.assertEqual(app.number_input(key="intl_r1").value, 63)
            self.assertEqual(app.number_input(key="intl_r2").value, 91)
            self.assertFalse(app.exception)

    def test_language_switch_preserves_demo_and_theme(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.selectbox(key="demo_scenario").set_value("03_transcript").run()
        app.button(key="theme_icon").click().run()
        app.button(key="fold_desktop").click().run()
        expected = app.dataframe[0].value["Итог"].tolist()
        for lang, grade in (("en", "Final"), ("kk", "Қорытынды"), ("ru", "Итог")):
            app.selectbox(key="language").set_value(lang).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox(key="demo_scenario").value, "03_transcript")
            self.assertEqual(app.dataframe[0].value[grade].tolist(), expected)
            self.assertTrue(app.session_state["dark_theme"])
            self.assertEqual(app.session_state["rail"], "compact")

    def test_localized_export_keeps_course_codes_and_escapes_formulas(self):
        frame = pd.DataFrame({"Дисциплина": ["001", "1E3", "=1+1"], "Итог": [78.5, 80.0, 72.0]})
        for lang, column, decimal in [("en", "Course", "."), ("kk", "Пән", ",")]:
            with patch.object(localized_ui.st, "session_state", {"language": lang}):
                table = localized_ui.display_table(frame)
                data = results_csv(table, course_column=column, decimal=decimal).decode("utf-8-sig")
                self.assertIn(f"001;78{decimal}50", data)
                self.assertIn("1E3;", data)
                self.assertIn("'=1+1;", data)
                self.assertEqual(table.at[2, column], "=1+1")

    def test_diagnostics_identify_field_row_and_week(self):
        for lang, field, row in [("en", "R2", "Row"), ("kk", "Р2", "Жол")]:
            with patch.object(localized_ui.st, "session_state", {"language": lang}):
                msg = localized_ui.diagnostic("Р2 должен содержать число от 0 до 100.")
                self.assertIn(field, msg)
                msg = localized_ui.diagnostic("Строка 17. У дисциплины две записи за неделю 4.")
                self.assertIn(f"{row} 17", msg)
                self.assertIn("4", msg)

    def test_kazakh_header_mapping(self):
        frame = pd.DataFrame(columns=["Пән", "Апта", "Дәріс", "Зертханалық", "Өзіндік жұмыс"])
        mapped = guess_columns(frame, ["course", "week", "lecture", "lab", "self_work"])
        self.assertTrue(all(mapped.values()))
