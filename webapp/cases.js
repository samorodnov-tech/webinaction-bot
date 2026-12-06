// Вкладка «Кейсы»: карточки из cases.json.
// cases.json не правим руками — его делает scripts/export_cases.py из content.py бота.
// Функции $, haptic, startFromCase, inTelegram, tg объявлены в app.js.

// Маленький помощник: создать элемент с классом и текстом.
// textContent (а не innerHTML) — текст вставляется как есть, без риска сломать разметку.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function section(label, text) {
  const box = el("div", "case-section");
  box.append(el("p", "case-label", label), el("p", "case-text", text));
  return box;
}

function openViewer(src, alt) {
  $("viewer-img").src = src;
  $("viewer-img").alt = alt;
  $("viewer").hidden = false;
  haptic();
}

function openProject(url) {
  // В Telegram ссылку открываем через SDK, иначе Mini App может закрыться
  if (inTelegram) tg.openLink(url);
  else window.open(url, "_blank", "noopener");
}

function renderCase(item, index, total) {
  const card = el("article", "case");

  if (item.cover) {
    const cover = el("button", "case-cover");
    cover.type = "button";
    cover.setAttribute("aria-label", "Открыть скриншот: " + item.title);
    const img = el("img");
    img.src = item.cover;
    img.alt = item.title;
    img.loading = "lazy"; // картинка грузится, только когда доходит очередь
    const counter = String(index + 1).padStart(2, "0") + " / " + String(total).padStart(2, "0");
    cover.append(img, el("span", "chip", item.category), el("span", "case-counter", counter));
    cover.addEventListener("click", () => openViewer(item.cover, item.title));
    card.append(cover);
  }

  const body = el("div", "case-body");
  body.append(el("h3", "case-title", item.title));
  if (item.tagline) body.append(el("p", "case-tagline", item.tagline));
  if (item.task) body.append(section("Задача", item.task));
  body.append(section("Решение", item.description));

  if (item.features.length) {
    const list = el("ul", "case-features");
    for (const feature of item.features) list.append(el("li", "", feature));
    body.append(list);
  }

  if (item.result) body.append(el("p", "case-result", "📈 " + item.result));
  if (item.stack) {
    const stack = el("div", "case-stack");
    for (const tech of item.stack.split(",")) stack.append(el("span", "", tech.trim()));
    body.append(stack);
  }

  if (item.gallery.length) {
    const gallery = el("div", "case-gallery");
    gallery.append(el("p", "case-label", item.gallery_label || "Ещё скриншоты"));
    const row = el("div", "case-thumbs");
    for (const src of item.gallery) {
      const thumb = el("button", "case-thumb");
      thumb.type = "button";
      const img = el("img");
      img.src = src;
      img.alt = item.title;
      img.loading = "lazy";
      thumb.append(img);
      thumb.addEventListener("click", () => openViewer(src, item.title));
      row.append(thumb);
    }
    gallery.append(row);
    body.append(gallery);
  }

  const actions = el("div", "case-actions");
  if (item.calc_type) {
    const cta = el("button", "case-cta", "Хочу так же →");
    cta.type = "button";
    cta.addEventListener("click", () => startFromCase(item.calc_type));
    actions.append(cta);
  }
  if (item.url) {
    const link = el("button", "case-link", "Открыть проект ↗");
    link.type = "button";
    link.addEventListener("click", () => openProject(item.url));
    actions.append(link);
  }
  if (actions.children.length) body.append(actions);

  card.append(body);
  return card;
}

async function initCases() {
  const box = $("cases");
  try {
    const response = await fetch("cases.json", { cache: "no-cache" });
    const cases = await response.json();
    cases.forEach((item, i) => box.append(renderCase(item, i, cases.length)));
  } catch (e) {
    box.append(el("p", "hint", "Не удалось загрузить кейсы. Обновите страницу."));
  }

  // Закрыть просмотр: по крестику или тапу по фону
  $("viewer").addEventListener("click", (event) => {
    if (event.target.id !== "viewer-img") $("viewer").hidden = true;
  });
}

initCases();
