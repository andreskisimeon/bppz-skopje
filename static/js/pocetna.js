// Home page: what is happening now, asked for again every 30 seconds. Only the parts that changed are replaced.
(function () {
  "use strict";
  var head = document.querySelector("[data-board]"), stale = document.getElementById("board-stale"), fresh = new Date();
  if (!head) return;
  var plain = function (html) { return html.replace(/name="csrfmiddlewaretoken" value="[^"]*"/g, ""); };  // new every time
  var last = {};
  function refresh() {
    if (document.hidden) return;
    fetch(head.dataset.board, { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) {
        if (r.redirected) { window.location.reload(); return null; }  // logged out meanwhile: show the login page
        if (!r.ok) throw new Error(r.status);
        return r.json();
      })
      .then(function (d) {
        if (!d) return;
        Object.keys(d.parts).forEach(function (name) {
          var box = document.getElementById("part-" + name), now = plain(d.parts[name]);
          if (!box || last[name] === now) return;
          if (box.contains(document.activeElement) || box.querySelector("[data-sent]")) return;  // someone is using it: next time
          box.innerHTML = d.parts[name]; last[name] = now;
        });
        window.dispatchEvent(new CustomEvent("bppz:pozari", { detail: d.points }));
        fresh = new Date(); stale.hidden = true;
      })
      .catch(function () {  // never show old fires as if they were current
        stale.textContent = "Нема врска со серверот. Прикажана е состојбата од " + ("0" + fresh.getHours()).slice(-2) + ":" +
          ("0" + fresh.getMinutes()).slice(-2) + ".";
        stale.hidden = false;
      });
  }
  window.setInterval(refresh, 30000);
  document.addEventListener("visibilitychange", refresh);
})();
