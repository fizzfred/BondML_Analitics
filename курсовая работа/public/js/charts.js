/**
 * Интерактивные графики (Chart.js). Все значения берутся из данных проекта,
 * ничего не генерируется. При наличии интернета Chart.js берётся с CDN,
 * без интернета — из public/vendor/chart.umd.min.js (скачайте его один раз, см. README).
 * Если библиотека недоступна, остальной сайт работает.
 */

const LOCAL_SRC = 'vendor/chart.umd.min.js';
const CDN_SRC = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js';

const COLORS = {
  market: '#60a5fa',
  model: '#2dd4bf',
  linear: '#94a3b8',
  warn: '#f59e0b',
  grid: 'rgba(148, 163, 184, 0.12)',
  text: '#9fb0c8',
};

const instances = new Map();
let loading = null;

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.onload = () => (window.Chart ? resolve(window.Chart) : reject(new Error('Chart.js не инициализирован')));
    s.onerror = () => { s.remove(); reject(new Error(`Не загружен ${src}`)); };
    document.head.appendChild(s);
  });
}

/** Загружает Chart.js один раз. Возвращает объект Chart или null. */
export function ensureChart() {
  if (window.Chart) return Promise.resolve(window.Chart);
  if (!loading) {
    const order = navigator.onLine ? [CDN_SRC, LOCAL_SRC] : [LOCAL_SRC];
    loading = order.slice(1).reduce((p, src) => p.catch(() => loadScript(src)), loadScript(order[0]))
      .then((Chart) => {
        Chart.defaults.color = COLORS.text;
        Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
        Chart.defaults.borderColor = COLORS.grid;
        Chart.defaults.plugins.legend.labels.boxWidth = 12;
        Chart.defaults.animation.duration = 450;
        return Chart;
      })
      .catch(() => null);
  }
  return loading;
}

function draw(canvas, config) {
  const Chart = window.Chart;
  if (!Chart || !canvas) return null;
  instances.get(canvas)?.destroy();
  const chart = new Chart(canvas, config);
  instances.set(canvas, chart);
  return chart;
}

const fmt = (v, d = 2) => Number(v).toLocaleString('ru-RU', { minimumFractionDigits: d, maximumFractionDigits: d });
const axis = (title, extra = {}) => ({ title: { display: true, text: title }, grid: { color: COLORS.grid }, ...extra });

/** Рыночная и модельная доходность выбранной облигации. */
export function predictionChart(canvas, { market, model, mae }) {
  const labels = ['Рыночная YTM', 'Оценка Random Forest'];
  const values = [market, model];
  return draw(canvas, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: [COLORS.market, COLORS.model],
        borderRadius: 6,
        barThickness: 34,
      }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (c) => ` ${fmt(c.raw)}% годовых` } },
        subtitle: Number.isFinite(mae) ? {
          display: true, position: 'bottom', padding: { top: 8 },
          text: `Средняя ошибка модели на тесте (MAE): ±${fmt(mae)} п.п.`,
        } : undefined,
      },
      scales: {
        x: axis('Доходность к погашению, % годовых', { beginAtZero: true }),
        y: { grid: { display: false } },
      },
    },
  });
}

/** Сравнение нескольких облигаций: рыночная и модельная YTM. */
export function compareChart(canvas, bonds) {
  return draw(canvas, {
    type: 'bar',
    data: {
      labels: bonds.map((b) => b.name),
      datasets: [
        { label: 'Рыночная YTM', data: bonds.map((b) => b.market), backgroundColor: COLORS.market, borderRadius: 4 },
        { label: 'Оценка модели', data: bonds.map((b) => b.model), backgroundColor: COLORS.model, borderRadius: 4 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${fmt(c.raw)}%` } } },
      scales: {
        x: { grid: { display: false } },
        y: axis('% годовых', { beginAtZero: true }),
      },
    },
  });
}

/** Все облигации последнего месяца: оценка модели (X) против рыночной YTM (Y). */
export function scatterChart(canvas, bonds, { selected, limit }) {
  const shown = limit ? bonds.filter((b) => b.market <= limit) : bonds;
  const points = shown.map((b) => ({ x: b.model, y: b.market, name: b.name, secid: b.secid }));
  const all = points.flatMap((p) => [p.x, p.y]);
  const lo = Math.floor(Math.min(...all)) - 0.5;
  const hi = Math.ceil(Math.max(...all)) + 0.5;
  const sel = points.filter((p) => p.secid === selected);
  return draw(canvas, {
    type: 'scatter',
    data: {
      datasets: [
        {
          label: 'Выбранная облигация', data: sel, pointRadius: 8, pointHoverRadius: 9,
          backgroundColor: COLORS.warn, borderColor: '#fff', borderWidth: 1.5, order: 0,
        },
        {
          label: 'Облигации выборки', data: points, pointRadius: 4, pointHoverRadius: 6,
          backgroundColor: 'rgba(45, 212, 191, 0.55)', borderColor: COLORS.model, order: 1,
        },
        {
          label: 'Рынок = модель', type: 'line', data: [{ x: lo, y: lo }, { x: hi, y: hi }],
          borderColor: 'rgba(226, 232, 240, 0.45)', borderDash: [6, 6], borderWidth: 1.2,
          pointRadius: 0, order: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        tooltip: {
          filter: (item) => item.dataset.type !== 'line',
          callbacks: {
            label: (c) => ` ${c.raw.name}: рынок ${fmt(c.raw.y)}%, модель ${fmt(c.raw.x)}%`,
          },
        },
      },
      scales: {
        x: axis('Оценка модели, % годовых', { min: lo, max: hi }),
        y: axis('Рыночная YTM, % годовых', { min: lo, max: hi }),
      },
    },
  });
}

/** MAE и RMSE двух моделей на временной тестовой выборке. */
export function metricsChart(canvas, metrics) {
  const lr = metrics.linear_regression;
  const rf = metrics.random_forest;
  return draw(canvas, {
    type: 'bar',
    data: {
      labels: ['MAE', 'RMSE'],
      datasets: [
        { label: 'Linear Regression', data: [lr.mae_pp, lr.rmse_pp], backgroundColor: COLORS.linear, borderRadius: 4 },
        { label: 'Random Forest', data: [rf.mae_pp, rf.rmse_pp], backgroundColor: COLORS.model, borderRadius: 4 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${fmt(c.raw, 3)} п.п.` } } },
      scales: {
        x: { grid: { display: false } },
        y: axis('Ошибка, процентные пункты (меньше — лучше)', { beginAtZero: true }),
      },
    },
  });
}

/** Важность признаков Random Forest (по уменьшению неоднородности). */
export function importanceChart(canvas, importance, labels) {
  const entries = Object.entries(importance).sort((a, b) => b[1] - a[1]);
  return draw(canvas, {
    type: 'bar',
    data: {
      labels: entries.map(([k]) => labels[k] || k),
      datasets: [{ data: entries.map(([, v]) => v * 100), backgroundColor: COLORS.model, borderRadius: 4 }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => ` ${fmt(c.raw, 1)}%` } } },
      scales: {
        x: axis('Доля в суммарной важности, %', { beginAtZero: true }),
        y: { grid: { display: false } },
      },
    },
  });
}

/** Ошибки Random Forest по тестовым месяцам: средняя и медианная абсолютная ошибка. */
export function errorsChart(canvas, rows, monthLabel) {
  const byMonth = new Map();
  for (const r of rows) {
    const list = byMonth.get(r.month) || [];
    list.push(Math.abs(r.actual_ytm - r.predicted_ytm));
    byMonth.set(r.month, list);
  }
  const months = [...byMonth.keys()].sort();
  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
  const median = (a) => {
    const s = [...a].sort((x, y) => x - y);
    const m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  };
  return draw(canvas, {
    type: 'bar',
    data: {
      labels: months.map(monthLabel),
      datasets: [
        { label: 'Средняя абсолютная ошибка', data: months.map((m) => mean(byMonth.get(m))), backgroundColor: COLORS.model, borderRadius: 4 },
        { label: 'Медианная абсолютная ошибка', data: months.map((m) => median(byMonth.get(m))), backgroundColor: COLORS.market, borderRadius: 4 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        tooltip: {
          callbacks: {
            label: (c) => ` ${c.dataset.label}: ${fmt(c.raw, 3)} п.п.`,
            afterBody: (items) => `Наблюдений: ${byMonth.get(months[items[0].dataIndex]).length}`,
          },
        },
      },
      scales: {
        x: { grid: { display: false } },
        y: axis('Ошибка, п.п.', { beginAtZero: true }),
      },
    },
  });
}
