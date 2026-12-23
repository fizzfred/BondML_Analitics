import { importanceChart, metricsChart } from '../charts.js';
import { $, bind, showBanner } from './dom.js';
import { FEATURE_LABELS, dateRu, monthName, num, pp } from './format.js';

function renderMetrics(metrics) {
  const { linear_regression: lr, random_forest: rf } = metrics.metrics;
  bind('total_bonds', metrics.total_bonds);
  bind('rows', (metrics.train_rows + metrics.test_rows).toLocaleString('ru-RU'));
  bind('period', `${monthName(metrics.observation_start.slice(0, 7))} — ${monthName(metrics.observation_end.slice(0, 7))}`);
  bind('period_full', `${dateRu(metrics.observation_start)} — ${dateRu(metrics.observation_end)} (${metrics.total_months} мес.)`);
  bind('split', `обучение ${metrics.train_rows} · тест ${metrics.test_rows}`);
  bind('rf_mae', pp(rf.mae_pp).replace('+', ''));
  const better = (1 - rf.mae_pp / lr.mae_pp) * 100;
  bind('rf_vs_lr', better > 0
    ? `на ${num(better, 0)}% меньше, чем у линейной регрессии`
    : `линейная регрессия точнее на ${num(-better, 0)}%`);
  bind('train_period', `${monthName(metrics.observation_start.slice(0, 7))} — ${monthName(metrics.train_through_month)}`);
  bind('test_period', `${monthName(metrics.test_from_month)} — ${monthName(metrics.observation_end.slice(0, 7))}`);
  bind('train_rows', metrics.train_rows);
  bind('test_rows', metrics.test_rows);
  bind('parity', Number.isFinite(metrics.json_parity_max_abs_diff_pp)
    ? `${metrics.json_parity_max_abs_diff_pp.toExponential(1)} п.п.` : '—');
  const ys = metrics.provenance?.yield_source_counts || {};
  bind('yield_source', Object.entries(ys).map(([k, v]) => `${k} (${v})`).join(', ') || '—');

  const rows = [['Linear Regression', lr], ['Random Forest', rf]];
  const best = (key, higher = false) => {
    const vals = rows.map(([, m]) => m[key]);
    return higher ? Math.max(...vals) : Math.min(...vals);
  };
  const cell = (value, key, higher, d) => {
    const td = document.createElement('td');
    td.textContent = num(value, d);
    if (value === best(key, higher)) td.className = 'best';
    return td;
  };
  const tbody = $('#metricsTable tbody');
  tbody.replaceChildren(...rows.map(([name, m]) => {
    const tr = document.createElement('tr');
    const th = document.createElement('td');
    th.textContent = name;
    tr.append(th, cell(m.mae_pp, 'mae_pp', false, 3), cell(m.rmse_pp, 'rmse_pp', false, 3), cell(m.r2, 'r2', true, 3));
    return tr;
  }));
  bind('metrics_note', `MAE и RMSE — в процентных пунктах доходности. Тест: ${metrics.test_rows} наблюдений, ${monthName(metrics.test_from_month)} — ${monthName(metrics.observation_end.slice(0, 7))}. Лучшее значение выделено.`);

  renderConclusions(metrics);
}

function renderConclusions(metrics) {
  const { linear_regression: lr, random_forest: rf } = metrics.metrics;
  const imp = Object.entries(metrics.feature_importance || {}).sort((a, b) => b[1] - a[1]);
  const items = [];
  if (rf.mae_pp < lr.mae_pp) {
    items.push(`Random Forest точнее линейной регрессии: MAE ${num(rf.mae_pp, 2)} против ${num(lr.mae_pp, 2)} п.п., R² ${num(rf.r2, 2)} против ${num(lr.r2, 2)}.`);
  } else {
    items.push(`Random Forest не превзошёл линейную регрессию: MAE ${num(rf.mae_pp, 2)} против ${num(lr.mae_pp, 2)} п.п.`);
  }
  items.push(`Модель объясняет около ${num(rf.r2 * 100, 0)}% разброса доходности на тесте: без кредитного рейтинга большая часть различий между эмитентами остаётся необъяснённой.`);
  if (imp.length >= 2) {
    items.push(`Наиболее значимы для модели ${FEATURE_LABELS[imp[0][0]].toLowerCase()} (${num(imp[0][1] * 100, 0)}%) и ${FEATURE_LABELS[imp[1][0]].toLowerCase()} (${num(imp[1][1] * 100, 0)}%).`);
  }
  if (rf.rmse_pp > 2 * rf.mae_pp) {
    items.push(`RMSE (${num(rf.rmse_pp, 2)}) намного больше MAE: ошибку создают немногие выпуски с аномально высокой доходностью, для типичной облигации ошибка заметно меньше.`);
  }
  items.push('Экспортированный лес даёт в браузере те же прогнозы, что scikit-learn, поэтому Python на сайте не нужен.');
  $('#conclusions').replaceChildren(...items.map((t) => Object.assign(document.createElement('li'), { textContent: t })));
}

export function showMetrics(metricsResult, chartsReady) {
  if (metricsResult.status === 'fulfilled') {
    const metrics = metricsResult.value;
    renderMetrics(metrics);
    if (chartsReady) {
      metricsChart($('#metricsChart'), metrics.metrics);
      importanceChart($('#importanceChart'), metrics.feature_importance || {}, FEATURE_LABELS);
    }
    return metrics;
  }
  showBanner(`Метрики не загружены: ${metricsResult.reason.message}`);
  for (const key of ['total_bonds', 'rows', 'rf_mae']) bind(key, 'нет данных');
  $('#metricsTable tbody').innerHTML = '<tr><td colspan="4" class="muted">metrics.json недоступен — результаты обучения не показаны.</td></tr>';
  $('#conclusions').innerHTML = '<li class="muted">Нет результатов обучения.</li>';
  return null;
}
