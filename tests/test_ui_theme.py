"""Unit tests for StudyHUB UI theme helpers and formula/card HTML rendering."""

import unittest

from grade_forecast.ui_theme import (
    band_bars_html,
    brand_header_html,
    build_theme_css,
    campus_table_html,
    forecast_hero_card_html,
    formula_header_html,
    kpi_grid_html,
    page_heading_html,
)


class UiThemeTests(unittest.TestCase):
    def test_theme_css_includes_light_and_dark_tokens(self):
        light_css = build_theme_css(dark=False)
        dark_css = build_theme_css(dark=True)
        self.assertIn("#eff1f8", light_css)
        self.assertIn("#504bc2", light_css)
        self.assertIn("#131726", dark_css)
        self.assertIn("#aaa8ff", dark_css)
        self.assertIn("InterVariable", light_css)
        self.assertIn('[data-baseweb="popover"]', dark_css)
        self.assertIn('[data-testid="stFileUploaderDropzone"] small', dark_css)

    def test_html_helpers_escape_content(self):
        heading = page_heading_html("<Eyebrow>", "Title & <Tag>", "Sub", badge="100%")
        self.assertIn("&lt;Eyebrow&gt;", heading)
        self.assertIn("Title &amp; &lt;Tag&gt;", heading)
        hero = forecast_hero_card_html("Label", "84,5", "Note <ok>", unit="/ 100", badge="CatBoost")
        self.assertIn("84,5", hero)
        self.assertIn("Note &lt;ok&gt;", hero)

    def test_kpi_bands_and_formula_headers(self):
        grid = kpi_grid_html([{"label": "MAE", "value": "4,56", "unit": "балла", "note": "test"}])
        self.assertIn("4,56", grid)
        bands = band_bars_html([{"label": "0–49", "value": 10.0, "display": "10,00"}])
        self.assertIn("100.0%", bands)
        formula = formula_header_html("Formula", "Tag", "Desc", [("P1", "rating 1")])
        self.assertIn("<code>P1</code>", formula)
        self.assertIn("AIU Forecast", brand_header_html())
        table = campus_table_html(["Метод", "MAE"], [["CatBoost", "4,56"]], numeric_cols={1}, highlight_row=0)
        self.assertIn("is-winner", table)
        self.assertIn('<td class="num">4,56</td>', table)


if __name__ == "__main__":
    unittest.main()
