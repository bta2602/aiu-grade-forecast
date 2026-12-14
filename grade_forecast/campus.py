"""Shared Campus shell, local upload cache and defense examples for all locales."""

from datetime import date
from functools import lru_cache
from hashlib import sha256
from html import escape
from pathlib import Path

import streamlit as st

from grade_forecast.planner_ui import t
from grade_forecast.ui_theme import brand_header_html, build_theme_css, panel_header_html
from grade_forecast.uploads import (
    read_grade_file,
    excel_sheets,
    transcript_context,
    single_transcript_columns,
)

DEMO = Path(__file__).resolve().parents[1] / "datasets" / "demo"
EXAMPLES = {
    "01_early": ("Первый рейтинг", "Бірінші рейтинг", "First rating"),
    "02_exam": ("Перед экзаменом", "Емтихан алдында", "Before the exam"),
    "03_transcript": ("Три семестра", "Үш семестр", "Three semesters"),
    "04_weekly": ("15 недель", "15 апта", "15 weeks"),
    "05_checks": ("Ошибки и допуск", "Қателер мен рұқсат", "Errors and eligibility"),
    "06_batch": ("5 000 записей", "5 000 жазба", "5,000 records"),
}


@lru_cache(maxsize=6)
def example(name):
    if name not in EXAMPLES:
        raise ValueError(name)
    return (DEMO / (name + ".csv")).read_bytes()


def parsed_upload(name, payload, select_sheet):
    # One file per browser session. Never cache personal files in a shared Streamlit cache.
    digest = sha256(payload).hexdigest()
    xlsx = name.lower().endswith(".xlsx")
    previous = st.session_state.get("_last_table", {})
    if previous.get("key") != (digest, xlsx):
        previous = {"key": (digest, xlsx), "sheets": excel_sheets(payload) if xlsx else []}
    sheets = previous["sheets"]
    sheet = select_sheet(sheets) if len(sheets) > 1 else (sheets or [None])[0]
    if "frame" not in previous or previous.get("sheet") != sheet:
        previous.update(sheet=sheet, frame=read_grade_file(name, payload, sheet))
        st.session_state["_last_table"] = previous
    return previous["frame"], sheet


def shell():
    lang = st.session_state.get("language", "ru")
    with st.sidebar:
        st.markdown(
            brand_header_html(t("Прогноз успеваемости", "Үлгерім болжамы", "Grade forecast")),
            unsafe_allow_html=True,
        )
        navigation = st.container()
        st.markdown(
            '<div class="sidebar-credit"><strong>Astana International University</strong><br>'
            + t("15 недель · 100 баллов", "15 апта · 100 балл", "15 weeks · 100 points")
            + "</div>",
            unsafe_allow_html=True,
        )
    with st.container(key="campus_top"):
        stamp, language, theme = st.columns([5.1, 1.85, 1.7], vertical_alignment="center", gap="small")
        with stamp:
            st.markdown(
                '<div class="campus-date"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="5" width="18" height="16" rx="4"/><path d="M7 3v5M17 3v5M3 11h18"/></svg>'
                + date.today().strftime("%d.%m.%Y")
                + " · "
                + t("Личный кабинет", "Жеке кабинет", "My workspace")
                + "</div>",
                unsafe_allow_html=True,
            )
        with language:
            st.selectbox(
                "Тіл / Язык / Language",
                ["ru", "kk", "en"],
                format_func={"ru": "Русский", "kk": "Қазақша", "en": "English"}.get,
                key="language",
                label_visibility="collapsed",
            )
        with theme:
            dark = st.toggle(t("Тёмная тема", "Түнгі режим", "Dark theme"), key="dark_theme")
    drop = t("Перетащите файл сюда", "Файлды осында апарыңыз", "Drop your file here")
    choose = t("Выбрать файл", "Файлды таңдау", "Choose file")
    st.markdown(
        build_theme_css(dark) + f'<style>:root{{--drop-tip:"{drop}";--choose-file:"{choose}"}}</style>',
        unsafe_allow_html=True,
    )
    return navigation, lang, dark


def _activate_demo(key):
    st.session_state[key] = True


def upload_choices(weekly, template, localized=False):
    file_col, samples = st.columns([1.1, 1], gap="medium")
    with file_col, st.container(border=True, key="campus_file"):
        st.markdown(
            panel_header_html(
                t("Своя ведомость", "Жеке ведомость", "Your gradebook"),
                t("До 5 МБ и 5 000 строк", "5 МБ және 5 000 жолға дейін", "Up to 5 MB and 5,000 rows"),
                "CSV · XLSX",
            ),
            unsafe_allow_html=True,
        )
        file = st.file_uploader(
            t("Загрузи ведомость", "Бағалар кестесі", "Gradebook"),
            type=["csv", "xlsx"],
            label_visibility="collapsed",
            key=f"{'intl_file' if localized else 'upload'}_{weekly}",
        )
        st.download_button(
            t("Скачать шаблон CSV", "CSV үлгісі", "CSV template"),
            template,
            "weekly_grades.csv" if weekly else "period_grades.csv",
            "text/csv",
            icon=":material/download:",
            on_click="ignore",
            key=f"template_{weekly}",
        )
    with samples, st.container(border=True, key="campus_demos"):
        st.markdown(
            panel_header_html(
                t("Демонстрация", "Көрсетілім", "Demo datasets"),
                t(
                    "Вымышленные данные для проверки прогноза",
                    "Болжамды тексеруге арналған жасанды деректер",
                    "Fictional records for testing the forecast",
                ),
            ),
            unsafe_allow_html=True,
        )
        options = ["sample"] + [k for k in EXAMPLES if (k == "04_weekly") == weekly]
        label = t("Быстрый пример", "Қысқа мысал", "Quick example")
        switch_key = "intl_demo" if localized else f"demo_{weekly}"
        chosen = st.selectbox(
            t("Набор данных", "Деректер жиыны", "Dataset"),
            options,
            format_func=lambda k: label if k == "sample" else t(*EXAMPLES[k]),
            key=f"demo_set_{weekly}",
            label_visibility="collapsed",
            disabled=file is not None,
            on_change=_activate_demo,
            args=(switch_key,),
        )
        switch = st.checkbox if localized else st.toggle
        active = switch(
            t("Показать пример", "Ойдан алынған мысал", "Use fictional example"),
            key=switch_key,
            disabled=file is not None,
        )
        payload = template if chosen == "sample" else example(chosen)
        if chosen != "sample":
            st.download_button(
                t("Скачать набор", "Жиынды жүктеу", "Download dataset"),
                payload,
                chosen + ".csv",
                "text/csv",
                icon=":material/download:",
                on_click="ignore",
            )
        if file is not None:
            st.caption(
                t("Сейчас выбрана ваша ведомость.", "Жеке кесте таңдалды.", "Using your uploaded file.")
            )
        elif chosen == "03_transcript":
            st.caption(
                t(
                    "Включите расчёт среднего из ведомости ниже.",
                    "Төменде кестеден орташа балды есептеуді қосыңыз.",
                    "Enable history from this transcript below.",
                )
            )
        elif chosen == "sample":
            st.caption(
                t(
                    "Для примера загружать файл не нужно.",
                    "Мысал үшін файл қажет емес.",
                    "No file required for this example.",
                )
            )
    if file is None and not active:
        st.session_state.pop("_last_table", None)
    return file, active, payload


def offer_context(frame, mapping, key):
    if (
        not mapping.get("course")
        or not mapping.get("r1")
        or mapping.get("other_r1")
        or single_transcript_columns(frame) is None
    ):
        return frame, mapping
    if not st.checkbox(
        t(
            "Учесть Р1 других предметов по этой ведомости одного студента",
            "Бір студенттің осы кестесіндегі басқа пәндердің Р1 балдарын ескеру",
            "Use other R1 grades from this single-student transcript",
        ),
        help=t(
            "Только оценки, уже известные в этом семестре. Текущий предмет исключается.",
            "Тек осы семестрде белгілі бағалар. Ағымдағы пән алынып тасталды.",
            "Include only known grades from this term. The current course is excluded.",
        ),
        key="derive_context_" + key,
    ):
        return frame, mapping
    derived = transcript_context(frame, mapping)
    return frame.assign(_other_r1=derived.fillna("")), dict(mapping, other_r1="_other_r1")


def preview(data):
    rows = data.dropna(subset=["Итог"])
    if rows.empty or len(rows) > 12:
        return
    bars = []
    for name, grade in rows[["Дисциплина", "Итог"]].itertuples(index=False, name=None):
        bars.append(
            f'<div class="grade-row"><span>{escape(str(name)) or "—"}</span>'
            f'<i><b style="width:{float(grade):.2f}%"></b></i><strong>{grade:.2f}</strong></div>'
        )
    st.markdown(
        '<section class="grade-preview"><h3>'
        + t("Прогноз по предметам", "Пәндер бойынша болжам", "Forecast by course")
        + "</h3>"
        + "".join(bars)
        + "</section>",
        unsafe_allow_html=True,
    )
