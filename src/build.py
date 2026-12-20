"""Rebuild the script-free Pages overview and its matching native Superset bundle."""

from html import escape

from analysis import ROOT, STEPS, read_case, totals
from bundle import dashboard_assets, write_bundle


def count(n):
    return f"{n:,.0f}".replace(",", " ")


def number(n, digits=1):
    return f"{n:.{digits}f}".replace(".", ",")


def percent(n, d):
    return number(100 * n / d) + "%"


def trend(weekly):
    xs = [52 + 425 * i / (len(weekly) - 1) for i in range(len(weekly))]

    def y(rate):
        return 154 - rate * 900

    values = [t["paid"] / t["trials"] for _, t in weekly]
    marks = []
    for tick in (0, 0.04, 0.08, 0.12):
        marks.append(
            f'<path d="M45 {y(tick)}H482" stroke="#e8e3e9"/><text x="38" y="{y(tick) + 4}" text-anchor="end">{tick:.0%}</text>'
        )
    coords = " ".join(f"{x:.2f},{y(v):.2f}" for x, v in zip(xs, values))
    marks.append(f'<polyline points="{coords}" fill="none" stroke="#674486" stroke-width="3"/>')
    for i, ((week, t), x, v) in enumerate(zip(weekly, xs, values)):
        marks.append(
            f'<circle cx="{x}" cy="{y(v)}" r="4" fill="#674486"><title>{week}: {percent(t["paid"], t["trials"])}</title></circle>'
        )
        marks.append(f'<text x="{x}" y="176" text-anchor="middle">{week[8:]}.{week[5:7]}</text>')
        if i in (0, len(xs) - 1):
            anchor = "start" if i == 0 else "end"
            marks.append(
                f'<text x="{x}" y="{y(v) - 10}" text-anchor="{anchor}">{number(v * 100)}%</text>'
            )
    return (
        '<svg viewBox="0 0 515 188" role="img" aria-label="Конверсия по восьми неделям" fill="#504658">'
        + "".join(marks)
        + "</svg>"
    )


def main():
    cohorts, arms, decisions, plan = read_case()
    write_bundle(dashboard_assets(cohorts, arms, decisions, plan))
    t = totals(cohorts)
    weeks = sorted({r["week"] for r in cohorts})
    weekly = [(w, totals([r for r in cohorts if r["week"] == w])) for w in weeks]
    kpis = [
        ("Оплата D14", percent(t["paid"], t["trials"]), f"Первые оплаты: {count(t['paid'])}"),
        ("Новые триалы", count(t["trials"]), "За 8 недель набора"),
        ("Зачёт D7", percent(t["graded"], t["trials"]), f"Сдали урок: {count(t['graded'])}"),
        (
            "Тренировка D7",
            percent(t["practice"], t["trials"]),
            f"Завершили: {count(t['practice'])}",
        ),
    ]
    channels = []
    for name in ["Органика", "Реклама"]:
        c = totals([r for r in cohorts if r["channel"] == name])
        channels.append(
            f"<tr><td>{name}</td><td>{count(c['trials'])}</td><td>{percent(c['trials'], t['trials'])}</td><td>{count(c['paid'])}</td><td>{percent(c['paid'], c['trials'])}</td></tr>"
        )

    def ads_share(week):
        rows = [r for r in cohorts if r["week"] == week]
        return percent(
            sum(r["trials"] for r in rows if r["channel"] == "Реклама"), totals(rows)["trials"]
        )

    fields = dict(
        STYLE=(ROOT / "src/style.css").read_text(),
        TREND=trend(weekly),
        MIX=f"Доля рекламы выросла с {ads_share(weeks[0])} до {ads_share(weeks[-1])}. Общая конверсия снизилась, хотя внутри каждого канала она стабильна.",
        GAP=f"До конца тренировки дошли {percent(t['practice'], t['graded'])} сдавших урок. Ещё {count(t['graded'] - t['practice'])} получили зачёт и остановились до завершения тренировки.",
        PLAN=f"Размер каждой группы — {count(plan['sample'])} человек. Планируем {plan['weeks']} недель набора и ещё 21 день наблюдения.",
        KPIS="".join(
            f'<div class="metric"><span>{label}</span><strong>{val}</strong><small>{caption}</small></div>'
            for label, val, caption in kpis
        ),
        FUNNEL="".join(
            f'<div class="step"><div><span>{label}</span><b>{count(t[key])} · {percent(t[key], t["trials"])}</b></div><progress aria-label="{label}" value="{t[key]}" max="{t["trials"]}"></progress></div>'
            for key, label in STEPS.items()
        ),
        CHANNELS="".join(channels),
        DECISIONS="".join(
            f'<tr><td>{escape(r["scenario"])}</td><td>{number(r["lift"], 2)}</td><td>{number(r["lower"], 2)} … {number(r["upper"], 2)}</td><td>{number(r["refund_limit"], 2)}</td><td class="decision">{escape(r["decision"])}</td></tr>'
            for r in decisions
        ),
    )
    html = (ROOT / "src/layout.html").read_text(encoding="utf-8")
    for name, value in fields.items():
        html = html.replace("{{" + name + "}}", value)
    (ROOT / "dashboard.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
