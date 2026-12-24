// SPDX-License-Identifier: AGPL-3.0-or-later
// Edit records: names, for screen readers, the boxes that Django's admin leaves without one. A box in a table of rows
// takes its column's heading (and in a list, its row); a type-to-find box takes the label beside it.
const words = (el) => (el ? el.textContent.trim().replace(/\s+/g, " ").replace(/:$/, "") : "");
function nameBoxes() {
  document.querySelectorAll(".tabular .form-row td").forEach((cell) => {
    const heading = [...cell.closest("table").querySelectorAll("thead th")];
    const before = [...cell.parentElement.children].filter((c) => !c.classList.contains("original"));
    const first = heading.findIndex((th) => !th.classList.contains("original"));
    const name = words(heading[first + before.indexOf(cell)]);
    if (!name) return;
    cell.querySelectorAll("input:not([type=hidden]), select, textarea").forEach((box) => {
      if (!box.labels?.length && !box.hasAttribute("aria-label")) box.setAttribute("aria-label", name);
    });
  });
  // A list whose rows are changed in place: the column's heading, and which row it is.
  document.querySelectorAll("#result_list tbody td[class^=field-]").forEach((cell) => {
    const column = cell.className.split(" ")[0].replace("field-", "column-");
    const name = words(document.querySelector(`#result_list thead th.${column} .text`));
    const row = words(cell.parentElement.querySelector("th"));
    cell.querySelectorAll("input:not([type=hidden]), select").forEach((box) => {
      if (name && !box.labels?.length && !box.hasAttribute("aria-label")) box.setAttribute("aria-label", `${name}, ${row}`);
    });
  });
  document.querySelectorAll(".select2-container").forEach((finder) => {
    const select = finder.previousElementSibling;
    if (!select?.matches?.("select")) return;
    const name = words(select.labels?.[0]) || select.getAttribute("aria-label") || "";
    if (!name) return;
    finder.querySelectorAll("[role=combobox], [role=textbox], .select2-search__field").forEach((el) => {
      const chosen = el.matches("[role=textbox]") ? words(el).replace(/^×/, "") : "";
      const label = chosen ? `${name}: ${chosen}` : name;
      if (el.getAttribute("aria-label") !== label) el.setAttribute("aria-label", label);
      if (el.matches(".select2-selection--single")) el.removeAttribute("aria-labelledby");
    });
  });
}
window.addEventListener("load", () => {
  nameBoxes();
  let waiting = 0;
  new MutationObserver(() => { cancelAnimationFrame(waiting); waiting = requestAnimationFrame(nameBoxes); })
    .observe(document.getElementById("content") || document.body, { childList: true, subtree: true });
});
