"""End-to-end checks of both localized interfaces and Kazakh gradebook columns."""
import unittest
from pathlib import Path
import pandas as pd
from streamlit.testing.v1 import AppTest
from grade_forecast.uploads import guess_columns
class LanguageTests(unittest.TestCase):
    def test_localized_forecasts_and_uploads(self):
        for language in ("kk","en"):
            with self.subTest(language=language):
                app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
                app.selectbox(key="language").set_value(language).run()
                app.radio(key="intl_stage").set_value("late").run()
                self.assertFalse(app.exception)
                self.assertTrue(any("78.44" in m.value for m in app.metric))
                for page in (1,2,3):
                    app.radio(key="intl_nav").set_value(page).run()
                    self.assertFalse(app.exception)
                    if page==1:
                        app.checkbox(key="intl_demo").set_value(True).run()
                        self.assertFalse(app.exception)
                        self.assertEqual(len(app.dataframe[0].value),3)
                        app.radio(key="intl_upload_kind").set_value(True).run()
                        self.assertFalse(app.exception)
    def test_kazakh_header_mapping(self):
        frame=pd.DataFrame(columns=["Пән","Апта","Дәріс","Зертханалық","Өзіндік жұмыс"])
        mapped=guess_columns(frame,["course","week","lecture","lab","self_work"])
        self.assertTrue(all(mapped.values()))
