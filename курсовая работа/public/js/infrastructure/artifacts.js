/**
 * Загрузка данных проекта. Каждый файл запрашивается один раз и кэшируется в памяти.
 * Источники: data/*.json — результаты реального обучения (копия output/ из Colab),
 * api/bonds.php — тот же bonds.json через минимальный PHP-эндпоинт.
 */

const cache = new Map();

export class DataError extends Error {
  constructor(message, file) {
    super(message);
    this.name = 'DataError';
    this.file = file;
  }
}

async function fetchWithTimeout(url, ms = 15000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await fetch(url, { signal: controller.signal, cache: 'no-cache' });
  } finally {
    clearTimeout(timer);
  }
}

function explain(url, error) {
  if (location.protocol === 'file:') {
    return 'Сайт открыт как файл (file://). Запустите его через сервер: php -S localhost:8000 -t public';
  }
  if (error?.name === 'AbortError') return `Истекло время ожидания: ${url}`;
  return `Не удалось загрузить ${url}: ${error?.message || error}`;
}

async function getJSON(url) {
  if (cache.has(url)) return cache.get(url);
  const promise = (async () => {
    let response;
    try {
      response = await fetchWithTimeout(url);
    } catch (error) {
      throw new DataError(explain(url, error), url);
    }
    if (!response.ok) throw new DataError(`${url}: HTTP ${response.status}`, url);
    try {
      return await response.json();
    } catch {
      throw new DataError(`${url}: файл повреждён или не является JSON`, url);
    }
  })();
  cache.set(url, promise);
  promise.catch(() => cache.delete(url)); // ошибку можно повторить
  return promise;
}

function validateBonds(payload) {
  if (!payload || !Array.isArray(payload.bonds)) throw new DataError('bonds.json: нет списка bonds', 'bonds.json');
  for (const bond of payload.bonds) {
    if (!bond.secid || typeof bond.features !== 'object' || bond.features === null) {
      throw new DataError('bonds.json: у облигации нет secid или признаков', 'bonds.json');
    }
  }
  return payload;
}

function validateMetrics(payload) {
  const m = payload?.metrics;
  if (!m?.random_forest || !m?.linear_regression) {
    throw new DataError('metrics.json: нет метрик моделей', 'metrics.json');
  }
  return payload;
}

/** Облигации: сначала PHP API, при его отсутствии (статический сервер) — data/bonds.json. */
export async function loadBonds() {
  if (cache.has('bonds')) return cache.get('bonds');
  const promise = (async () => {
    try {
      const viaApi = await getJSON('api/bonds.php');
      return { ...validateBonds(viaApi), _source: 'api/bonds.php' };
    } catch {
      const direct = await getJSON('data/bonds.json');
      return { ...validateBonds(direct), _source: 'data/bonds.json' };
    }
  })();
  cache.set('bonds', promise);
  promise.catch(() => cache.delete('bonds'));
  return promise;
}

export const loadModel = () => getJSON('data/model.json');
export const loadMetrics = async () => validateMetrics(await getJSON('data/metrics.json'));

/** Тестовые прогнозы (CSV из обучения): date, month, secid, actual_ytm, predicted_ytm. */
export async function loadTestPredictions() {
  const url = 'data/test_predictions.csv';
  if (cache.has(url)) return cache.get(url);
  const promise = (async () => {
    const response = await fetchWithTimeout(url).catch((e) => { throw new DataError(explain(url, e), url); });
    if (!response.ok) throw new DataError(`${url}: HTTP ${response.status}`, url);
    const lines = (await response.text()).trim().split(/\r?\n/);
    const header = lines.shift().split(',');
    const rows = lines.map((line) => Object.fromEntries(line.split(',').map((v, i) => [header[i], v])));
    return rows.map((r) => ({ ...r, actual_ytm: Number(r.actual_ytm), predicted_ytm: Number(r.predicted_ytm) }))
      .filter((r) => Number.isFinite(r.actual_ytm) && Number.isFinite(r.predicted_ytm));
  })();
  cache.set(url, promise);
  promise.catch(() => cache.delete(url));
  return promise;
}
