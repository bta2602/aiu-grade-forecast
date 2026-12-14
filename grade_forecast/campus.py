"""Shared Campus shell, local upload cache and defense examples for all locales."""

from datetime import date
from functools import lru_cache
from hashlib import sha256
from html import escape

import streamlit as st

from grade_forecast.examples import SCENARIOS, example_bytes, weekly_bytes
from grade_forecast.planner_ui import decimal_text, t
from grade_forecast.ui_theme import (
    brand_header_html,
    build_theme_css,
    panel_header_html,
)
from grade_forecast.uploads import (
    excel_sheets,
    read_grade_file,
    single_transcript_columns,
    transcript_context,
)

PAGES = {
    "upload": ("Загрузить оценки", "Бағаларды жүктеу", "Upload grades"),
    "manual": ("Ручной ввод", "Қолмен енгізу", "Manual forecast"),
    "weekly": ("Недельный журнал", "Апталық журнал", "Weekly journal"),
    "quality": ("Точность модели", "Модель сапасы", "Model quality"),
}
ICONS = {"upload": "upload_file", "manual": "calculate", "weekly": "calendar_month", "quality": "monitoring"}
EXAMPLES = {
    "01_early": ("После РК1", "РК1-ден кейін", "After checkpoint 1"),
    "02_exam": ("После РК2", "РК2-ден кейін", "After checkpoint 2"),
    "03_transcript": ("С историей прошлых семестров", "Өткен семестрлер тарихымен", "With prior semesters"),
}


@lru_cache(maxsize=3)
def example(name):
    return example_bytes(name)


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


def _route(key):
    if key != "weekly":
        st.session_state.pop("_editor_base", None)
    st.session_state.page = key
    if key != "upload":
        st.session_state.pop("_last_table", None)
    if st.session_state.get("rail") == "wide_mobile":
        st.session_state.rail = "auto"


def _set_rail(value):
    st.session_state.rail = value


def _theme():
    st.session_state.dark_theme = not st.session_state.get("dark_theme", False)


def _keep_selections():
    # Streamlit recalculates widget identity when translated option text changes.
    for key in list(st.session_state):
        if key in ("intl_stage", "intl_eval_stage", "intl_upload_kind", "demo_scenario") or key.startswith(
            "map_"
        ):
            st.session_state[key] = st.session_state[key]


def _retain_local_inputs():
    # Streamlit normally retires keys for widgets absent on the next run.
    # Retain only local form values, never file uploaders or computed tables.
    for key in list(st.session_state):
        if key.startswith(("intl_", "plan_")) or key in ("other_r1", "mc1", "mc2", "demo_scenario"):
            st.session_state[key] = st.session_state[key]


def shell():
    _retain_local_inputs()
    page = st.session_state.get("page", "upload")
    dark = st.session_state.get("dark_theme", False)
    rail = st.session_state.get("rail", "auto")
    expand = t("Развернуть меню", "Мәзірді ашу", "Expand navigation")
    collapse = t("Свернуть меню", "Мәзірді жинау", "Collapse navigation")
    with st.container(key="navrail"):
        st.markdown(
            brand_header_html(t("Прогноз успеваемости", "Үлгерім болжамы", "Grade forecast")),
            unsafe_allow_html=True,
        )
        with st.container(key="rail_" + rail):
            for size, compact in [("desktop", rail == "compact"), ("mobile", rail != "wide_mobile")]:
                next_mode = ("auto" if size == "desktop" else "wide_mobile") if compact else "compact"
                st.button(
                    expand if compact else collapse,
                    icon=":material/chevron_right:" if compact else ":material/chevron_left:",
                    key="fold_" + size,
                    on_click=_set_rail,
                    args=(next_mode,),
                    width="stretch",
                )
        with st.container(key="nav_items"):
            for key, labels in PAGES.items():
                st.button(
                    t(*labels),
                    icon=f":material/{ICONS[key]}:",
                    type="primary" if key == page else "secondary",
                    key="nav_" + key,
                    on_click=_route,
                    args=(key,),
                    width="stretch",
                )
        st.markdown(
            '<div class="sidebar-credit"><strong>Astana International University</strong><br>'
            + t("15 недель · 100 баллов", "15 апта · 100 балл", "15 weeks · 100 points")
            + "</div>",
            unsafe_allow_html=True,
        )
    with st.container(key="campus_top"):
        stamp, language, theme = st.columns([6, 1.65, 0.55], vertical_alignment="center", gap="small")
        with stamp:
            hints = {"fold": expand, **{key: t(*labels) for key, labels in PAGES.items()}}
            st.markdown(
                '<div class="campus-date"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="5" width="18" height="16" rx="4"/><path d="M7 3v5M17 3v5M3 11h18"/></svg>'
                + date.today().strftime("%d.%m.%Y")
                + " · "
                + t("Личный кабинет", "Жеке кабинет", "My workspace")
                + "".join(f'<span class="nav-hint hint-{k}">{escape(v)}</span>' for k, v in hints.items())
                + "</div>",
                unsafe_allow_html=True,
            )
        with language:
            st.selectbox(
                "Тіл / Язык / Language",
                ["ru", "kk", "en"],
                format_func={"ru": "Русский", "kk": "Қазақша", "en": "English"}.get,
                key="language",
                on_change=_keep_selections,
                filter_mode=None,
                label_visibility="collapsed",
            )
        with theme:
            hint = (
                t("Светлая тема", "Жарық режим", "Light theme")
                if dark
                else t("Тёмная тема", "Түнгі режим", "Dark theme")
            )
            st.button(
                hint,
                icon=":material/light_mode:" if dark else ":material/dark_mode:",
                help=hint,
                key="theme_icon",
                on_click=_theme,
            )
    drop = t("Перетащите файл сюда", "Файлды осында апарыңыз", "Drop your file here")
    choose = t("Выбрать файл", "Файлды таңдау", "Choose file")
    st.markdown(
        build_theme_css(dark) + f'<style>:root{{--drop-tip:"{drop}";--choose-file:"{choose}"}}</style>',
        unsafe_allow_html=True,
    )
    return page


def upload_choices(weekly, template):
    left, right = st.columns([1.06, 1], gap="medium")
    with left, st.container(border=True, key="campus_file"):
        st.markdown(
            panel_header_html(
                t("Своя ведомость", "Жеке кесте", "Your gradebook"),
                t("До 5 МБ и 5 000 строк", "5 МБ және 5 000 жолға дейін", "Up to 5 MB and 5,000 rows"),
                "CSV · XLSX",
            ),
            unsafe_allow_html=True,
        )
        file = st.file_uploader(
            "CSV / XLSX", type=["csv", "xlsx"], label_visibility="collapsed", key=f"file_{weekly}"
        )
        st.download_button(
            t("Шаблон CSV", "CSV үлгісі", "CSV template"),
            template,
            "template.csv",
            "text/csv",
            icon=":material/download:",
            on_click="ignore",
            key=f"template_{weekly}",
        )
    chosen = None
    if weekly:
        with right, st.container(border=True, key="campus_demos"):
            st.markdown(
                panel_header_html(
                    t("Недельный пример", "Апталық мысал", "Weekly demo"),
                    t("3 предмета · 15 недель", "3 пән · 15 апта", "3 courses · 15 weeks"),
                ),
                unsafe_allow_html=True,
            )
            demo = st.toggle(
                t("Показать пример", "Мысалды көрсету", "Show example"),
                key="intl_week_demo",
                disabled=file is not None,
            )
            st.download_button(
                t("Скачать пример", "Мысалды жүктеу", "Download example"),
                weekly_bytes(),
                "app_weekly.csv",
                "text/csv",
                icon=":material/download:",
                on_click="ignore",
            )
            if demo and file is None:
                return "app_weekly.csv", weekly_bytes(), "weekly"
    else:
        with right, st.container(border=True, key="campus_demos"):
            st.markdown(
                panel_header_html(
                    t("Демонстрация", "Көрсетілім", "Demo datasets"),
                    t(
                        "Вымышленные данные о занятиях и нагрузке",
                        "Сабақ пен жүктеме туралы жасанды деректер",
                        "Fictional attendance and workload data",
                    ),
                ),
                unsafe_allow_html=True,
            )
            names = {k: t(*EXAMPLES[k]) for k in SCENARIOS}
            chosen = st.selectbox(
                t("Пример", "Мысал", "Example"),
                SCENARIOS,
                format_func=names.get,
                index=None,
                placeholder=t("Выберите сценарий", "Сценарий таңдаңыз", "Choose a scenario"),
                key="demo_scenario",
                disabled=file is not None,
                filter_mode=None,
                label_visibility="collapsed",
            )
            if file is not None:
                st.caption(
                    t(
                        "Используется загруженная ведомость.",
                        "Жүктелген кесте қолданылды.",
                        "Using your uploaded file.",
                    )
                )
            elif chosen:
                st.download_button(
                    t("Скачать пример", "Мысалды жүктеу", "Download example"),
                    example(chosen),
                    f"app_{chosen}.csv",
                    "text/csv",
                    icon=":material/download:",
                    on_click="ignore",
                )
            else:
                st.caption(
                    t(
                        "После РК1, после РК2 или с историей семестров.",
                        "РК1, РК2 немесе өткен семестрлер тарихы.",
                        "After checkpoint 1, checkpoint 2 or with semester history.",
                    )
                )
    if file is not None:
        return file.name, file.getvalue(), None
    if chosen:
        return chosen + ".csv", example(chosen), chosen
    st.session_state.pop("_last_table", None)
    return None, None, None


def offer_context(frame, mapping, key):
    if (
        not mapping.get("course")
        or not mapping.get("r1")
        or mapping.get("other_r1")
        or (mapping.get("r2") and frame[mapping["r2"]].fillna("").astype(str).str.strip().ne("").all())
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
    heading = t("Прогноз по предметам", "Пәндер бойынша болжам", "Forecast by course")
    if "Точность ±5, %" in rows and rows["Точность ±5, %"].nunique() == 1:
        value = f"{rows['Точность ±5, %'].dropna().iloc[0]:.1f}".replace(".", t(",", ",", "."))
        heading += " · " + t("Точность ±5", "Дәлдік ±5", "Accuracy ±5") + f"  {value}%"
    bars = []
    for name, grade in rows[["Дисциплина", "Итог"]].itertuples(index=False, name=None):
        bars.append(
            f'<div class="grade-row"><span>{escape(str(name)) or "—"}</span>'
            f'<i><b style="width:{float(grade):.2f}%"></b></i><strong>{decimal_text(f"{grade:.2f}")}</strong></div>'
        )
    st.markdown(
        '<section class="grade-preview"><h3>' + heading + "</h3>" + "".join(bars) + "</section>",
        unsafe_allow_html=True,
    )
