"""Shared Russian, Kazakh and English interface using the shared, language-independent predictors."""

import json
import re
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from grade_forecast.campus import offer_context, parsed_upload, preview, upload_choices
from grade_forecast.engagement import FACTOR_LABELS, TIPS
from grade_forecast.examples import APP_COURSES, FACTORS, WEEK_FIELDS, weekly_rows
from grade_forecast.model import predict
from grade_forecast.planner_ui import (
    decimal_text,
    other_input,
    planner,
    show_journal,
    t,
)
from grade_forecast.ui_theme import band_bars_html, kpi_grid_html
from grade_forecast.uploads import (
    ALIASES,
    guess_columns,
    ongoing_courses,
    rating_forecasts,
    results_csv,
    single_transcript_columns,
    transcript_history,
    weekly_forecasts,
)
from grade_forecast.validation import predict_weekly

ROOT = Path(__file__).resolve().parents[1]


def tr(kk, en):
    return kk if st.session_state.get("language") == "kk" else en


@st.cache_data
def report(name, stamp):
    return json.loads((ROOT / "artifacts" / name).read_text(encoding="utf-8-sig"))


def read(name):
    return report(name, (ROOT / "artifacts" / name).stat().st_mtime_ns)


LABELS = {
    "Точность ±5, %": ("Дәлдік ±5, %", "Accuracy ±5, %"),
    "Средний Р1 других предметов": ("Басқа пәндердің орташа Р1 балы", "Other courses R1 mean"),
    "Другие Р1 учтены": ("Басқа Р1 ескерілді", "Other R1 used"),
    "Нижняя граница": ("Төменгі шек", "Lower bound"),
    "Верхняя граница": ("Жоғарғы шек", "Upper bound"),
    "Строка": ("Жол", "Row"),
    "Дисциплина": ("Пән", "Course"),
    "Этап": ("Кезең", "Stage"),
    "Итог": ("Қорытынды", "Final"),
    "Экзамен": ("Емтихан", "Exam"),
    "Статус": ("Мәртебе", "Status"),
    "Отметок": ("Бағалар саны", "Recorded marks"),
    "История учтена": ("Тарих ескерілді", "History used"),
    "Средний прошлых семестров": ("Бұрынғы орташа балл", "Prior average"),
    "После РК1": ("РК1-ден кейін", "After checkpoint 1"),
    "После РК2": ("РК2-ден кейін", "After checkpoint 2"),
    "Прогноз готов": ("Болжам дайын", "Forecast ready"),
    "Средний рейтинг ниже 50": ("Орташа рейтинг 50-ден төмен", "Average rating below 50"),
    "Прогноз экзамена ниже 50": ("Емтихан болжамы 50-ден төмен", "Predicted exam below 50"),
    "Нет оценок к выбранной неделе": ("Таңдалған аптаға баға жоқ", "No marks by selected week"),
    "Да": ("Иә", "Yes"),
    "Нет": ("Жоқ", "No"),
    "Р1": ("Р1", "R1"),
    "Р2": ("Р2", "R2"),
    "РК1": ("РК1", "MC1"),
    "РК2": ("РК2", "MC2"),
    "Лекции": ("Дәріс", "Lecture"),
    "Лабораторные": ("Зертханалық жұмыс", "Laboratory"),
    "Самостоятельные": ("Өзіндік жұмыс", "Independent work"),
    "Неделя": ("Апта", "Week"),
    "Средний балл прошлых семестров": ("Бұрынғы орташа балл", "Prior average"),
    "baseline": ("Базалық ереже", "Baseline"),
    "linear": ("Сызықтық регрессия", "Linear regression"),
    "catboost": ("CatBoost", "CatBoost"),
    "ridge": ("Ridge", "Ridge"),
    "early": ("РК1-ден кейін", "After checkpoint 1"),
    "late": ("РК2-ден кейін", "After checkpoint 2"),
}

ERRORS = {
    "Повторяется дисциплина в одном семестре.": (
        "Бір семестрде пән қайталанды.",
        "Duplicate course in the same semester.",
    ),
    "Каждому назначению нужен отдельный столбец.": (
        "Әр өріске бөлек баған таңдаңыз.",
        "Choose a different column for each field.",
    ),
    "Укажи столбец с рейтингом первого периода (Р1).": (
        "Бірінші кезеңнің Р1 бағанын таңдаңыз.",
        "Select the first period rating column (R1).",
    ),
    "Укажи столбцы с дисциплиной и номером недели.": (
        "Пән мен апта бағандарын таңдаңыз.",
        "Select the course and week columns.",
    ),
    "Укажи хотя бы один столбец с оценками за занятия.": (
        "Кемінде бір баға бағанын таңдаңыз.",
        "Select at least one column of marks.",
    ),
    "Укажи название дисциплины.": ("Пән атауын енгізіңіз.", "Enter a course name."),
    "Проверь идентификаторы. Для одной дисциплины нужны оценки одного студента.": (
        "Студент кодтарын тексеріңіз. Бір пәнге бір студенттің бағаларын ғана енгізіңіз.",
        "Check student IDs. Supply marks for one student per course.",
    ),
    "Оценка должна быть числом от 0 до 100.": (
        "0 мен 100 аралығындағы санды енгізіңіз.",
        "Enter a number from 0 to 100.",
    ),
    "Укажи целый сквозной номер семестра в каждой строке ведомости.": (
        "Әр жолға семестрдің реттік нөмірін енгізіңіз.",
        "Give each row an integer semester number.",
    ),
    "Номер семестра повторяется в разных учебных годах. Укажи сквозную нумерацию семестров.": (
        "Семестр нөмірлерін жыл сайын қайталамай, ретімен жазыңыз.",
        "Number semesters continuously across academic years.",
    ),
    "В первой строке нужны названия всех столбцов (до 150).": (
        "Бірінші жолға барлық баған атауын енгізіңіз (150-ге дейін).",
        "Name all columns in the first row (up to 150).",
    ),
    "Два столбца имеют одинаковые имена. Переименуй один из них.": (
        "Баған атаулары қайталанбауы керек.",
        "Use unique column names.",
    ),
    "Можно обработать до 5 000 строк за одну загрузку.": (
        "Бір файлға 5 000 жолға дейін енгізіңіз.",
        "Upload up to 5,000 rows at a time.",
    ),
    "Под заголовками пока нет оценок.": (
        "Баған атауларынан кейін бағаларды енгізіңіз.",
        "Add marks below the header row.",
    ),
    "Файл пуст.": ("Файл бос.", "The file is empty."),
    "Файл превышает 5 МБ. Выбери только лист или строки с нужными оценками.": (
        "Файл 5 МБ-тан аспауы керек.",
        "Choose a file of 5 MB or less.",
    ),
    "В книге нет видимых листов с данными.": (
        "Кітапта көрінетін парақ жоқ.",
        "The workbook has no visible sheets.",
    ),
    "Не удалось прочитать книгу. Сохрани её в формате XLSX или CSV.": (
        "Файлды XLSX немесе CSV пішімінде қайта сақтаңыз.",
        "Cannot read the workbook. Save it again as XLSX or CSV.",
    ),
    "Не удалось разобрать CSV. Проверь разделители и кавычки.": (
        "CSV бөлгіштері мен тырнақшаларын тексеріңіз.",
        "Check the CSV delimiters and quotation marks.",
    ),
    "Сохрани CSV в кодировке UTF-8 или Windows-1251.": (
        "CSV файлын UTF-8 немесе Windows-1251 кодтауымен сақтаңыз.",
        "Save the CSV as UTF-8 or Windows-1251.",
    ),
}


def diagnostic(message):
    if st.session_state.get("language", "ru") == "ru":
        return message
    if message in LABELS:
        return translated(message)
    if message in ERRORS:
        return tr(*ERRORS[message])
    if message.endswith(" должен содержать число от 0 до 100."):
        field = message.split(" должен")[0]
        match = re.fullmatch(r"Балл «(.+)» за неделю (\d+)", field)
        if match:
            field = f"{translated(match[1])}, {translated('Неделя')} {match[2]}"
        elif field.startswith("Итог в строке "):
            field = f"{translated('Итог')}, {translated('Строка')} {field.split()[-1]}"
        else:
            field = translated(field)
        return f"{field} — " + translated_error_score()
    numbers = re.findall(r"\d+", message)
    if numbers:
        row = f"{translated('Строка')} {numbers[0]}"
        control = translated(("РК" if "РК" in message else "Р") + numbers[-1])
        if "две записи" in message:
            return row + tr(f" — {numbers[-1]}-апта қайталанды.", f" — duplicate week {numbers[-1]}.")
        if "Противоречивые" in message:
            return row + tr(f" — {control} бағалары әртүрлі.", f" — conflicting {control} scores.")
        if "номер недели" in message:
            return row + tr(
                " — 1–15 аралығындағы апта нөмірін енгізіңіз.", " — enter a week number from 1 to 15."
            )
        if "больше значений" in message:
            return row + tr(" — артық ұяшықтарды тексеріңіз.", " — more cells than column headings.")
        if "нужен столбец" in message:
            return tr(f"{control} бағанын таңдаңыз.", f"Select the {control} column.")
        if message.startswith("Добавь строку"):
            return tr(
                f"{numbers[0]}-аптаға {control} бағасын енгізіңіз.",
                f"Enter the {control} score for week {numbers[0]}.",
            )
    return tr(
        "Файл пішімін және міндетті бағандарды тексеріңіз.",
        "Check the file format and required columns.",
    )


def translated_error_score():
    return tr(*ERRORS["Оценка должна быть числом от 0 до 100."])


def translated(value):
    if st.session_state.get("language", "ru") == "ru":
        return {
            "catboost": "CatBoost",
            "ridge": "Ridge",
            "baseline": "Базовое правило",
            "linear": "Линейная регрессия",
            "early": "После РК1",
            "late": "После РК2",
        }.get(value, value)
    if isinstance(value, str):
        if value in LABELS:
            return tr(*LABELS[value])
        if value.startswith("Неделя "):
            return tr("Апта ", "Week ") + value.split()[-1]
    return value


def display_table(data):
    result = data.copy()
    for c in result:
        if c in ("Этап", "Статус", "История учтена", "Другие Р1 учтены"):
            result[c] = result[c].map(diagnostic if c == "Статус" else translated)
    return result.rename(columns={k: translated(k) for k in LABELS})


def error(exc):
    st.error(diagnostic(str(exc)))


def stage_selector(label, key):
    stages = {stage: translated(stage) for stage in ("early", "late")}
    return st.radio(label, list(stages), format_func=stages.get, key=key, horizontal=True)


def _localized_cells(frame, precision):
    # Styler display values preserve numeric sorting and leave the CSV data untouched.
    decimals = t(",", ",", ".")
    return frame.style.format(precision=precision, decimal=decimals, na_rep="—")


def grid(frame, *, precision=3, **kwargs):
    # Leave room for the horizontal scrollbar below the last visible row.
    st.dataframe(_localized_cells(frame, precision), height=56 + 35 * min(len(frame), 10), **kwargs)


def table(frame):
    st.table(_localized_cells(frame, 4))


def bar_chart(data, category, measure):
    dark = st.session_state.get("dark_theme", False)
    ink = "#f1f2fc" if dark else "#191c2d"
    line = "#525b7b" if dark else "#d6d9ec"
    axis = {"labelColor": ink, "titleColor": ink, "domainColor": line, "tickColor": line, "gridColor": line}
    label_expr = "datum.label"
    if st.session_state.get("language") != "en":
        label_expr = (
            "replace(datum.label, ',', ' ')" if measure == "count" else "replace(datum.label, '.', ',')"
        )
    st.vega_lite_chart(
        data,
        {
            "background": "transparent",
            "mark": {"type": "bar", "color": "#a4abff" if dark else "#5257c8"},
            "encoding": {
                "x": {
                    "field": category,
                    "type": "nominal",
                    "sort": None,
                    "title": None,
                    "axis": {"labelAngle": 0},
                },
                "y": {
                    "field": measure,
                    "type": "quantitative",
                    "title": None,
                    "axis": {"labelExpr": label_expr},
                },
            },
            "config": {"axis": axis, "view": {"stroke": None}},
        },
        theme=None,
        width="stretch",
    )


def pct(x):
    return decimal_text(f"{x:.1f}") + "%"


def accuracy(g):
    return pct(100 * g["within5"] / g["test_n"])


def accuracy_note():
    st.caption(
        t(
            "Точность ±5 показывает, как часто модель ошибалась в итоговой оценке максимум на 5 баллов. Процент рассчитан на проверочных данных и не даёт гарантии для отдельного прогноза.",
            "±5 дәлдігі — нақты қорытындыдан бес балдан артық ауытқымаған тест болжамдарының үлесі. Бұл жеке бағаның ықтималдығы емес.",
            "Accuracy ±5 is the share of test predictions within five points of the actual final grade. It is a model metric, not an individual probability.",
        )
    )


def cards(items):
    st.markdown(
        kpi_grid_html([{"label": k, "value": str(v), "note": n} for k, v, n in items]), unsafe_allow_html=True
    )


def quality_label():
    return t("Точность ±5", "Дәлдік ±5", "Accuracy ±5")


def manual(model):
    left, right = st.columns([1, 1.08], gap="medium")
    with left, st.container(border=True, key="campus_inputs"):
        stage = stage_selector(t("Этап прогноза", "Болжам кезеңі", "Forecast stage"), "intl_stage")
        st.caption(
            t(
                "Укажите рейтинг за весь период, не балл отдельной работы.",
                "Жеке бақылау бағасының орнына кезең рейтингін енгізіңіз.",
                "Use the period rating, not the score of one assignment.",
            )
        )
        r1 = st.number_input(
            t("Первый рейтинг (Р1)", "Бірінші кезең рейтингі (Р1)", "First period rating (R1)"),
            0.0,
            100.0,
            75.0,
            step=0.5,
            key="intl_r1",
        )
        r2 = (
            st.number_input(
                t("Второй рейтинг (Р2)", "Екінші кезең рейтингі (Р2)", "Second period rating (R2)"),
                0.0,
                100.0,
                80.0,
                step=0.5,
                key="intl_r2",
            )
            if stage == "late"
            else None
        )
        prior = st.number_input(
            t(
                "Средний балл прошлых семестров",
                "Бұрынғы семестрлердің орташа балы",
                "Prior-semester average",
            ),
            0.0,
            100.0,
            None,
            step=0.5,
            key="intl_prior",
            placeholder=t("Необязательно", "Міндетті емес", "Optional"),
            help=t(
                "Средний итог завершённых предметов до текущего семестра.",
                "Ағымдағы семестрге дейін аяқталған пәндердің орташа балы.",
                "Mean final grade of completed courses before this term.",
            ),
        )
        other = other_input(model, r2, prior)
    p = predict(model, r1, r2, prior_average=prior, other_r1=other)
    with right:
        with st.container(key="intl_score"):
            if p["final_grade"] is not None:
                st.metric(
                    t("Прогноз итоговой оценки", "Қорытынды баға болжамы", "Predicted final grade"),
                    decimal_text(f"{p['final_grade']:.2f} / 100"),
                )
            else:
                st.metric(t("Итог", "Қорытынды", "Final"), "—")
                st.write(
                    translated(
                        "Средний рейтинг ниже 50"
                        if p["status"] == "rating_below_50"
                        else "Прогноз экзамена ниже 50"
                    )
                )
            if r2 is not None:
                st.caption(
                    t("Прогноз экзамена", "Емтихан болжамы", "Predicted exam")
                    + decimal_text(f" · {p['exam_score']:.2f} / 100")
                )
            else:
                st.caption(
                    t(
                        "После первого рубежного контроля",
                        "Бірінші межелік бақылаудан кейін",
                        "After the first checkpoint",
                    )
                )
        g = p["guidance"]
        if g:
            cards(
                [
                    (quality_label(), accuracy(g), f"{g['within5']} / {g['test_n']}"),
                    (
                        "MAE",
                        decimal_text(f"{g['mae']:.2f}"),
                        t("Средняя ошибка, баллы", "Орташа қате, балл", "Mean error in points"),
                    ),
                ]
            )
            accuracy_note()
        if p["history_used"]:
            st.caption(
                t(
                    "Учтён средний балл прошлых семестров.",
                    "Бұрынғы орташа балл ескерілді.",
                    "Prior average included.",
                )
            )
    if r1 < 50:
        st.warning(
            t(
                "При низком рейтинге возможна существенная переоценка результата.",
                "Төмен рейтинг кезінде болжам тым жоғары болуы мүмкін.",
                "Low ratings can lead to large overestimates.",
            )
        )
    planner(r1, r2, p)
    with st.expander(t("Разложение прогноза и формула", "Болжам түсіндірмесі", "Prediction explanation")):
        e = p["explanation"]
        names = {
            "r1": translated("Р1"),
            "r2": translated("Р2"),
            "prior_average": translated("Средний балл прошлых семестров"),
            "other_r1": translated("Средний Р1 других предметов"),
        }
        st.caption(
            t(
                "Сумма вкладов SHAP и базового значения даёт прогноз до ограничения шкалы. На втором этапе объясняется экзамен.",
                "SHAP үлестері мен базалық мәннің қосындысы шектеуге дейінгі болжамға тең. Екінші кезеңде емтихан түсіндіріледі.",
                "SHAP contributions plus the base value give the raw forecast. In stage two this explains the exam.",
            )
        )
        table(
            pd.DataFrame(
                [(t("Базовое значение", "Бастапқы мән", "Base value"), e["base"])]
                + [(names[k], v) for k, v in e["contributions"].items()],
                columns=[t("Вклад", "Құраушы", "Term"), t("Баллы", "Балл", "Points")],
            ).round(4)
        )
        st.latex(r"f(x)=\phi_0+\sum_j\phi_j(x)")
        if r2 is not None:
            st.latex(r"\hat G=0.30R_1+0.30R_2+0.40\hat E")
            st.write(
                decimal_text(
                    f"0.30 × {r1:g} + 0.30 × {r2:g} + 0.40 × {p['exam_score']:.4f} ≈ {p['formula_grade']:.2f}"
                )
            )


def template(weekly):
    fields = (
        list(WEEK_FIELDS)
        if weekly
        else [
            "course",
            "r1",
            "r2",
            "mc1",
            "mc2",
            "semester",
            "status",
            "final_grade",
            "prior_average",
            "other_r1",
            *FACTORS,
        ]
    )
    return (";".join(fields) + "\n").encode("utf-8-sig")


def study_details(result):
    details = result.pop("_study")
    if not any(details):
        return False
    result[t("Посещаемость, %", "Қатысу, %", "Attendance, %")] = details.map(lambda d: d.get("attendance"))
    result[t("Несданные задания", "Қалған тапсырмалар", "Pending tasks")] = details.map(
        lambda d: d.get("pending")
    )
    result[t("Часы подготовки", "Дайындық сағаты", "Study hours")] = details.map(
        lambda d: d.get("study_hours")
    )
    result[t("Рекомендации", "Ұсыныстар", "Suggestions")] = details.map(
        lambda d: " · ".join(t(*TIPS[k]) for k in d.get("tips", ()))
    )
    attendance = result[t("Посещаемость, %", "Қатысу, %", "Attendance, %")].dropna()
    grades = result["Итог"].dropna()
    cards(
        [
            (t("Дисциплины", "Пәндер", "Courses"), len(result), t("В таблице", "Кестеде", "In table")),
            (
                t("Средняя посещаемость", "Орташа қатысу", "Mean attendance"),
                pct(attendance.mean()) if len(attendance) else "—",
                t("По предметам", "Пәндер бойынша", "Across courses"),
            ),
            (
                t("Средний итог", "Орташа балл", "Mean grade"),
                decimal_text(f"{grades.mean():.2f}") if len(grades) else "—",
                t("По готовым прогнозам", "Дайын болжамдар", "Available forecasts"),
            ),
        ]
    )
    st.caption(
        t(
            "Пропуски, задания, время и самочувствие используются для рекомендаций. Оценка рассчитывается по рейтингам и доступной истории.",
            "Қатысу, тапсырмалар, уақыт пен көңіл күй ұсыныстарға әсер етеді. Болжам рейтингтер мен оқу тарихына сүйенеді.",
            "Attendance, tasks, study time and well-being guide suggestions. Ratings and available academic history determine the forecast.",
        )
    )
    return True


def show_details(shown, extra, has_plan):
    @st.dialog(t("Подробности прогноза", "Болжам туралы мәлімет", "Forecast details"), width="large")
    def dialog():
        if "Нижняя граница" in extra:
            st.write(
                t(
                    "Нижняя и верхняя границы показывают диапазон итоговой оценки по прошлым ошибкам модели. Фактическая оценка может выйти за его пределы.",
                    "Төменгі және жоғарғы шектер бұрынғы қателерден алынған болжам аралығын көрсетеді. Нақты баға осы аралықтан шығуы мүмкін.",
                    "The lower and upper bounds use past prediction errors. The actual final grade may fall outside this range.",
                )
            )
        if has_plan:
            st.write(
                t(
                    "Несданные задания — сколько работ осталось к сроку. Часы подготовки — время на предмет за неделю. Эти данные используются только для рекомендаций.",
                    "Қалған тапсырмалар — мерзімі келген, бірақ тапсырылмаған жұмыстар. Дайындық сағаты — пәнге аптасына бөлінген уақыт. Бұл мәліметтер ұсыныстарға ғана әсер етеді.",
                    "Pending tasks are due assignments not yet submitted. Study hours are weekly hours per course. Both inform suggestions only.",
                )
            )
        subject = translated("Дисциплина")
        advice = t("Рекомендации", "Ұсыныстар", "Suggestions")
        cols = [subject] + [translated(k) for k in extra if k != "Строка" and k != advice]
        grid(shown[cols], hide_index=True, width="stretch", precision=2)
        if has_plan and advice in shown:
            st.subheader(t("План по предметам", "Пәндер бойынша жоспар", "Study plan by course"))
            if len(shown) <= 12:
                for name, message in shown[[subject, advice]].itertuples(index=False, name=None):
                    st.text(f"{name or '—'}  ·  {message or '—'}")
            else:
                grid(shown[[subject, advice]], hide_index=True, width="stretch")

    dialog()


def uploads(model):
    with st.container(border=True, key="campus_mode"):
        kinds = {
            False: t("Рейтинги периодов", "Кезең рейтингтері", "Period ratings"),
            True: t("Недельные оценки", "Апталық бағалар", "Weekly marks"),
        }
        weekly = st.radio(
            t("Тип данных", "Дерек түрі", "Data type"),
            [False, True],
            format_func=kinds.get,
            horizontal=True,
            key="intl_upload_kind",
        )
        if weekly:
            horizon = st.radio(
                t("Неделя прогноза", "Болжам аптасы", "Forecast week"),
                [3, 7, 15],
                horizontal=True,
                key="intl_horizon",
            )
            st.caption(
                t(
                    "Одна строка на неделю и предмет. «н» даёт ноль за пропуск, «н.п.» / a/np и пустые ячейки пропускаются.",
                    "Бір пәннің бір аптасына бір жол. «н» — нөл, «н.п.» / a/np және бос ұяшық есепке алынбайды.",
                    "Use one row per course and week. «н» scores zero. «н.п.» / a/np and blank cells are skipped.",
                )
            )
        else:
            st.caption(
                t(
                    "Для раннего прогноза достаточно Р1. Добавьте Р2 для прогноза экзамена. История берётся только из предыдущих семестров.",
                    "Ерте болжам үшін Р1 жеткілікті. Емтихан болжамына Р2 қосыңыз. Тарихқа тек өткен семестрлер кірді.",
                    "R1 is enough for an early forecast. Add R2 for an exam estimate. History uses strictly earlier terms.",
                )
            )
    name, payload, scenario = upload_choices(weekly, template(weekly))
    if payload is None:
        return
    try:
        identifier = sha256(payload).hexdigest()[:16]
        frame, sheet = parsed_upload(
            name,
            payload,
            lambda sheets: st.selectbox(
                t("Лист книги", "Парақ", "Sheet"), sheets, filter_mode=None, key=f"sheet_{identifier}"
            ),
        )
        fields = (
            list(WEEK_FIELDS) if weekly else ["course", "r1", "r2", "mc1", "mc2", "prior_average", "other_r1"]
        )
        guessed = guess_columns(frame, fields)
        mapping = {}
        required = ["course", "week"] if weekly else ["r1"]
        with st.expander(
            t("Соответствие столбцов", "Бағандарды сәйкестендіру", "Map columns"),
            expanded=not all(guessed[k] for k in required),
        ):
            options = [None, *frame.columns]
            skip = t("Пропустить", "Өткізу", "Skip")
            factors = guess_columns(frame, FACTORS) if not weekly else {}
            labels = {
                col: t(*FACTOR_LABELS[col.casefold()]) for col in frame.columns if col.casefold() in FACTORS
            }
            columns = st.columns(3)
            for i, field in enumerate(fields):
                mapping[field] = columns[i % 3].selectbox(
                    translated(ALIASES[field][0]),
                    options,
                    filter_mode=None,
                    index=options.index(guessed[field]),
                    format_func=lambda v: labels.get(v, v) or skip,
                    key=f"map_{weekly}_{field}_{identifier}_{sheet}",
                )
            if not weekly:
                # Explicit grade mappings take precedence over inferred planning fields.
                taken = set(mapping.values())
                mapping.update({k: col if col not in taken else None for k, col in factors.items()})
                st.caption(
                    t(
                        "Поля плана определяются по заголовкам. Для стресса, усталости и трудностей с началом укажите 1 или 0.",
                        "Жоспар өрістері атаулары бойынша танылды. Қобалжу, шаршау және бастау қиындығы үшін 1 немесе 0 енгізіңіз.",
                        "Planning columns are detected by header. Use 1 or 0 for stress, fatigue and difficulty starting.",
                    )
                )
                st.write(" · ".join(t(*FACTOR_LABELS[k]) for k in FACTORS if mapping[k]))
        assigned = [v for v in mapping.values() if v is not None]
        if len(set(assigned)) != len(assigned):
            raise ValueError("Каждому назначению нужен отдельный столбец.")
        history = None
        if not weekly and single_transcript_columns(frame):
            if st.checkbox(
                t(
                    "Учесть историю этого студента",
                    "Осы студенттің оқу тарихын ескеру",
                    "Use this student's history",
                ),
                value=scenario == "03_transcript" or name.endswith("03_transcript.csv"),
                key=f"history_{identifier}_{sheet}",
            ):
                history = transcript_history(frame)
            if mapping.get("r2") and st.checkbox(
                t(
                    "Показать ранний прогноз без РК2 и Р2",
                    "РК2 мен Р2 ескерілмеген ерте болжамды көрсету",
                    "Show early forecast without MC2 and R2",
                ),
                key=f"early_only_{identifier}_{sheet}",
            ):
                mapping = dict(mapping, r2=None, mc2=None)
            frame, mapping = offer_context(frame, mapping, f"{identifier}_{sheet}")
        if not weekly:
            ongoing = ongoing_courses(frame)
            if ongoing is not None and st.checkbox(
                t("Только текущие дисциплины", "Тек ағымдағы пәндер", "Current courses only"),
                value=True,
                key=f"current_{identifier}_{sheet}",
            ):
                frame = frame.loc[ongoing]
        result = (
            weekly_forecasts(frame, mapping, read("weekly.json"), horizon)
            if weekly
            else rating_forecasts(frame, mapping, model, derived_history=history)
        )
        has_plan = "_study" in result and study_details(result)
        if not has_plan:
            ready = result["Итог"].dropna()
            cards(
                [
                    (t("Дисциплины", "Пәндер", "Courses"), len(result), ""),
                    (t("Прогноз готов", "Болжам дайын", "Forecast ready"), len(ready), ""),
                    (
                        t("Средний итог", "Орташа балл", "Mean grade"),
                        decimal_text(f"{ready.mean():.2f}") if len(ready) else "—",
                        "",
                    ),
                ]
            )
        if weekly:
            h = next(row for row in read("weekly.json")["horizons"] if row["week"] == horizon)
            result.loc[result["Итог"].notna(), "Точность ±5, %"] = round(weekly_pct(h, "predicted"), 1)
            st.caption(
                t(
                    "Перекрёстная проверка на 33 студентах",
                    "33 студент бойынша айқас тексеріс",
                    "Cross-validation on 33 students",
                )
            )
        preview(result)
        accuracy_note()
        main = [
            "Дисциплина",
            "РК1",
            "Р1",
            "РК2",
            "Р2",
            "Итог",
            "Экзамен",
            "Точность ±5, %",
            t("Посещаемость, %", "Қатысу, %", "Attendance, %"),
            "Статус",
        ]
        optional = {"РК1", "Р1", "РК2", "Р2", "Экзамен"}
        main = [k for k in main if k in result and (k not in optional or result[k].notna().any())]
        extra = [k for k in result if k not in main and not result[k].isna().all()]
        shown = display_table(result[main + extra])
        visible = shown[[translated(k) for k in main]].copy()
        grid(visible, hide_index=True, width="stretch", precision=2)
        st.caption(
            t(
                "РК — рубежный контроль, Р — рейтинг за период. Показаны только доступные оценки.",
                "РК — межелік бақылау, Р — кезең рейтингі. Тек белгілі бағалар көрсетілді.",
                "MC is the checkpoint mark. R is the period rating. Only available marks are shown.",
            )
        )
        if st.button(t("Подробнее", "Толығырақ", "Details"), icon=":material/info:", key="details"):
            show_details(shown, extra, has_plan)
        st.download_button(
            t("Скачать результаты CSV", "Нәтижені жүктеу", "Download results"),
            results_csv(shown, course_column=translated("Дисциплина"), decimal=t(",", ",", ".")),
            "forecasts.csv",
            "text/csv",
            on_click="ignore",
            icon=":material/download:",
        )
    except (ValueError, KeyError) as exc:
        error(exc)


def weekly_pct(h, field):
    rows = h["predictions"]
    return 100 * sum(abs(x[field] - x["actual"]) <= 5 for x in rows) / len(rows)


def weekly_page():
    week = st.radio(t("Неделя", "Апта", "Week"), [3, 7, 15], key="intl_week", horizontal=True)
    data = read("weekly.json")
    horizon = next(h for h in data["horizons"] if h["week"] == week)
    stats = next(x for x in horizon["models"] if x["model"] == "ridge")
    cards(
        [
            (
                quality_label(),
                pct(weekly_pct(horizon, "predicted")),
                t("Перекрёстная проверка", "Айқас тексеріс", "Cross-validation"),
            ),
            ("MAE", decimal_text(f"{stats['mae']:.2f}"), "Ridge"),
            ("RMSE", decimal_text(f"{stats['rmse']:.2f}"), "Ridge"),
        ]
    )
    st.caption(
        t(
            "Проверка на 33 студентах курса Java. Процент показывает долю прогнозов с ошибкой не более пяти баллов.",
            "Java курсындағы 33 студенттің бағалары тексерілді. Пайыз қатесі бес балдан аспаған болжамдар үлесін көрсетеді.",
            "Checked on 33 Java students. The percentage is the share of predictions within five points.",
        )
    )
    fields = ("lecture", "lab", "self_work")
    st.caption(
        t(
            "Вводите оценки от 0 до 100. «н» даёт ноль, «н.п.» / a/np и пустое поле исключаются.",
            "0–100 балын енгізіңіз. «н» нөлге тең, «н.п.» / a/np мен бос ұяшық есепке алынбайды.",
            "Enter 0–100. «н» counts as zero. «н.п.» / a/np and blank cells are ignored.",
        )
    )
    demo = st.toggle(t("Демо-журнал", "Үлгі журнал", "Demo journal"), key="intl_demo_journal")
    if demo:
        rows = [row for row in weekly_rows() if row["course"] == APP_COURSES[0]]
        st.caption(
            t(
                "Учебный пример Python. Ваши записи сохранены.",
                "Python пәнінің мысалы. Өз жазбаларыңыз сақталды.",
                "Python example. Your own entries are preserved.",
            )
        )
    # The editor sends deltas against a stable base. Keep the latest full journal
    # separately so a changed horizon, language, or page can rebuild that base.
    journal = st.session_state.setdefault(
        "_demo_marks" if demo else "_journal",
        pd.DataFrame({k: [""] * 15 for k in fields}, index=range(1, 16))
        if not demo
        else pd.DataFrame(rows, columns=fields, index=range(1, 16)).astype(str),
    )
    identity = (week, st.session_state.get("language"), demo)
    if st.session_state.get("_editor_base", (None,))[0] != identity:
        st.session_state["_editor_base"] = (identity, journal.iloc[:week].copy())
    frame = st.session_state["_editor_base"][1]
    edited = st.data_editor(
        frame,
        key=f"demo_editor_{week}" if demo else f"editor_{week}",
        width="stretch",
        column_config={k: st.column_config.TextColumn(translated(ALIASES[k][0])) for k in fields},
    )
    journal.iloc[:week] = edited.to_numpy()
    mc1 = (
        st.number_input(
            translated("РК1"),
            0.0,
            100.0,
            float(rows[6]["mc1"]) if demo else 75.0,
            key="intl_demo_mc1" if demo else "mc1",
        )
        if week >= 7
        else None
    )
    mc2 = (
        st.number_input(
            translated("РК2"),
            0.0,
            100.0,
            float(rows[14]["mc2"]) if demo else 80.0,
            key="intl_demo_mc2" if demo else "mc2",
        )
        if week >= 15
        else None
    )
    try:
        marks = edited.to_dict("list")
        p = predict_weekly(data, week, marks, mc1, mc2)
        if p["prediction"] is None:
            st.info(
                t("Введите хотя бы одну оценку.", "Кемінде бір баға енгізіңіз.", "Enter at least one mark.")
            )
        else:
            st.metric(
                t("Итоговый прогноз", "Қорытынды болжам", "Predicted final"),
                decimal_text(f"{p['prediction']:.2f}"),
            )
            show_journal(marks, week)
            with st.expander(t("Признаки модели", "Модель белгілері", "Model inputs")):
                names = {k: translated(ALIASES[k][0]) for k in (*fields, "mc1", "mc2")}
                names["zero_share"] = t("Доля нулей", "Нөлдер үлесі", "Zero share")
                table(pd.DataFrame({names[k]: [v] for k, v in p["features"].items()}))
    except ValueError as exc:
        error(exc)


def evaluation(model):
    data = read("public_metrics.json")
    stage = stage_selector(t("Этап проверки", "Кезең", "Stage"), "intl_eval_stage")
    info = data["stages"][stage]
    variants = [(t("Только рейтинги", "Тек рейтингтер", "Ratings only"), model["stages"][stage])]
    if stage in model.get("history_stages", {}):
        variants.append((t("С историей", "Оқу тарихымен", "With history"), model["history_stages"][stage]))
    if stage == "early":
        for name, label in (
            ("context_early", t("Другие Р1", "Өзге Р1", "Other R1")),
            ("combined_early", t("История и другие Р1", "Тарих және өзге Р1", "History + other R1")),
        ):
            if name in model:
                variants.append((label, model[name]))
    items = []
    for label, m in variants:
        g = m.get("guidance")
        if g:
            items.append(
                (
                    label,
                    accuracy(g),
                    decimal_text(f"±5 · {g['within5']} / {g['test_n']}  ·  MAE {g['mae']:.2f}"),
                )
            )
    st.subheader(quality_label())
    if items:
        cards(items)
    accuracy_note()
    st.caption(
        t(
            "Для сравнения взяты все 2 212 записей 364 студентов до применения порогов допуска. Время публикации других Р1 неизвестно.",
            "Салыстыруға шектер қолданылғанға дейінгі 364 студенттің 2 212 жазбасы алынды. Өзге Р1 жарияланған уақыт белгісіз.",
            "All 2,212 records from 364 students were scored before eligibility filters. Other R1 posting times were unavailable.",
        )
    )
    st.subheader(t("Сравнение методов", "Әдістерді салыстыру", "Method comparison"))
    metrics = {
        "mae": "MAE",
        "rmse": "RMSE",
        "bias": t("Смещение", "Ығысу", "Bias"),
        "count": t("Количество", "Саны", "Count"),
        "model": t("Модель", "Модель", "Model"),
        "label": t("Диапазон", "Диапазон", "Band"),
    }
    grid(
        pd.DataFrame(
            [
                {
                    metrics["model"]: translated(m["name"]),
                    t("MAE валидации", "Валидация MAE", "Validation MAE"): m["validation"]["mae"],
                    t("MAE теста", "Тест MAE", "Test MAE"): m["test"]["mae"],
                    "RMSE": m["test"]["rmse"],
                    "R²": m["test"]["r2"],
                    t("MAE итога", "Қорытынды MAE", "Final MAE"): m["final_test"]["mae"],
                }
                for m in info["models"]
            ]
        ).round(3),
        hide_index=True,
        width="stretch",
    )
    if stage == "late":
        st.caption(
            t(
                "После РК2 модель прогнозирует экзамен. Столбец MAE итога учитывает веса 30%, 30% и 40%.",
                "РК2-ден кейін модель емтиханды болжады. Қорытынды MAE үшін 30%, 30% және 40% салмақтары қолданылды.",
                "After checkpoint 2 the target is the exam. Final MAE uses the 30/30/40 weighting.",
            )
        )
    st.subheader(
        t("Ошибка по фактическим оценкам", "Нақты бағалар бойынша қате", "Error by actual final grade")
    )
    bands = info["errors"]["final_bands"]
    st.markdown(
        band_bars_html(
            [
                {"label": b["label"], "value": b["mae"], "display": decimal_text(f"{b['mae']:.2f}")}
                for b in bands
            ]
        ),
        unsafe_allow_html=True,
    )
    grid(pd.DataFrame(bands).rename(columns=metrics).round(2), hide_index=True, width="stretch")
    st.warning(
        t(
            "В тесте всего семь итогов ниже 50. На них ошибка особенно велика. Прогноз не определяет допуск.",
            "Тестте 50-ден төмен жеті баға ғана бар. Бұл топта қате жоғары. Болжам емтиханға жіберу туралы шешімге жарамайды.",
            "Only seven final grades were below 50. Their errors are high. Do not use the forecast for eligibility decisions.",
        )
    )
    with st.expander(
        t(
            "Крупные ошибки и вклад рейтингов",
            "Үлкен қателер мен рейтингтердің үлесі",
            "Large errors and rating effects",
        )
    ):
        grid(
            pd.DataFrame(info["errors"]["examples"])
            .dropna(axis=1, how="all")
            .rename(
                columns={
                    "r1": translated("Р1"),
                    "r2": translated("Р2"),
                    "actual": t("Факт", "Нақты", "Actual"),
                    "predicted": t("Прогноз", "Болжам", "Forecast"),
                    "absolute_error": t("Ошибка", "Қате", "Error"),
                }
            )
            .round(2),
            precision=2,
            hide_index=True,
            width="stretch",
        )
        st.write(
            t("Средний модуль вклада SHAP", "SHAP үлесінің орташа модулі", "Mean absolute SHAP contribution")
        )
        effects = info["catboost_shap"]["mean_abs_effect"]
        rating_labels = {"r1": translated("Р1"), "r2": translated("Р2")}
        bar_chart(
            pd.DataFrame(
                {"rating": [rating_labels.get(k, k) for k in effects], "SHAP": list(effects.values())}
            ),
            "rating",
            "SHAP",
        )
    with st.expander(
        t(
            "Распределение оценок в обучающей выборке",
            "Оқыту бағаларының таралуы",
            "Training grade distribution",
        )
    ):
        bar_chart(pd.DataFrame(data["eda"]["histogram"]), "label", "count")
    st.subheader(t("Недельная модель", "Апталық тексеріс", "Weekly validation"))
    rows = []
    for h in read("weekly.json")["horizons"]:
        for m in h["models"]:
            rows.append(
                {
                    translated("Неделя"): h["week"],
                    **m,
                    quality_label(): pct(weekly_pct(h, "predicted" if m["model"] == "ridge" else "baseline")),
                }
            )
    weekly = pd.DataFrame(rows)
    weekly["model"] = weekly["model"].map(translated)
    grid(weekly.rename(columns=metrics).round(2), hide_index=True, width="stretch")
    with st.expander(t("Математические формулы", "Математикалық формулалар", "Mathematical formulas")):
        for formula in [
            r"\hat y_{base,early}=R_1,\quad \hat E_{base,late}=(R_1+R_2)/2",
            r"f_{linear}(x)=\beta_0+\sum_j\beta_jx_j",
            r"f_{CatBoost}(x)=b+\eta\sum_{m=1}^{M}T_m(x),\quad\eta=0.07",
            r"\min_{w,b}\sum_i(y_i-b-w^Tz_i)^2+10\|w\|_2^2",
            r"\hat G=0.30R_1+0.30R_2+0.40\hat E",
            r"MAE=\frac1n\sum_i|y_i-\hat y_i|,\quad RMSE=\sqrt{\frac1n\sum_i(y_i-\hat y_i)^2}",
            r"A_{\pm5}=\frac{100\%}{n}\sum_{i=1}^{n}\mathbf{1}(|y_i-\hat y_i|\le5)",
        ]:
            st.latex(formula)
    st.markdown(
        "[GitHub](https://github.com/bta2602/aiu-grade-forecast) · [AIU](https://www.aiu.kz/students/documents/academic-policy?lang=kk)"
    )
