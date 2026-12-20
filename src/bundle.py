"""Build a portable Superset v1 dashboard bundle from the small teaching cohorts."""

import json
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from analysis import ROOT, STEPS

TITLE = "Конверсия из триала в подписку"
VERSION = "1.0.0"
DATABASE = "postgresql+psycopg2://edtech_reader@warehouse:5432/analytics"


def uid(key):
    return str(uuid5(NAMESPACE_URL, "https://github.com/Alexxios/edtech-product-analytics/" + key))


def metric(name, expression, fmt=",d"):
    return dict(metric_name=name, expression=expression, d3format=fmt)


def share(name, column):
    return metric(name, f"SUM({column})::float / NULLIF(SUM(trials), 0)", ".1%")


def sql_value(value, kind):
    if kind == "DATE":
        return "DATE '" + value + "'"
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return str(value)


def dataset(name, rows, columns, metrics, labels):
    # The import carries the synthetic data with it. PostgreSQL only executes SELECT.
    values = [", ".join(sql_value(r[key], kind) for key, kind in columns.items()) for r in rows]
    sql = (
        "SELECT * FROM (VALUES\n  ("
        + "),\n  (".join(values)
        + ")\n) AS sample ("
        + ", ".join(columns)
        + ")"
    )
    fields = [
        dict(
            column_name=key,
            type=kind,
            verbose_name=labels.get(key, key),
            is_dttm=kind == "DATE",
            groupby=True,
            filterable=True,
            is_active=True,
        )
        for key, kind in columns.items()
    ]
    return dict(
        table_name=name,
        uuid=uid(name),
        database_uuid=uid("database"),
        version=VERSION,
        sql=sql,
        schema="public",
        columns=fields,
        metrics=metrics,
        main_dttm_col="week" if "week" in columns else None,
    )


def dashboard_assets(cohorts, arms, decisions, plan):
    assets = {
        "metadata.yaml": {
            "version": VERSION,
            "type": "Dashboard",
            "timestamp": "2026-12-20T00:00:00Z",
        },
        "databases/edtech.yaml": dict(
            database_name="EdTech analytics",
            sqlalchemy_uri=DATABASE,
            uuid=uid("database"),
            version=VERSION,
            extra={},
            expose_in_sqllab=False,
        ),
    }
    labels = dict(
        week="Неделя старта",
        period="Период",
        channel="Канал",
        step="Шаг",
        scenario="Сценарий",
        variant="Группа",
        decision="Решение",
        lift="Прирост оплаты, п. п.",
        lower="Нижняя 95% ДИ, п. п.",
        upper="Верхняя 95% ДИ, п. п.",
        refund_limit="Верхняя граница возвратов, п. п.",
    )
    dims = dict(week="DATE", period="TEXT", channel="TEXT")
    participants = metric("Триалы", "SUM(trials)")
    conversion = share("Оплата D14", "paid")
    graded = share("Зачёт D7", "graded")
    practice = share("Тренировка D7", "practice")
    cohorts_ds = dataset(
        "trial_cohorts",
        cohorts,
        {**dims, **dict.fromkeys([*STEPS, "paid"], "INTEGER")},
        [participants, conversion, graded, practice, metric("Первые оплаты", "SUM(paid)")],
        labels,
    )
    funnel = [
        {**{k: r[k] for k in dims}, "step": label, "students": r[key]}
        for r in cohorts
        for key, label in STEPS.items()
    ]
    funnel_ds = dataset(
        "learning_steps",
        funnel,
        {**dims, "step": "TEXT", "students": "INTEGER"},
        [metric("Студенты", "SUM(students)")],
        labels,
    )
    arms_ds = dataset(
        "experiment_groups",
        arms,
        {
            "scenario": "TEXT",
            "variant": "TEXT",
            **dict.fromkeys(["trials", "paid", "practice", "graded", "refund"], "INTEGER"),
        },
        [participants, conversion, graded, practice, share("Возврат D21", "refund")],
        labels,
    )
    decision_rows = [
        {**r, **{k: round(r[k], 2) for k in ("lift", "lower", "upper", "refund_limit")}}
        for r in decisions
    ]
    decisions_ds = dataset(
        "experiment_outcomes",
        decision_rows,
        dict(
            scenario="TEXT",
            lift="NUMERIC",
            lower="NUMERIC",
            upper="NUMERIC",
            refund_limit="NUMERIC",
            decision="TEXT",
        ),
        [],
        labels,
    )
    for ds in [cohorts_ds, funnel_ds, arms_ds, decisions_ds]:
        assets[f"datasets/EdTech/{ds['table_name']}.yaml"] = ds

    position = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": []},
        "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": TITLE}},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "parents": ["ROOT_ID"], "children": []},
    }

    def node(key, kind, parent, **meta):
        position[parent]["children"].append(key)
        position[key] = dict(
            id=key,
            type=kind,
            meta=meta,
            children=[],
            parents=[*position[parent].get("parents", []), parent],
        )
        return key

    tabs = node("TABS-main", "TABS", "ROOT_ID")
    health = node("TAB-product", "TAB", tabs, text="Состояние продукта")
    test = node("TAB-test", "TAB", tabs, text="A/B-тест")

    def row(key, tab):
        return node("ROW-" + key, "ROW", tab, background="BACKGROUND_TRANSPARENT")

    def markdown(key, tab, code, height):
        node("MARKDOWN-" + key, "MARKDOWN", row(key, tab), code=code, height=height, width=12)

    chart_ids = {health: [], test: []}

    def chart(number, title, ds, kind, parent, width, height, **options):
        name = f"chart-{number}"
        params = dict(
            viz_type=kind, adhoc_filters=[], time_range="No filter", row_limit=500, **options
        )
        assets[f"charts/{name}.yaml"] = dict(
            slice_name=title,
            viz_type=kind,
            params=params,
            dataset_uuid=ds["uuid"],
            uuid=uid(name),
            version=VERSION,
        )
        node(
            "CHART-" + str(number),
            "CHART",
            parent,
            chartId=number,
            uuid=uid(name),
            sliceName=title,
            width=width,
            height=height,
        )
        chart_ids[position[parent]["parents"][-1]].append(number)

    markdown(
        "read",
        health,
        "**Восемь недельных когорт, 28 сентября — 22 ноября 2026 года.** "
        "Все данные синтетические. Доли считаются от новых триалов выбранного периода и канала. "
        "Оплата возможна на любом этапе. Все окна наблюдения закрыты.",
        13,
    )
    kpis = row("kpis", health)
    for number, (title, measure, fmt) in enumerate(
        [
            ("Первая оплата за 14 суток", "Оплата D14", ".1%"),
            ("Начали триал", "Триалы", ",d"),
            ("Зачёт первого урока D7", "Зачёт D7", ".1%"),
            ("Завершили тренировку D7", "Тренировка D7", ".1%"),
        ],
        1,
    ):
        chart(
            number,
            title,
            cohorts_ds,
            "big_number_total",
            kpis,
            3,
            18,
            metric=measure,
            y_axis_format=fmt,
            header_font_size=0.4,
            subheader_font_size=0.15,
        )
    graphs = row("graphs", health)
    chart(
        5,
        "Конверсия в оплату по неделе старта",
        cohorts_ds,
        "echarts_timeseries_line",
        graphs,
        6,
        43,
        x_axis="week",
        metrics=["Оплата D14"],
        groupby=[],
        time_grain_sqla="P1D",
        show_legend=False,
        y_axis_format=".1%",
        x_axis_time_format="%d.%m",
        markerEnabled=True,
    )
    chart(
        6,
        "Учебные шаги в первые 7 суток",
        funnel_ds,
        "funnel",
        graphs,
        6,
        43,
        groupby=["step"],
        metric="Студенты",
        show_labels=True,
        label_type=3,
        show_legend=False,
        number_format=",d",
    )
    chart(
        7,
        "Конверсия по каналу привлечения",
        cohorts_ds,
        "table",
        row("channels", health),
        12,
        25,
        query_mode="aggregate",
        groupby=["channel"],
        metrics=["Триалы", "Первые оплаты", "Зачёт D7", "Оплата D14"],
        show_cell_bars=False,
    )
    markdown(
        "interpret",
        health,
        "**Как читать воронку.** Зачёт открывает доступ к персональной тренировке. "
        "Сравните число завершивших тренировку с числом сдавших урок. Динамику оплаты проверяйте внутри канала: "
        "рост доли рекламы может снизить общий показатель при стабильной конверсии каждого канала.",
        15,
    )
    sample = f"{plan['sample']:,}".replace(",", " ")
    weekly = f"{plan['weekly']:,.0f}".replace(",", " ")
    markdown(
        "plan",
        test,
        f"**План, эксперимент ещё не запущен.** Контроль A открывает тренировку из меню. Вариант B также "
        f"видит её на экране зачёта. Цель — поднять оплату D14 с 10% до 12%. Размер группы — {sample} человек "
        f"при α = 5% и мощности 80%. При {weekly} стартах в неделю нужно {plan['weeks']} недель набора "
        "и ещё 21 день наблюдения. В таблицах ниже приведены отдельные иллюстративные сценарии.",
        21,
    )
    chart(
        8,
        "Доли от всех назначенных в группу",
        arms_ds,
        "table",
        row("arms", test),
        12,
        36,
        query_mode="aggregate",
        groupby=["scenario", "variant"],
        metrics=["Триалы", "Оплата D14", "Тренировка D7", "Зачёт D7", "Возврат D21"],
        show_cell_bars=False,
    )
    chart(
        9,
        "Прирост B − A и решение по сценарию",
        decisions_ds,
        "table",
        row("decisions", test),
        12,
        37,
        query_mode="raw",
        all_columns=["scenario", "lift", "lower", "upper", "refund_limit", "decision"],
        show_cell_bars=False,
    )
    markdown(
        "rules",
        test,
        "**Правило запуска.** Для оплаты нижняя граница двустороннего 95% ДИ должна быть выше нуля, "
        "а прирост не меньше 1 п. п. Верхняя односторонняя 95% граница прироста возвратов на участника должна быть ниже "
        "0,5 п. п. Интервалы Ньюкомба считаются до округления. Тренировка D7 проверяет механизм подсказки, "
        "зачёт D7 — сопоставимость пути до показа.",
        17,
    )

    filters = []
    for column, ds, tab in [
        ("period", cohorts_ds, health),
        ("channel", cohorts_ds, health),
        ("scenario", arms_ds, test),
    ]:
        filters.append(
            dict(
                id="NATIVE_FILTER-" + column,
                type="NATIVE_FILTER",
                name=labels[column],
                filterType="filter_select",
                targets=[{"datasetUuid": ds["uuid"], "column": {"name": column}}],
                cascadeParentIds=[],
                controlValues={
                    "multiSelect": True,
                    "enableEmptyFilter": False,
                    "defaultToFirstItem": False,
                },
                defaultDataMask={"extraFormData": {}, "filterState": {}, "ownState": {}},
                scope={
                    "rootPath": ["ROOT_ID"],
                    "excluded": chart_ids[test if tab == health else health],
                },
                chartsInScope=chart_ids[tab],
                tabsInScope=[tab],
            )
        )
    assets["dashboards/edtech.yaml"] = dict(
        dashboard_title=TITLE,
        slug="edtech-trial",
        uuid=uid("dashboard"),
        version=VERSION,
        published=True,
        position=position,
        metadata=dict(native_filter_configuration=filters, cross_filters_enabled=False),
    )
    return assets


def write_bundle(assets):
    # JSON is a YAML 1.2 subset accepted by Superset. Fixed ZIP timestamps make rebuilds reproducible.
    with ZipFile(ROOT / "superset/edtech-dashboard.zip", "w") as archive:
        for path, obj in assets.items():
            info = ZipInfo("edtech/" + path)
            archive.writestr(
                info,
                json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
                compress_type=ZIP_DEFLATED,
            )
