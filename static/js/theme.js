// Light / dark theme. Loaded in <head> without defer, so the theme is set before the page is drawn.
// Choice per device in localStorage: "light", "dark", or nothing = follow the system setting.
(function () {
  var KEY = "bppz-theme";
  var root = document.documentElement;
  var media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function apply() {
    var choice = stored();
    var dark = choice === "dark" || (choice !== "light" && media && media.matches);
    root.setAttribute("data-theme", dark ? "dark" : "light");
    var buttons = document.querySelectorAll("[data-theme-choice]");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute("aria-pressed", String(buttons[i].getAttribute("data-theme-choice") === (choice || "system")));
    }
  }
  apply();
  if (media && media.addEventListener) media.addEventListener("change", apply);

  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-theme-choice]");
    if (!button) return;
    var choice = button.getAttribute("data-theme-choice");
    try {
      if (choice === "system") localStorage.removeItem(KEY); else localStorage.setItem(KEY, choice);
    } catch (e) { /* private window: the choice lasts until the page is closed */ }
    apply();
  });
  document.addEventListener("DOMContentLoaded", apply);
  // Paper is always light.
  window.addEventListener("beforeprint", function () { root.setAttribute("data-theme", "light"); });
  window.addEventListener("afterprint", apply);

  // Side menu expanded / collapsed (computers), remembered per device like the theme.
  var NAV = "bppz-nav";
  function navApply() {
    var collapsed = false;
    try { collapsed = localStorage.getItem(NAV) === "collapsed"; } catch (e) { /* default: expanded */ }
    if (collapsed) root.setAttribute("data-nav", "collapsed"); else root.removeAttribute("data-nav");
    var toggles = document.querySelectorAll("[data-nav-toggle]");
    for (var i = 0; i < toggles.length; i++) {
      var label = collapsed ? "Рашири го менито" : "Собери го менито";
      toggles[i].setAttribute("aria-expanded", String(!collapsed));
      toggles[i].setAttribute("title", label);
      var text = toggles[i].querySelector(".nav-label"); if (text) text.textContent = label;
    }
  }
  navApply();
  document.addEventListener("DOMContentLoaded", navApply);
  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-nav-toggle]");
    if (!button) return;
    var collapse = root.getAttribute("data-nav") !== "collapsed";
    try { if (collapse) localStorage.setItem(NAV, "collapsed"); else localStorage.removeItem(NAV); } catch (e) { /* private window */ }
    if (collapse) root.setAttribute("data-nav", "collapsed"); else root.removeAttribute("data-nav");
    navApply();
  });
})();
