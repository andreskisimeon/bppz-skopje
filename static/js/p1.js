// Tabs for the P-1 / P-2 sheet form. Without JavaScript all tabs are shown one under another.
(function () {
  var tabs = document.querySelectorAll("[data-tab]");
  var panels = document.querySelectorAll("[data-panel]");
  var current = document.querySelector("[data-current-tab]");
  if (!tabs.length) return;
  document.documentElement.classList.add("js");

  function show(key) {
    var found = false;
    panels.forEach(function (p) { if (p.dataset.panel === key) found = true; });
    if (!found) key = tabs[0].dataset.tab;
    tabs.forEach(function (t) {
      var on = t.dataset.tab === key;
      t.classList.toggle("tab-active", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
    });
    panels.forEach(function (p) { p.hidden = p.dataset.panel !== key; });
    if (current) current.value = key;
  }

  document.querySelectorAll("[data-goto-tab]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      show(a.dataset.gotoTab);
      history.replaceState(null, "", "#" + a.dataset.gotoTab);
      if (a.hasAttribute("data-scroll")) {
        var top = document.querySelector(".form-layout");
        if (top) top.scrollIntoView({ block: "start" });
      }
    });
  });

  tabs.forEach(function (t) {
    t.addEventListener("click", function (e) {
      e.preventDefault();
      show(t.dataset.tab);
      history.replaceState(null, "", "#" + t.dataset.tab);
    });
  });

  // Open the first tab with an error, else the one in the URL.
  var firstError = document.querySelector("[data-panel] .has-error");
  var errorPanel = firstError && firstError.closest("[data-panel]");
  show(errorPanel ? errorPanel.dataset.panel : (location.hash || "#t1").slice(1));

  // Put the documents block (its own form) inside the last tab.
  var docs = document.getElementById("dokumenti-blok");
  var slot = document.getElementById("dokumenti-lista");
  if (docs && slot) { slot.appendChild(docs); docs.classList.remove("card", "mt-6"); }

  document.querySelectorAll("form[data-confirm]").forEach(function (f) {
    f.addEventListener("submit", function (e) { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
  });

  // Live "вкупно" row for the fixed-row tables.
  document.querySelectorAll("table[data-totals]").forEach(function (table) {
    function recalc() {
      table.querySelectorAll("[data-total]").forEach(function (cell) {
        var col = cell.dataset.total, sum = 0;
        table.querySelectorAll('tbody td[data-col="' + col + '"] input').forEach(function (i) {
          var v = parseFloat((i.value || "").replace(",", "."));
          if (!isNaN(v)) sum += v;
        });
        cell.textContent = (Math.round(sum * 100) / 100).toLocaleString("mk-MK");
      });
    }
    table.addEventListener("input", recalc);
  });

  // Warn before leaving with unsaved changes.
  var form = document.getElementById("sheet-form");
  if (form) {
    var dirty = false;
    form.addEventListener("input", function () { dirty = true; });
    form.addEventListener("submit", function () { dirty = false; });
    window.addEventListener("beforeunload", function (e) { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
  }
})();
