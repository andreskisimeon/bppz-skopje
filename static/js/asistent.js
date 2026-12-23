// The assistant's answer is prepared on the server: ask every 2 seconds whether it is ready, then show it.
(function () {
  "use strict";
  var note = document.querySelector("[data-ceka]"), tries = 0;
  if (!note) return;
  function check() {
    if (++tries > 300) return;  // 10 minutes; the "Освежи" link stays
    fetch(note.dataset.ceka, { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok && !r.redirected ? r.json() : { ceka: false }; })
      .then(function (d) { if (d.ceka) setTimeout(check, 2000); else window.location.reload(); })
      .catch(function () { setTimeout(check, 5000); });
  }
  setTimeout(check, 1500);
})();
