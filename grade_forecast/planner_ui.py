"""Shared, optional study planner for all three interface languages."""

import streamlit as st

from grade_forecast.planner import journal_summary, simulate, study_actions


def t(ru, kk, en):
    return {"ru": ru, "kk": kk, "en": en}[st.session_state.get("language", "ru")]


def context_comparison(bundle):
    if "context_early" not in bundle:
        return
    st.subheader(t("Что дают другие предметы", "Басқа пәндердің ықпалы", "Using other course ratings"))
    models = [bundle["stages"]["early"], bundle["context_early"]]
    if "early" in bundle.get("history_stages", {}):
        models.append(bundle["history_stages"]["early"])
    labels = [
        "Р1" if st.session_state.get("language") != "en" else "R1",
        t("Р1 и другие предметы", "Р1 және басқа пәндер", "R1 and other courses"),
        t("Р1 и история", "Р1 және оқу тарихы", "R1 and prior grades"),
    ]
    if "combined_early" in bundle:
        models.append(bundle["combined_early"])
        labels.append(t("Р1, история и другие", "Р1, тарих және өзге Р1", "Both inputs"))
    for col, model, label in zip(st.columns(len(models)), models, labels):
        stats = model["guidance"]
        col.metric(label, f"MAE {stats['mae']:.2f}")
        col.caption(f"±5   ·   {stats['within5']} / {stats['test_n']}")
    st.caption(
        t(
            "Ранний прогноз на уже изученном тесте. Дат публикации нет. Учитывай только известные на этот момент рейтинги других предметов.",
            "Бұрын қаралған тесттегі ерте болжам. Бағалардың жарияланған уақыты белгісіз. Сол сәтте белгілі болған басқа пәндердің рейтингтерін ғана енгізіңіз.",
            "Early forecasts on a previously inspected test set. Posting dates are unavailable. Include only ratings known at forecast time.",
        )
    )


def other_input(bundle, r2, prior):
    if r2 is not None or ("combined_early" if prior is not None else "context_early") not in bundle:
        return None
    return st.number_input(
        t("Средний Р1 по другим предметам", "Басқа пәндердің орташа Р1 балы", "Other courses’ R1 mean"),
        0.0,
        100.0,
        value=None,
        step=0.5,
        key="other_r1",
        placeholder=t("Необязательно", "Міндетті емес", "Optional"),
        help=t(
            "Включи только уже известные Р1 этого семестра, исключая текущий предмет. Если данных нет, оставь поле пустым.",
            "Ағымдағы пәнді қоспай, осы семестрдегі басқа пәндердің белгілі Р1 балдарының орташа мәнін енгізіңіз. Белгісіз болса, бос қалдырыңыз.",
            "Use only published first ratings from this semester. Exclude this course. Leave blank if unknown.",
        ),
    )


def show_guidance(result):
    g = result.get("guidance")
    if not g:
        return
    with st.container(border=True, key="campus_interval"):
        if result["context_used"]:
            st.caption(
                t(
                    "Учтены Р1 других предметов этого семестра.",
                    "Осы семестрдегі басқа пәндердің Р1 балдары ескерілді.",
                    "This forecast uses first ratings from your other courses.",
                )
            )
        if result["interval"]:
            lo, hi = result["interval"]
            st.metric(
                t(
                    "Ориентировочный диапазон итога",
                    "Қорытындының болжамды аралығы",
                    "Estimated final grade range",
                ),
                f"{lo:.1f} – {hi:.1f}",
            )
            pct = f"{100 * g['coverage']:.1f}%"
            n = g["shown_n"]
            st.caption(
                t(
                    f"По прошлым ошибкам. На тесте в такой диапазон попали {pct} из {n} показанных итогов. Для отдельного студента это не гарантия.",
                    f"Бұрынғы қателер бойынша есептелді. Тестте көрсетілген {n} нәтиженің {pct} осы аралыққа кірді. Жеке бағаға кепілдік берілмейді.",
                    f"Based on past errors. On the test set, {pct} of {n} displayed results fell within their ranges. Individual results can fall outside.",
                )
            )
        s = g["screen"]
        if result["review_flag"]:
            st.warning(
                t(
                    "Экспериментальная проверка выявила риск итога ниже 50. Уточни текущие баллы у преподавателя.",
                    "Тәжірибелік тексеріс 50-ден төмен баға қаупін көрсетті. Ағымдағы балдарды оқытушымен нақтылаңыз.",
                    "Experimental alert for a possible final below 50. Check your current marks with the instructor.",
                )
            )
        with st.expander(
            t("Как проверялся риск", "Тәуекелді тексеру", "Risk screening"), expanded=result["review_flag"]
        ):
            hit, low, false = s["hits"], s["test_low"], s["false_alerts"]
            if not result["review_flag"]:
                st.write(
                    t(
                        "Сигнал не сработал. Риск остаётся возможным.",
                        "Ескерту шықпады. Тәуекел әлі де болуы мүмкін.",
                        "No alert was triggered. A low grade is still possible.",
                    )
                )
            st.write(
                t(
                    f"По рейтингам модель отметила {hit} из {low} низких итогов, ложных предупреждений — {false}. Для решений о допуске эта проверка непригодна.",
                    f"Модель рейтингтер арқылы {low} төмен бағаның {hit} жағдайын анықтады. Жалған ескерту саны — {false}. Бұл тексеріс емтиханға жіберу туралы шешімге жарамайды.",
                    f"Using ratings alone, the model flagged {hit} of {low} low grades and raised {false} false alarms. Do not use this for admission decisions.",
                )
            )


def scenario(r1, r2, result):
    st.caption(
        t(
            "Меняй предполагаемые баллы. Сценарий не изменяет прогноз модели.",
            "Болжамды балдарды өзгертіп көріңіз. Сценарий модельдің болжамын өзгертпейді.",
            "Adjust hypothetical scores here. Your model forecast stays unchanged.",
        )
    )
    second = r2
    if second is None:
        second = st.slider(t("Возможный Р2", "Ықтимал Р2", "Possible R2"), 0, 100, round(r1), key="plan_r2")
    c1, c2 = st.columns(2)
    with c1:
        exam = st.slider(t("Балл за экзамен", "Емтихан балы", "Exam score"), 0, 100, 75, key="plan_exam")
    with c2:
        goal = st.number_input(
            t("Желаемый итог", "Қалаған қорытынды", "Target final grade"),
            0.0,
            100.0,
            80.0,
            step=1.0,
            key="plan_target",
        )
    values = simulate(r1, second, exam, goal)
    if values["status"] == "rating_below_50":
        st.warning(
            t(
                "Среднее рейтингов ниже 50. Сначала уточни допуск.",
                "Орташа рейтинг 50-ден төмен. Алдымен емтиханға жіберілу шартын нақтылаңыз.",
                "Average rating is below 50. Check exam eligibility first.",
            )
        )
        if r2 is None:
            st.write(
                t(
                    "Минимальный Р2 для среднего 50",
                    "Орташа 50 үшін ең төменгі Р2",
                    "Minimum R2 to average 50",
                ),
                f"{100 - r1:.2f}",
            )
        return
    a, b = st.columns(2)
    a.metric(
        t("Итог по сценарию", "Сценарий нәтижесі", "Scenario final"),
        "—" if values["final"] is None else f"{values['final']:.2f}",
    )
    b.metric(
        t("Минимум за экзамен для цели", "Мақсатқа қажет емтихан балы", "Exam needed for target"),
        "—" if values["required"] is None else f"{values['required']:.2f}",
    )
    if values["final"] is None:
        st.warning(
            t(
                "При экзамене ниже 50 итог не выставляется.",
                "Емтихан балы 50-ден төмен болса, қорытынды қойылмайды.",
                "No final grade when the exam is below 50.",
            )
        )
    if values["required"] is None:
        best = simulate(r1, second, 100, goal)["final"]
        st.info(
            t(
                "Цель недостижима. Максимум при экзамене 100",
                "Мақсатқа жету мүмкін емес. Емтиханнан 100 алғанда ең жоғары баға",
                "Target out of reach. Best possible with a 100 exam",
            ),
            icon="ℹ️",
        )
        st.write(f"0.30 × {r1:g} + 0.30 × {second:g} + 0.40 × 100 = {best:.2f}")
    elif values["final"] is not None:
        st.caption(f"0.30 × {r1:g} + 0.30 × {second:g} + 0.40 × {exam} = {values['final']:.2f}")
    if result["exam_score"] is not None and values["required"] is not None:
        diff = values["required"] - result["exam_score"]
        st.caption(
            t(
                "Необходимый балл минус прогноз экзамена",
                "Қажетті балл мен емтихан болжамының айырмасы",
                "Required score minus predicted exam",
            )
            + f"  {diff:+.2f}"
        )
    if st.checkbox(
        t(
            "Сравнить с моими прошлыми экзаменами",
            "Бұрынғы емтихандарыммен салыстыру",
            "Compare with my past exams",
        ),
        key="plan_compare",
    ):
        gap = st.number_input(
            t(
                "Обычная разница между экзаменом и средним рейтингом",
                "Емтихан балы мен орташа рейтингтің әдеттегі айырмасы",
                "Usual exam score minus average rating",
            ),
            -100.0,
            100.0,
            None,
            step=0.5,
            key="plan_gap",
        )
        st.caption(
            t(
                "Пример. Если раньше средний рейтинг был 80, а экзамен 75, введи −5. Это отдельный сценарий.",
                "Мысалы, бұрын орташа рейтинг 80, емтихан балы 75 болса, −5 енгізіңіз. Бұл жеке сценарий.",
                "For example, enter −5 for an average rating of 80 and an exam score of 75. This is a separate scenario.",
            )
        )
        if gap is not None:
            past_exam = (r1 + second) / 2 + gap
            if not 0 <= past_exam <= 100:
                st.info(
                    t(
                        "С такой разницей балл выходит за пределы 0–100.",
                        "Мұндай айырмамен емтихан балы 0–100 ауқымынан шықты.",
                        "This difference puts the exam score outside the 0–100 range.",
                    )
                )
            else:
                past = simulate(r1, second, past_exam, goal)
                st.write(
                    t(
                        "Экзамен при той же разнице",
                        "Айырма сақталса, емтихан балы",
                        "Exam with the same gap",
                    ),
                    f"{past_exam:.2f}",
                )
                if past["final"] is None:
                    st.warning(
                        t(
                            "При экзамене ниже 50 итог не выставляется.",
                            "Емтихан балы 50-ден төмен болса, қорытынды қойылмайды.",
                            "No final grade when the exam is below 50.",
                        )
                    )
                else:
                    st.metric(
                        t(
                            "Итог при той же разнице",
                            "Айырма сақталса, қорытынды балл",
                            "Final with the same gap",
                        ),
                        f"{past['final']:.2f}",
                    )


def plan(r1, r2, result):
    st.caption(
        t(
            "По желанию. Ответы нужны только для подсказок. Они не меняют оценку и не записываются в датасет.",
            "Жауап беру міндетті емес. Деректер тек кеңеске арналған, бағаға әсер етпейді және деректер жиынына жазылмайды.",
            "Optional. These answers guide your plan only. They do not change your score or enter the training data.",
        )
    )
    a, b = st.columns(2)
    with a:
        missed = st.number_input(
            t("Пропущено занятий", "Қатыспаған сабақ саны", "Classes missed"), 0, 500, None, key="plan_missed"
        )
        hours = st.number_input(
            t("Часов на подготовку за неделю", "Апталық дайындық сағаты", "Study hours available this week"),
            0.0,
            168.0,
            None,
            step=0.5,
            key="plan_hours",
        )
        stress = st.checkbox(
            t("Волнуюсь перед экзаменом", "Емтихан алдында қобалжимын", "I feel stressed about the exam"),
            key="plan_stress",
        )
        fatigue = st.checkbox(t("Быстро устаю", "Тез шаршаймын", "I get tired quickly"), key="plan_fatigue")
    with b:
        late = st.number_input(
            t("Несданных заданий", "Тапсырылмаған жұмыс саны", "Outstanding assignments"),
            0,
            500,
            None,
            key="plan_late",
        )
        courses = st.number_input(
            t("Предметов в этом семестре", "Осы семестрдегі пән саны", "Courses this semester"),
            1,
            100,
            None,
            key="plan_courses",
        )
        motivation = st.checkbox(
            t("Трудно начать подготовку", "Дайындықты бастау қиын", "I find it hard to start studying"),
            key="plan_motivation",
        )
    if r2 is not None:
        st.write(
            t("Изменение рейтинга за два периода", "Екі кезеңдегі рейтинг өзгерісі", "Change between periods")
            + f"  {r2 - r1:+.2f}"
        )
    mins = round(60 * (hours or 0) / (courses or 1))
    tips = {
        "check": t(
            "Уточни допуск и доступные пересдачи у преподавателя.",
            "Оқытушыдан емтиханға жіберу және қайта тапсыру шарттарын сұраңыз.",
            "Confirm eligibility and retake options with your instructor.",
        ),
        "trend": t(
            "Р2 ниже Р1. Разбери ошибки во второй половине курса.",
            "Р2 көрсеткіші Р1-ден төмен. Екінші кезеңнің қателерін талдаңыз.",
            "R2 fell below R1. Review errors from the second half of the course.",
        ),
        "absence": t(
            f"Восстанови материалы пропущенных занятий ({missed}) и выпиши непонятные темы.",
            f"Қатыспаған {missed} сабақтың материалын алып, түсініксіз тақырыптарды белгілеңіз.",
            f"Collect notes for {missed} missed classes and list unclear topics.",
        ),
        "tasks": t(
            f"Проверь сроки для оставшихся заданий ({late}). Начни с ближайшего.",
            f"Қалған {late} тапсырманың мерзімін тексеріп, ең жақынынан бастаңыз.",
            f"Check deadlines for {late} outstanding tasks. Start with the nearest one.",
        ),
        "practice": t(
            "Пройди короткий пробный экзамен с таймером и разбери ошибки.",
            "Уақыт белгілеп, қысқа сынақ тапсырыңыз да, қателерді талдаңыз.",
            "Try a short timed mock exam and review mistakes.",
        ),
        "start": t(
            "Начни с одной задачи на 10 минут.",
            "Бір тапсырмаға 10 минут бөліп бастаңыз.",
            "Start with a single ten-minute task.",
        ),
        "break": t(
            "Раздели подготовку на короткие занятия с перерывами. Сложную тему поставь первой.",
            "Дайындықты үзілісі бар қысқа бөліктерге бөліңіз. Күрделі тақырыптан бастаңыз.",
            "Use short study sessions with breaks. Start with the most demanding topic.",
        ),
        "time": t(
            f"При равном распределении времени на предмет доступно около {mins} мин. в неделю.",
            f"Уақытты тең бөлгенде бір пәнге аптасына шамамен {mins} минут тиеді.",
            f"An equal split gives about {mins} study minutes per course this week.",
        ),
        "busy": t(
            "Выбери свободное окно для первого повторения.",
            "Қайталауға бос уақыт белгілеңіз.",
            "Set aside a time slot for the first review.",
        ),
        "load": t(
            "Сверь сроки по всем предметам перед распределением времени.",
            "Уақытты бөлмес бұрын барлық пәннің мерзімдерін салыстырыңыз.",
            "Check deadlines across your courses before allocating time.",
        ),
        "review": t(
            "Реши пробный вариант и повтори темы с ошибками.",
            "Сынақ нұсқасын орындап, қате кеткен тақырыптарды қайталаңыз.",
            "Try a practice exam and revisit topics you missed.",
        ),
    }
    st.markdown(
        "\n".join(
            "- " + tips[k]
            for k in study_actions(
                r1=r1,
                r2=r2,
                missed=missed,
                late=late,
                hours=hours,
                courses=courses,
                stress=stress,
                motivation=motivation,
                fatigue=fatigue,
                flag=result.get("review_flag"),
            )
        )
    )


@st.fragment
def planner(r1, r2, result):
    show_guidance(result)
    a, b = st.tabs(
        [
            t("Сценарий экзамена", "Емтихан сценарийі", "Exam simulator"),
            t("Мой план", "Жеке жоспар", "Study plan"),
        ]
    )
    with a:
        scenario(r1, r2, result)
    with b:
        plan(r1, r2, result)


def show_journal(marks, week):
    summary = journal_summary(marks, week)
    delta = summary["change"]
    spread = summary["spread"]
    a, b, c = st.columns(3)
    a.metric(t("Пропуски «н»", "«н» белгілері", "Absences «н»"), summary["absences"])
    b.metric(t("Разброс (σ)", "Шашырау (σ)", "Spread (σ)"), "—" if spread is None else f"{spread:.1f}")
    c.metric(t("Динамика", "Өзгеріс", "Change"), "—" if delta is None else f"{delta:+.1f}")
    st.caption(
        t(
            f"Сравнение недель 1–{week // 2} и {week // 2 + 1}–{week}. Усредняются изменения по видам занятий с оценками в обеих частях. Это описание журнала, без дополнительного штрафа.",
            f"1–{week // 2} және {week // 2 + 1}–{week} апталар салыстырылды. Екі кезеңде де бағасы бар сабақ түрлеріндегі орташа өзгеріс көрсетілді. Қосымша балл шегерілмейді.",
            f"Weeks 1–{week // 2} vs {week // 2 + 1}–{week}. Average change across activities with marks in both periods. Descriptive only, no extra penalty.",
        )
    )
    if summary["absences"] or (delta is not None and delta < 0):
        st.info(
            t(
                "Сверь пропуски и повтори темы с низкими баллами.",
                "Қатыспаған сабақтарды тексеріп, төмен баға алған тақырыптарды қайталаңыз.",
                "Check missed classes and revisit low-scoring topics.",
            )
        )
