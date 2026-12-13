// Hours table and day view: clicking a day (or a name) opens a small menu to set that day (shift or leave). The form posts and the page reloads.
(function () {
  "use strict";
  var menu = document.getElementById("day-menu");
  if (!menu) return;
  // Back after a change (#v<id>): a person in a closed list (day view, "free that day") is shown again.
  var back = location.hash && document.getElementById(location.hash.slice(1));
  if (back) {
    var box = back.closest("details");
    if (box && !box.open) { box.open = true; back.scrollIntoView({ block: "center" }); }
  }
  var form = menu.querySelector("form"), title = menu.querySelector(".day-menu-title"), opener = null;
  var KINDS = [["c-go", "GO"], ["c-b", "B"], ["c-po", "PO"], ["c-day", "D"], ["c-night", "N"]];

  function current(el) {
    if (el.hasAttribute("data-day-now")) return el.getAttribute("data-day-now");
    var cls = (el.closest("td") || el).className;
    for (var i = 0; i < KINDS.length; i++) if ((" " + cls + " ").indexOf(" " + KINDS[i][0] + " ") >= 0) return KINDS[i][1];
    return "OFF";
  }
  function close() {
    if (menu.hidden) return;
    menu.hidden = true;
    if (opener) opener.focus();
  }
  function open(btn) {
    opener = btn;
    form.elements.vraboten.value = btn.getAttribute("data-day-v");
    form.elements.datum.value = btn.getAttribute("data-day-d");
    title.textContent = btn.getAttribute("data-day-label");
    var now = current(btn);
    menu.querySelectorAll("[data-opt]").forEach(function (o) {
      o.setAttribute("aria-current", String(o.getAttribute("data-opt") === now));
    });
    menu.hidden = false;
    var r = btn.getBoundingClientRect(), w = menu.offsetWidth, h = menu.offsetHeight;
    var left = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), window.innerWidth - w - 8);
    var top = r.bottom + 6 + h > window.innerHeight ? r.top - h - 6 : r.bottom + 6;
    menu.style.left = left + window.scrollX + "px";
    menu.style.top = Math.max(8, top) + window.scrollY + "px";
    var first = menu.querySelector('[aria-current="true"]') || menu.querySelector("[data-opt]");
    first.focus();
  }
  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-day-v]");
    if (btn) { e.preventDefault(); open(btn); return; }
    if (!menu.hidden && !menu.contains(e.target)) close();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
  window.addEventListener("resize", close);
})();
