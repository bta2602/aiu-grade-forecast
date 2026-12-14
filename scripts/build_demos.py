"""Generate fictional defense fixtures without reading any local gradebooks."""

import csv
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[1]
SUBJECTS = ["Алгоритмдер", "Деректер қоры", "Статистика", "Python", "Web", "English"]


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)

    def save(name, header, rows):
        with (folder / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, delimiter=";", lineterminator="\n")
            writer.writerow(header.split())
            writer.writerows(rows)

    first = [75, 92, 68, 84, 77, 89]
    header = "course r1 prior_average other_r1"
    save(
        "01_early",
        header,
        [
            [name, value, 81 if i >= 2 else "", round((sum(first) - value) / 5, 2)]
            for i, (name, value) in enumerate(zip(SUBJECTS, first, strict=True))
        ],
    )
    save(
        "02_exam",
        "course r1 r2 prior_average",
        [
            [name, value, end, "" if i == 0 else 81]
            for i, (name, value, end) in enumerate(
                zip(SUBJECTS, first, [80, 85, 84, 78, 73, 97], strict=True)
            )
        ],
    )
    completed = [
        [f"Intro {s}", 1, "completed", 70 + i, 77 + i, 75 + i, ""] for i, s in enumerate(SUBJECTS)
    ] + [[f"Lab {s}", 2, "completed", 80 + i, 84 + i, 83 + i, ""] for i, s in enumerate(SUBJECTS)]
    current = [
        [s, 3, "in_progress", r, "", "", round((sum(first) - r) / 5, 2)]
        for s, r in zip(SUBJECTS, first, strict=True)
    ]
    save("03_transcript", "course semester status r1 r2 final_grade other_r1", completed + current)
    rows = []
    for i, name in enumerate(SUBJECTS[:4]):
        for w in range(1, 16):
            score = [60 + 2 * w, 96 - 2 * w, 83 + w % 4, 68 + w][i]
            lecture = "н" if i == 3 and w in (2, 6) else score
            lab = "н.п." if w % 4 == 0 else score + 3
            rows.append(
                [name, w, lecture, lab, score - 2, score + 1 if w == 7 else "", score if w == 15 else ""]
            )
    save("04_weekly", "course week lecture lab self_work mc1 mc2", rows)
    save(
        "05_checks",
        "course r1 r2",
        [
            ["001", 75, 80],
            ["1E3", 70, "?"],
            ["C03", 40, 49],
            ["C04", 101, 78],
            ["C05", "", 80],
            ["C06", 50, 50],
            ["C07", "82,5", ""],
            ["C08", 96, 93],
        ],
    )
    rng = Random(716)
    save(
        "06_batch",
        "course r1 r2 prior_average other_r1",
        (
            [
                f"DEMO-{i:04}",
                rng.randint(35, 100),
                rng.randint(40, 100) if i % 2 else "",
                rng.randint(55, 98) if i % 3 else "",
                rng.randint(50, 95) if i % 4 == 0 else "",
            ]
            for i in range(1, 5001)
        ),
    )


if __name__ == "__main__":
    build(ROOT / "datasets" / "demo")
