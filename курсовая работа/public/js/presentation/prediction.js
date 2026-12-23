import { evaluateBond } from '../application/bondAnalysis.js';
import { predictionChart } from '../charts.js';
import { $ } from './dom.js';
import { FEATURE_LABELS, num, pp } from './format.js';

function interpret(gap, mae) {
  if (!Number.isFinite(gap)) {
    return { cls: 'neutral', title: 'Сравнение невозможно', text: 'Для облигации нет рыночной доходности, показана только модельная оценка.' };
  }
  const abs = Math.abs(gap);
  if (abs < 0.25) {
    return { cls: 'neutral', title: 'Рынок и модель практически совпадают', text: 'Рыночная доходность соответствует типичной для облигаций с такими признаками.' };
  }
  const withinError = Number.isFinite(mae) && abs <= mae;
  const tail = withinError
    ? ` Отклонение не превышает средней ошибки модели (MAE ${num(mae, 2)} п.п.), поэтому статистически оно не выделяется.`
    : ` Отклонение больше средней ошибки модели (MAE ${num(mae, 2)} п.п.) — стоит разобраться в причинах: кредитный риск эмитента, ликвидность, условия выпуска или ошибка модели.`;
  if (gap > 0) {
    return {
      cls: withinError ? 'soft-up' : 'up',
      title: 'Рыночная доходность выше модельной',
      text: `Рынок требует от выпуска большую доходность, чем от похожих облигаций. Это может быть признаком возможной недооценённости — или того, что рынок видит дополнительный риск, которого нет в признаках модели.${tail}`,
    };
  }
  return {
    cls: withinError ? 'soft-down' : 'down',
    title: 'Рыночная доходность ниже модельной',
    text: `Рынок готов получать меньшую доходность, чем от похожих облигаций. Это может говорить о возможной переоценённости — или о надёжности эмитента и спросе на выпуск, которые модель не учитывает.${tail}`,
  };
}

function renderEvaluation({ market, model, gap, mae, missing, trees, diff }, verdict, tech) {
  $('[data-r="model"]').textContent = num(model, 2);
  $('[data-r="market"]').textContent = Number.isFinite(market) ? num(market, 2) : '—';
  $('[data-r="gap"]').textContent = pp(gap);
  const box = $('[data-r="gapBox"]');
  box.className = `kpi ${Number.isFinite(gap) ? (gap > 0 ? 'kpi--up' : gap < 0 ? 'kpi--down' : '') : ''}`;
  $('[data-r="gapNote"]').textContent = Number.isFinite(gap)
    ? (gap > 0 ? 'рынок выше модели' : gap < 0 ? 'рынок ниже модели' : 'совпадают') : 'нет рыночной YTM';

  const v = interpret(gap, mae);
  verdict.className = `verdict verdict--${v.cls}`;
  verdict.replaceChildren(
    Object.assign(document.createElement('b'), { textContent: v.title }),
    Object.assign(document.createElement('p'), { textContent: v.text }),
  );
  if (missing.length) {
    verdict.append(Object.assign(document.createElement('p'), {
      className: 'warn',
      textContent: `Нет признаков: ${missing.map((m) => FEATURE_LABELS[m] || m).join(', ')}. Они заменены медианой обучающей выборки, как при обучении.`,
    }));
  }

  tech.textContent = `Прогноз — среднее ${trees.length} деревьев (разброс от ${num(Math.min(...trees), 2)} до ${num(Math.max(...trees), 2)}%).`
    + (Number.isFinite(diff) ? ` Совпадение с Python (scikit-learn): расхождение ${diff.toExponential(1)} п.п.` : '');
}

export function showPrediction(bond, forest, mae, chartsReady) {
  const result = $('#resultBody');
  const verdict = $('[data-r="verdict"]');
  const tech = $('[data-r="tech"]');
  try {
    const evaluation = evaluateBond(bond, forest, mae);
    const { market, model } = evaluation;
    renderEvaluation(evaluation, verdict, tech);

    $('#resultEmpty').hidden = true;
    result.hidden = false;
    if (chartsReady) {
      predictionChart($('#predChart'), { market, model, mae });
    } else {
      $('#predChart').parentElement.classList.add('chart--off');
    }
  } catch (error) {
    $('#resultEmpty').hidden = true;
    result.hidden = false;
    for (const k of ['model', 'market', 'gap']) $(`[data-r="${k}"]`).textContent = '—';
    $('[data-r="gapNote"]').textContent = '\u00a0';
    verdict.className = 'verdict verdict--error';
    verdict.replaceChildren(
      Object.assign(document.createElement('b'), { textContent: 'Прогноз не рассчитан' }),
      Object.assign(document.createElement('p'), { textContent: error.message }),
    );
    tech.textContent = '';
  }
}
