// Формула калькулятора — чистые функции без DOM.
// Та же формула продублирована в utils/calculator.py; тест tests/test_calculator.py
// запускает этот файл через Node и сверяет результаты, чтобы они не разъехались.

function roundPrice(value, step) {
  // Math.floor(x + 0.5) вместо Math.round — так же считает Python-версия
  return Math.floor(value / step + 0.5) * step;
}

function roundWeeks(value) {
  return Math.max(1, Math.floor(value + 0.5));
}

function estimate(pricing, typeKey, optionKeys, urgencyKey) {
  const type = pricing.types[typeKey];
  const urgency = pricing.urgency[urgencyKey];
  let [priceMin, priceMax] = type.price;
  let [weeksMin, weeksMax] = type.weeks;

  for (const key of optionKeys) {
    const option = pricing.options[key];
    priceMin += option.price[0];
    priceMax += option.price[1];
    weeksMin += option.weeks;
    weeksMax += option.weeks;
  }

  return {
    priceMin: roundPrice(priceMin * urgency.multiplier, pricing.round_to),
    priceMax: roundPrice(priceMax * urgency.multiplier, pricing.round_to),
    weeksMin: roundWeeks(weeksMin * urgency.weeks_factor),
    weeksMax: roundWeeks(weeksMax * urgency.weeks_factor),
  };
}

// «90 тыс.», «1,2 млн»
function formatMoney(value) {
  if (value >= 1000000) {
    return (value / 1000000).toFixed(1).replace(".0", "").replace(".", ",") + " млн";
  }
  return Math.round(value / 1000) + " тыс.";
}

function formatRange(min, max) {
  const a = formatMoney(min);
  const b = formatMoney(max);
  const sameUnit = a.split(" ")[1] === b.split(" ")[1];
  return sameUnit ? `${a.split(" ")[0]}–${b} ₽` : `${a} – ${b} ₽`;
}

function weeksWord(n) {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return "неделя";
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return "недели";
  return "недель";
}

function formatWeeks(min, max) {
  return min === max ? `${min} ${weeksWord(min)}` : `${min}–${max} ${weeksWord(max)}`;
}

// В браузере функции глобальные, в Node (для тестов) — экспортируются
if (typeof module !== "undefined") {
  module.exports = { estimate, formatRange, formatWeeks, roundPrice, roundWeeks };
}
