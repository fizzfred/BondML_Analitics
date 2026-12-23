export const FEATURE_LABELS = {
  years_to_maturity: 'Срок до погашения',
  coupon_percent: 'Купонная ставка',
  key_rate: 'Ключевая ставка',
  log_prev_month_value: 'Оборот прошлого месяца',
  rating: 'Кредитный рейтинг',
  sector: 'Отрасль',
};

const nf = (digits) => new Intl.NumberFormat('ru-RU', { minimumFractionDigits: digits, maximumFractionDigits: digits });

export function pct(value, digits = 2) {
  return Number.isFinite(value) ? `${nf(digits).format(value)}%` : '—';
}

export function pp(value, digits = 2) {
  if (!Number.isFinite(value)) return '—';
  const sign = value > 0 ? '+' : value < 0 ? '−' : '';
  return `${sign}${nf(digits).format(Math.abs(value))} п.п.`;
}

export function num(value, digits = 2) {
  return Number.isFinite(value) ? nf(digits).format(value) : '—';
}

export function monthName(ym) {
  if (!ym) return '—';
  const [y, m] = ym.split('-').map(Number);
  const names = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'];
  return names[m - 1] ? `${names[m - 1]} ${y}` : ym;
}

export function dateRu(iso) {
  if (!iso) return '—';
  const d = new Date(`${iso}T00:00:00`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('ru-RU');
}
