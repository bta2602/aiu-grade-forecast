"""Study-plan inputs are observations, never corrections to an academic score."""

import math

from grade_forecast.examples import FACTORS

FACTOR_LABELS = {
    "classes_held": ("Занятий проведено", "Өткен сабақ", "Classes held"),
    "absences": ("Пропуски", "Қатыспаған сабақ", "Absences"),
    "tasks_due": ("Заданий к сроку", "Тапсырма саны", "Tasks due"),
    "tasks_done": ("Сдано заданий", "Тапсырылған жұмыс", "Tasks done"),
    "study_hours": ("Часов в неделю", "Аптасына сағат", "Hours per week"),
    "stress": ("Стресс", "Қобалжу", "Stress"),
    "fatigue": ("Усталость", "Шаршау", "Fatigue"),
    "hard_to_start": ("Трудно начать", "Бастау қиын", "Hard to start"),
}

TIPS = {
    "invalid": (
        "Проверьте данные о занятиях и нагрузке",
        "Сабақ пен жүктеме деректерін тексеріңіз",
        "Check attendance and workload inputs",
    ),
    "missed": ("Повторить пропущенные темы", "Өткен тақырыптарды қайталау", "Review missed topics"),
    "pending": ("Закрыть оставшиеся задания", "Қалған тапсырмаларды аяқтау", "Finish pending tasks"),
    "time": ("Выделить время на подготовку", "Дайындыққа уақыт бөлу", "Schedule study time"),
    "stress": ("Решить пробный вариант", "Сынақ нұсқасын орындау", "Try a mock exam"),
    "fatigue": ("Делать перерывы", "Үзіліс жасау", "Take breaks"),
    "hard_to_start": ("Начать с 10 минут", "10 минуттан бастау", "Start with 10 minutes"),
    "steady": ("Сохранить темп", "Қарқынды сақтау", "Keep the current pace"),
}


def summary(values):
    fields = {}
    try:
        for name in FACTORS:
            raw = values.get(name)
            if raw is None or not str(raw).strip():
                continue
            n = float(str(raw).strip().replace(",", "."))
            if not math.isfinite(n) or n < 0 or (name != "study_hours" and not n.is_integer()):
                raise ValueError
            if (name == "study_hours" and n > 168) or (
                name in ("stress", "fatigue", "hard_to_start") and n > 1
            ):
                raise ValueError
            fields[name] = n if name == "study_hours" else int(n)
        if not fields:
            return {}
        held, absent, due, done = (fields.get(k) for k in FACTORS[:4])
        if (held is not None and absent is not None and absent > held) or (
            done is not None and due is not None and done > due
        ):
            raise ValueError
    except (ValueError, OverflowError):
        return {"tips": ("invalid",)}
    attendance = round(100 * (held - absent) / held, 1) if held and absent is not None else None
    pending = due - done if due is not None and done is not None else None
    tips = [
        k
        for k, condition in (
            ("pending", pending),
            ("missed", absent),
            ("time", fields.get("study_hours") == 0),
            ("stress", fields.get("stress")),
            ("fatigue", fields.get("fatigue")),
            ("hard_to_start", fields.get("hard_to_start")),
        )
        if condition
    ]
    return {
        "attendance": attendance,
        "pending": pending,
        "study_hours": fields.get("study_hours"),
        "tips": tuple(tips or ["steady"]),
    }
