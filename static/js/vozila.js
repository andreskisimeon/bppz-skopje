// Fire form: the vehicles from the list as buttons under the text field. A click writes the name on its own line or
// takes it out again; the text field stays the one that is saved, so other names can still be typed.
(function () {
  "use strict";
  var box = document.querySelector("[data-vozila]"), area = document.getElementById("id_vozila");
  if (!box || !area) return;
  function norm(s) { return s.trim().replace(/\s+/g, " ").toLowerCase(); }
  function names() { return area.value.split(/[\n,]/).map(function (s) { return s.trim(); }).filter(Boolean); }
  function show() {
    var have = names().map(norm);
    box.querySelectorAll("[data-vozilo]").forEach(function (b) {
      var on = have.indexOf(norm(b.dataset.vozilo)) !== -1;
      b.classList.toggle("is-chosen", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  box.addEventListener("click", function (e) {
    var b = e.target.closest("[data-vozilo]");
    if (!b) return;
    var list = names(), key = norm(b.dataset.vozilo), rest = list.filter(function (n) { return norm(n) !== key; });
    if (rest.length === list.length) rest.push(b.dataset.vozilo);
    area.value = rest.join("\n");
    show();
  });
  area.addEventListener("input", show);
  show();
})();
