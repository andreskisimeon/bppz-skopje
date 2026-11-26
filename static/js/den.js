// Дневен преглед: the time left until the end of the shift on duty, refreshed every 30 seconds.
(function () {
  "use strict";
  var box = document.querySelector("[data-end]");
  if (!box) return;
  var end = new Date(box.getAttribute("data-end")), out = box.querySelector("[data-countdown]");
  function tick() {
    var ms = end - new Date();
    if (ms <= 0) { window.location.reload(); return; }
    var h = Math.floor(ms / 3600000), m = Math.floor((ms % 3600000) / 60000);
    out.textContent = h + " ч " + (m < 10 ? "0" : "") + m + " мин";
  }
  tick();
  window.setInterval(tick, 30000);
})();
