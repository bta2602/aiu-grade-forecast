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
        for language in ("kk", "en"):
            with self.subTest(language=language):
                app = AppTest.from_file(
                    str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
                ).run()
                app.selectbox(key="language").set_value(language).run()
                app.radio(key="intl_stage").set_value("late").run()
                self.assertFalse(app.exception)
                self.assertTrue(any("78.44" in m.value for m in app.metric))
                for page in (1, 2, 3):
                    app.radio(key="intl_nav").set_value(page).run()
                    self.assertFalse(app.exception)
                    if page == 1:
                        app.checkbox(key="intl_demo").set_value(True).run()
                        self.assertFalse(app.exception)
                        self.assertEqual(len(app.dataframe[0].value), 3)
                        app.radio(key="intl_upload_kind").set_value(True).run()
                        self.assertFalse(app.exception)
                        self.assertFalse(app.error)
                        self.assertEqual(len(app.dataframe[0].value), 1)
                        app.selectbox(key="intl_horizon").set_value(15).run()
                        self.assertFalse(app.error)
                        self.assertIn(
                            "Болжам дайын" if language == "kk" else "Forecast ready",
                            app.dataframe[0].value.iloc[0].tolist(),
                        )
                    if page == 3:
                        app.radio(key="intl_eval_stage").set_value("late").run()
                        self.assertFalse(app.exception)
                        self.assertIn("Апта" if language == "kk" else "Week", app.dataframe[-1].value)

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
