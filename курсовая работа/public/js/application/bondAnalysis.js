import { missingFeatures, predictBond, treePredictions } from '../predict.js';

export function prepareBonds(payload, model) {
  if (!model) {
    return {
      list: payload.bonds.map((bond) => ({ ...bond, market: Number(bond.market_ytm_percent), jsModel: NaN, gap: NaN })),
      parityMax: 0,
    };
  }
  let parityMax = 0;
  const list = [];
  for (const bond of payload.bonds) {
    let jsModel = NaN;
    try {
      jsModel = predictBond(bond.features, model);
    } catch { /* облигация будет помечена как без прогноза */ }
    if (Number.isFinite(jsModel) && Number.isFinite(bond.model_ytm_percent)) {
      parityMax = Math.max(parityMax, Math.abs(jsModel - bond.model_ytm_percent));
    }
    const market = Number(bond.market_ytm_percent);
    list.push({ ...bond, market: Number.isFinite(market) ? market : NaN, jsModel, gap: market - jsModel });
  }
  list.sort((a, b) => String(a.name).localeCompare(String(b.name), 'ru'));
  return { list, parityMax };
}

export function topDeviations(bonds, limit) {
  return [...bonds].filter((b) => Number.isFinite(b.gap))
    .sort((a, b) => Math.abs(b.gap) - Math.abs(a.gap)).slice(0, limit).map((b) => b.secid);
}

export function evaluateBond(bond, forest, mae) {
  if (!forest) throw new Error('Модель не загрузилась — прогноз невозможен.');
  if (!bond) throw new Error('Облигация не найдена. Выберите выпуск из списка.');
  const missing = missingFeatures(bond.features, forest);
  if (missing.length === forest.preprocessing.numeric.length) {
    throw new Error('Недостаточно признаков: у облигации нет ни одного числового признака модели.');
  }
  const model = predictBond(bond.features, forest);
  const market = bond.market;
  const trees = treePredictions(bond.features, forest);
  const diff = Number.isFinite(bond.model_ytm_percent) ? Math.abs(model - bond.model_ytm_percent) : NaN;
  return { missing, model, market, gap: market - model, mae, trees, diff };
}
