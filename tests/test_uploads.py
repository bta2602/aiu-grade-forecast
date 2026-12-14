"""Regression tests for user-provided gradebooks and the two upload workflows."""

import csv
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook
from streamlit.testing.v1 import AppTest

from grade_forecast.examples import example_bytes, weekly_bytes
from grade_forecast.model import (
    DEFAULT_ARTIFACTS,
    load_bundle,
    predict,
    predict_batch,
    score_matrix,
)
from grade_forecast.uploads import (
    ALIASES,
    excel_sheets,
    guess_columns,
    ongoing_courses,
    rating_forecasts,
    read_grade_file,
    results_csv,
    single_transcript_columns,
    transcript_history,
    weekly_forecasts,
)
from grade_forecast.validation import predict_weekly

RATING_SAMPLE = [
    ["Дисциплина", "Р1", "Р2"],
    ["Базы данных", 78, ""],
    ["Математический анализ", 85, 90],
    ["Физика", 64, 75],
]


def sample_file(weekly=False, history=False):
    if weekly:
        rows = [["Дисциплина", "Неделя", "Лекции", "Лабораторные", "Самостоятельные", "РК1", "РК2"]]
        for i in range(1, 16):
            rows.append(
                [
                    "Основы Java",
                    i,
                    {2: "н", 3: "н.п."}.get(i, 78 + i % 6),
                    72 + i,
                    75 + i % 5,
                    82 if i == 7 else "",
                    86 if i == 15 else "",
                ]
            )
    elif history:
        rows = [
            row + [value]
            for row, value in zip(RATING_SAMPLE, ["Средний балл прошлых семестров", "", 83, 81], strict=True)
        ]
        for row, value in zip(rows, [ALIASES["other_r1"][0], 85, "", ""], strict=True):
            row.append(value)
    else:
        rows = RATING_SAMPLE
    buffer = io.StringIO()
    csv.writer(buffer, delimiter=";").writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


class GradebookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = load_bundle()
        cls.weekly = json.loads((DEFAULT_ARTIFACTS / "weekly.json").read_text(encoding="utf-8-sig"))

    def test_checkpoints_are_distinct_from_ratings(self):
        frame = read_grade_file("demo.csv", example_bytes("02_exam", defense=True))
        mapping = guess_columns(frame, ALIASES)
        result = rating_forecasts(frame, mapping, self.bundle)
        self.assertEqual(result.loc[0, ["РК1", "Р1", "РК2", "Р2"]].tolist(), [79, 75, 83, 80])
        frame.loc[:, "mc1"] = "0"
        changed = rating_forecasts(frame, mapping, self.bundle)
        self.assertEqual(changed.at[0, "РК1"], 0)
        self.assertEqual(changed.at[0, "Итог"], result.at[0, "Итог"])

    def test_weekly_demo_hides_later_results(self):
        frame = read_grade_file("demo.csv", weekly_bytes(defense=True))
        mapping = guess_columns(frame, ALIASES)
        for week, count, expected in [(3, 8, 78.15), (7, 20, 78.11), (15, 43, 79.72)]:
            output = weekly_forecasts(frame, mapping, self.weekly, week)
            self.assertEqual(len(output), 3)
            self.assertEqual(output.at[0, "Отметок"], count)
            self.assertAlmostEqual(output.at[0, "Итог"], expected, places=2)
            self.assertEqual(output.at[0, "РК1"], 77 if week >= 7 else None)
            self.assertEqual(output.at[0, "Р1"], 73 if week >= 7 else None)
            self.assertEqual(output.at[0, "РК2"], 83 if week == 15 else None)
            self.assertEqual(output.at[0, "Р2"], 79 if week == 15 else None)

    def test_weekly_file_is_separate_from_builtin_demo(self):
        file = Path(__file__).resolve().parents[1] / "datasets/demo/04_weekly.csv"
        data = file.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(data, weekly_bytes(defense=True))
        self.assertNotEqual(data, weekly_bytes())

    def test_cp1251_csv_stages_and_invalid_rows(self):
        data = (
            "Предмет;Р1;Р2;Экзамен\nАлгебра;78,5;;0\n\nФизика;90;95;1\nХимия;74;н.п.;50\nМеханика;0;0;99\n"
        ).encode("cp1251")
        frame = read_grade_file("grades.csv", data)
        output = rating_forecasts(frame, guess_columns(frame, ["course", "r1", "r2"]), self.bundle)
        self.assertEqual(output["Строка"].tolist(), [2, 4, 5, 6])
        self.assertAlmostEqual(output.at[0, "Итог"], predict(self.bundle, 78.5)["final_grade"])
        self.assertAlmostEqual(output.at[1, "Экзамен"], predict(self.bundle, 90, 95)["exam_score"])
        self.assertIn("Р2", output.at[2, "Статус"])
        self.assertEqual(output.at[3, "Статус"], "Средний рейтинг ниже 50")
        self.assertTrue(output.loc[[2, 3], "Итог"].isna().all())

    def test_distinguishes_rating_and_control_columns(self):
        frame = read_grade_file("test.csv", "РК1,РК2,Итог\n80,75,77".encode())
        mapping = guess_columns(frame, ["r1", "r2"])
        self.assertIsNone(mapping["r1"])
        with self.assertRaisesRegex(ValueError, "Р1"):
            rating_forecasts(frame, mapping, self.bundle)

    def test_batch_matches_manual_in_original_order_and_scores_once_per_model(self):
        records = [
            (0, 0, None),
            (72, None, 77),
            (100, None, None),
            (52, 48, 0),
            (75, 80, 95),
            (75, 80, None),
        ] * 2
        with patch("grade_forecast.model.score_matrix", wraps=score_matrix) as score:
            batch = predict_batch(self.bundle, records)
            self.assertLessEqual(score.call_count, 4)
        for result, (r1, r2, prior) in zip(batch, records, strict=True):
            manual = predict(self.bundle, r1, r2, prior_average=prior)
            manual.pop("explanation")
            self.assertEqual(result, manual)
        self.assertEqual(predict_batch(self.bundle, []), [])

    def test_weekly_upload_never_combines_different_student_ids(self):
        data = "Пән;Апта;Дәріс;Студент коды\nJava;1;79;A\nJava;2;95;B\nWeb;1;80;B"
        frame = read_grade_file("weekly.csv", data.encode())
        mapping = guess_columns(frame, ["course", "week", "lecture"])
        result = weekly_forecasts(frame, mapping, self.weekly, 3)
        self.assertIn("одного студента", result.at[0, "Статус"])
        self.assertEqual(result.at[1, "Статус"], "Прогноз готов")

    def test_history_respects_student_and_academic_year_in_kazakh(self):
        data = "Семестр;Мәртебе;Қорытынды;ЖСН;Оқу жылы\n1;аяқталды;77;001;2025\n1;оқылуда;;002;2026"
        frame = read_grade_file("grades.csv", data.encode())
        self.assertIsNone(single_transcript_columns(frame))
        frame.at[3, "ЖСН"] = "001"
        with self.assertRaisesRegex(ValueError, "учебных годах"):
            transcript_history(frame)
        frame.at[3, "Семестр"] = "3"
        self.assertEqual(transcript_history(frame).loc[ongoing_courses(frame)].tolist(), [77])

    def test_weekly_manual_accepts_decimal_comma_like_csv(self):
        marks = {"lecture": ["78,5", "", ""], "lab": [""] * 3, "self_work": [""] * 3}
        manual = predict_weekly(self.weekly, 3, marks)
        frame = read_grade_file("weekly.csv", b"Course;Week;Lecture\nJava;1;78,5")
        mapping = guess_columns(frame, ["course", "week", "lecture"])
        result = weekly_forecasts(frame, mapping, self.weekly, 3)
        self.assertEqual(result.at[0, "Итог"], manual["prediction"])

    def test_xlsx_sheet_selection_and_export(self):
        book = Workbook()
        book.active.title = "Описание"
        second = book.create_sheet("Ведомость")
        second.append(["Дисциплина", "Р1", "Р2"])
        second.append(["+test", 77.5, None])
        buffer = io.BytesIO()
        book.save(buffer)
        book.close()
        payload = buffer.getvalue()
        self.assertEqual(excel_sheets(payload), ["Описание", "Ведомость"])
        frame = read_grade_file("marks.XLSX", payload, "Ведомость")
        output = rating_forecasts(frame, guess_columns(frame, ["course", "r1", "r2"]), self.bundle)
        exported = results_csv(output).decode("utf-8-sig")
        self.assertIn("'+test", exported)
        self.assertEqual(output.at[0, "Дисциплина"], "+test")
        self.assertAlmostEqual(output.at[0, "Итог"], predict(self.bundle, 77.5)["final_grade"])

    def test_file_errors(self):
        for name, payload in [
            ("marks.xlsx", b"broken"),
            ("marks.csv", b"r1;r1\n4;8"),
            ("marks.csv", b""),
            ("marks.csv", b"r1\n"),
            ("marks.xls", b"old"),
        ]:
            with self.subTest(name=name, payload=payload), self.assertRaises(ValueError):
                read_grade_file(name, payload)

    def test_weekly_grades_cutoff_and_duplicate(self):
        data = sample_file(weekly=True).decode("utf-8-sig")
        data += "Химия;1;75;;;;\nХимия;1;80;;;;\n"
        frame = read_grade_file("weekly.csv", data.encode())
        mapping = guess_columns(frame, ["course", "week", "lecture", "lab", "self_work", "mc1", "mc2"])
        before = weekly_forecasts(frame, mapping, self.weekly, 3)
        self.assertEqual(before.at[0, "Отметок"], 8)
        self.assertIn("две записи", before.at[1, "Статус"])
        frame.loc[frame["Неделя"] == "15", "Лекции"] = "неизвестно"
        after = weekly_forecasts(frame, mapping, self.weekly, 3)
        self.assertEqual(before.at[0, "Итог"], after.at[0, "Итог"])
        all_weeks = weekly_forecasts(frame, mapping, self.weekly, 15)
        self.assertIn("неделю 15", all_weeks.at[0, "Статус"])

    def test_history_blanks_and_results_match_manual(self):
        if not self.bundle.get("history_stages"):
            self.skipTest("No history model in this artifact")
        frame = read_grade_file("history.csv", sample_file(history=True))
        mapping = guess_columns(frame, ["course", "r1", "r2", "prior_average"])
        result = rating_forecasts(frame, mapping, self.bundle)
        self.assertEqual(result.at[0, "История учтена"], "Нет")
        self.assertEqual(result.at[1, "История учтена"], "Да")
        self.assertAlmostEqual(
            result.at[1, "Итог"], predict(self.bundle, 85, 90, prior_average=83)["final_grade"]
        )

    def test_transcript_uses_only_completed_prior_terms_and_all_their_known_finals(self):
        data = (
            "course,semester,status,r1,final_grade,prior_average\n"
            "Future,3,completed,90,100,\nFirst,1,completed,,60,\n"
            "Second,1,completed,80,80,\nNever sat,1,in_progress,40,0,\n"
            "Current,2,in_progress,75,95,\nSame term,2,completed,71,71,65\n"
        )
        frame = read_grade_file("transcript.csv", data.encode())
        history = transcript_history(frame)
        self.assertTrue(history.loc[[3, 4, 5]].isna().all())
        self.assertEqual(history.at[6], 70)
        self.assertAlmostEqual(history.at[2], (60 + 80 + 71) / 3)
        mapping = guess_columns(frame, ["course", "r1", "r2", "prior_average"])
        forecasts = rating_forecasts(frame, mapping, self.bundle, derived_history=history)
        self.assertEqual(forecasts.at[4, "Средний прошлых семестров"], 70)
        self.assertEqual(forecasts.at[5, "Средний прошлых семестров"], 65)
        frame.loc[2, "final_grade"] = 0
        self.assertEqual(transcript_history(frame).at[6], 70)
        frame["student_id"] = ["Second", "One", "One", "One", "One", "One"]
        self.assertIsNone(single_transcript_columns(frame))
        with self.assertRaisesRegex(ValueError, "одного студента"):
            transcript_history(frame)

    def test_streamlit_switches_between_samples_and_manual(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()
        app.selectbox(key="demo_scenario").set_value("01_early").run()
        self.assertEqual(len(app.dataframe[0].value), 4)
        app.radio(key="intl_upload_kind").set_value(True).run()
        self.assertFalse(any(s.key == "demo_scenario" for s in app.selectbox))
        app.button(key="nav_manual").click().run()
        self.assertFalse(app.exception)
        app.number_input(key="intl_prior").set_value(80.0).run()
        self.assertTrue(any("Учтён средний" in c.value for c in app.caption))
        app.button(key="nav_weekly").click().run()
        app.radio(key="intl_week").set_value(15).run()
        self.assertFalse(app.exception)
        app.button(key="nav_quality").click().run()
        app.radio(key="intl_eval_stage").set_value("late").run()
        app.button(key="theme_icon").click().run()
        self.assertTrue(app.session_state["dark_theme"])
        app.button(key="fold_desktop").click().run()
        self.assertEqual(app.session_state["rail"], "compact")
        self.assertFalse(app.exception)

    def test_hidden_first_sheet_and_styled_empty_columns_in_xlsx(self):
        book = Workbook()
        book.active.title = "Скрытый"
        book.active.sheet_state = "hidden"
        book.active.append(["bad"])
        visible = book.create_sheet("Оценки")
        visible.append(["Дисциплина", "Р1", "Р2"])
        visible.append(["Информатика", 82, 88])
        # Simulate empty styled trailing column far past MAX_COLUMNS.
        visible.cell(row=1, column=200, value=None)
        buffer = io.BytesIO()
        book.save(buffer)
        book.close()
        frame = read_grade_file("styled.xlsx", buffer.getvalue())
        self.assertEqual(list(frame.columns), ["Дисциплина", "Р1", "Р2"])
        output = rating_forecasts(frame, guess_columns(frame, ["course", "r1", "r2"]), self.bundle)
        self.assertEqual(output.at[0, "Статус"], "Прогноз готов")

    def test_multiline_quoted_csv_header_and_pass_fail_transcript(self):
        csv_data = ('"Дисциплина\n(код)",Р1,Р2\n"Математика",80,85\n').encode()
        frame = read_grade_file("multiline.csv", csv_data)
        self.assertEqual(len(frame), 1)
        transcript = (
            "course,semester,status,r1,final_grade\n"
            "PE,1,completed,,зачёт\n"
            "Algo,1,completed,75,85\n"
            "DB,2,in_progress,78,\n"
        ).encode()
        t_frame = read_grade_file("transcript.csv", transcript)
        history = transcript_history(t_frame)
        self.assertEqual(history.at[4], 85)

    def test_weekly_forecasts_accepts_mc1_outside_week_7_and_rejects_conflict(self):
        csv_data = (
            "Дисциплина;Неделя;Лекции;Лабораторные;Самостоятельные;РК1\nJava;6;85;80;90;78\n"
        ).encode()
        frame = read_grade_file("weekly_mc.csv", csv_data)
        mapping = guess_columns(frame, ["course", "week", "lecture", "lab", "self_work", "mc1", "mc2"])
        result = weekly_forecasts(frame, mapping, self.weekly, 7)
        self.assertEqual(result.at[0, "Статус"], "Прогноз готов")
        conflict = (
            "Дисциплина;Неделя;Лекции;Лабораторные;Самостоятельные;РК1\n"
            "Java;6;85;80;90;78\n"
            "Java;7;85;80;90;82\n"
        ).encode()
        c_frame = read_grade_file("conflict.csv", conflict)
        c_result = weekly_forecasts(c_frame, mapping, self.weekly, 7)
        self.assertIn("Противоречивые", c_result.at[0, "Статус"])


if __name__ == "__main__":
    unittest.main()
