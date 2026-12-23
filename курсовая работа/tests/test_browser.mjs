// Проверка JavaScript-прогноза против эталонов scikit-learn. Запуск: node --test tests/test_browser.mjs
import { strict as assert } from 'node:assert';
import { existsSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import { predictBond, missingFeatures } from '../js/predict.js';

const read = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), 'utf8'));
const TOL = 1e-6; // процентного пункта
const model = read('../output/model.json');

test('20 контрольных случаев Colab: JS = scikit-learn', () => {
  const cases = read('../output/parity_cases.json');
  assert.ok(cases.length >= 10, 'нужно минимум 10 контрольных облигаций');
  for (const c of cases) {
    const got = predictBond(c.features, model);
    assert.ok(Math.abs(got - c.expected_sklearn_percent) < TOL, `ожидалось ${c.expected_sklearn_percent}, получено ${got}`);
  }
});

test('все наблюдения датасета: JS = scikit-learn (parity_full.json)', (t) => {
  const url = new URL('../output/parity_full.json', import.meta.url);
  if (!existsSync(url)) return t.skip('сначала выполните python -m unittest tests.test_parity');
  const cases = JSON.parse(readFileSync(url, 'utf8'));
  let worst = 0;
  for (const c of cases) worst = Math.max(worst, Math.abs(predictBond(c.features, model) - c.expected_sklearn_percent));
  assert.ok(worst < TOL, `максимальное расхождение ${worst}`);
  t.diagnostic(`${cases.length} наблюдений, максимальное расхождение ${worst.toExponential(2)} п.п.`);
});

test('все облигации bonds.json: JS = прогноз, сохранённый Python', () => {
  const { bonds } = read('../output/bonds.json');
  assert.ok(bonds.length > 0);
  for (const b of bonds) assert.ok(Math.abs(predictBond(b.features, model) - b.model_ytm_percent) < TOL, b.secid);
});

test('сайт использует ту же копию predict.js и те же данные', () => {
  const src = readFileSync(new URL('../js/predict.js', import.meta.url), 'utf8');
  const pub = readFileSync(new URL('../public/js/predict.js', import.meta.url), 'utf8');
  assert.equal(pub, src, 'public/js/predict.js отличается от js/predict.js — выполните tools/sync_public.py');
  for (const f of ['model.json', 'bonds.json', 'metrics.json']) {
    assert.deepEqual(read(`../public/data/${f}`), read(`../output/${f}`), `public/data/${f} устарел`);
  }
});

test('пропуски признаков заполняются медианой, как в scikit-learn', () => {
  const full = { years_to_maturity: 2, coupon_percent: 14, key_rate: 15, log_prev_month_value: null };
  assert.deepEqual(missingFeatures(full, model), ['log_prev_month_value']);
  const imputed = { ...full, log_prev_month_value: model.preprocessing.numeric[3].impute };
  assert.equal(predictBond(full, model), predictBond(imputed, model));
});

test('неверный model.json даёт понятную ошибку', () => {
  assert.throws(() => predictBond({}, { schema_version: 2 }), /схема/);
  assert.throws(() => predictBond({}, null), /не загружен/);
});
