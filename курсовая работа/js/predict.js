/**
 * BondML Analytics — выполнение экспортированного Random Forest в браузере.
 * Python на сайте не нужен: деревья и параметры предобработки берутся из model.json
 * (формат создаёт src/export_model.py, schema_version = 1).
 *
 *   import { predictBond } from './predict.js';
 *   const model = await fetch('data/model.json').then(r => r.json());
 *   const ytm = predictBond(bond.features, model); // % годовых
 *
 * Этот файл — единственный источник алгоритма: копия лежит в public/js/predict.js,
 * тест tests/test_browser.mjs проверяет, что копии совпадают.
 */

function isMissing(raw) {
  return raw === null || raw === undefined || raw === '' || !Number.isFinite(Number(raw));
}

/** Проверяет схему model.json; бросает понятную ошибку при неверном формате. */
export function validateModel(model) {
  if (!model || typeof model !== 'object') throw new Error('model.json не загружен');
  if (model.schema_version !== 1 || model.model_type !== 'RandomForestRegressor') {
    throw new Error('Неподдерживаемая схема model.json');
  }
  const prep = model.preprocessing;
  if (!prep || !Array.isArray(prep.numeric) || !Array.isArray(prep.categorical)
      || !Array.isArray(prep.transformed_feature_order)) {
    throw new Error('В model.json нет параметров предобработки');
  }
  if (!Array.isArray(model.trees) || model.trees.length === 0) {
    throw new Error('В model.json нет деревьев решений');
  }
  return true;
}

/** Список числовых признаков, которых нет у облигации (будут заполнены медианой обучения). */
export function missingFeatures(features, model) {
  validateModel(model);
  const source = features || {};
  return model.preprocessing.numeric
    .filter(({ feature }) => isMissing(source[feature]))
    .map(({ feature }) => feature);
}

/** Та же предобработка, что в scikit-learn: медианное заполнение, one-hot, float32 для деревьев. */
export function encodeBond(features, model) {
  validateModel(model);
  const source = features || {};
  const values = [];
  for (const { feature, impute } of model.preprocessing.numeric) {
    const raw = source[feature];
    const value = isMissing(raw) ? Number(impute) : Number(raw);
    if (!Number.isFinite(value)) throw new Error(`Некорректный признак ${feature}`);
    values.push(Math.fround(value)); // деревья scikit-learn сравнивают float32
  }
  for (const { feature, missing_value, categories } of model.preprocessing.categorical) {
    const raw = source[feature];
    const value = (raw === null || raw === undefined || String(raw).trim() === '')
      ? missing_value : String(raw);
    for (const category of categories) values.push(value === category ? 1 : 0);
  }
  if (values.length !== model.preprocessing.transformed_feature_order.length) {
    throw new Error('Число признаков не совпадает с моделью');
  }
  return values;
}

/** Прогноз одного дерева: спуск от корня до листа. */
function predictTree(tree, x) {
  let node = 0;
  for (let guard = 0; guard <= tree.feature.length; guard++) {
    const splitFeature = tree.feature[node];
    if (splitFeature === -2) return tree.value[node]; // лист
    if (!Number.isInteger(splitFeature) || splitFeature < 0 || splitFeature >= x.length) {
      throw new Error('Повреждён индекс признака в дереве');
    }
    node = x[splitFeature] <= tree.threshold[node] ? tree.left[node] : tree.right[node];
    if (!Number.isInteger(node) || node < 0 || node >= tree.feature.length) {
      throw new Error('Повреждена ссылка на узел дерева');
    }
  }
  throw new Error('Обход дерева не завершился');
}

/** Прогноз леса = среднее прогнозов всех деревьев. Возвращает YTM в % годовых. */
export function predictBond(features, model) {
  const x = encodeBond(features, model);
  let sum = 0;
  for (const tree of model.trees) sum += predictTree(tree, x);
  const result = sum / model.trees.length;
  if (!Number.isFinite(result)) throw new Error('Прогноз не может быть рассчитан');
  return result;
}

/** Прогнозы каждого дерева — для пояснения разброса внутри леса. */
export function treePredictions(features, model) {
  const x = encodeBond(features, model);
  return model.trees.map((tree) => predictTree(tree, x));
}
