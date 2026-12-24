// SPDX-License-Identifier: AGPL-3.0-or-later
// Photo gallery: clicking a thumbnail shows it as the main photo.
// Without JavaScript the thumbnails simply open the full-size photo.
// Words shown by this script, translated on the server (base.html puts them in #phaema-text).
const PHAEMA_TEXT = (() => { try { return JSON.parse(document.getElementById("phaema-text").textContent); } catch (e) { return {}; } })();
const t = (text, values = {}) => (PHAEMA_TEXT[text] || text).replace(/%\((\w+)\)s/g, (_, k) => values[k] ?? "");
for (const gallery of document.querySelectorAll("[data-phaema-gallery]")) {
  const main = gallery.querySelector("[data-gallery-main]");
  const caption = gallery.querySelector("[data-gallery-caption]");
  const link = gallery.querySelector("[data-gallery-link]");
  const thumbs = gallery.querySelectorAll("[data-gallery-thumb]");
  thumbs.forEach((thumb, index) => {
    thumb.addEventListener("click", (event) => {
      event.preventDefault();
      main.src = thumb.href;
      main.alt = thumb.dataset.alt;
      link.href = thumb.href;
      caption.textContent = t("Photo %(n)s of %(total)s", { n: index + 1, total: thumbs.length }) + (thumb.dataset.caption ? `: ${thumb.dataset.caption}` : "");
      thumbs.forEach((t) => t.removeAttribute("aria-current"));
      thumb.setAttribute("aria-current", "true");
    });
  });
}

// After changing a display setting, keep the settings open to try another.
if (location.hash === "#display-settings") {
  const display = document.getElementById("display-settings");
  if (display) { display.open = true; history.replaceState(null, "", location.pathname + location.search); }
}

// Header menus: one open at a time; close on Escape or a click elsewhere.
const menus = document.querySelectorAll(".phaema-menu");
menus.forEach((menu) => menu.addEventListener("toggle", () => {
  if (menu.open) menus.forEach((other) => { if (other !== menu) other.open = false; });
}));
document.addEventListener("click", (event) => {
  menus.forEach((menu) => { if (menu.open && !menu.contains(event.target)) menu.open = false; });
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  menus.forEach((menu) => { if (menu.open) { menu.open = false; menu.querySelector("summary").focus(); } });
});

// On a small screen the staff menu opens from a button.
const menuButton = document.querySelector(".phaema-header__toggle");
if (menuButton) {
  menuButton.hidden = false;
  menuButton.addEventListener("click", () => {
    menuButton.setAttribute("aria-expanded", String(menuButton.getAttribute("aria-expanded") !== "true"));
  });
}

// Long lists of records: type part of a name or reference instead of scrolling. Uses the GOV.UK "accessible
// autocomplete". The list itself stays in the page, hidden, and is what the form sends; without JavaScript it is used
// as it is.
const LONG_LIST = 15;
const longLists = [...document.querySelectorAll("select[data-find]")].filter((s) => s.options.length > LONG_LIST);
if (longLists.length) {
  const style = document.createElement("link");
  style.rel = "stylesheet";
  style.href = document.body.dataset.finderCss;
  document.head.append(style);
  const script = document.createElement("script");
  script.src = document.body.dataset.finderJs;
  script.addEventListener("load", () => longLists.forEach(makeFinder));
  document.head.append(script);
}
function makeFinder(select) {
  const id = select.id;
  const text = (option) => option.textContent.trim().replace(/\s+/g, " ");
  const options = [...select.options].filter((option) => option.value);
  const names = options.map(text);
  const plain = names.map((name) => name.toLowerCase());
  const choose = (typed) => {
    const at = names.indexOf(typed.trim());
    select.value = at < 0 ? "" : options[at].value;
    return at >= 0 || typed.trim() === "";
  };
  // The autocomplete puts what it is given on the page as HTML, so names are escaped first.
  const plainText = (name) => {
    const holder = document.createElement("span");
    holder.textContent = name || "";
    return holder.innerHTML;
  };
  window.accessibleAutocomplete.enhanceSelectElement({
    templates: { inputValue: (name) => name || "", suggestion: plainText },
    selectElement: select,
    defaultValue: select.value ? text(select.selectedOptions[0]) : "",
    autoselect: true, // Enter takes the first match
    confirmOnBlur: false,
    minLength: 1,
    placeholder: t("Type to search"),
    source: (typed, show) => {
      const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
      show(names.filter((_, i) => words.every((word) => plain[i].includes(word))).slice(0, 50));
    },
    onConfirm: (name) => { if (name !== undefined) { choose(name); clearProblem(); } },
    tNoResults: () => t("Nothing matches"),
    tStatusQueryTooShort: (n) => t("Type %(n)s or more characters", { n }),
    tStatusNoResults: () => t("Nothing matches"),
    tStatusSelectedOption: (option, n, i) => t("%(option)s, %(i)s of %(n)s", { option, n, i: i + 1 }),
    tStatusResults: (n, option) => t("%(n)s found.", { n }) + (option ? ` ${option}` : ""),
    tAssistiveHint: () => t("As you type, matches appear below. Use the up and down arrows to look through them and Enter to choose one."),
  });
  const input = document.getElementById(id);
  const box = input.closest(".autocomplete__wrapper").parentElement;
  box.classList.add("phaema-finder");
  // Words that match nothing in the list must not be lost quietly when the form is sent.
  let problem = null;
  function clearProblem() {
    if (problem) { problem.remove(); problem = null; input.removeAttribute("aria-invalid"); }
  }
  input.addEventListener("input", () => { choose(input.value); clearProblem(); });
  select.form.addEventListener("submit", (event) => {
    if (choose(input.value)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!problem) {
      problem = document.createElement("p");
      problem.className = "govuk-error-message";
      problem.setAttribute("role", "alert");
      problem.textContent = t("Choose one from the list, or clear the box.");
      box.before(problem);
      input.setAttribute("aria-invalid", "true");
    }
    input.focus();
  });
}

// Collapsible panels. Each <section class="phaema-panel" data-panel="key"> gets a show/hide button in its
// heading. Closed panels are remembered in this browser. Without JavaScript every panel stays open.
const PANEL_STORE = "phaema_closed_panels";
function closedPanels() {
  try { return new Set(JSON.parse(localStorage.getItem(PANEL_STORE) || "[]")); } catch (e) { return new Set(); }
}
function rememberPanels(set) {
  try { localStorage.setItem(PANEL_STORE, JSON.stringify([...set])); } catch (e) { /* private browsing */ }
}
const panels = [...document.querySelectorAll(".phaema-panel[data-panel]")];
function setPanel(panel, open, store) {
  const button = panel.querySelector(".phaema-panel__toggle");
  const body = panel.querySelector(".phaema-panel__body");
  button.setAttribute("aria-expanded", String(open));
  button.querySelector(".phaema-panel__state").textContent = open ? t("Hide") : t("Show");
  body.hidden = !open;
  panel.classList.toggle("phaema-panel--closed", !open);
  if (store) {
    const closed = closedPanels();
    if (open) closed.delete(panel.dataset.panel); else closed.add(panel.dataset.panel);
    rememberPanels(closed);
  }
}
const closedAtStart = closedPanels();
panels.forEach((panel, i) => {
  const title = panel.querySelector(".phaema-panel__title");
  const body = panel.querySelector(".phaema-panel__body");
  if (!title || !body) return;
  body.id = body.id || `panel-body-${i}`;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "phaema-panel__toggle";
  button.setAttribute("aria-controls", body.id);
  const label = document.createElement("span");
  label.className = "phaema-panel__label";
  while (title.firstChild) label.appendChild(title.firstChild);
  const state = document.createElement("span");
  state.className = "phaema-panel__state";
  state.setAttribute("aria-hidden", "true");
  button.append(label, state);
  title.appendChild(button);
  setPanel(panel, !closedAtStart.has(panel.dataset.panel), false);
  button.addEventListener("click", () => setPanel(panel, button.getAttribute("aria-expanded") !== "true", true));
});
const panelsControl = document.querySelector("[data-panels-control]");
if (panelsControl && panels.length > 1) {
  const all = document.createElement("button");
  all.type = "button";
  all.className = "phaema-link-button govuk-body-s govuk-!-margin-0";
  const allOpen = () => panels.every((p) => !p.classList.contains("phaema-panel--closed"));
  const refresh = () => {
    all.textContent = allOpen() ? t("Hide all") : t("Show all");
  };
  all.addEventListener("click", () => {
    const open = !allOpen();
    panels.forEach((p) => setPanel(p, open, true));
    refresh();
  });
  panels.forEach((p) => p.querySelector(".phaema-panel__toggle")?.addEventListener("click", refresh));
  refresh();
  panelsControl.appendChild(all);
}

// Wide tables scroll sideways inside their own box on small screens, instead of the whole page.
// A table that is wider than the screen becomes a labelled, focusable region so keyboard users can scroll it.
// Without JavaScript the page itself scrolls, as before.
function tableName(table) {
  const caption = table.querySelector("caption");
  if (caption && caption.textContent.trim()) return caption.textContent.trim();
  let el = table.closest(".phaema-table-scroll") || table;
  while (el && el !== document.body) {
    let prev = el.previousElementSibling;
    while (prev) {
      if (/^H[1-4]$/.test(prev.tagName)) return prev.textContent.trim();
      const inner = prev.querySelectorAll ? prev.querySelectorAll("h1, h2, h3, h4") : [];
      if (inner.length) return inner[inner.length - 1].textContent.trim();
      prev = prev.previousElementSibling;
    }
    el = el.parentElement;
  }
  return "Table";
}
const scrollBoxes = [];
document.querySelectorAll("main table.govuk-table").forEach((table) => {
  let box = table.parentElement;
  if (!box.classList.contains("phaema-table-scroll")) {
    box = document.createElement("div");
    box.className = "phaema-table-scroll";
    table.parentNode.insertBefore(box, table);
    box.appendChild(table);
  }
  scrollBoxes.push(box);
});
function markScrollable() {
  scrollBoxes.forEach((box) => {
    if (box.scrollWidth > box.clientWidth + 1) {
      box.setAttribute("tabindex", "0");
      box.setAttribute("role", "region");
      if (!box.hasAttribute("aria-label")) box.setAttribute("aria-label", tableName(box.querySelector("table")));
    } else if (!box.dataset.keep) {
      box.removeAttribute("tabindex");
      box.removeAttribute("role");
    }
  });
}
scrollBoxes.forEach((box) => { if (box.hasAttribute("tabindex")) box.dataset.keep = "1"; });
markScrollable();
window.addEventListener("resize", markScrollable);
