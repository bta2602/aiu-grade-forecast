"""Read grade tables in memory and apply the same predictors as the manual forms."""

import csv
import io
import math
import re
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

import pandas as pd

from grade_forecast.engagement import FACTOR_LABELS, summary
from grade_forecast.examples import FACTORS
from grade_forecast.history import previous_average
from grade_forecast.model import predict_batch
from grade_forecast.validation import COMPONENT_WEIGHTS, numeric_mark, predict_weekly

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 150
ALIASES = {
    **{k: [*labels, k] for k, labels in FACTOR_LABELS.items()},
    "other_r1": ["Средний Р1 других предметов", "Басқа пәндердің орташа Р1 балы", "other_r1", "Other courses R1 mean"],
    "course": ["Дисциплина", "Пән", "Предмет", "Курс", "course_name", "course", "course_id"],
    "r1": ["Р1", "R1", "Рейтинг 1", "Рейтинг за первый период", "Rat1", "Rating 1"],
    "r2": ["Р2", "R2", "Рейтинг 2", "Рейтинг за второй период", "Rat2", "Rating 2"],
    "prior_average": ["Средний балл прошлых семестров", "Бұрынғы орташа балл", "prior_average"],
    "week": ["Неделя", "Апта", "Week"],
    "lecture": ["Лекции", "Дәріс", "Лекция", "lecture"],
    "lab": ["Лабораторные", "Зертханалық", "Зертханалық жұмыс", "Лабораторная", "lab", "Laboratory"],
    "self_work": ["Самостоятельные", "Өзіндік жұмыс", "Самостоятельная работа", "self_work", "СРС", "Independent work"],
    "mc1": ["РК1", "RK1", "MC1"],
    "mc2": ["РК2", "RK2", "MC2"],
    "semester": ["Семестр", "semester", "Номер семестра", "Семестр нөмірі"],
    "status": ["Статус", "Мәртебе", "status", "Статус дисциплины"],
    "final": ["Итог", "Қорытынды", "Қорытынды баға", "final_grade", "Final", "Итоговая оценка"],
}
STUDENT_KEYS = ("student", "student_id", "student_code", "student_name", "student number",
                "student identifier", "learner_id", "user_id", "Студент", "ID студента",
                "Код студента", "Личный номер", "Номер зачетки", "ИИН", "ФИО", "ФИО студента",
                "Студенттің аты-жөні", "Аты-жөні", "Студент коды", "Студенттің коды",
                "Студент ID", "Студент нөмірі", "ЖСН")
COMPLETED = {"аяқталды", "аяқталған", "completed", "завершен", "завершена", "завершено"}
PASS_GRADES = {"сынақ", "есептелді", "зачет", "зачёт", "pass", "passed", "credit", "credited"}
STATUS = {
    "estimated": "Прогноз готов",
    "rating_below_50": "Средний рейтинг ниже 50",
    "exam_below_50": "Прогноз экзамена ниже 50",
}


def _text(value):
    return "" if value is None else str(value).strip()


def _name(value):
    return re.sub(r"[\s_.()-]+", "", _text(value).casefold())


def guess_columns(frame, fields):
    available = {_name(column): column for column in frame.columns}
    return {field: next((available[_name(a)] for a in ALIASES[field] if _name(a) in available), None)
            for field in fields}


def _excel(payload):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 64 * 1024 * 1024:
                raise ValueError("Лист слишком большой. Сохрани нужные столбцы отдельно.")
        return load_workbook(io.BytesIO(payload), read_only=True, data_only=True, keep_links=False)
    except (BadZipFile, InvalidFileException, OSError, KeyError, ParseError) as exc:
        raise ValueError("Не удалось прочитать книгу. Сохрани её в формате XLSX или CSV.") from exc


def _size(payload):
    if len(payload) > MAX_BYTES:
        raise ValueError("Файл превышает 5 МБ. Выбери только лист или строки с нужными оценками.")
    if not payload:
        raise ValueError("Файл пуст.")


def excel_sheets(payload):
    _size(payload)
    book = _excel(payload)
    try:
        sheets = [sheet.title for sheet in book.worksheets if sheet.sheet_state == "visible"]
        if not sheets:
            raise ValueError("В книге нет видимых листов с данными.")
        return sheets
    finally:
        book.close()


def _table(rows):
    rows = iter(rows)
    header = [_text(h) for h in next(rows, [])]
    while header and not header[-1]:
        header.pop()
    if not header or len(header) > MAX_COLUMNS or any(not h for h in header):
        raise ValueError("В первой строке нужны названия всех столбцов (до 150).")
    if len(set(map(_name, header))) != len(header):
        raise ValueError("Два столбца имеют одинаковые имена. Переименуй один из них.")
    records, numbers = [], []
    max_scan = MAX_ROWS * 4 + 1
    for line, record in enumerate(rows, 2):
        if line > max_scan:
            raise ValueError("Лист слишком длинный. Скопируй заполненную область на отдельный лист.")
        if not any(_text(value) for value in record):
            continue
        if len(records) >= MAX_ROWS:
            raise ValueError("Можно обработать до 5 000 строк за одну загрузку.")
        if any(_text(value) for value in record[len(header):]):
            raise ValueError(f"В строке {line} больше значений, чем названий столбцов.")
        values = list(record[:len(header)])
        records.append(values + [None] * (len(header) - len(values)))
        numbers.append(line)
    if not records:
        raise ValueError("Под заголовками пока нет оценок.")
    return pd.DataFrame(records, columns=header, index=numbers, dtype=object)


def _detect_delimiter(raw):
    def header_width(delimiter):
        try:
            return len(next(csv.reader(io.StringIO(raw, newline=""), delimiter=delimiter), []))
        except csv.Error:
            return 0

    return max((";", ",", "\t"), key=header_width)


def read_grade_file(filename, payload, sheet=None):
    _size(payload)
    extension = Path(filename).suffix.lower()
    if extension == ".xlsx":
        book = _excel(payload)
        try:
            if sheet:
                page = book[sheet]
            else:
                page = next((s for s in book.worksheets if s.sheet_state == "visible"), None)
                if page is None:
                    raise ValueError("В книге нет видимых листов с данными.")
            rows = page.iter_rows(max_row=MAX_ROWS * 4 + 2, max_col=MAX_COLUMNS + 1, values_only=True)
            return _table(rows)
        finally:
            book.close()
    if extension != ".csv":
        raise ValueError("Выбери файл CSV или XLSX.")
    try:
        raw = payload.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            raw = payload.decode("cp1251")
        except UnicodeDecodeError as exc:
            raise ValueError("Сохрани CSV в кодировке UTF-8 или Windows-1251.") from exc
    delimiter = _detect_delimiter(raw)
    try:
        return _table(csv.reader(io.StringIO(raw, newline=""), delimiter=delimiter, strict=True))
    except csv.Error as exc:
        raise ValueError("Не удалось разобрать CSV. Проверь разделители и кавычки.") from exc


def _score(value, label):
    try:
        return numeric_mark(value)
    except ValueError as exc:
        raise ValueError(f"{label} должен содержать число от 0 до 100.") from exc


def _records(frame, mapping, fields):
    """Iterate only selected columns and preserve the source row numbers."""
    columns = [mapping.get(field) for field in fields]
    data = {c: frame[c].to_numpy(copy=False) for c in columns if c}
    missing = [None] * len(frame)
    return zip(frame.index, *(data.get(c, missing) for c in columns), strict=True)


def _consistent_student(frame):
    student_keys = set(map(_name, STUDENT_KEYS))
    for column in frame.columns:
        if _name(column) in student_keys:
            values = frame[column].map(_text)
            if values.eq("").any() or values.nunique() != 1:
                return False
    return True


def single_transcript_columns(frame):
    fields = guess_columns(frame, ("semester", "status", "final"))
    return fields if all(fields.values()) and _consistent_student(frame) else None


def ongoing_courses(frame):
    """Filter only after computing history over the entire transcript."""
    column = guess_columns(frame, ["status"])["status"]
    if not column:
        return None
    mask = frame[column].map(_name).isin({"inprogress", "впроцессе", "изучается", "оқылуда", "оқужүріпжатыр"})
    return mask if mask.any() and not mask.all() else None


def _transcript_terms(frame):
    columns = single_transcript_columns(frame)
    if columns is None:
        raise ValueError("Для расчёта нужна ведомость одного студента со столбцами семестра, статуса и итога.")
    term = pd.to_numeric(frame[columns["semester"]], errors="coerce")
    if term.isna().any() or not (term.ge(0) & term.mod(1).eq(0)).all():
        raise ValueError("Укажи целый сквозной номер семестра в каждой строке ведомости.")
    year = next((c for c in frame if _name(c) in {"academicyear", "учебныйгод", "оқужылы"}), None)
    if year and frame[year].map(_text).groupby(term).nunique().gt(1).any():
        raise ValueError("Номер семестра повторяется в разных учебных годах. Укажи сквозную нумерацию семестров.")
    return columns, term


def transcript_context(frame, mapping):
    """Mean of valid peer course R1 values, never the current subject or another term."""
    from grade_forecast.personalization import other_ratings

    _, terms = _transcript_terms(frame)
    names = frame[mapping["course"]].map(_name)
    ratings = pd.to_numeric(frame[mapping["r1"]].map(lambda v: _text(v).replace(",", ".")), errors="coerce")
    data = pd.DataFrame({"course": names, "student": 0, "semester": terms,
                         "r1": ratings.where(ratings.between(0, 100))})
    # Unnamed rows cannot contribute to a peer average. Report them per row below.
    data = data.loc[names.ne("")]
    if data.duplicated(["course", "semester"]).any():
        raise ValueError("Повторяется дисциплина в одном семестре.")
    return other_ratings(data).reindex(frame.index)


def transcript_history(frame):
    columns, term = _transcript_terms(frame)
    completed = frame[columns["status"]].map(lambda s: _text(s).casefold().replace("ё", "е")).isin(COMPLETED)
    final = pd.Series(float("nan"), index=frame.index)
    for number, value in frame.loc[completed, columns["final"]].items():
        text = _text(value)
        if text and text.casefold() not in PASS_GRADES:
            final.at[number] = _score(value, f"Итог в строке {number}")
    transcript = pd.DataFrame({"student": 1, "semester": term, "final": final})
    return previous_average(transcript)


def rating_forecasts(frame, mapping, bundle, *, derived_history=None):
    if not mapping.get("r1"):
        raise ValueError("Укажи столбец с рейтингом первого периода (Р1).")
    rows = []
    pending = []
    fields = ("course", "r1", "r2", "prior_average", "other_r1", "mc1", "mc2")
    has_factors = any(mapping.get(k) for k in FACTORS)
    for number, course, first, second, previous, other, mc1, mc2, *extra in _records(
        frame, mapping, fields + FACTORS if has_factors else fields
    ):
        course = _text(course)
        output = {"Строка": number, "Дисциплина": course, "Этап": None, "Итог": None, "Экзамен": None}
        output.update({"РК1": None, "Р1": None, "РК2": None, "Р2": None})
        if has_factors:
            output["_study"] = summary(dict(zip(FACTORS, extra, strict=True)))
        try:
            if mapping.get("course") and not _name(course):
                raise ValueError("Укажи название дисциплины.")
            r1 = _score(first, "Р1")
            r2 = _score(second, "Р2") if _text(second) else None
            output.update({"Р1": r1, "Р2": r2})
            for key, raw in (("РК1", mc1), ("РК2", mc2)):
                if _text(raw):
                    output[key] = _score(raw, key)
            if _text(previous):
                prior = _score(previous, "Средний балл прошлых семестров")
            elif derived_history is not None and pd.notna(derived_history.at[number]):
                prior = _score(derived_history.at[number], "Средний балл прошлых семестров")
            else:
                prior = None
            other = _score(other, ALIASES["other_r1"][0]) if _text(other) else None
            if r2 is not None:
                other = None  # Validate every supplied value, then select only stage inputs.
            pending.append((output, (r1, r2, prior, other)))
        except ValueError as exc:
            output["Статус"] = str(exc)
        rows.append(output)
    forecasts = predict_batch(bundle, (inputs for _, inputs in pending))
    for (output, (_, r2, prior, _)), result in zip(pending, forecasts, strict=True):
        output.update(
            {
                "Этап": "После РК1" if r2 is None else "После РК2",
                "Итог": result["final_grade"],
                "Экзамен": result["exam_score"],
                "Статус": STATUS[result["status"]],
            }
        )
        if mapping.get("prior_average") or derived_history is not None:
            output["История учтена"] = "Да" if result["history_used"] else "Нет"
            output["Средний прошлых семестров"] = prior
        if mapping.get("other_r1"):
            output["Другие Р1 учтены"] = "Да" if result["context_used"] else "Нет"
        if result["guidance"]:
            g = result["guidance"]
            output["Точность ±5, %"] = round(100 * g["within5"] / g["test_n"], 1)
            output["Нижняя граница"], output["Верхняя граница"] = result["interval"] or (None, None)
    return pd.DataFrame(rows)


def weekly_forecasts(frame, mapping, report, horizon):
    if not mapping.get("course") or not mapping.get("week"):
        raise ValueError("Укажи столбцы с дисциплиной и номером недели.")
    if not any(mapping.get(k) for k in COMPONENT_WEIGHTS):
        raise ValueError("Укажи хотя бы один столбец с оценками за занятия.")
    for field, week in (("mc1", 7), ("mc2", 15)):
        if horizon >= week and not mapping.get(field):
            raise ValueError(f"Для этого прогноза нужен столбец с оценкой за РК{1 if week == 7 else 2}.")
    results = []
    for course, group in frame.groupby(frame[mapping["course"]].map(_text), sort=False):
        output = {
            "Строка": int(group.index[0]),
            "Дисциплина": course,
            "Этап": f"Неделя {horizon}",
            "Итог": None,
            "Отметок": None,
        }
        try:
            if not course:
                raise ValueError("Укажи название дисциплины.")
            if not _consistent_student(group):
                raise ValueError("Проверь идентификаторы. Для одной дисциплины нужны оценки одного студента.")
            marks = {activity: [None] * horizon for activity in COMPONENT_WEIGHTS}
            written = set()
            controls = {}
            milestones = (("mc1", 7), ("r1", 7), ("mc2", 15), ("r2", 15))
            fields = ("week", *COMPONENT_WEIGHTS, *(key for key, _ in milestones))
            for number, week_value, *values in _records(group, mapping, fields):
                try:
                    week = float(_text(week_value).replace(",", "."))
                    if not math.isfinite(week) or not week.is_integer() or not 1 <= week <= 15:
                        raise ValueError
                except ValueError:
                    raise ValueError(f"Строка {number}. Нужен номер недели от 1 до 15.") from None
                week = int(week)
                if week > horizon:
                    continue
                if week in written:
                    raise ValueError(f"Строка {number}. У дисциплины две записи за неделю {week}.")
                written.add(week)
                for activity, raw in zip(COMPONENT_WEIGHTS, values[: len(COMPONENT_WEIGHTS)], strict=True):
                    value = _text(raw).lower()
                    if value not in ("", "н", "н.п.", "a/np"):
                        value = _score(value, f"Балл «{ALIASES[activity][0]}» за неделю {week}")
                    marks[activity][week - 1] = value
                for (field, cutoff), raw in zip(milestones, values[len(COMPONENT_WEIGHTS) :], strict=True):
                    if horizon < cutoff:
                        continue
                    cell_val = _text(raw)
                    if cell_val:
                        parsed = _score(cell_val, ALIASES[field][0])
                        if field in controls and not math.isclose(controls[field], parsed, abs_tol=1e-9):
                            raise ValueError(
                                f"Строка {number}. Противоречивые значения для {ALIASES[field][0]}."
                            )
                        controls[field] = parsed
            for field, week in (("mc1", 7), ("mc2", 15)):
                if horizon >= week and field not in controls:
                    raise ValueError(f"Добавь строку за неделю {week} с баллом за {ALIASES[field][0]}.")
            for field, _ in milestones:
                output[ALIASES[field][0]] = controls.get(field)
            result = predict_weekly(report, horizon, marks, controls.get("mc1"), controls.get("mc2"))
            output["Итог"], output["Отметок"] = result["prediction"], result["observations"]
            output["Статус"] = (
                "Прогноз готов" if result["prediction"] is not None else "Нет оценок к выбранной неделе"
            )
        except ValueError as exc:
            output["Статус"] = str(exc)
        results.append(output)
    return pd.DataFrame(results)


def results_csv(results, *, course_column="Дисциплина", decimal=","):
    # An uploaded name may resemble a spreadsheet formula when the export is opened.
    safe = results.drop(columns=["_study"], errors="ignore")
    safe[course_column] = safe[course_column].map(
        lambda name: "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name
    )
    return safe.to_csv(index=False, sep=";", decimal=decimal, float_format="%.2f").encode("utf-8-sig")
