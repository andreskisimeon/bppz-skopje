// Every form on the site: a question before it does something that cannot be undone (data-confirm), and one send
// per click: a double click must not save the same thing twice.
(function () {
  "use strict";
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (e.defaultPrevented || f.method !== "post") return;
    if (f.dataset.sent) { e.preventDefault(); return; }
    if (f.dataset.confirm && !window.confirm(f.dataset.confirm)) { e.preventDefault(); return; }
    f.dataset.sent = "1";
    window.setTimeout(function () { delete f.dataset.sent; }, 10000);  // the server did not answer: allow another try
  });
  // Typing counts as work: the login must not run out in the middle of a long sheet.
  var shell = document.querySelector("[data-ping]"), pinged = Date.now();
  if (shell) document.addEventListener("input", function (e) {
    if (Date.now() - pinged < 300000 || !e.target.form || e.target.form.method !== "post") return;
    pinged = Date.now();
    fetch(shell.dataset.ping, { credentials: "same-origin" }).catch(function () {});
  });
  // Back to a page the browser kept: its forms can be sent again.
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("form[data-sent]").forEach(function (f) { delete f.dataset.sent; });
  });
})();
