// Логика Mini App: рендер выбора, пересчёт цены, отправка расчёта в бот.
// Формула лежит в calc.js, цены — в pricing.json.

const tg = window.Telegram && window.Telegram.WebApp;
// Проверяем platform, а не initData: при запуске reply-кнопкой Telegram НЕ передаёт initData,
// хотя sendData там работает. В обычном браузере platform = "unknown".
const inTelegram = Boolean(tg && tg.platform && tg.platform !== "unknown");

const state = { type: null, options: new Set(), urgency: "normal" };
let activeTab = "calc"; // "calc" или "cases"
let pricing = null;

const $ = (id) => document.getElementById(id);

// Те же правила, что в utils/validators.py (бот всё равно проверит ещё раз)
const NAME_RE = /^[\p{L}]+(?:[ '\-][\p{L}]+)*$/u;
const CONTACT_RES = [
  /^@[A-Za-z][A-Za-z0-9_]{4,31}$/,
  /^(?:https?:\/\/)?t\.me\/[A-Za-z][A-Za-z0-9_]{4,31}\/?$/,
  /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/,
];

// Фирменные цвета (как в style.css): шапка, фон и кнопка Telegram в тон приложению
const BRAND = { bg: "#090d17", accent: "#a9baff", accentText: "#101935", disabled: "#2d3c5b" };

// kind: "select" — лёгкий щелчок, "impact" — заметнее, "success" / "error" — уведомление
function haptic(kind = "select") {
  if (!inTelegram || !tg.HapticFeedback) return;
  try {
    if (kind === "impact") tg.HapticFeedback.impactOccurred("light");
    else if (kind === "success" || kind === "error") tg.HapticFeedback.notificationOccurred(kind);
    else tg.HapticFeedback.selectionChanged();
  } catch (e) {
    /* старые версии Telegram — просто без вибрации */
  }
}

// ── Рендер ──────────────────────────────────────────────────────────────
function renderTypes() {
  const box = $("types");
  box.innerHTML = "";
  for (const [key, type] of Object.entries(pricing.types)) {
    const btn = document.createElement("button");
    btn.className = "type";
    btn.type = "button";
    btn.setAttribute("role", "radio");
    btn.setAttribute("aria-checked", String(state.type === key));
    btn.innerHTML = `
      <span class="type-emoji">${type.emoji}</span>
      <span class="type-label">${type.label}</span>
      <span class="type-price">${formatRange(type.price[0], type.price[1])}</span>`;
    btn.addEventListener("click", () => selectType(key));
    box.append(btn);
  }
}

function renderOptions() {
  const box = $("options");
  box.innerHTML = "";
  for (const key of pricing.types[state.type].options) {
    const option = pricing.options[key];
    const btn = document.createElement("button");
    btn.className = "option";
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(state.options.has(key)));
    btn.innerHTML = `${option.label}<small>+${formatMoney(option.price[0])}</small>`;
    btn.addEventListener("click", () => toggleOption(key));
    box.append(btn);
  }
}

function renderUrgency() {
  const box = $("urgency");
  box.innerHTML = "";
  for (const [key, item] of Object.entries(pricing.urgency)) {
    const btn = document.createElement("button");
    btn.className = "segment";
    btn.type = "button";
    btn.setAttribute("role", "radio");
    btn.setAttribute("aria-checked", String(state.urgency === key));
    btn.innerHTML = `${item.label}<small>${item.hint}</small>`;
    btn.addEventListener("click", () => {
      state.urgency = key;
      haptic();
      renderUrgency();
      renderResult();
    });
    box.append(btn);
  }
}

// «Живой» счётчик: цифры плавно докручиваются до новой цены
let shown = { min: 0, max: 0 };
let countFrame = 0;
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function animatePrice(toMin, toMax) {
  const price = $("price");
  cancelAnimationFrame(countFrame);
  const from = { ...shown };
  const finish = () => {
    shown = { min: toMin, max: toMax };
    price.textContent = formatRange(toMin, toMax);
  };
  if (reduceMotion || (from.min === toMin && from.max === toMax)) return finish();
  const start = performance.now();
  const duration = 450;
  const step = (now) => {
    const t = Math.min(1, (now - start) / duration);
    const k = 1 - Math.pow(1 - t, 3); // ease-out
    const round = (v) => Math.round(v / 1000) * 1000;
    price.textContent = formatRange(
      round(from.min + (toMin - from.min) * k),
      round(from.max + (toMax - from.max) * k)
    );
    if (t < 1) countFrame = requestAnimationFrame(step);
    else finish();
  };
  countFrame = requestAnimationFrame(step);
  // Перезапуск «подпрыгивания»: снять класс, форсировать reflow, добавить снова
  price.classList.remove("bump");
  void price.offsetWidth;
  price.classList.add("bump");
}

// Из чего сложилась цена: база + дополнения + срочность
function renderBreakdown() {
  const box = $("breakdown");
  box.innerHTML = "";
  const row = (label, value, cls) => {
    const li = document.createElement("li");
    if (cls) li.className = cls;
    const a = document.createElement("span");
    const b = document.createElement("span");
    a.textContent = label;
    b.textContent = value;
    li.append(a, b);
    box.append(li);
  };
  const type = pricing.types[state.type];
  row(`${type.emoji} ${type.label}`, formatRange(type.price[0], type.price[1]), "is-base");
  for (const key of state.options) {
    const option = pricing.options[key];
    row("+ " + option.label, "+" + formatRange(option.price[0], option.price[1]));
  }
  const urgency = pricing.urgency[state.urgency];
  if (urgency.multiplier !== 1) {
    const percent = Math.round((urgency.multiplier - 1) * 100);
    row("⚡ " + urgency.label, (percent > 0 ? "+" : "") + percent + "%", "is-urgent");
  }
}

function renderResult() {
  const e = estimate(pricing, state.type, [...state.options], state.urgency);
  animatePrice(e.priceMin, e.priceMax);
  $("weeks").textContent = "⏱ " + formatWeeks(e.weeksMin, e.weeksMax);
  renderBreakdown();
}

// ── Действия ────────────────────────────────────────────────────────────
function selectType(key) {
  const firstChoice = state.type === null;
  state.type = key;
  // Дополнения, которых нет у нового типа, сбрасываем
  const allowed = new Set(pricing.types[key].options);
  state.options = new Set([...state.options].filter((o) => allowed.has(o)));
  haptic("impact");
  renderTypes();
  renderOptions();
  renderUrgency();
  renderResult();
  for (const id of ["options-block", "urgency-block", "result", "contact-block"]) {
    const block = $(id);
    if (firstChoice) block.classList.add("reveal");
    block.hidden = false;
  }
  updateSendButton();
  // При первом выборе мягко подводим к следующему шагу
  if (firstChoice && !reduceMotion) {
    setTimeout(() => $("options-block").scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  }
}

function toggleOption(key) {
  if (state.options.has(key)) state.options.delete(key);
  else state.options.add(key);
  haptic();
  renderOptions();
  renderResult();
}

function validate() {
  const name = $("name").value.trim().replace(/\s+/g, " ");
  const contact = $("contact").value.trim();
  if (!state.type) return "Выберите тип проекта";
  if (name.length < 2 || name.length > 50 || !NAME_RE.test(name)) return "Проверьте имя: только буквы";
  const phone = contact.replace(/[\s\-()]/g, "");
  const okContact = CONTACT_RES.some((re) => re.test(contact)) || /^\+?\d{10,15}$/.test(phone);
  if (!okContact) return "Нужен телефон, email или @username";
  return "";
}

function updateSendButton() {
  const valid = validate() === "";
  if (inTelegram && activeTab !== "calc") {
    tg.MainButton.hide(); // на вкладке кейсов отправлять нечего
    return;
  }
  if (inTelegram) {
    // Нативная кнопка Telegram внизу экрана
    tg.MainButton.setText("Отправить расчёт");
    if (state.type) tg.MainButton.show();
    valid ? tg.MainButton.enable() : tg.MainButton.disable();
    tg.MainButton.setParams({
      color: valid ? BRAND.accent : BRAND.disabled,
      text_color: valid ? BRAND.accentText : "#8a9ab8",
    });
  } else {
    $("send").hidden = !state.type;
    $("send").disabled = !valid;
  }
}

function submit() {
  const error = validate();
  $("error").textContent = error;
  if (error) {
    haptic("error");
    return;
  }
  haptic("success");

  const payload = {
    v: 1,
    type: state.type,
    options: [...state.options],
    urgency: state.urgency,
    name: $("name").value.trim().replace(/\s+/g, " "),
    contact: $("contact").value.trim(),
    comment: $("comment").value.trim(),
  };

  if (inTelegram) {
    // Отправляет строку боту (лимит 4096 байт) и закрывает Mini App.
    // Работает, только если приложение открыто кнопкой нижней клавиатуры.
    tg.sendData(JSON.stringify(payload));
  } else {
    $("demo").hidden = false;
    $("demo").textContent =
      "Демо-режим (открыто не в Telegram). Боту ушло бы:\n" + JSON.stringify(payload, null, 2);
  }
}

// ── Вкладки ─────────────────────────────────────────────────────────────
function showTab(name) {
  activeTab = name;
  for (const tab of ["calc", "cases"]) {
    $("view-" + tab).hidden = tab !== name;
    $("tab-" + tab).setAttribute("aria-selected", String(tab === name));
  }
  haptic();
  window.scrollTo(0, 0);
  updateSendButton();
}

// Кнопка «Хочу так же» в кейсе: открываем расчёт с уже выбранным типом
function startFromCase(typeKey) {
  showTab("calc");
  if (pricing && pricing.types[typeKey]) selectType(typeKey);
}

// ── Старт ───────────────────────────────────────────────────────────────
async function init() {
  if (inTelegram) {
    tg.ready();   // сообщаем Telegram, что страница загрузилась
    tg.expand();  // раскрываем на всю высоту
    // Шапка и фон Telegram в цвет приложения (методы есть не во всех версиях клиента)
    try {
      if (tg.setHeaderColor) tg.setHeaderColor(BRAND.bg);
      if (tg.setBackgroundColor) tg.setBackgroundColor(BRAND.bg);
      if (tg.setBottomBarColor) tg.setBottomBarColor(BRAND.bg);
    } catch (e) {
      /* старый клиент — остаются цвета темы */
    }
    tg.MainButton.onClick(submit);
    // Подставляем имя и @username из профиля Telegram
    const user = tg.initDataUnsafe && tg.initDataUnsafe.user;
    if (user) {
      $("name").value = user.first_name || "";
      if (user.username) $("contact").value = "@" + user.username;
    }
  }
  $("send").addEventListener("click", submit);
  $("tab-calc").addEventListener("click", () => showTab("calc"));
  $("tab-cases").addEventListener("click", () => showTab("cases"));
  for (const id of ["name", "contact"]) {
    $(id).addEventListener("input", () => {
      $("error").textContent = "";
      updateSendButton();
    });
  }

  try {
    const response = await fetch("pricing.json", { cache: "no-cache" });
    pricing = await response.json();
  } catch (e) {
    document.querySelector(".lead").textContent = "Не удалось загрузить цены. Обновите страницу.";
    return;
  }
  renderTypes();
}

init();
