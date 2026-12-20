"""Shared calculations for the Superset datasets and the static overview."""

import json
from datetime import date
from math import ceil, hypot, sqrt
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
CHANNELS = {"organic": "Органика", "ads": "Реклама"}
STEPS = {
    "trials": "Начали триал",
    "opened": "Открыли урок",
    "graded": "Сдали урок",
    "practice": "Завершили тренировку",
}
OUTCOMES = {
    "paid": "Оплата D14",
    "practice": "Тренировка D7",
    "graded": "Зачёт D7",
    "refund": "Возврат D21",
}


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def totals(rows):
    return {key: sum(row[key] for row in rows) for key in [*STEPS, "paid"]}


def experiment_plan(settings, cohorts):
    p, q = settings["baseline"], settings["target"]
    z_alpha = NormalDist().inv_cdf(1 - settings["alpha"] / 2)
    z_power = NormalDist().inv_cdf(settings["power"])
    middle = (p + q) / 2
    sample = ceil(
        (
            (z_alpha * sqrt(2 * middle * (1 - middle)) + z_power * sqrt(p * (1 - p) + q * (1 - q)))
            / (q - p)
        )
        ** 2
    )
    traffic = totals(cohorts)["trials"] / len({row["week"] for row in cohorts})
    return {"sample": sample, "weekly": traffic, "weeks": ceil(2 * sample / traffic)}


def wilson(rate, n, z):
    denom = 1 + z * z / n
    center = (rate + z * z / (2 * n)) / denom
    half = z * sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / denom
    return center - half, center + half


def difference_interval(a, b, key, z):
    p, q = a[key] / a["trials"], b[key] / b["trials"]
    a_lo, a_hi = wilson(p, a["trials"], z)
    b_lo, b_hi = wilson(q, b["trials"], z)
    return q - p - hypot(q - b_lo, a_hi - p), q - p + hypot(b_hi - q, p - a_lo)


def read_case():
    cohorts, settings = load("cohorts.json"), load("experiment.json")
    weeks = sorted({row["week"] for row in cohorts})
    assert len({(r["week"], r["channel"]) for r in cohorts}) == len(cohorts)
    for r in cohorts:
        assert date.fromisoformat(r["week"]).weekday() == 0
        assert 0 <= r["practice"] <= r["graded"] <= r["opened"] <= r["trials"]
        assert 0 <= r["paid"] <= r["trials"]
        r["channel"] = CHANNELS[r["channel"]]
        r["period"] = "Первые 4 недели" if r["week"] in weeks[:4] else "Последние 4 недели"
    total = totals(cohorts)
    assert total["paid"] / total["trials"] == settings["baseline"]
    a = settings["control"]
    arms, decisions = [], []
    for b in settings["examples"].values():
        for variant, arm in [("A", a), ("B", b)]:
            assert 0 <= arm["refund"] <= arm["paid"] <= arm["trials"]
            assert 0 <= arm["practice"] <= arm["graded"] <= arm["trials"]
            arms.append(
                {
                    "scenario": b["label"],
                    "variant": variant,
                    "trials": arm["trials"],
                    **{key: arm[key] for key in OUTCOMES},
                }
            )
        low, high = difference_interval(
            a, b, "paid", NormalDist().inv_cdf(1 - settings["alpha"] / 2)
        )
        _, upper = difference_interval(a, b, "refund", NormalDist().inv_cdf(1 - settings["alpha"]))
        lift = b["paid"] / b["trials"] - a["paid"] / a["trials"]
        if upper >= settings["refund_margin"]:
            decision = "Отложить запуск и разобрать возвраты"
        elif low > 0 and lift >= settings["business_floor"]:
            decision = "Расширять показ поэтапно"
        else:
            decision = "Уточнить гипотезу и провести новый тест"
        decisions.append(
            dict(
                scenario=b["label"],
                lift=100 * lift,
                lower=100 * low,
                upper=100 * high,
                refund_limit=100 * upper,
                decision=decision,
            )
        )
    return cohorts, arms, decisions, experiment_plan(settings, cohorts)
