// The assistant as a pop-up on every page. Wide screen: docked on the right, the page makes room, so nothing is
// covered, and it stays open from page to page. Narrower: a window in the corner; phone: the whole screen; both close
// when another page opens. The conversation goes on where it stopped. Loaded without defer: no jump after drawing.
(function () {
  "use strict";
  var pop = document.getElementById("asistent-prozorec"), openers = document.querySelectorAll("[data-pop-open]"), opener = null;
  if (!pop || !openers.length) return;
  var content = pop.querySelector("[data-pop-content]"), root = document.documentElement;
  var wide = window.matchMedia("(min-width: 1280px)"), timer = 0, turn = 0, shown = false;
  function get(k) { try { return sessionStorage.getItem("asistent-" + k); } catch (e) { return null; } }
  function set(k, v) { try { if (v) sessionStorage.setItem("asistent-" + k, v); else sessionStorage.removeItem("asistent-" + k); } catch (e) { /* private window */ } }
  function note(text) {
    var p = document.createElement("p");
    p.className = "note-box m-4"; p.setAttribute("role", "alert"); p.textContent = text;
    var old = content.querySelector("[data-note]"); if (old) old.remove();
    p.setAttribute("data-note", ""); content.insertBefore(p, content.firstChild);
  }
  // Every answer carries the X-Prozorec header; without it, it is another page (the login ran out).
  function load(url, options, then) {
    var mine = ++turn; clearTimeout(timer);
    options = options || {}; options.credentials = "same-origin"; options.headers = { "X-Prozorec": "1" };
    content.setAttribute("aria-busy", "true");
    return fetch(url, options).then(function (r) {
      if (r.status === 404 && get("razgovor")) { set("razgovor", ""); if (mine === turn) return load(pop.dataset.pocetok); return; }
      if (!r.headers.get("X-Prozorec")) throw new Error(r.redirected ? "login" : "server");
      return r.text().then(function (html) {
        if (mine !== turn) return;  // something newer was asked for meanwhile
        content.innerHTML = html; shown = true;
        var body = content.querySelector(".pop-body"), last = body.querySelector("article:last-of-type");
        set("razgovor", body.dataset.razgovor);
        pop.querySelector("[data-pop-full]").href = body.dataset.cela;
        if (last) body.scrollTop = last.offsetTop - body.offsetTop - 12;
        if (body.querySelector("[data-greska]")) body.scrollTop = 0;
        wait();
        if (then) then(body);
      });
    }).catch(function (e) {
      if (mine !== turn) return;
      note(e.message === "login" ? "Најавата истече. Освежете ја страницата и најавете се повторно."
        : "Нема врска со системот. Обидете се повторно.");
      var b = content.querySelector("form button"); if (b) b.disabled = false;
    }).then(function () { if (mine === turn) content.removeAttribute("aria-busy"); });
  }
  function current() { var n = get("razgovor"); return pop.dataset.pocetok + (/^\d+$/.test(n || "") ? n + "/" : ""); }
  function wait() {
    var p = content.querySelector("[data-ceka]"), mine = turn;
    if (!p) return;
    timer = setTimeout(function () {
      fetch(p.dataset.ceka, { credentials: "same-origin" }).then(function (r) { return r.ok && !r.redirected ? r.json() : { ceka: false }; })
        .then(function (d) { if (mine !== turn) return; if (d.ceka) wait(); else load(current(), null, focusText); })
        .catch(function () { if (mine === turn) wait(); });
    }, 2000);
  }
  function focusText() {
    var t = content.querySelector("textarea");
    if (t && !t.disabled && (document.activeElement === document.body || pop.contains(document.activeElement))) t.focus({ preventScroll: true });
  }
  function expanded(value) { openers.forEach(function (o) { o.setAttribute("aria-expanded", value); }); }
  function back() {  // the menu item that opened it, or the phone's "Повеќе" when the menu is closed again
    return [opener].concat(Array.from(openers), document.querySelector(".mobile-menu summary")).find(function (x) { return x && x.offsetParent; });
  }
  function open(byUser) {
    pop.hidden = false; root.setAttribute("data-asistent", "open"); expanded("true"); set("otvoren", "1");
    window.dispatchEvent(new Event("resize"));  // the map takes the new width
    if (byUser) pop.querySelector("[data-pop-close]").focus();
    if (shown && !content.querySelector("[data-ceka]")) { if (byUser) focusText(); return; }  // keeps what was being typed
    load(current(), null, byUser ? focusText : null);
  }
  function close() {
    var had = pop.contains(document.activeElement);
    turn++; clearTimeout(timer); content.removeAttribute("aria-busy");
    pop.hidden = true; root.removeAttribute("data-asistent"); expanded("false"); set("otvoren", "");
    window.dispatchEvent(new Event("resize"));
    var to = had && back(); if (to) to.focus();
  }
  openers.forEach(function (o) {
    o.addEventListener("click", function (e) {  // a link in the menu: with Ctrl it still opens the whole page in a new tab
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); opener = o;
      var menu = o.closest("details"); if (menu) menu.open = false;
      open(true);
    });
  });
  pop.querySelector("[data-pop-close]").addEventListener("click", close);
  pop.querySelector("[data-pop-new]").addEventListener("click", function () { set("razgovor", ""); load(pop.dataset.pocetok, null, focusText); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !pop.hidden && !e.defaultPrevented && (pop.contains(e.target) || !wide.matches)) close();
  });
  content.addEventListener("click", function (e) {  // conversations open here; Excel files are downloaded as usual
    var a = e.target.closest("a[href]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || a.pathname.indexOf("/excel/") !== -1) return;
    e.preventDefault(); load(a.href, null, focusText);
  });
  content.addEventListener("keydown", function (e) {  // Enter sends, Shift+Enter is a new line
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.target.tagName === "TEXTAREA") { e.preventDefault(); e.target.form.requestSubmit(); }
  });
  content.addEventListener("submit", function (e) {
    var f = e.target, text = f.elements.tekst.value, b = f.querySelector("button");
    e.preventDefault();
    if (b.disabled) return;
    b.disabled = true;
    load(f.action, { method: "POST", body: new FormData(f) }, function (body) {
      if (body.querySelector("[data-greska]")) { var t = content.querySelector("textarea"); if (t) t.value = text; }  // not sent: keep it
    });
  });
  if (get("otvoren") && wide.matches) open(false); else set("otvoren", "");
})();
