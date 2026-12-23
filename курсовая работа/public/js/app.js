import { errorsChart, ensureChart } from './charts.js';
import { loadBonds, loadMetrics, loadModel, loadTestPredictions } from './infrastructure/artifacts.js';
import { validateModel } from './predict.js';
import { CatalogView } from './presentation/catalog.js';
import { $, $$, setupNav, showBanner } from './presentation/dom.js';
import { monthName } from './presentation/format.js';
import { showMetrics } from './presentation/metrics.js';

function getModel(result) {
  if (result.status === 'rejected') {
    showBanner(`Модель не загрузилась: ${result.reason.message}`);
    return null;
  }
  try {
    validateModel(result.value);
    return result.value;
  } catch (error) {
    showBanner(`model.json имеет неверный формат: ${error.message}`);
    return null;
  }
}

function showTestErrors(result, chartsReady) {
  const canvas = $('#errorsChart');
  if (result.status === 'fulfilled') {
    if (chartsReady && result.value.length) errorsChart(canvas, result.value, monthName);
  } else {
    canvas.parentElement.classList.add('chart--off');
  }
}

function showCatalog(result, options) {
  if (result.status === 'fulfilled') {
    new CatalogView(result.value, options).mount();
  } else {
    showBanner(`Список облигаций не загружен: ${result.reason.message}`);
    $('#bondSelect').replaceChildren(new Option('Нет данных об облигациях', ''));
  }
}

async function main() {
  setupNav();
  const chartPromise = ensureChart();
  const [metricsResult, modelResult, bondsResult, predictionsResult] = await Promise.allSettled([
    loadMetrics(), loadModel(), loadBonds(), loadTestPredictions(),
  ]);
  const chartsReady = Boolean(await chartPromise);
  if (!chartsReady) {
    showBanner('Интерактивные графики недоступны: не загружен Chart.js (нет интернета и нет файла public/vendor/chart.umd.min.js). Прогноз, таблицы и PNG-графики работают.');
    for (const canvas of $$('canvas')) canvas.parentElement.classList.add('chart--off');
  }

  const metrics = showMetrics(metricsResult, chartsReady);
  showTestErrors(predictionsResult, chartsReady);
  const model = getModel(modelResult);
  showCatalog(bondsResult, { model, metrics, chartsReady });
}

main().catch((error) => showBanner(`Ошибка запуска интерфейса: ${error.message}`));
