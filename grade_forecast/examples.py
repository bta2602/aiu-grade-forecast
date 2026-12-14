"""Three synthetic, time-bounded cases. Built-in fixtures are separate from defense files."""

import csv
import io

SCENARIOS = ("01_early", "02_exam", "03_transcript")
FACTORS = (
    "classes_held",
    "absences",
    "tasks_due",
    "tasks_done",
    "study_hours",
    "stress",
    "fatigue",
    "hard_to_start",
)
APP_COURSES = ("Python", "Web", "UX Design", "English")
DEFENSE_COURSES = ("Алгоритмдер", "Деректер қоры", "Статистика", "Желілер", "Математика", "Физика")


def example_bytes(scenario, *, defense=False):
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    subjects = DEFENSE_COURSES if defense else APP_COURSES
    first = (75, 92, 68, 84, 77, 89) if defense else (81, 66, 90, 73)
    second = (80, 85, 84, 78, 73, 97) if defense else (89, 72, 86, 78)
    history = scenario == "03_transcript"
    late = scenario != "01_early"
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter=";", lineterminator="\n")
    fields = ["course", "r1", "mc1"]
    if late:
        fields.extend(["r2", "mc2"])
    if history:
        fields += ["semester", "status", "final_grade"]
    writer.writerow([*fields, *FACTORS])
    for term in [1, 2, 3] if history else [1]:
        past = history and term < 3
        for i, subject in enumerate(subjects):
            offset = i + (3 if defense else 0) + term
            held = (30 if late or past else 14) + 2 * (offset % 3)
            missed = offset % 5
            due = (10 if late or past else 5) + offset % 3
            done = due - offset % 3
            factors = [
                held,
                missed,
                due,
                done,
                2 + offset % 6,
                int(offset % 3 == 1),
                int(offset % 4 == 0),
                int(offset % 5 == 0),
            ]
            if past:
                mark = (73 if defense else 67) + term * 4 + i
                row = [
                    ("Intro " if term == 1 else "Lab ") + subject,
                    mark - 3,
                    mark - 1,
                    mark + 3,
                    mark + 1,
                    term,
                    "completed",
                    mark,
                ]
            else:
                row = [subject, first[i] + (2 if history else 0), first[i] + (4 if i % 2 == 0 else -3)]
                if late:
                    row.extend([second[i], second[i] + (3 if i % 2 == 0 else -4)])
                if history:
                    row.extend([term, "in_progress", ""])
            writer.writerow([*row, *factors])
    return stream.getvalue().encode("utf-8-sig")


WEEK_FIELDS = ("course", "week", "lecture", "lab", "self_work", "mc1", "r1", "mc2", "r2")


def weekly_rows(*, defense=False):
    """Synthetic weekly snapshots. Period ratings and checkpoints are separate observations."""
    subjects = DEFENSE_COURSES[:3] if defense else APP_COURSES[:3]
    for i, course in enumerate(subjects):
        base = (72, 86, 65)[i] if defense else (78, 68, 82)[i]
        for week in range(1, 16):
            trend = (week // 3, -(week // 4), week // 2)[i]
            level = base + trend
            lecture = "н" if week == 4 + i else level + (week * 3) % 7
            lab = level + (week * 5) % 9 - 2
            work = "a/np" if week in (2, 10) else level + (week * 2) % 5
            yield dict(
                zip(
                    WEEK_FIELDS,
                    (
                        course,
                        week,
                        lecture,
                        lab,
                        work,
                        base + 5 if week == 7 else "",
                        base + 1 if week == 7 else "",
                        level + 6 if week == 15 else "",
                        level + 2 if week == 15 else "",
                    ),
                    strict=True,
                )
            )


def weekly_bytes(*, defense=False):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=WEEK_FIELDS, delimiter=";", lineterminator="\n")
    writer.writeheader()
    writer.writerows(weekly_rows(defense=defense))
    return stream.getvalue().encode("utf-8-sig")
