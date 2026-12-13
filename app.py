"""Streamlit interface for the AIU grade forecasting project (StudyHUB / Campus redesign)."""

import json
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from grade_forecast.model import DEFAULT_ARTIFACTS, load_bundle, predict
from grade_forecast.planner_ui import context_comparison, other_input, planner, show_journal
from grade_forecast.ui_theme import (
    ACCENT_DARK_PRIMARY,
    ACCENT_PRIMARY,
    ACCENT_SECONDARY,
    band_bars_html,
    brand_header_html,
    build_theme_css,
    campus_table_html,
    forecast_hero_card_html,
    formula_header_html,
    kpi_grid_html,
    page_heading_html,
    panel_header_html,
)
from grade_forecast.uploads import (
    ALIASES,
    excel_sheets,
    guess_columns,
    ongoing_courses,
    rating_forecasts,
    read_grade_file,
    results_csv,
    sample_file,
    single_transcript_columns,
    transcript_history,
    weekly_forecasts,
)


ARTIFACTS = Path(DEFAULT_ARTIFACTS)
MODEL_NAMES = {
    "baseline": "Базовое правило",
    "linear": "Линейная регрессия",
    "catboost": "CatBoost",
    "ridge": "Гребневая регрессия",
}
STAGES = {"После РК1": "early", "После РК2": "late"}


def decimal(number, digits=1):
    return f"{number:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def latex_num(number, digits=2):
    return f"{number:.{digits}f}"


@st.cache_data
def _read_report(filename, modified):
    return json.loads((ARTIFACTS / filename).read_text(encoding="utf-8-sig"))

def read_report(filename):
    return _read_report(filename, (ARTIFACTS / filename).stat().st_mtime_ns)


@st.cache_resource(show_spinner=False)
def cached_bundle(file_stamp):
    return load_bundle(ARTIFACTS)


def chart_accent(dark: bool) -> str:
    return ACCENT_DARK_PRIMARY if dark else ACCENT_PRIMARY


def vega_theme_config(dark: bool) -> dict:
    ink = "#f0f2fa" if dark else "#181c2c"
    muted = "#b0b8ce" if dark else "#586078"
    grid = "#384158" if dark else "#dce0eb"
    return {
        "background": "transparent",
        "view": {"stroke": "transparent"},
        "axis": {
            "labelColor": muted,
            "titleColor": ink,
            "gridColor": grid,
            "domainColor": grid,
            "tickColor": grid,
            "labelFont": "InterVariable, Segoe UI, sans-serif",
            "titleFont": "InterVariable, Segoe UI, sans-serif",
            "labelFontSize": 12,
            "titleFontSize": 12,
        },
        "legend": {
            "labelColor": ink,
            "titleColor": ink,
            "labelFont": "InterVariable, Segoe UI, sans-serif",
            "labelFontSize": 12,
        },
    }


def render_formula_card(
    title: str,
    tag: str,
    description: str,
    latex_expr: str,
    variables: list[tuple[str, str]] | None = None,
):
    with st.container(border=True):
        st.markdown(
            formula_header_html(title, tag, description, variables),
            unsafe_allow_html=True,
        )
        st.latex(latex_expr)


def forecast_page(bundle, report):
    stage_label = st.session_state.get("stage", "После РК1")
    st.markdown(
        page_heading_html(
            eyebrow="Индивидуальный расчёт",
            title="Ручной ввод",
            subtitle="Оцени будущий итог дисциплины по рейтингам из журнала Platonus и истории прошлых семестров.",
            badge=stage_label,
            tone="accent",
        ),
        unsafe_allow_html=True,
    )

    controls, result = st.columns([1, 1.12], gap="large")
    with controls:
        with st.container(border=True):
            st.markdown(
                panel_header_html(
                    "Входные рейтинги",
                    "Введи рейтинги периода из журнала Platonus. Они учитывают текущие работы и рубежный контроль.",
                ),
                unsafe_allow_html=True,
            )
            stage_label = st.radio("Момент прогноза", list(STAGES), horizontal=True, key="stage")
            stage = STAGES[stage_label]
            r1 = st.number_input("Рейтинг за первый период (Р1)", 0.0, 100.0, 75.0, 0.5, format="%.2f")
            r2 = None
            if stage == "late":
                r2 = st.number_input("Рейтинг за второй период (Р2)", 0.0, 100.0, 80.0, 0.5, format="%.2f")
            history = None
            if stage in bundle.get("history_stages", {}):
                history = st.number_input(
                    "Средний балл прошлых семестров",
                    0.0,
                    100.0,
                    value=None,
                    step=0.5,
                    format="%.2f",
                    placeholder="По желанию",
                    help="Обычное среднее итогов завершённых дисциплин за все предыдущие семестры по шкале 0–100. Текущий семестр пропусти.",
                )

            other = other_input(bundle, r2, history)
    prediction = predict(bundle,r1,r2,prior_average=history,other_r1=other)
    method = prediction["model"]
    stage_report = report["stages"][stage]

    with result:
        if prediction["status"] == "estimated":
            note = (
                "По рейтингу первого периода. После второго контроля прогноз можно обновить."
                if stage == "early"
                else f"Прогноз экзамена — {decimal(prediction['exam_score'])} из 100. Итог рассчитан при успешной сдаче."
            )
            st.markdown(
                forecast_hero_card_html(
                    "Прогноз итоговой оценки",
                    decimal(prediction["final_grade"]),
                    note,
                    unit="/ 100",
                    badge=MODEL_NAMES.get(method, method),
                ),
                unsafe_allow_html=True,
            )
        elif prediction["status"] == "rating_below_50":
            st.markdown(
                forecast_hero_card_html(
                    "Допуск к экзамену",
                    "Рейтинг ниже 50",
                    "Среднее введённых рейтингов ниже порога допуска. Официальный допуск указан в Platonus.",
                    badge="Порог допуска",
                    tone="warning",
                ),
                unsafe_allow_html=True,
            )
        else:
            exam = prediction["exam_score"]
            shown_exam = "< 50" if round(exam, 1) >= 50 else decimal(exam)
            st.markdown(
                forecast_hero_card_html(
                    "Прогноз экзамена",
                    shown_exam,
                    "Ожидаемый балл ниже порога 50. По правилам AIU при FX/F итог по формуле не выставляется.",
                    unit="/ 100",
                    badge="Риск FX/F",
                    tone="danger",
                ),
                unsafe_allow_html=True,
            )

        if prediction["context_used"]:
            mae_str = decimal(prediction["guidance"]["mae"], 2)
            history_note = "С учётом других предметов"
        elif prediction.get("history_used"):
            history_metrics = report["extensions"][stage]["history"]["test"]
            mae_str = decimal(history_metrics["candidate_mae"], 2)
            history_note = "Учтена история прошлых семестров"
        else:
            winner_metrics = next(row for row in stage_report["models"] if row["name"] == method)
            error = winner_metrics.get("final_test", winner_metrics["test"])["mae"]
            mae_str = decimal(error, 2)
            history_note = "Только рейтинги текущего семестра"

        st.markdown(
            kpi_grid_html(
                [
                    {
                        "label": "Точность на тесте (MAE)",
                        "value": mae_str,
                        "unit": "балла",
                        "note": history_note,
                    },
                    {
                        "label": "Этап прогноза",
                        "value": "7 нед." if stage == "early" else "15 нед.",
                        "note": "После РК1" if stage == "early" else "После РК2 · до экзамена",
                    },
                ]
            ),
            unsafe_allow_html=True,
        )
        if prediction.get("history_used"):
            st.caption(
                f"Учтён средний итог прошлых семестров. Средняя ошибка итоговой оценки на открытом тесте — {mae_str} балла."
            )
        else:
            st.caption(
                f"{MODEL_NAMES.get(method, method)} · Средняя ошибка итоговой оценки на открытом тесте — {mae_str} балла."
            )
        if stage == "early" and r1 < 50:
            st.warning(
                "Рейтинг первого периода ниже 50. В обучающей выборке мало записей с низким итогом "
                "(ошибка в группе 0–49 велика), поэтому точечный прогноз может завышать результат."
            )

    planner(r1,r2,prediction)
    details = prediction.get("explanation")
    if details:
        with st.expander("Как получился прогноз (разложение и формула)", expanded=False):
            target = "итоговой оценки" if stage == "early" else "экзамена"
            st.write(
                f"Модель начинает с базового прогноза {target}. Вклады рейтингов показывают, "
                "на сколько баллов каждый из них меняет оценку для введённых значений."
            )
            contrib_labels = {
                "r1": "Вклад Р1",
                "r2": "Вклад Р2",
                "prior_average": "Вклад среднего прошлых семестров",
                "other_r1": "Вклад Р1 по другим предметам",
            }
            terms_rows = [["Базовый прогноз", decimal(float(details["base"]), 2)]]
            for name, value in details["contributions"].items():
                terms_rows.append([contrib_labels.get(name, name), decimal(float(value), 2)])
            terms_rows.append(["Сумма до ограничения шкалы", decimal(float(details["raw_prediction"]), 2)])
            st.markdown(
                campus_table_html(["Слагаемое", "Баллы"], terms_rows, numeric_cols={1}),
                unsafe_allow_html=True,
            )

            contrib_terms = " ".join(
                f"{'+' if val >= 0 else '-'} {latex_num(abs(val))}"
                for val in details["contributions"].values()
            )
            st.latex(
                rf"\hat{{y}}_{{\text{{raw}}}} = {latex_num(details['base'])} {contrib_terms} = {latex_num(details['raw_prediction'])}"
            )
            if stage == "late":
                exam_val = prediction["exam_score"]
                formula_val = prediction["formula_grade"]
                if prediction["status"] == "estimated":
                    st.markdown(
                        "При допуске и успешной сдаче экзамена AIU рассчитывает итог по формуле академической политики:"
                    )
                else:
                    st.markdown(
                        "Порог допуска или экзамена не выполнен, поэтому итог по формуле не выставляется. "
                        "Условный расчёт при выполнении порогов дал бы:"
                    )
                st.latex(
                    rf"G_{{\text{{итог}}}} = 0.30 \cdot {latex_num(r1)} + 0.30 \cdot {latex_num(r2)} + 0.40 \cdot {latex_num(exam_val)} = {latex_num(formula_val)}"
                )
                st.markdown("[Академическая политика AIU](https://aiu.kz/students/documents/academic-policy?lang=ru)")


def upload_page(bundle, weekly_available):
    st.markdown(
        page_heading_html(
            eyebrow="Массовый расчёт",
            title="Загрузить оценки",
            subtitle="Загрузи ведомость CSV или Excel XLSX, проверь соответствие столбцов и выгрузи готовый прогноз по всем дисциплинам.",
            badge="CSV · XLSX · до 5 МБ",
            tone="accent",
        ),
        unsafe_allow_html=True,
    )

    choices = ["Рейтинги периодов", "Недельные оценки"] if weekly_available else ["Рейтинги периодов"]
    with st.container(border=True):
        mode = st.radio("Какие оценки у тебя есть?", choices, horizontal=True, key="upload_mode")
        weekly = mode == "Недельные оценки"
        history = bool(bundle.get("history_stages")) and not weekly
        if weekly:
            st.write("Одна строка — одна неделя по дисциплине. Для каждой дисциплины загружай оценки только одного студента.")
            horizon = st.radio(
                "Прогноз по неделям до",
                [3, 7, 15],
                horizontal=True,
                key="upload_horizon",
                help="Прогноз использует отметки до выбранной недели включительно.",
            )
            st.caption(
                "«н» даёт 0, «н.п.» исключает занятие из среднего. Балл за РК1 внеси в строку 7-й недели, "
                "за РК2 — в строку 15-й. Недельная модель обучена на 33 студентах курса Java."
            )
        else:
            st.write(
                "Одна строка — одна дисциплина. Для первого прогноза достаточно Р1. "
                "Если заполнен Р2, появятся прогноз экзамена и ожидаемый итог."
            )
            st.caption("Р1 и Р2 — рейтинги всего периода в Platonus. РК1 и РК2 — оценки за отдельные рубежные работы.")

        demo = sample_file(weekly, history)
        template, example = st.columns([1.3, 1.7])
        with template:
            st.download_button(
                "Скачать шаблон CSV",
                demo,
                "weekly_grades.csv" if weekly else "period_grades.csv",
                "text/csv",
                icon=":material/download:",
                key=f"template_{weekly}",
                on_click="ignore",
            )
        with example:
            use_demo = st.toggle("Показать пример с вымышленными оценками", key=f"demo_{weekly}")

        uploaded = st.file_uploader(
            "Загрузи ведомость",
            type=["csv", "xlsx"],
            key=f"upload_{weekly}",
            help="CSV в UTF-8 или Windows-1251, Excel XLSX. До 5 МБ и 5 000 строк. Оценки обрабатываются в памяти текущего приложения.",
        )

    if uploaded is None and not use_demo:
        return
    try:
        if uploaded is None:
            name, payload = "example.csv", demo
            st.caption("Сейчас показаны вымышленные данные из шаблона.")
        else:
            name, payload = uploaded.name, uploaded.getvalue()
        sheet = None
        if name.lower().endswith(".xlsx"):
            sheets = excel_sheets(payload)
            sheet = (
                st.selectbox("Лист книги", sheets, key=f"sheet_{sha256(payload).hexdigest()[:16]}")
                if len(sheets) > 1
                else sheets[0]
            )
        frame = read_grade_file(name, payload, sheet)
        fields = (
            ["course", "week", "lecture", "lab", "self_work", "mc1", "mc2"]
            if weekly
            else ["course", "r1", "r2","other_r1"]
        )
        if history:
            fields.append("prior_average")
        mapping = guess_columns(frame, fields)
        has_required = (
            (mapping["course"] and mapping["week"] and any(mapping[k] for k in ("lecture", "lab", "self_work")))
            if weekly
            else mapping["r1"]
        )
        with st.expander("Соответствие столбцов", expanded=not has_required):
            st.caption("Проверь назначение столбцов. Остальные поля файла пропускаются.")
            options = [None, *frame.columns]
            columns = st.columns(3)
            for index, field in enumerate(fields):
                mapping[field] = columns[index % 3].selectbox(
                    ALIASES[field][0],
                    options,
                    index=options.index(mapping[field]),
                    format_func=lambda value: value if value is not None else "Пропустить",
                    key=f"map_{weekly}_{name}_{sheet}_{field}_{tuple(frame.columns)}",
                )
            chosen = [m for m in mapping.values() if m is not None]
            if len(chosen) != len(set(chosen)):
                raise ValueError("Каждому назначению нужен отдельный столбец.")
        if weekly:
            results = weekly_forecasts(frame, mapping, read_report("weekly.json"), horizon)
        else:
            derived = None
            if history and single_transcript_columns(frame):
                derive = st.checkbox(
                    "Рассчитать средний балл из этой ведомости одного студента",
                    key=f"derive_transcript_{sha256(payload).hexdigest()[:16]}_{sheet}",
                    help=(
                        "Включи, если весь файл относится к одному студенту и номера семестров сквозные. "
                        "Учтутся числовые итоги дисциплин со статусом completed или «завершена» из строго предыдущих "
                        "семестров, даже если у них пустые Р1 и Р2. Явно введённый средний балл имеет приоритет в своей строке."
                    ),
                )
                if derive:
                    derived = transcript_history(frame)
            st.caption("Средний Р1 других предметов учитывается только без Р2 и истории. Границы рассчитаны по прошлым ошибкам, итог может выйти за их пределы.")
            ongoing = ongoing_courses(frame)
            if ongoing is not None and st.checkbox(
                "Показать только текущие дисциплины",
                value=True,
                key=f"current_courses_{sha256(payload).hexdigest()[:16]}_{sheet}",
            ):
                frame = frame.loc[ongoing]
            results = rating_forecasts(frame, mapping, bundle, derived_history=derived)
    except ValueError as exc:
        st.warning(str(exc))
        return

    ready = int(results["Итог"].notna().sum())
    avg_final = results["Итог"].dropna().mean() if ready else None
    st.markdown(
        kpi_grid_html(
            [
                {"label": "Дисциплин в таблице", "value": str(len(results)), "note": "Обработано в памяти"},
                {"label": "Числовой прогноз", "value": f"{ready} / {len(results)}", "note": "С учётом порогов допуска"},
                {
                    "label": "Средний прогноз итога",
                    "value": decimal(avg_final, 1) if avg_final is not None else "—",
                    "unit": "/ 100" if avg_final is not None else "",
                    "note": "По готовым строкам",
                },
            ]
        ),
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown(
            panel_header_html(
                "Прогноз по дисциплинам",
                f"Числовой итог получен в {ready} из {len(results)} случаев. Строки с пропусками или ограничениями отмечены в столбце «Статус».",
            ),
            unsafe_allow_html=True,
        )
        st.dataframe(
            results,
            hide_index=True,
            width="stretch",
            column_config={
                "Итог": st.column_config.NumberColumn("Прогноз итога", format="%.2f"),
                "Экзамен": st.column_config.NumberColumn("Прогноз экзамена", format="%.2f"),
                "Статус": st.column_config.TextColumn(width=320),
                **{
                    name: st.column_config.NumberColumn(format="%.2f")
                    for name in ("Нижняя граница", "Верхняя граница")
                    if name in results
                },
            },
        )
        st.download_button(
            "Скачать результаты CSV",
            results_csv(results),
            "grade_forecasts.csv",
            "text/csv",
            type="primary",
            icon=":material/download:",
            key=f"export_{weekly}",
            on_click="ignore",
        )


def render_math_formulas_section():
    st.markdown(
        panel_header_html(
            "Математические формулы моделей и оценивания",
            "Точные уравнения, используемые при обучении CatBoost/Ridge, расчёте итоговой оценки AIU и вычислении ошибок на отложенной выборке.",
            badge="KaTeX · Спецификация",
            tone="accent",
        ),
        unsafe_allow_html=True,
    )

    row1_left, row1_right = st.columns(2, gap="large")
    with row1_left:
        render_formula_card(
            "1. Итоговая оценка AIU и допуск",
            "После РК2",
            "После второго рубежного контроля модель оценивает балл за экзамен, а итоговая оценка рассчитывается по формуле AIU при выполнении обоих порогов.",
            r"\begin{gathered} G_{\text{final}} = 0.30 \cdot P_1 + 0.30 \cdot P_2 + 0.40 \cdot \hat{E} \\[6pt] \frac{P_1 + P_2}{2} \ge 50, \qquad \hat{E} \ge 50 \end{gathered}",
            variables=[
                ("P₁, P₂", "рейтинги 1 и 2 периодов"),
                ("Ê", "прогноз экзамена"),
            ],
        )
    with row1_right:
        render_formula_card(
            "2. Разложение прогноза и клиппинг",
            "SHAP / Линейная",
            "Сырой прогноз складывается из базового значения выборки и вкладов признаков, после чего ограничивается шкалой от 0 до 100 баллов.",
            r"\hat{y} = \operatorname{clip}\!\left(\phi_0 + \sum_{j=1}^{k} \phi_j(x_j),\; 0,\; 100\right)",
            variables=[
                ("φ₀", "базовое ожидание модели"),
                ("φⱼ(xⱼ)", "вклад признака xⱼ"),
            ],
        )

    row2_left, row2_right = st.columns(2, gap="large")
    with row2_left:
        render_formula_card(
            "3. Средний балл прошлых семестров",
            "История",
            "При наличии истории учитывается среднее завершённых дисциплин строго предыдущих семестров одного студента; текущий семестр исключён.",
            r"\bar{G}_{\text{prev}}(s, t) = \frac{1}{|H_{s,<t}|} \sum_{i \in H_{s,<t}} G_i",
            variables=[
                ("H(s, < t)", "завершённые курсы студента s до семестра t"),
                ("Gᵢ", "итоговый балл по шкале 0–100"),
            ],
        )
    with row2_right:
        render_formula_card(
            "4. Гребневая регрессия (Ridge) и недельный вес",
            "Недельный журнал",
            "Признаки стандартизируются (z-оценка), затем применяется L2-регуляризация. Базовое правило курса взвешивает доступные виды работ.",
            r"\begin{gathered} \min_{w,\,b} \sum_{i=1}^{n}\left(y_i - w^\top z_i - b\right)^2 + \alpha\|w\|_2^2 \\[6pt] z_{ij} = \frac{x_{ij} - \mu_j}{\sigma_j}, \qquad \alpha = 10 \end{gathered}",
            variables=[
                ("w_лек = 0.20", "лекции"),
                ("w_лаб = 0.50", "лабораторные"),
                ("w_СРС = 0.30", "самостоятельная"),
            ],
        )

    render_formula_card(
        "5. Базовое правило, линейная регрессия и CatBoost",
        "Рейтинги периодов",
        "Базовое правило использует первый рейтинг для прогноза итога и среднее двух рейтингов для прогноза экзамена. Линейная модель складывает взвешенные признаки, а CatBoost суммирует поправки деревьев.",
        r"\begin{gathered}\hat G_{\mathrm{base}}=P_1,\quad\hat E_{\mathrm{base}}=(P_1+P_2)/2\\[6pt]f_{\mathrm{linear}}(x)=\beta_0+\sum_j\beta_jx_j\\[6pt]f_{\mathrm{CatBoost}}(x)=b+\eta\sum_{m=1}^{M}T_m(x)\end{gathered}",
        variables=[
            ("x", "доступные рейтинги и средний балл прошлых семестров, если он указан"),
            ("Tₘ(x)", "поправка дерева до умножения на скорость обучения"),
            ("M = 250, η = 0,07", "число деревьев и скорость обучения"),
        ],
    )
    render_formula_card(
        "6. Метрики качества на отложенной тестовой выборке",
        "Валидация и тест",
        "Выбор победителя осуществляется по минимальной средней абсолютной ошибке (MAE) на валидации; дополнительно контролируются RMSE, смещение (Bias) и R².",
        r"\begin{gathered} \text{MAE} = \frac{1}{n}\sum_{i=1}^{n}|y_i - \hat{y}_i|, \qquad \text{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i - \hat{y}_i)^2} \\[6pt] \text{Bias} = \frac{1}{n}\sum_{i=1}^{n}(\hat{y}_i - y_i), \qquad R^2 = 1 - \frac{\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}{\sum_{i=1}^{n}(y_i - \bar{y})^2} \end{gathered}",
    )


def model_evaluation(report, dark: bool):
    st.markdown(
        page_heading_html(
            eyebrow="Валидация и методология",
            title="Точность модели",
            subtitle="Сравнение алгоритмов на открытой казахстанской выборке, анализ ошибок по диапазонам и математические формулы расчётов.",
            badge="Тест: семестр 4",
            tone="accent",
        ),
        unsafe_allow_html=True,
    )

    stage_label = st.radio("Этап проверки", list(STAGES), horizontal=True, key="test_stage")
    stage = STAGES[stage_label]
    info = report["stages"][stage]
    native_target = "итоговой оценки" if stage == "early" else "экзамена"
    winner_name = MODEL_NAMES.get(info["winner"], info["winner"])
    winner_row = next(row for row in info["models"] if row["name"] == info["winner"])
    history_info = report.get("extensions", {}).get(stage, {}).get("history", {}).get("test")
    history_mae = (
        decimal(history_info["candidate_mae"], 2)
        if history_info and history_info.get("candidate_mae") is not None
        else "—"
    )

    history_card_label = "С прошлым средним" if stage == "early" else "MAE итога с историей"
    if history_info and stage == "late":
        no_hist_final = decimal(winner_row["final_test"]["mae"], 2)
        hist_exam = decimal(history_info["native_test"]["mae"], 2)
        history_card_note = f"Без истории — {no_hist_final} · экзамен — {hist_exam}"
    elif history_info:
        history_card_note = f"На {history_info['rows']} записях с историей"
    else:
        history_card_note = "История семестров"

    st.markdown(
        kpi_grid_html(
            [
                {
                    "label": "Лучшая модель",
                    "value": winner_name,
                    "note": "Выбрана по MAE валидации",
                },
                {
                    "label": f"MAE {native_target}",
                    "value": decimal(winner_row["test"]["mae"], 2),
                    "unit": "балла",
                    "note": f"RMSE теста — {decimal(winner_row['test']['rmse'], 2)}",
                },
                {
                    "label": history_card_label,
                    "value": history_mae,
                    "unit": "балла" if history_mae != "—" else "",
                    "note": history_card_note,
                },
                {
                    "label": "Тестовая выборка",
                    "value": f"{report['split']['test']['rows']:,}".replace(",", "\u202f"),
                    "unit": "записей",
                    "note": f"{report['split']['test']['students']} новых студентов",
                },
            ]
        ),
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown(
            panel_header_html(
                "Сравнение моделей",
                f"Модель выбиралась по средней абсолютной ошибке прогноза {native_target} на валидации. Ошибки приведены в баллах по шкале от 0 до 100.",
                badge=f"Победитель: {winner_name}",
                tone="success",
            ),
            unsafe_allow_html=True,
        )
        headers = ["Метод", "MAE валидации", "MAE теста", "RMSE теста"]
        if stage == "late":
            headers.append("MAE итога по формуле")
        comp_rows = []
        winner_idx = None
        for idx, row in enumerate(info["models"]):
            if row["name"] == info["winner"]:
                winner_idx = idx
            vals = [
                MODEL_NAMES.get(row["name"], row["name"]),
                decimal(row["validation"]["mae"], 2),
                decimal(row["test"]["mae"], 2),
                decimal(row["test"]["rmse"], 2),
            ]
            if stage == "late":
                vals.append(decimal(row["final_test"]["mae"], 2))
            comp_rows.append(vals)
        st.markdown(
            campus_table_html(
                headers,
                comp_rows,
                numeric_cols=set(range(1, len(headers))),
                highlight_row=winner_idx,
            ),
            unsafe_allow_html=True,
        )
        st.caption("MAE — средняя абсолютная ошибка. RMSE сильнее учитывает большие промахи.")

        if history_info and history_info.get("candidate_mae") is not None:
            st.write(
                f"На {history_info['rows']} записях с доступной историей средняя ошибка итоговой оценки "
                f"составила **{decimal(history_info['candidate_mae'], 2)} балла** с учётом прошлых семестров "
                f"и **{decimal(history_info['reference_mae'], 2)}** по одним рейтингам."
            )
        if stage == "late":
            st.caption(
                "MAE итога по формуле рассчитана на всём открытом тесте. В кабинете AIU выставление итога зависит от допуска и сдачи экзамена."
            )
            shown = info.get("displayed_final_test")
            if shown and shown.get("mae") is not None:
                st.write(
                    f"При применении порогов допуска и экзамена числовой итог выдан для "
                    f"**{shown['rows']} из {shown['total_rows']}** тестовых записей. "
                    f"На них средняя ошибка итогового балла — **{decimal(shown['mae'], 2)}**."
                )

    accent = chart_accent(dark)
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            st.markdown(
                panel_header_html(
                    "Ошибки по диапазонам",
                    f"Средняя ошибка по фактическому баллу {native_target} на тесте.",
                ),
                unsafe_allow_html=True,
            )
            bands = pd.DataFrame(info["errors"]["bands"])
            bands = bands.loc[bands["count"].gt(0)].rename(
                columns={"label": "Диапазон", "mae": "MAE", "count": "Наблюдения"}
            )
            if not bands.empty:
                st.vega_lite_chart(
                    bands,
                    {
                        "config": vega_theme_config(dark),
                        "mark": {"type": "bar", "color": accent, "cornerRadiusEnd": 6},
                        "height": 200,
                        "encoding": {
                            "x": {
                                "field": "Диапазон",
                                "type": "ordinal",
                                "sort": None,
                                "axis": {"labelAngle": 0, "title": "Фактический балл"},
                            },
                            "y": {"field": "MAE", "type": "quantitative", "title": "Ошибка, баллы"},
                            "tooltip": [{"field": "Диапазон"}, {"field": "Наблюдения"}, {"field": "MAE", "format": ".2f"}],
                        },
                    },
                    width="stretch",
                )
                band_rows = [
                    {
                        "label": row["Диапазон"],
                        "value": float(row["MAE"]),
                        "display": f"{decimal(row['MAE'], 2)} ({int(row['Наблюдения'])})",
                    }
                    for _, row in bands.iterrows()
                ]
                st.markdown(band_bars_html(band_rows), unsafe_allow_html=True)

    with right:
        with st.container(border=True):
            st.markdown(
                panel_header_html(
                    "Разделение данных",
                    "Тест состоит из более позднего семестра. Один студент встречается только в одной из трёх выборок.",
                ),
                unsafe_allow_html=True,
            )
            split_labels = {"train": "Обучение", "validation": "Валидация", "test": "Тест"}
            split_rows = [
                [
                    label,
                    f"{report['split'][key]['students']:,}".replace(",", "\u202f"),
                    f"{report['split'][key]['rows']:,}".replace(",", "\u202f"),
                ]
                for key, label in split_labels.items()
            ]
            st.markdown(
                campus_table_html(
                    ["Выборка", "Студенты", "Записи"],
                    split_rows,
                    numeric_cols={1, 2},
                ),
                unsafe_allow_html=True,
            )

    st.divider()
    render_math_formulas_section()

    with st.expander("Примеры наибольших ошибок"):
        examples = pd.DataFrame(info["errors"]["examples"])
        if stage == "early":
            examples = examples.drop(columns=["r2"], errors="ignore")
        columns = {
            "r1": "Р1",
            "r2": "Р2",
            "actual": "Факт",
            "predicted": "Прогноз",
            "absolute_error": "Абсолютная ошибка",
        }
        examples = examples[[k for k in columns if k in examples]].rename(columns=columns)
        ex_headers = list(examples.columns)
        ex_rows = [[decimal(val, 2) for val in row] for row in examples.itertuples(index=False, name=None)]
        st.markdown(
            campus_table_html(
                ex_headers,
                ex_rows,
                numeric_cols=set(range(len(ex_headers))),
            ),
            unsafe_allow_html=True,
        )

    with st.expander("Вклад рейтингов в прогноз CatBoost (SHAP)"):
        shap = info["catboost_shap"]
        st.write(
            f"Средний абсолютный вклад каждого рейтинга в прогноз CatBoost по {shap['rows']} "
            "валидационным записям. Единица измерения — балл целевой оценки."
        )
        shap_rows = [
            [k.upper().replace("R", "Р"), decimal(float(v), 2)]
            for k, v in shap["mean_abs_effect"].items()
        ]
        st.markdown(
            campus_table_html(["Рейтинг", "Средний вклад"], shap_rows, numeric_cols={1}),
            unsafe_allow_html=True,
        )

    with st.expander("Распределение оценок в обучающей выборке"):
        histogram = pd.DataFrame(report["eda"]["histogram"]).rename(
            columns={"label": "Итоговый балл", "count": "Записи"}
        )
        st.vega_lite_chart(
            histogram,
            {
                "config": vega_theme_config(dark),
                "height": 210,
                "mark": {"type": "bar", "color": accent, "cornerRadiusEnd": 4},
                "encoding": {
                    "x": {"field": "Итоговый балл", "type": "ordinal", "sort": None, "axis": {"labelAngle": 0}},
                    "y": {"field": "Записи", "type": "quantitative"},
                    "tooltip": [{"field": "Итоговый балл"}, {"field": "Записи"}],
                },
            },
            width="stretch",
        )

    st.markdown(
        "[Данные исследования](https://github.com/Mikhail31415/cgpa-prediction/tree/main/data/final_grade_prediction_dataset)"
    )


@st.cache_data(show_spinner=False)
def java_gradebook():
    directory = Path(__file__).resolve().parent / "datasets"
    lectures = pd.read_csv(directory / "kz_java_15_weeks.csv")
    assignments = pd.read_csv(directory / "kz_java_assignments.csv")
    return lectures.merge(assignments, on="student_id", validate="one_to_one").set_index("student_id")


def weekly_prediction(report):
    from grade_forecast.validation import predict_weekly

    with st.container(border=True):
        st.markdown(
            panel_header_html(
                "Прогноз по текущим работам",
                f"Модель обучена на {report['n_students']} студентах казахстанского курса Java. "
                "Она использует оценки за лекции, лабораторные, самостоятельные работы и доступные РК.",
                badge="Ridge · α = 10",
                tone="accent",
            ),
            unsafe_allow_html=True,
        )
        week = st.radio(
            "Неделя прогноза",
            [h["week"] for h in report["horizons"]],
            key="new_week",
            horizontal=True,
        )
        student = java_gradebook().iloc[0]
        activity_names = {"lecture": "Лекции", "lab": "Лабораторные", "self_work": "Самостоятельные"}
        sample = {"Неделя": list(range(1, week + 1))}
        for prefix, label in activity_names.items():
            values = [student[f"{prefix}_week_{i:02d}"] for i in sample["Неделя"]]
            sample[label] = ["" if pd.isna(value) else f"{value:g}" for value in values]
        st.caption(
            "В таблице пример из открытой ведомости Java. Можно заменить оценки своими. "
            "Введи балл 0–100, «н» за отсутствие или «н.п.» за неделю без оценивания. "
            "Пустая клетка означает, что балл ещё неизвестен."
        )
        edited = st.data_editor(
            pd.DataFrame(sample),
            hide_index=True,
            num_rows="fixed",
            disabled=["Неделя"],
            key=f"new_marks_{week}",
            width="stretch",
            column_config={label: st.column_config.TextColumn(label) for label in activity_names.values()},
        )
        mc1 = mc2 = None
        if week >= 7:
            left, right = st.columns(2)
            mc1 = left.number_input(
                "Балл за РК1",
                0.0,
                100.0,
                float(student["MC1"]),
                0.5,
                format="%.2f",
                key=f"weekly_mc1_{week}",
            )
            if week == 15:
                mc2 = right.number_input(
                    "Балл за РК2",
                    0.0,
                    100.0,
                    float(student["MC2"]),
                    0.5,
                    format="%.2f",
                    key="weekly_mc2",
                )

    marks = {
        prefix: [None if pd.isna(value) else str(value).strip().replace(",", ".") for value in edited[label]]
        for prefix, label in activity_names.items()
    }
    try:
        result = predict_weekly(report, week, marks, mc1=mc1, mc2=mc2)
    except ValueError as exc:
        st.warning(str(exc))
        return
    if result["prediction"] is None:
        st.info("Чтобы рассчитать прогноз, внеси хотя бы одну выставленную оценку или отметку «н».")
        return

    horizon = next(h for h in report["horizons"] if h["week"] == week)
    study_mae = next(m["mae"] for m in horizon["models"] if m["model"] == "ridge")
    st.markdown(
        forecast_hero_card_html(
            "Прогноз итоговой оценки по недельным данным",
            decimal(result["prediction"]),
            f"Учтено отметок — {result['observations']}. Средняя ошибка на отложенных студентах курса Java для недели {week} — {decimal(study_mae, 2)} балла.",
            unit="/ 100",
            badge=f"Неделя {week}",
        ),
        unsafe_allow_html=True,
    )

    show_journal(marks, week)
    if week == 3:
        formula_title = "Формула весов курса и стандартизации признаков"
        formula_desc = (
            "На 3-й неделе базовое правило взвешивает доступные виды работ "
            "(0.20 · лекции + 0.50 · лабораторные + 0.30 · СРС), а модель Ridge учитывает "
            "также долю нулей/пропусков «н»."
        )
        formula_tex = (
            r"\hat{y}_{\text{base}} = \frac{\sum_{c \in C_{\text{avail}}} w_c \bar{m}_c}{\sum_{c \in C_{\text{avail}}} w_c}, "
            r"\qquad \hat{y}_{\text{ridge}} = \operatorname{clip}\!\left(w^\top \frac{x - \mu}{\sigma} + b,\; 0,\; 100\right)"
        )
        formula_vars = [
            ("w_лек = 0.20", "лекции"),
            ("w_лаб = 0.50", "лабораторные"),
            ("w_СРС = 0.30", "самостоятельная"),
        ]
    elif week == 7:
        formula_title = "Модель 7-й недели: стандартизация и Ridge"
        formula_desc = (
            "На 7-й неделе базовым ориентиром служит первый рейтинг (Rat1), а модель Ridge "
            "использует средние по видам работ, долю нулей/пропусков «н» и балл РК1."
        )
        formula_tex = (
            r"\hat{y}_{\text{base}} = \text{Rat}_1, "
            r"\qquad \hat{y}_{\text{ridge}} = \operatorname{clip}\!\left(w^\top \frac{x - \mu}{\sigma} + b,\; 0,\; 100\right)"
        )
        formula_vars = [
            ("Rat₁", "первый рейтинг курса"),
            ("РК₁", "балл первого рубежного контроля"),
        ]
    else:
        baseline_mae = next(m["mae"] for m in horizon["models"] if m["model"] == "baseline")
        formula_title = "Модель 15-й недели: стандартизация и Ridge"
        formula_desc = (
            f"На 15-й неделе базовое правило равно среднему двух рейтингов (MAE = {decimal(baseline_mae, 2)} на курсе Java), "
            "а модель Ridge использует недельные средние, долю нулей/пропусков «н» и оба РК."
        )
        formula_tex = (
            r"\hat{y}_{\text{base}} = \frac{\text{Rat}_1 + \text{Rat}_2}{2}, "
            r"\qquad \hat{y}_{\text{ridge}} = \operatorname{clip}\!\left(w^\top \frac{x - \mu}{\sigma} + b,\; 0,\; 100\right)"
        )
        formula_vars = [
            ("Rat₁, Rat₂", "первый и второй рейтинги"),
            ("РК₁, РК₂", "баллы рубежных контролей"),
        ]

    render_formula_card(
        formula_title,
        f"Горизонт {week} нед.",
        formula_desc,
        formula_tex,
        variables=formula_vars,
    )


def weekly_example(horizons):
    with st.container(border=True):
        st.markdown(
            panel_header_html("Динамика одного студента"),
            unsafe_allow_html=True,
        )
        student_input, week_input = st.columns(2, gap="large")
        with student_input:
            student_id = st.selectbox(
                "Студент в открытом наборе Java",
                [r["student_id"] for r in horizons[0]["predictions"]],
                format_func=lambda value: f"Студент № {value}",
            )
        with week_input:
            week = st.radio(
                "Доступны оценки по неделю включительно",
                [h["week"] for h in horizons],
                horizontal=True,
                key="example_week",
            )
        horizon = next(h for h in horizons if h["week"] == week)
        item = next(r for r in horizon["predictions"] if r["student_id"] == student_id)
        reveal = st.checkbox("Раскрыть итог из ведомости")

        metrics_items = [
            {"label": "Прогноз модели", "value": decimal(item["predicted"]), "unit": "/ 100"},
            {"label": "Базовое правило", "value": decimal(item["baseline"]), "unit": "/ 100"},
        ]
        if reveal:
            metrics_items.append(
                {
                    "label": "Фактический итог",
                    "value": decimal(item["actual"]),
                    "unit": "/ 100",
                    "note": f"Абсолютная ошибка модели — {decimal(abs(item['predicted'] - item['actual']))} балла",
                }
            )
        st.markdown(kpi_grid_html(metrics_items), unsafe_allow_html=True)

        with st.expander("Какие оценки уже были известны"):
            student = java_gradebook().loc[student_id]
            marks = pd.DataFrame(
                {
                    "Неделя": range(1, week + 1),
                    **{
                        label: [student[f"{prefix}_week_{i:02d}"] for i in range(1, week + 1)]
                        for label, prefix in (
                            ("Лекции", "lecture"),
                            ("Лабораторные", "lab"),
                            ("Самостоятельные", "self_work"),
                        )
                    },
                }
            )
            st.dataframe(marks, hide_index=True, width="stretch")
            if week >= 7:
                controls = [f"РК1 — {decimal(student['MC1'])}"]
                if week >= 15:
                    controls.append(f"РК2 — {decimal(student['MC2'])}")
                st.write(" · ".join(controls))


def weekly_evaluation(dark: bool):
    report = read_report("weekly.json")
    st.markdown(
        page_heading_html(
            eyebrow="Курс Java · 15 недель",
            title="Недельный журнал",
            subtitle="Ранний прогноз итоговой оценки по текущим недельным баллам за лекции, лабораторные, СРС и рубежные контроли.",
            badge=f"{report['n_students']} студентов",
            tone="accent",
        ),
        unsafe_allow_html=True,
    )
    action = st.radio(
        "Недельные данные",
        ["Прогноз по ведомости", "Проверка на курсе Java"],
        horizontal=True,
        key="weekly_action",
    )
    if action == "Прогноз по ведомости":
        weekly_prediction(report)
        st.markdown("[Исследование и исходные таблицы](https://doi.org/10.1080/2331186X.2025.2481008)")
        return

    st.write(
        f"Открытая ведомость по курсу Java содержит {report['n_students']} студентов. "
        f"Для каждого срока прогноз проверен по {report['n_splits']} частям выборки. "
        "Каждый студент получил прогноз от модели, обученной на других студентах."
    )
    weekly_example(report["horizons"])

    with st.container(border=True):
        st.markdown(
            panel_header_html(
                "Ошибка по всему потоку",
                "Это один учебный поток. Точность для других курсов нужно оценивать отдельно.",
            ),
            unsafe_allow_html=True,
        )
        rows = [
            {
                "Неделя": h["week"],
                "Метод": MODEL_NAMES.get(m["model"], m["model"]),
                "MAE": m["mae"],
                "RMSE": m["rmse"],
            }
            for h in report["horizons"]
            for m in h["models"]
        ]
        df = pd.DataFrame(rows)
        accent = chart_accent(dark)
        st.vega_lite_chart(
            df,
            {
                "config": vega_theme_config(dark),
                "height": 250,
                "mark": {"type": "line", "point": {"filled": True, "size": 90}, "strokeWidth": 3},
                "encoding": {
                    "x": {
                        "field": "Неделя",
                        "type": "quantitative",
                        "axis": {"values": [h["week"] for h in report["horizons"]]},
                        "title": "Учебная неделя",
                    },
                    "y": {"field": "MAE", "type": "quantitative", "title": "Средняя ошибка, баллы"},
                    "color": {
                        "field": "Метод",
                        "type": "nominal",
                        "scale": {"range": [ACCENT_SECONDARY, accent]},
                        "legend": {"orient": "bottom", "title": None},
                    },
                    "tooltip": [{"field": "Неделя"}, {"field": "Метод"}, {"field": "MAE", "format": ".2f"}],
                },
            },
            width="stretch",
        )

    with st.expander("Численные результаты и правила недель"):
        weekly_rows = [
            [str(int(r["Неделя"])), str(r["Метод"]), decimal(float(r["MAE"]), 2), decimal(float(r["RMSE"]), 2)]
            for _, r in df.iterrows()
        ]
        st.markdown(
            campus_table_html(["Неделя", "Метод", "MAE", "RMSE"], weekly_rows, numeric_cols={0, 2, 3}),
            unsafe_allow_html=True,
        )
        for horizon in report["horizons"]:
            if "baseline_rule" in horizon:
                st.write(f"**Неделя {horizon['week']}.** {horizon['baseline_rule']}")
    st.markdown("[Исследование и таблицы по неделям](https://doi.org/10.1080/2331186X.2025.2481008)")


def main():
    st.set_page_config(
        page_title="AIU Forecast · Прогноз итоговой оценки",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    language = st.sidebar.selectbox('Тіл / Язык / Language', ['ru', 'kk', 'en'], format_func=lambda x: {'ru': 'Русский', 'kk': 'Қазақша', 'en': 'English'}[x], key='language')
    if language != 'ru':
        from grade_forecast.localized_ui import main as localized_main
        localized_main()
        return
    bundle_file = ARTIFACTS / "forecast.json"
    weekly_available = (ARTIFACTS / "weekly.json").is_file()
    sections = (
        ["Загрузить оценки", "Ручной ввод"]
        + (["Недельный журнал"] if weekly_available else [])
        + ["Точность модели"]
    )

    with st.sidebar:
        st.markdown(brand_header_html(), unsafe_allow_html=True)
        st.markdown('<div class="sidebar-nav-label">Навигация</div>', unsafe_allow_html=True)
        section = st.radio(
            "Раздел",
            sections,
            key="section_nav",
            label_visibility="collapsed",
        )
        st.markdown("<div style='height: 12px'></div>", unsafe_allow_html=True)
        dark_mode = st.toggle("Тёмная тема", value=False, key="dark_theme")
        st.markdown(
            """
            <div class="sidebar-credit">
              <strong>Astana International University</strong><br/>
              15 учебных недель · 100-балльная шкала<br/>
              Оценка носит рекомендательный характер
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(build_theme_css(dark=dark_mode), unsafe_allow_html=True)

    if not bundle_file.is_file() or not (ARTIFACTS / "public_metrics.json").is_file():
        st.info("Для первого запуска подготовь данные и обучи модели по инструкции в README проекта.")
        st.stop()

    bundle = cached_bundle(bundle_file.stat().st_mtime_ns)
    report = read_report("public_metrics.json")

    if section == "Загрузить оценки":
        upload_page(bundle, weekly_available)
    elif section == "Ручной ввод":
        forecast_page(bundle, report)
    elif section == "Точность модели":
        model_evaluation(report, dark_mode)
        context_comparison(bundle)
    elif section == "Недельный журнал":
        weekly_evaluation(dark_mode)


if __name__ == "__main__":
    main()
