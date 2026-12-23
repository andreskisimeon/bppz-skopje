// Дневен преглед: the time left until the end of the shift on duty, refreshed every 30 seconds.
(function () {
  "use strict";
  var box = document.querySelector("[data-end]");
  if (!box) return;
  // Counted from the server's clock: with a computer clock that runs ahead the page would reload without end.
  var out = box.querySelector("[data-countdown]"), opened = Date.now();
  var left = new Date(box.getAttribute("data-end")) - new Date(box.getAttribute("data-now"));
  function tick() {
    var ms = left - (Date.now() - opened);
    if (ms <= 0) { window.location.reload(); return; }
    var h = Math.floor(ms / 3600000), m = Math.floor((ms % 3600000) / 60000);
    out.textContent = h + " ч " + (m < 10 ? "0" : "") + m + " мин";
  }
  tick();
  window.setInterval(tick, 30000);
})();
