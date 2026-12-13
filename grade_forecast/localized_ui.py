"""Kazakh and English interface using the shared, language-independent predictors."""
import io
import json
from pathlib import Path
import pandas as pd
import streamlit as st
from grade_forecast.model import load_bundle, predict
from grade_forecast.uploads import (read_grade_file, excel_sheets, guess_columns, rating_forecasts,
    weekly_forecasts, results_csv, sample_file, transcript_history, single_transcript_columns)
from grade_forecast.validation import predict_weekly, COMPONENT_WEIGHTS
from grade_forecast.ui_theme import build_theme_css

ROOT = Path(__file__).resolve().parents[1]
def tr(kk, en):
    return kk if st.session_state.get("language") == "kk" else en

@st.cache_resource
def bundle(stamp):
    return load_bundle()
@st.cache_data
def report(name, stamp):
    return json.loads((ROOT/"artifacts"/name).read_text(encoding="utf-8-sig"))
def read(name):
    return report(name, (ROOT/"artifacts"/name).stat().st_mtime_ns)

LABELS = {
 "Строка": ("Жол", "Row"), "Дисциплина": ("Пән", "Course"), "Этап": ("Кезең", "Stage"),
 "Итог": ("Қорытынды", "Final"), "Экзамен": ("Емтихан", "Exam"), "Статус": ("Мәртебе", "Status"),
 "Отметок": ("Бағалар саны", "Recorded marks"), "История учтена": ("Тарих ескерілді", "History used"),
 "Средний прошлых семестров": ("Бұрынғы орташа балл", "Prior average"),
 "После РК1": ("РК1-ден кейін", "After checkpoint 1"), "После РК2": ("РК2-ден кейін", "After checkpoint 2"),
 "Прогноз готов": ("Болжам дайын", "Forecast ready"),
 "Средний рейтинг ниже 50": ("Орташа рейтинг 50-ден төмен", "Average rating below 50"),
 "Прогноз экзамена ниже 50": ("Емтихан болжамы 50-ден төмен", "Predicted exam below 50"),
 "Нет оценок к выбранной неделе": ("Таңдалған аптаға баға жоқ", "No marks by selected week"),
 "Да": ("Иә", "Yes"), "Нет": ("Жоқ", "No"),
}
def translated(value):
    if isinstance(value,str):
        if value in LABELS:return tr(*LABELS[value])
        if value.startswith("Неделя "):return tr("Апта ","Week ")+value.split()[-1]
    return value
def display_table(data):
    result=data.copy()
    for c in result:
        if c in ("Этап","Статус","История учтена"):
            result[c]=result[c].map(translated)
            if c=="Статус":
                result[c]=result[c].map(lambda v: tr("Жолдағы бағаларды және міндетті бағандарды тексеріңіз.","Check this row’s grades and required columns.") if isinstance(v,str) and v not in [tr(*pair) for pair in LABELS.values()] else v)
    return result.rename(columns={k:tr(*v) for k,v in LABELS.items()})
def error(exc):
    st.error(tr("Деректерді тексеріңіз. Бағалар 0–100 аралығында болуы, міндетті бағандар толтырылуы және апта жолдары қайталанбауы керек.",
                "Check the input. Scores must be between 0 and 100, required columns must be supplied and weeks must not be duplicated."))
    # Original diagnostic is retained for troubleshooting, explicitly identified.
    with st.expander(tr("Қате түрі", "Error type")):st.code(type(exc).__name__)

def manual(model):
    st.header(tr("Қолмен енгізу","Manual forecast"))
    stage=st.radio(tr("Болжам кезеңі","Forecast stage"),["early","late"],format_func={"early":tr("РК1-ден кейін","After checkpoint 1"),"late":tr("РК2-ден кейін","After checkpoint 2")}.get,key="intl_stage")
    st.caption(tr("Platonus журналындағы кезең рейтингтерін енгізіңіз. РК жұмысының жеке бағасын кезең рейтингімен шатастырмаңыз.",
                  "Enter period ratings from Platonus. A checkpoint test score and a period rating are different fields."))
    r1=st.number_input(tr("Бірінші кезең рейтингі (Р1)","First period rating (R1)"),0.,100.,75.,key="intl_r1")
    r2=st.number_input(tr("Екінші кезең рейтингі (Р2)","Second period rating (R2)"),0.,100.,80.,key="intl_r2") if stage=="late" else None
    use=st.checkbox(tr("Бұрынғы семестрлердің орташа балын қосу","Use prior-semester average"),key="intl_history")
    prior=st.number_input(tr("Бұрынғы орташа балл (0–100)","Prior average (0–100)"),0.,100.,80.,key="intl_prior") if use else None
    st.caption(tr("Тек бұрын аяқталған пәндердің арифметикалық ортасы. Әр пәннің салмағы бірдей, ағымдағы семестр кірмейді.",
                  "Arithmetic mean of completed courses in earlier semesters. Each course has equal weight. Exclude the current semester."))
    p=predict(model,r1,r2,prior_average=prior)
    if p["final_grade"] is not None:st.metric(tr("Қорытынды баға болжамы","Predicted final grade"),f'{p["final_grade"]:.2f} / 100')
    else:st.warning(translated({"rating_below_50":"Средний рейтинг ниже 50","exam_below_50":"Прогноз экзамена ниже 50"}[p["status"]]))
    if r2 is not None:
        st.metric(tr("Емтихан болжамы","Predicted exam"),f'{p["exam_score"]:.2f} / 100')
        st.latex(r"\hat G=0.30R_1+0.30R_2+0.40\hat E")
    st.warning(tr("Бұл бағдарлық болжам. Нақты қорытындысы 50-ден төмен жеті тест жазбасында қате өте жоғары болды. Жүйе үлгермеу қаупін сенімді анықтамайды. Ресми допуск пен бағаны университет анықтайды.",
                  "This forecast is advisory. Errors were very large on the seven test records with final grades below 50. The system does not reliably detect failure risk. Official admission and grades are determined by the university."))
    with st.expander(tr("Болжам түсіндірмесі","Prediction explanation")):
        e=p["explanation"]
        names={"r1":"R1","r2":"R2","prior_average":tr("Бұрынғы орташа балл","Prior average")}
        st.caption(tr("Үлестер шектеуге дейінгі болжамға қосылады. Екінші кезеңде емтихан түсіндіріледі.",
                      "Contributions sum to the raw prediction before clipping. The second stage explains the exam."))
        st.table(pd.DataFrame([(tr("Базалық мән","Base value"),e["base"])]+[(names[k],v) for k,v in e["contributions"].items()],columns=[tr("Құраушы","Term"),tr("Балл","Points")]))
        st.latex(r"f(x)=\phi_0+\sum_j\phi_j(x)")

def uploads(model):
    st.header(tr("Бағаларды жүктеу","Upload grades"))
    weekly=st.radio(tr("Дерек түрі","Data type"),[False,True],format_func={True:tr("Апталық бағалар","Weekly marks"),False:tr("Кезең рейтингтері","Period ratings")}.get,key="intl_upload_kind")
    horizon=st.selectbox(tr("Болжам аптасы","Forecast week"),[3,7,15],key="intl_horizon") if weekly else 15
    st.caption(tr("CSV немесе XLSX, 5 МБ дейін. Апталық кестеде бір пәннің бір аптасына бір жол. «н» — нөл, «н.п.» және бос ұяшық есепке алынбайды.",
                  "CSV or XLSX, up to 5 MB. Weekly tables use one row per course per week. «н» means zero. «н.п.» and blank cells are omitted."))
    template=sample_file(weekly=weekly,history=not weekly)
    sample=pd.read_csv(io.BytesIO(template),sep=";",keep_default_na=False)
    extra={"Лекции":tr("Дәріс","lecture"),"Лабораторные":tr("Зертханалық","lab"),"Самостоятельные":tr("Өзіндік жұмыс","self_work"),"Неделя":tr("Апта","Week"),"Средний балл прошлых семестров":tr("Бұрынғы орташа балл","prior_average")}
    sample=sample.rename(columns={"Дисциплина":tr("Пән","course"),**extra})
    sample.iloc[:,0]=[tr("Мысал пән","Example course")+(" "+str(i+1) if not weekly else "") for i in range(len(sample))]
    template=sample.to_csv(index=False,sep=";").encode("utf-8-sig")
    st.download_button(tr("CSV үлгісі","CSV template"),template,"template.csv","text/csv")
    demo=st.checkbox(tr("Ойдан алынған мысал","Use fictional example"),key="intl_demo")
    file=st.file_uploader(tr("Ведомость","Gradebook"),type=["csv","xlsx"],key="intl_file")
    if file is None and not demo:return
    try:
        name,payload=(file.name,file.getvalue()) if file else ("example.csv",template)
        sheet=st.selectbox(tr("Парақ","Sheet"),excel_sheets(payload)) if name.lower().endswith(".xlsx") else None
        frame=read_grade_file(name,payload,sheet)
        fields=["course","week","lecture","lab","self_work","mc1","mc2"] if weekly else ["course","r1","r2","prior_average"]
        labels={"course":tr("Пән","Course"),"week":tr("Апта","Week"),"lecture":tr("Дәріс","Lecture"),"lab":tr("Зертханалық жұмыс","Laboratory"),"self_work":tr("Өзіндік жұмыс","Independent work"),"prior_average":tr("Бұрынғы орташа балл","Prior average"),"r1":"R1","r2":"R2","mc1":"MC1","mc2":"MC2"}
        guessed=guess_columns(frame,fields)
        mapping={}
        with st.expander(tr("Бағандарды сәйкестендіру","Map columns"),expanded=True):
            for field in fields:
                options=[None,*frame.columns]
                mapping[field]=st.selectbox(labels[field],options,index=options.index(guessed[field]),format_func=lambda v, skip=tr("Өткізу","Skip"):skip if v is None else v,key=f"intl_map_{weekly}_{field}_{name}")
        assigned=[x for x in mapping.values() if x is not None]
        if len(set(assigned))!=len(assigned):raise ValueError("Каждому назначению нужен отдельный столбец.")
        history=None
        if not weekly and single_transcript_columns(frame) and st.checkbox(tr("Бір студент ведомосынан тарихты есептеу","Derive history from this single-student transcript")):history=transcript_history(frame)
        result=weekly_forecasts(frame,mapping,read("weekly.json"),horizon) if weekly else rating_forecasts(frame,mapping,model,derived_history=history)
        shown=display_table(result)
        st.dataframe(shown,hide_index=True,use_container_width=True)
        # Sanitize course names with the shared exporter before changing display headers.
        safe=pd.read_csv(io.BytesIO(results_csv(result)),sep=";",keep_default_na=False)
        st.download_button(tr("Нәтижені жүктеу","Download results"),display_table(safe).to_csv(index=False,sep=";").encode("utf-8-sig"),"forecasts.csv","text/csv")
    except (ValueError,KeyError) as exc:error(exc)

def weekly_page():
    st.header(tr("Апталық журнал","Weekly journal"))
    week=st.radio(tr("Апта","Week"),[3,7,15],key="intl_week")
    columns={k:tr(*v) for k,v in {"lecture":("Дәріс","Lecture"),"lab":("Зертханалық","Laboratory"),"self_work":("Өзіндік жұмыс","Independent work")}.items()}
    st.caption(tr("0–100 балын, «н» немесе «н.п.» енгізіңіз. Бос ұяшық әлі белгісіз бағаны білдіреді.",
                  "Enter a score from 0 to 100, «н» or «н.п.». Leave unknown marks blank."))
    frame=pd.DataFrame({v:[""]*week for v in columns.values()},index=range(1,week+1))
    edited=st.data_editor(frame,key=f"intl_editor_{week}",use_container_width=True)
    mc1=st.number_input("MC1",0.,100.,75.) if week>=7 else None
    mc2=st.number_input("MC2",0.,100.,80.) if week>=15 else None
    try:
        p=predict_weekly(read("weekly.json"),week,{k:edited[v].tolist() for k,v in columns.items()},mc1,mc2)
        if p["prediction"] is None:st.info(tr("Кемінде бір баға енгізіңіз.","Enter at least one mark."))
        else:st.metric(tr("Қорытынды болжам","Predicted final"),f'{p["prediction"]:.2f}')
    except ValueError as exc:error(exc)
    st.caption(tr("Тәжірибе бір Java курсының 33 студентімен шектелген. 15-аптада қарапайым ереже Ridge моделінен дәлірек болды.",
                  "Evidence is limited to 33 students on one Java course. At week 15 the baseline outperformed Ridge."))

def evaluation():
    st.header(tr("Модель сапасы","Model quality"))
    data=read("public_metrics.json")
    stage=st.radio(tr("Кезең","Stage"),["early","late"],key="intl_eval_stage")
    info=data["stages"][stage]
    st.caption(tr("Модель валидациялық MAE бойынша таңдалды. Тестте 364 студенттің 2 212 жазбасы пайдаланылды.",
                  "Selection used validation MAE. The test contains 2,212 records from 364 students."))
    st.dataframe(pd.DataFrame([{tr("Модель","Model"):m["name"],tr("Валидация MAE","Validation MAE"):m["validation"]["mae"],tr("Тест MAE","Test MAE"):m["test"]["mae"],tr("Тест RMSE","Test RMSE"):m["test"]["rmse"],tr("Қорытынды MAE","Final MAE"):m["final_test"]["mae"]} for m in info["models"]]),hide_index=True)
    st.caption(tr("Кеш кезеңдегі мақсат — емтихан. Қорытынды MAE бөлек есептелді. 3,01 барлық тестке, 2,91 көрсетілген 2 193 нәтижеге қатысты.",
                  "The late target is the exam. Final-grade MAE is evaluated separately. 3.01 covers all test rows, while 2.91 covers 2,193 displayed results."))
    st.subheader(tr("Нақты қорытынды диапазондары бойынша қате","Errors by actual final-grade band"))
    st.dataframe(pd.DataFrame(info["errors"]["final_bands"]).rename(columns={"label":tr("Диапазон","Band"),"count":tr("Саны","Count"),"bias":tr("Ығысу","Bias")}),hide_index=True)
    st.subheader(tr("Апталық тексеріс","Weekly validation"))
    st.dataframe(pd.DataFrame([{"Week":h["week"],**m} for h in read("weekly.json")["horizons"] for m in h["models"]]),hide_index=True)
    with st.expander(tr("Математикалық формулалар","Mathematical formulas")):
        for formula in [r"\hat y_{base,early}=R_1,\quad \hat E_{base,late}=(R_1+R_2)/2",
            r"f_{linear}(x)=\beta_0+\sum_j\beta_jx_j",
            r"f_{CatBoost}(x)=b+\eta\sum_{m=1}^{M}T_m(x),\quad\eta=0.07",
            r"\min_{w,b}\sum_i(y_i-b-w^Tz_i)^2+10\|w\|_2^2",
            r"MAE=\frac1n\sum_i|y_i-\hat y_i|,\quad RMSE=\sqrt{\frac1n\sum_i(y_i-\hat y_i)^2}"]:st.latex(formula)
    st.markdown("[GitHub](https://github.com/bta2602/aiu-grade-forecast) · [AIU](https://aiu.kz/students/documents/academic-policy?lang=kk)")
def main():
    dark=st.sidebar.toggle(tr("Қараңғы тақырып","Dark theme"),key="intl_dark")
    st.markdown(build_theme_css(dark),unsafe_allow_html=True)
    st.title("AIU Grade Forecast")
    st.caption(tr("Студенттің қорытынды бағасын болжау · 0–100 балл","Student final-grade forecast · 0–100 points"))
    pages=[tr("Қолмен енгізу","Manual forecast"),tr("Бағаларды жүктеу","Upload grades"),tr("Апталық журнал","Weekly journal"),tr("Модель сапасы","Model quality")]
    page=st.sidebar.radio(tr("Бөлім","Section"),range(4),format_func=lambda i:pages[i],key="intl_nav")
    model=bundle((ROOT/"artifacts/forecast.json").stat().st_mtime_ns)
    [lambda:manual(model),lambda:uploads(model),weekly_page,evaluation][page]()
