"""AIU Forecast. The same pages, navigation and instruments in all three languages."""

import streamlit as st

from grade_forecast.campus import PAGES, shell
from grade_forecast.localized_ui import evaluation, manual, uploads, weekly_page
from grade_forecast.model import DEFAULT_ARTIFACTS, load_bundle
from grade_forecast.planner_ui import t
from grade_forecast.ui_theme import page_heading_html


@st.cache_resource(show_spinner=False)
def cached_bundle(stamp):
    return load_bundle(DEFAULT_ARTIFACTS)


def main():
    st.set_page_config(page_title="AIU Grade Forecast", page_icon="🎓", layout="wide")
    page = shell()
    descriptions = {
        "upload": (
            "Выберите ведомость Platonus или попробуйте прогноз на примере.",
            "Platonus кестесін жүктеңіз немесе мысал бойынша болжамды көріңіз.",
            "Upload a Platonus gradebook or explore a sample forecast.",
        ),
        "manual": (
            "Введите рейтинги за период из журнала Platonus.",
            "Platonus журналындағы кезең рейтингтерін енгізіңіз.",
            "Enter the period ratings from your Platonus gradebook.",
        ),
        "weekly": (
            "Проверьте динамику оценок и посещаемость по неделям.",
            "Апта бойынша бағалар мен қатысуды салыстырыңыз.",
            "Compare marks and attendance by week.",
        ),
        "quality": (
            "Сравните ошибки моделей на одних и тех же данных.",
            "Бірдей деректердегі модель қателерін салыстырыңыз.",
            "Compare models on the same test records.",
        ),
    }
    st.markdown(
        page_heading_html("AIU Grade Forecast", t(*PAGES[page]), t(*descriptions[page])),
        unsafe_allow_html=True,
    )
    if page == "weekly":
        weekly_page()
        return
    path = DEFAULT_ARTIFACTS / "forecast.json"
    if not path.is_file():
        st.error(t("Файл модели не найден.", "Модель файлы табылмады.", "Model file missing."))
        return
    model = cached_bundle(path.stat().st_mtime_ns)
    {"upload": uploads, "manual": manual, "quality": evaluation}[page](model)


if __name__ == "__main__":
    main()
