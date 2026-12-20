'use strict';
const {cohorts, experiment, plan} = JSON.parse(document.getElementById('source').textContent);
const get = id => document.getElementById(id);
const fmt = value => value.toLocaleString('ru-RU');
const decimal = value => value.toLocaleString('ru-RU', {minimumFractionDigits: 1, maximumFractionDigits: 1});
const pct = value => `${decimal(100 * value)}%`;
const points = (value, digits = 1) => `${value > 0 ? '+' : ''}${(100 * value).toLocaleString('ru-RU', {minimumFractionDigits: digits, maximumFractionDigits: digits})} п. п.`;
const channelNames = {organic: 'Органика', ads: 'Реклама'};
const weeks = [...new Set(cohorts.map(row => row.week))].sort();
const shortDate = week => week.slice(8) + '.' + week.slice(5, 7);

function totals(rows) {
  const result = {trials: 0, opened: 0, graded: 0, practice: 0, paid: 0};
  for (const row of rows) {
    for (const key of Object.keys(result)) result[key] += row[key];
  }
  return result;
}
function kpi(title, value, caption) {
  return `<div class="kpi"><span>${title}</span><strong>${value}</strong><small>${caption}</small></div>`;
}
function trendChart(series) {
  const width = 488, height = 180, left = 39, right = 22, top = 27, bottom = 25;
  const x = i => left + i * (width - left - right) / (series.length - 1);
  const y = rate => height - bottom - rate / 0.14 * (height - top - bottom);
  const coords = series.map(({rate}, i) => `${x(i)},${y(rate)}`).join(' ');
  const grid = [0, .04, .08, .12].map(rate => `<line x1="${left}" x2="${width-right}" y1="${y(rate)}" y2="${y(rate)}" stroke="#e8e3e9"/><text x="${left-7}" y="${y(rate)+4}" text-anchor="end">${Math.round(rate*100)}%</text>`).join('');
  const markers = series.map(({week, rate, count}, i) => `<g><title>Неделя ${shortDate(week)}: ${pct(rate)}, ${fmt(count.paid)} из ${fmt(count.trials)}</title><circle cx="${x(i)}" cy="${y(rate)}" r="4" fill="#694789" stroke="white" stroke-width="1.5"/><text x="${x(i)}" y="${height-5}" text-anchor="middle">${shortDate(week)}</text>${i === 0 || i === series.length-1 ? `<text x="${x(i)}" y="${y(rate)-10}" text-anchor="${i === 0 ? 'start' : 'end'}" fill="#51376f" font-weight="bold">${pct(rate)}</text>` : ''}</g>`).join('');
  const description = series.map(row => `${shortDate(row.week)}: ${pct(row.rate)}`).join(', ');
  return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Конверсия по неделям. ${description}" fill="#625e6b">${grid}<polygon points="${left},${y(0)} ${coords} ${width-right},${y(0)}" fill="#795597" opacity=".09"/><polyline points="${coords}" fill="none" stroke="#694789" stroke-width="3"/>${markers}</svg>`;
}
function renderOverview() {
  const period = get('period').value, channel = get('channel').value;
  const visibleWeeks = period === 'all' ? weeks : period === 'early' ? weeks.slice(0, 4) : weeks.slice(4);
  const rows = cohorts.filter(r => visibleWeeks.includes(r.week) && (channel === 'all' || r.channel === channel));
  const t = totals(rows);
  get('kpis').innerHTML = [kpi('Конверсия в оплату D14', pct(t.paid/t.trials), `${fmt(t.paid)} первых оплат`), kpi('Новые триалы', fmt(t.trials), `${visibleWeeks.length} ${visibleWeeks.length === 4 ? 'недели' : 'недель'} набора`), kpi('Зачёт первого урока D7', pct(t.graded/t.trials), `${fmt(t.graded)} студентов`), kpi('Завершили тренировку D7', pct(t.practice/t.trials), `${fmt(t.practice)} студентов`)].join('');
  const series = visibleWeeks.map(week => {
    const count = totals(rows.filter(r => r.week === week));
    return {week, count, rate: count.paid / count.trials};
  });
  get('trend').innerHTML = trendChart(series);
  if (channel === 'all') {
    const adsShare = week => rows.find(r => r.channel === 'ads' && r.week === week).trials / totals(rows.filter(r => r.week === week)).trials;
    get('trendNote').innerHTML = `Доля рекламы выросла с <strong>${pct(adsShare(visibleWeeks[0]))}</strong> до <strong>${pct(adsShare(visibleWeeks.at(-1)))}</strong>. При конверсии 8% из рекламы и 12% из органики это снижает общий показатель.`;
  } else {
    get('trendNote').innerHTML = `В этом канале недельная конверсия стабильна и составляет <strong>${pct(t.paid/t.trials)}</strong>. Переключитесь на оба канала, чтобы увидеть влияние их долей.`;
  }
  const stages = [['Начали триал','trials'],['Открыли первый урок','opened'],['Сдали первый урок','graded'],['Завершили тренировку','practice']];
  get('funnel').innerHTML = stages.map(([label, key]) => `<div class="step"><header><span>${label}</span><b>${fmt(t[key])} · ${pct(t[key]/t.trials)}</b></header><div class="track"><i style="width:${100*t[key]/t.trials}%"></i></div></div>`).join('');
  get('funnelNote').innerHTML = `Среди сдавших урок тренировку завершили <strong>${pct(t.practice/t.graded)}</strong>. Ещё <strong>${fmt(t.graded-t.practice)}</strong> получили зачёт и остановились до конца тренировки.`;
  get('channels').innerHTML = Object.entries(channelNames).filter(([id]) => channel === 'all' || channel === id).map(([id,label]) => {
    const c = totals(rows.filter(r => r.channel === id));
    return `<tr><td>${label}</td><td>${fmt(c.trials)}</td><td>${pct(c.trials/t.trials)}</td><td>${fmt(c.graded)}</td><td>${fmt(c.paid)}</td><td>${pct(c.paid/c.trials)}</td></tr>`;
  }).join('');
}
// Newcombe, method 10: Wilson limits for each proportion, then the difference B–A.
function wilson(rate, n, z) {
  const denom = 1 + z*z/n;
  const center = (rate + z*z/(2*n))/denom;
  const half = z*Math.sqrt(rate*(1-rate)/n + z*z/(4*n*n))/denom;
  return [center-half, center+half];
}
function differenceInterval(a, b, key, z) {
  const p = a[key]/a.trials, q = b[key]/b.trials;
  const [aLo, aHi] = wilson(p, a.trials, z), [bLo, bHi] = wilson(q, b.trials, z);
  return [q-p - Math.hypot(q-bLo, aHi-p), q-p + Math.hypot(bHi-q, p-aLo)];
}
const metrics = [['paid','Первая оплата D14'], ['practice','Завершение тренировки D7'], ['graded','Зачёт первого урока D7'], ['refund','Возврат первой оплаты D21']];
function renderExperiment() {
  const selected = get('scenario').value, b = experiment.examples[selected], a = experiment.control;
  const targetRise = experiment.target - experiment.baseline;
  get('testKpis').innerHTML = [kpi('Целевой прирост оплаты', points(targetRise), `с ${pct(experiment.baseline)} до ${pct(experiment.target)}`), kpi('Минимум на группу', fmt(plan.sample), 'мощность 80%, α = 5%'), kpi('Набор участников', `${plan.weeks} недель`, `${fmt(plan.weekly)} триалов в неделю`), kpi('После набора', '21 день', 'до закрытия окна возвратов')].join('');
  get('sampleNote').textContent = b ? `Иллюстративный сценарий. По ${fmt(a.trials)} участников в каждой группе, все окна закрыты.` : 'Эксперимент запланирован. После запуска здесь появятся доли и число участников с событием.';
  get('arms').innerHTML = metrics.map(([key,label]) => b ? `<tr><td>${label}</td><td>${pct(a[key]/a.trials)} (${fmt(a[key])})</td><td>${pct(b[key]/b.trials)} (${fmt(b[key])})</td><td>${points(b[key]/b.trials-a[key]/a.trials, key === 'refund' ? 2 : 1)}</td></tr>` : `<tr><td>${label}</td><td>—</td><td>—</td><td>—</td></tr>`).join('');
  if (!b) {
    get('intervals').textContent = 'Для примера итогового анализа выберите сценарий вверху. Все числа в сценариях вымышлены.';
    get('verdict').textContent = 'Ожидаем запуск';
    return;
  }
  const [low, high] = differenceInterval(a,b,'paid',1.959963984540054);
  const [, ceiling] = differenceInterval(a,b,'refund',1.6448536269514722);
  const lift = b.paid/b.trials-a.paid/a.trials;
  get('intervals').textContent = `95% ДИ прироста оплаты от ${points(low)} до ${points(high)} Верхняя односторонняя 95% граница прироста возвратов ${points(ceiling, 2)}`;
  let decision = 'Уточнить гипотезу и спланировать новый тест';
  if (ceiling >= experiment.refund_margin) decision = 'Отложить запуск и разобрать возвраты';
  else if (low > 0 && lift >= experiment.business_floor) decision = 'Расширять показ подсказки поэтапно';
  get('verdict').textContent = `По сценарию: ${decision.toLowerCase()}`;
}
for (const [id, scenario] of Object.entries(experiment.examples)) get('scenario').add(new Option('Пример: ' + scenario.label, id));
for (const id of ['period','channel']) get(id).addEventListener('change', renderOverview);
get('scenario').addEventListener('change', renderExperiment);
for (const page of ['overview','experiment']) {
  get(page+'Btn').addEventListener('click', () => {
    for (const id of ['overview','experiment']) {
      get(id).hidden = page !== id;
      get(id+'Btn').setAttribute('aria-pressed', String(page === id));
    }
  });
}
renderOverview();
renderExperiment();
