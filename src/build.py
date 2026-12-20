"""Сборка автономного HTML из учебных когорт, сценариев и ресурсов интерфейса."""

import json
from datetime import date
from math import ceil, sqrt
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'


def load(name):
    return json.loads((ROOT / 'data' / name).read_text(encoding='utf-8'))


def experiment_plan(settings, cohorts):
    p, q = settings['baseline'], settings['target']
    z_alpha = NormalDist().inv_cdf(1 - settings['alpha'] / 2)
    z_power = NormalDist().inv_cdf(settings['power'])
    middle = (p + q) / 2
    sample = ceil(((z_alpha * sqrt(2 * middle * (1 - middle))
                    + z_power * sqrt(p * (1 - p) + q * (1 - q))) / (q - p)) ** 2)
    traffic = sum(row['trials'] for row in cohorts) / len({row['week'] for row in cohorts})
    return {'sample': sample, 'weekly': traffic, 'weeks': ceil(2 * sample / traffic)}


def main():
    cohorts = load('cohorts.json')
    experiment = load('experiment.json')
    keys = [(row['week'], row['channel']) for row in cohorts]
    assert len(set(keys)) == len(keys)
    for row in cohorts:
        assert date.fromisoformat(row['week']).weekday() == 0
        assert 0 <= row['practice'] <= row['graded'] <= row['opened'] <= row['trials']
        assert 0 <= row['paid'] <= row['trials']
    total = sum(row['trials'] for row in cohorts)
    assert sum(row['paid'] for row in cohorts) / total == experiment['baseline']
    for arm in [experiment['control'], *experiment['examples'].values()]:
        assert 0 <= arm['refund'] <= arm['paid'] <= arm['trials']
        assert 0 <= arm['practice'] <= arm['graded'] <= arm['trials']
    plan = experiment_plan(experiment, cohorts)
    payload = json.dumps(dict(cohorts=cohorts, experiment=experiment, plan=plan), ensure_ascii=False)
    html = (SRC / 'layout.html').read_text(encoding='utf-8')
    for key, value in {'STYLE': (SRC / 'style.css').read_text(encoding='utf-8'),
                       'DATA': payload.replace('<', r'\u003c'),
                       'SCRIPT': (SRC / 'dashboard.js').read_text(encoding='utf-8')}.items():
        html = html.replace('{{' + key + '}}', value)
    (ROOT / 'dashboard.html').write_text(html, encoding='utf-8')
    print(f"{total} триалов, {plan['sample']} участников на группу, {plan['weeks']} недель набора")


if __name__ == '__main__':
    main()
