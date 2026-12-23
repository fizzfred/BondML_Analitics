import { prepareBonds, topDeviations } from '../application/bondAnalysis.js';
import { compareChart, scatterChart } from '../charts.js';
import { $, bind, showBanner } from './dom.js';
import { dateRu, monthName, num, pct } from './format.js';
import { showPrediction } from './prediction.js';

const SCATTER_LIMIT = 30;
const COMPARE_MAX = 6;
const PARITY_TOLERANCE = 1e-6;

function setFact(key, text, muted = false) {
  const el = $(`[data-f="${key}"]`);
  el.textContent = text;
  el.classList.toggle('muted', muted);
}

export class CatalogView {
  #model;
  #metrics;
  #bonds;
  #asOf;
  #selected = null;
  #compare = [];
  #chartsReady;

  constructor(payload, { model, metrics, chartsReady }) {
    const { list, parityMax } = prepareBonds(payload, model);
    this.#model = model;
    this.#metrics = metrics;
    this.#chartsReady = chartsReady;
    this.#asOf = payload.as_of_month;
    this.#bonds = list;

    bind('as_of_month', monthName(this.#asOf));
    $('#dataSource').textContent = `Список облигаций: ${payload._source}.`;
    if (parityMax > PARITY_TOLERANCE) {
      showBanner(`Внимание: прогноз JavaScript расходится с Python на ${parityMax.toExponential(2)} п.п. Проверьте, что model.json и bonds.json из одного запуска обучения.`);
    }
  }

  mount() {
    this.#setupBonds();
    this.#renderCompare();
    if (this.#chartsReady) this.#drawScatter();
  }

  #evaluate(event) {
    event.preventDefault();
    showPrediction(this.#selected, this.#model, this.#metrics?.metrics?.random_forest?.mae_pp, this.#chartsReady);
  }

  #fillSelect(filter = '') {
    const select = $('#bondSelect');
    const q = filter.trim().toLowerCase();
    const items = this.#bonds.filter((b) => !q || `${b.name} ${b.isin} ${b.secid}`.toLowerCase().includes(q));
    select.replaceChildren(...items.map((b) => {
      const o = document.createElement('option');
      o.value = b.secid;
      o.textContent = `${b.name} · ${b.isin}`;
      return o;
    }));
    if (!items.length) {
      select.append(Object.assign(document.createElement('option'), { textContent: 'Облигация не найдена', value: '' }));
    }
    $('#bondCount').textContent = q ? `Найдено: ${items.length} из ${this.#bonds.length}` : `${this.#bonds.length} выпусков, срез ${monthName(this.#asOf)}`;
    const keep = items.find((b) => b.secid === this.#selected?.secid);
    select.value = keep ? keep.secid : (items[0]?.secid || '');
    this.#selectBond(select.value, { silent: Boolean(keep) });
  }

  #selectBond(secid, { silent = false } = {}) {
    const bond = this.#bonds.find((b) => b.secid === secid) || null;
    this.#selected = bond;
    $('#evalBtn').disabled = !bond;
    if (!bond) {
      for (const k of ['name', 'isin', 'maturity', 'ytm_years', 'coupon', 'key_rate', 'turnover', 'market', 'rating', 'sector', 'asof']) setFact(k, '—');
      return;
    }
    const f = bond.features;
    setFact('name', bond.name || bond.secid);
    setFact('isin', bond.isin || bond.secid);
    setFact('maturity', dateRu(bond.maturity_date));
    setFact('ytm_years', Number.isFinite(f.years_to_maturity) ? `${num(f.years_to_maturity, 2)} г.` : 'нет данных', !Number.isFinite(f.years_to_maturity));
    setFact('coupon', Number.isFinite(f.coupon_percent) ? pct(f.coupon_percent) : 'нет данных', !Number.isFinite(f.coupon_percent));
    setFact('key_rate', Number.isFinite(f.key_rate) ? pct(f.key_rate) : 'нет данных', !Number.isFinite(f.key_rate));
    setFact('turnover', Number.isFinite(f.log_prev_month_value)
      ? `${num(Math.expm1(f.log_prev_month_value) / 1e6, 1)} млн ₽` : 'нет данных (будет взята медиана)', !Number.isFinite(f.log_prev_month_value));
    setFact('rating', f.rating || 'нет данных', !f.rating);
    setFact('sector', f.sector || 'нет данных', !f.sector);
    setFact('market', Number.isFinite(bond.market) ? pct(bond.market) : 'нет данных', !Number.isFinite(bond.market));
    setFact('asof', dateRu(bond.as_of));
    if (!silent) {
      $('#resultBody').hidden = true;
      $('#resultEmpty').hidden = false;
    }
    if (this.#chartsReady) this.#drawScatter();
  }

  #drawScatter() {
    const showAll = $('#scatterAll').checked;
    const valid = this.#bonds.filter((b) => Number.isFinite(b.market) && Number.isFinite(b.jsModel))
      .map((b) => ({ secid: b.secid, name: b.name, market: b.market, model: b.jsModel }));
    scatterChart($('#scatterChart'), valid, { selected: this.#selected?.secid, limit: showAll ? null : SCATTER_LIMIT });
    const hidden = valid.filter((b) => b.market > SCATTER_LIMIT);
    $('#scatterNote').textContent = !showAll && hidden.length
      ? `Не показаны выпуски с YTM выше ${SCATTER_LIMIT}%: ${hidden.map((b) => `${b.name} (${num(b.market, 1)}%)`).join(', ')}.`
      : `Показано выпусков: ${valid.length}.`;
  }

  #renderCompare() {
    const chips = $('#compareChips');
    chips.replaceChildren(...this.#compare.map((secid) => {
      const b = this.#bonds.find((x) => x.secid === secid);
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'chip';
      chip.dataset.secid = secid;
      chip.innerHTML = '<span></span><i aria-hidden="true">×</i>';
      chip.firstChild.textContent = b ? b.name : secid;
      chip.setAttribute('aria-label', `Убрать ${b ? b.name : secid} из сравнения`);
      return chip;
    }));
    if (!this.#compare.length) {
      chips.append(Object.assign(document.createElement('span'), { className: 'muted small', textContent: 'Нет выбранных выпусков.' }));
    }
    const add = $('#compareAdd');
    add.disabled = this.#compare.length >= COMPARE_MAX;
    add.options[0].textContent = add.disabled ? `Максимум ${COMPARE_MAX} выпусков` : '+ Добавить выпуск…';
    if (this.#chartsReady) {
      const data = this.#compare.map((s) => this.#bonds.find((b) => b.secid === s)).filter(Boolean)
        .map((b) => ({ name: b.name, market: b.market, model: b.jsModel }));
      compareChart($('#compareChart'), data);
    }
  }

  #setupBonds() {
    const select = $('#bondSelect');
    const search = $('#bondSearch');
    select.disabled = false;
    search.disabled = false;
    select.addEventListener('change', () => this.#selectBond(select.value));
    search.addEventListener('input', () => this.#fillSelect(search.value));
    $('#evalForm').addEventListener('submit', (event) => this.#evaluate(event));
    $('#scatterAll').addEventListener('change', () => this.#drawScatter());

    const add = $('#compareAdd');
    for (const b of this.#bonds) add.append(new Option(`${b.name} · ${b.isin}`, b.secid));
    add.addEventListener('change', () => {
      if (add.value && !this.#compare.includes(add.value) && this.#compare.length < COMPARE_MAX) {
        this.#compare.push(add.value);
        this.#renderCompare();
      }
      add.value = '';
    });
    $('#compareChips').addEventListener('click', (e) => {
      const chip = e.target.closest('.chip');
      if (!chip) return;
      this.#compare = this.#compare.filter((s) => s !== chip.dataset.secid);
      this.#renderCompare();
    });
    $('#compareTop').addEventListener('click', () => { this.#compare = topDeviations(this.#bonds, COMPARE_MAX); this.#renderCompare(); });
    $('#compareClear').addEventListener('click', () => { this.#compare = []; this.#renderCompare(); });

    this.#compare = topDeviations(this.#bonds, COMPARE_MAX);
    this.#fillSelect('');
  }
}
