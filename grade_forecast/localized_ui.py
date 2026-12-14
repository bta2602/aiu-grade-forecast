"""Kazakh and English interface using the shared, language-independent predictors."""

import io
import json
import re
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from grade_forecast.model import predict
from grade_forecast.campus import parsed_upload, upload_choices, preview, offer_context
from grade_forecast.planner_ui import context_comparison, other_input, planner, show_journal
from grade_forecast.ui_theme import page_heading_html
from grade_forecast.uploads import (
    ALIASES,
    guess_columns,
    ongoing_courses,
    rating_forecasts,
    results_csv,
    sample_file,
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
        control = translated("РК" + numbers[-1])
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
    return result.rename(columns={k: tr(*v) for k, v in LABELS.items()})


def error(exc):
    st.error(diagnostic(str(exc)))


def stage_selector(label, key):
    stages = {stage: translated(stage) for stage in ("early", "late")}
    return st.radio(label, list(stages), format_func=stages.get, key=key, horizontal=True)


def manual(model):
    left, right = st.columns([1, 1.05], gap="medium")
    with left, st.container(border=True, key="campus_inputs"):
        stage = stage_selector(tr("Болжам кезеңі", "Forecast stage"), "intl_stage")
        st.caption(
            tr(
                "Platonus журналындағы кезең рейтингтерін енгізіңіз. РК жұмысының жеке бағасын кезең рейтингімен шатастырмаңыз.",
                "Enter period ratings from Platonus. A checkpoint test score and a period rating are different fields.",
            )
        )
        r1 = st.number_input(
            tr("Бірінші кезең рейтингі (Р1)", "First period rating (R1)"), 0.0, 100.0, 75.0, key="intl_r1"
        )
        r2 = (
            st.number_input(
                tr("Екінші кезең рейтингі (Р2)", "Second period rating (R2)"),
                0.0,
                100.0,
                80.0,
                key="intl_r2",
            )
            if stage == "late"
            else None
        )
        use = st.checkbox(
            tr("Бұрынғы семестрлердің орташа балын қосу", "Use prior-semester average"), key="intl_history"
        )
        prior = (
            st.number_input(
                tr("Бұрынғы орташа балл (0–100)", "Prior average (0–100)"),
                0.0,
                100.0,
                80.0,
                key="intl_prior",
            )
            if use
            else None
        )
        st.caption(
            tr(
                "Тек бұрын аяқталған пәндердің арифметикалық ортасы. Әр пәннің салмағы бірдей, ағымдағы семестр кірмейді.",
                "Arithmetic mean of completed courses in earlier semesters. Each course has equal weight. Exclude the current semester.",
            )
        )
        other = other_input(model, r2, prior)
    p = predict(model, r1, r2, prior_average=prior, other_r1=other)
    with right:
        if p["final_grade"] is not None:
            with st.container(key="intl_score"):
                st.metric(
                    tr("Қорытынды баға болжамы", "Predicted final grade"), f"{p['final_grade']:.2f} / 100"
                )
                if p["guidance"]:
                    mae = p["guidance"]["mae"]
                    st.caption(
                        tr(
                            f"Тесттегі орташа қате · {mae:.2f} балл",
                            f"Mean absolute test error · {mae:.2f} points",
                        )
                    )
        else:
            st.warning(
                translated(
                    {
                        "rating_below_50": "Средний рейтинг ниже 50",
                        "exam_below_50": "Прогноз экзамена ниже 50",
                    }[p["status"]]
                )
            )
        if r2 is not None:
            st.metric(tr("Емтихан болжамы", "Predicted exam"), f"{p['exam_score']:.2f} / 100")
            st.latex(r"\hat G=0.30R_1+0.30R_2+0.40\hat E")
        st.warning(
            tr(
                "Нақты бағасы 50-ден төмен жеті жазбада қате жоғары болды. Емтиханға жіберу мен ресми бағаны университет анықтайды.",
                "Errors were high on the seven grades below 50. Only the university determines eligibility and official grades.",
            )
        )
    planner(r1, r2, p)
    with st.expander(tr("Болжам түсіндірмесі", "Prediction explanation")):
        e = p["explanation"]
        names = {
            "r1": "R1",
            "r2": "R2",
            "prior_average": tr("Бұрынғы орташа балл", "Prior average"),
            "other_r1": translated("Средний Р1 других предметов"),
        }
        st.caption(
            tr(
                "Үлестер шектеуге дейінгі болжамға қосылады. Екінші кезеңде емтихан түсіндіріледі.",
                "Contributions sum to the raw prediction before clipping. The second stage explains the exam.",
            )
        )
        st.table(
            pd.DataFrame(
                [(tr("Базалық мән", "Base value"), e["base"])]
                + [(names[k], v) for k, v in e["contributions"].items()],
                columns=[tr("Құраушы", "Term"), tr("Балл", "Points")],
            )
        )
        st.latex(r"f(x)=\phi_0+\sum_j\phi_j(x)")


def localized_template(weekly):
    template = sample_file(weekly=weekly, history=not weekly)
    sample = pd.read_csv(io.BytesIO(template), sep=";", dtype=str, keep_default_na=False)
    sample = sample.rename(columns=translated)
    sample.iloc[:, 0] = [
        tr("Мысал пән", "Example course") + (" " + str(i + 1) if not weekly else "")
        for i in range(len(sample))
    ]
    return sample.to_csv(index=False, sep=";").encode("utf-8-sig")


def uploads(model):
    weekly = st.radio(
        tr("Дерек түрі", "Data type"),
        [False, True],
        format_func={
            True: tr("Апталық бағалар", "Weekly marks"),
            False: tr("Кезең рейтингтері", "Period ratings"),
        }.get,
        horizontal=True,
        key="intl_upload_kind",
    )
    horizon = (
        st.selectbox(tr("Болжам аптасы", "Forecast week"), [3, 7, 15], key="intl_horizon") if weekly else 15
    )
    st.caption(
        tr(
            "CSV немесе XLSX, 5 МБ дейін. Апталық кестеде бір пәннің бір аптасына бір жол. «н» — нөл, «н.п.» және бос ұяшық есепке алынбайды.",
            "CSV or XLSX, up to 5 MB. Weekly tables use one row per course per week. «н» means zero. «н.п.» and blank cells are omitted.",
        )
    )
    if weekly:
        st.caption(
            tr(
                "Әр пән бойынша бір студенттің ғана бағаларын жүктеңіз.",
                "Include marks for one student per course.",
            )
        )
    template = localized_template(weekly)
    file, demo, template = upload_choices(weekly, template, localized=True)
    if file is None and not demo:
        return
    try:
        name, payload = (file.name, file.getvalue()) if file else ("example.csv", template)
        identifier = sha256(payload).hexdigest()[:16]
        frame, sheet = parsed_upload(
            name,
            payload,
            lambda sheets: st.selectbox(tr("Парақ", "Sheet"), sheets, key=f"intl_sheet_{identifier}"),
        )
        fields = (
            ["course", "week", "lecture", "lab", "self_work", "mc1", "mc2"]
            if weekly
            else ["course", "r1", "r2", "prior_average", "other_r1"]
        )
        labels = {field: translated(ALIASES[field][0]) for field in fields}
        guessed = guess_columns(frame, fields)
        mapping = {}
        with st.expander(
            tr("Бағандарды сәйкестендіру", "Map columns"),
            expanded=not all(v for k, v in guessed.items() if k != "other_r1"),
        ):
            options = [None, *frame.columns]
            skip = tr("Өткізу", "Skip")
            columns = st.columns(3)
            for i, field in enumerate(fields):
                mapping[field] = columns[i % 3].selectbox(
                    labels[field],
                    options,
                    index=options.index(guessed[field]),
                    format_func=lambda v: skip if v is None else v,
                    key=f"intl_map_{weekly}_{field}_{identifier}_{sheet}",
                )
        assigned = [x for x in mapping.values() if x is not None]
        if len(set(assigned)) != len(assigned):
            raise ValueError("Каждому назначению нужен отдельный столбец.")
        history = None
        if (
            not weekly
            and single_transcript_columns(frame)
            and st.checkbox(
                tr(
                    "Бір студенттің кестесінен бұрынғы орташа балын есептеу",
                    "Derive history from this single-student transcript",
                ),
                key=f"intl_history_{identifier}_{sheet}",
            )
        ):
            history = transcript_history(frame)
        if not weekly:
            frame, mapping = offer_context(frame, mapping, f"{identifier}_{sheet}")
        ongoing = None if weekly else ongoing_courses(frame)
        if ongoing is not None and st.checkbox(
            tr("Тек ағымдағы пәндерді көрсету", "Show only current courses"),
            value=True,
            key=f"intl_current_{identifier}_{sheet}",
        ):
            frame = frame.loc[ongoing]
        result = (
            weekly_forecasts(frame, mapping, read("weekly.json"), horizon)
            if weekly
            else rating_forecasts(frame, mapping, model, derived_history=history)
        )
        preview(result)
        shown = display_table(result)
        if not weekly:
            st.caption(
                tr(
                    "Басқа пәндердің Р1 орташа балы Р2 шыққанға дейін оқу тарихымен бірге де ескерілді. Шектер бұрынғы қателерге негізделген, нақты баға одан тыс болуы мүмкін.",
                    "Other courses’ R1 mean can be used with prior grades before R2. Bounds use past errors. Actual grades may fall outside them.",
                )
            )
        columns = {
            translated(field): st.column_config.NumberColumn(format="%.2f")
            for field in ("Итог", "Экзамен", "Нижняя граница", "Верхняя граница")
            if translated(field) in shown
        }
        columns[translated("Статус")] = st.column_config.TextColumn(width=320)
        st.dataframe(shown, hide_index=True, width="stretch", column_config=columns)
        csv = results_csv(shown, course_column=translated("Дисциплина"), decimal=tr(",", "."))
        st.download_button(
            tr("Нәтижені жүктеу", "Download results"),
            csv,
            "forecasts.csv",
            "text/csv",
            on_click="ignore",
        )
    except (ValueError, KeyError) as exc:
        error(exc)


def weekly_page():
    week = st.radio(tr("Апта", "Week"), [3, 7, 15], key="intl_week", horizontal=True)
    columns = {
        k: tr(*v)
        for k, v in {
            "lecture": ("Дәріс", "Lecture"),
            "lab": ("Зертханалық", "Laboratory"),
            "self_work": ("Өзіндік жұмыс", "Independent work"),
        }.items()
    }
    st.caption(
        tr(
            "0–100 балын, «н» немесе «н.п.» енгізіңіз. Бос ұяшық әлі белгісіз бағаны білдіреді.",
            "Enter a score from 0 to 100, «н» or «н.п.». Leave unknown marks blank.",
        )
    )
    frame = pd.DataFrame({v: [""] * week for v in columns.values()}, index=range(1, week + 1))
    edited = st.data_editor(frame, key=f"intl_editor_{week}", width="stretch")
    mc1 = st.number_input(translated("РК1"), 0.0, 100.0, 75.0) if week >= 7 else None
    mc2 = st.number_input(translated("РК2"), 0.0, 100.0, 80.0) if week >= 15 else None
    try:
        p = predict_weekly(
            read("weekly.json"), week, {k: edited[v].tolist() for k, v in columns.items()}, mc1, mc2
        )
        if p["prediction"] is None:
            st.info(tr("Кемінде бір баға енгізіңіз.", "Enter at least one mark."))
        else:
            st.metric(tr("Қорытынды болжам", "Predicted final"), f"{p['prediction']:.2f}")
            show_journal({k: edited[v].tolist() for k, v in columns.items()}, week)
    except ValueError as exc:
        error(exc)
    st.caption(
        tr(
            "Тәжірибе бір Java курсының 33 студентімен шектелген. 15-аптада қарапайым ереже Ridge моделінен дәлірек болды.",
            "Evidence is limited to 33 students on one Java course. At week 15 the baseline outperformed Ridge.",
        )
    )


def evaluation(model):
    data = read("public_metrics.json")
    stage = stage_selector(tr("Кезең", "Stage"), "intl_eval_stage")
    info = data["stages"][stage]
    st.caption(
        tr(
            "Модель валидациялық MAE бойынша таңдалды. Тестте 364 студенттің 2 212 жазбасы пайдаланылды.",
            "Selection used validation MAE. The test contains 2,212 records from 364 students.",
        )
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    tr("Модель", "Model"): translated(m["name"]),
                    tr("Валидация MAE", "Validation MAE"): m["validation"]["mae"],
                    tr("Тест MAE", "Test MAE"): m["test"]["mae"],
                    tr("Тест RMSE", "Test RMSE"): m["test"]["rmse"],
                    tr("Қорытынды MAE", "Final MAE"): m["final_test"]["mae"],
                }
                for m in info["models"]
            ]
        ).round(2),
        hide_index=True,
    )
    st.caption(
        tr(
            "Кеш кезеңдегі мақсат — емтихан. Қорытынды MAE бөлек есептелді. 3,01 барлық тестке, 2,91 көрсетілген 2 193 нәтижеге қатысты.",
            "The late target is the exam. Final-grade MAE is evaluated separately. 3.01 covers all test rows, while 2.91 covers 2,193 displayed results.",
        )
    )
    st.subheader(tr("Нақты қорытынды диапазондары бойынша қате", "Errors by actual final-grade band"))
    metrics = {
        "mae": "MAE",
        "rmse": "RMSE",
        "bias": tr("Ығысу", "Bias"),
        "n": tr("Саны", "Count"),
        "model": tr("Модель", "Model"),
    }
    st.dataframe(
        pd.DataFrame(info["errors"]["final_bands"])
        .rename(columns={"label": tr("Диапазон", "Band"), "count": tr("Саны", "Count"), **metrics})
        .round(2),
        hide_index=True,
    )
    context_comparison(model)
    st.subheader(tr("Апталық тексеріс", "Weekly validation"))
    weekly = pd.DataFrame(
        [{translated("Неделя"): h["week"], **m} for h in read("weekly.json")["horizons"] for m in h["models"]]
    )
    weekly["model"] = weekly["model"].map(translated)
    st.dataframe(weekly.rename(columns=metrics).round(2), hide_index=True)
    with st.expander(tr("Математикалық формулалар", "Mathematical formulas")):
        for formula in [
            r"\hat y_{base,early}=R_1,\quad \hat E_{base,late}=(R_1+R_2)/2",
            r"f_{linear}(x)=\beta_0+\sum_j\beta_jx_j",
            r"f_{CatBoost}(x)=b+\eta\sum_{m=1}^{M}T_m(x),\quad\eta=0.07",
            r"\min_{w,b}\sum_i(y_i-b-w^Tz_i)^2+10\|w\|_2^2",
            r"MAE=\frac1n\sum_i|y_i-\hat y_i|,\quad RMSE=\sqrt{\frac1n\sum_i(y_i-\hat y_i)^2}",
        ]:
            st.latex(formula)
    st.markdown(
        "[GitHub](https://github.com/bta2602/aiu-grade-forecast) · [AIU](https://aiu.kz/students/documents/academic-policy?lang=kk)"
    )


def main(navigation, model):
    pages = [
        tr("Қолмен енгізу", "Manual forecast"),
        tr("Бағаларды жүктеу", "Upload grades"),
        tr("Апталық журнал", "Weekly journal"),
        tr("Модель сапасы", "Model quality"),
    ]
    with navigation:
        page = st.radio(
            tr("Бөлім", "Section"),
            range(4),
            format_func=lambda i: pages[i],
            key="intl_nav",
            label_visibility="collapsed",
        )
    subtitles = [
        tr(
            "Platonus журналындағы рейтингтерді енгізіңіз.",
            "Enter the period ratings from your Platonus gradebook.",
        ),
        tr("Жеке кестені немесе дайын мысалды таңдаңыз.", "Choose a gradebook or explore a sample forecast."),
        tr("Апта бойынша бағалар мен қатысуды салыстырыңыз.", "Compare marks and attendance by week."),
        tr("Тесттегі болжам қателерін салыстырыңыз.", "Compare prediction errors on the test set."),
    ]
    st.markdown(page_heading_html("AIU Grade Forecast", pages[page], subtitles[page]), unsafe_allow_html=True)
    [lambda: manual(model), lambda: uploads(model), weekly_page, lambda: evaluation(model)][page]()
