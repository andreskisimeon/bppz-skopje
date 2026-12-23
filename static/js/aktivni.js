// Active fires map (Leaflet + the map of Skopje stored on this PC). One script, four modes set on #fire-map:
// "view" all fires, refreshed every 30 s; "home" the same on the home page (pocetna.js refreshes it); "one" a single fire; "pick" the form's point picker.
(function () {
  "use strict";
  var el = document.getElementById("fire-map");
  if (!el || !window.L) return;
  function data(id) { var s = document.getElementById(id); return s ? JSON.parse(s.textContent) : null; }
  var mode = el.getAttribute("data-mode");
  var map = L.map(el, { scrollWheelZoom: mode === "pick" }).setView(data("map-centre"), Number(el.getAttribute("data-zoom")) || 12);
  // The map's box changes size when the side menu is collapsed or expanded, or the window resizes: redraw then,
  // or the new area stays empty.
  if (window.ResizeObserver) new ResizeObserver(function () { map.invalidateSize(); }).observe(el);
  map.attributionControl.setPrefix(false);
  map.setMaxZoom(18);
  // The map of Skopje comes from this server (deploy/fetch_map.py), no internet needed. Light or dark like the site.
  var base = null;
  var drawBase = function () {
    if (!window.protomapsL) return;
    if (base) map.removeLayer(base);
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    base = protomapsL.leafletLayer({
      url: el.getAttribute("data-tiles"), maxDataZoom: 15, flavor: dark ? "dark" : "light", lang: "mk",
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, Protomaps'
    }).addTo(map);
    base.bringToBack();
  };
  drawBase();
  new MutationObserver(drawBase).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  function pin(status) {
    return L.divIcon({ className: "fire-pin-box", html: '<span class="fire-pin fire-pin-' + status + '"></span>',
                       iconSize: [24, 24], iconAnchor: [12, 12] });
  }

  if (mode === "view" || mode === "one" || mode === "home") {
    var layer = L.layerGroup().addTo(map);
    var markers = {};
    var draw = function (points) {
      layer.clearLayers(); markers = {};
      points.forEach(function (p) {
        var m = L.marker([p.lat, p.lng], { icon: pin(p.status), title: p.title || p.label, riseOnHover: true,
                                           zIndexOffset: p.status === "likvidiran" ? -100 : 0 });
        m.bindTooltip("<strong>" + escape(p.label) + "</strong> " + escape(p.time) + (p.title ? "<br>" + escape(p.title) : ""));
        if (mode !== "one") m.on("click", function () { window.location.href = p.url; });
        m.addTo(layer); markers[p.id] = m;
      });
      return points;
    };
    var first = draw(data("map-points") || []);
    var fit = function (points) { map.fitBounds(points.map(function (p) { return [p.lat, p.lng]; }), { padding: [40, 40], maxZoom: 14 }); };
    if (mode !== "one" && first.length > 1 || mode === "home" && first.length) fit(first);

    if (mode === "home") {
      var ids = function (points) { return points.map(function (p) { return p.id; }).join(); };
      var seen = ids(first);
      window.addEventListener("bppz:pozari", function (e) {
        draw(e.detail);
        if (ids(e.detail) !== seen && e.detail.length) fit(e.detail);  // a new fire: show it; else leave the map where it is
        seen = ids(e.detail);
      });
    }

    if (mode === "view") {
      var list = document.getElementById("fire-list");
      list.addEventListener("click", function (e) {
        var b = e.target.closest("[data-locate]");
        if (!b) return;
        var m = markers[b.getAttribute("data-locate")];
        if (m) { map.setView(m.getLatLng(), 16); m.openTooltip(); el.scrollIntoView({ behavior: "smooth", block: "nearest" }); }
      });
      var feed = el.getAttribute("data-feed"), stale = document.getElementById("fire-stale"), fresh = new Date();
      var refresh = function () {
        if (document.hidden) return;
        fetch(feed, { credentials: "same-origin", headers: { Accept: "application/json" } })
          .then(function (r) {
            if (r.redirected) { window.location.reload(); return null; }  // logged out meanwhile: show the login page
            if (!r.ok) throw new Error(r.status);
            return r.json();
          })
          .then(function (d) {
            if (!d) return;
            draw(d.points); list.innerHTML = d.html;
            var c = document.getElementById("fire-count"); if (c) c.textContent = d.active;
            fresh = new Date(); stale.hidden = true;
          })
          .catch(function () {  // never show old fires as if they were current
            stale.textContent = "Нема врска со серверот. Состојба од " + ("0" + fresh.getHours()).slice(-2) + ":" +
              ("0" + fresh.getMinutes()).slice(-2) + ".";
            stale.hidden = false;
          });
      };
      window.setInterval(refresh, 30000);
      document.addEventListener("visibilitychange", refresh);  // back to this tab: at once, not in 30 seconds
    }
  }

  if (mode === "pick") {
    var lat = document.querySelector("[data-lat]"), lng = document.querySelector("[data-lng]");
    var opstina = document.querySelector("[data-opstina]");
    var centres = data("map-centres") || {};
    var suggested = !opstina.value;  // only a value the form suggested is replaced when the point moves
    opstina.addEventListener("change", function () { suggested = false; });
    var marker = null;
    // Address from the point: filled in until the person types their own; then only offered.
    var adresa = document.querySelector("[name=adresa]"), note = document.querySelector("[data-adresa-note]");
    var geocodeUrl = el.getAttribute("data-geocode"), autoAddress = !adresa.value, asked = 0, timer = null;
    adresa.addEventListener("input", function () { autoAddress = !adresa.value; });
    var say = function (text, offer) {
      note.textContent = text;
      if (offer) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "link ml-2"; b.textContent = "Користи ја";
        b.addEventListener("click", function () { adresa.value = offer; autoAddress = true; say("Адресата е пополнета според точката: проверете ја."); });
        note.appendChild(b);
      }
    };
    var lookup = function (ll) {
      if (!geocodeUrl) return;  // address lookup off (no outside service): the address is typed
      window.clearTimeout(timer);
      timer = window.setTimeout(function () {
        var n = ++asked;
        say("Се бара адресата…");
        fetch(geocodeUrl + "?lat=" + ll.lat.toFixed(6) + "&lng=" + ll.lng.toFixed(6), { credentials: "same-origin", headers: { Accept: "application/json" } })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            if (n !== asked) return;  // the pin moved again meanwhile
            if (d.opstina && suggested) opstina.value = String(d.opstina);
            if (!d.adresa) { say(d.error === "unavailable" ? "Услугата за адреси не одговара: внесете ја адресата рачно." : "Нема адреса за оваа точка: внесете ја рачно."); return; }
            if (autoAddress) { adresa.value = d.adresa; say("Адресата е пополнета според точката: проверете ја."); }
            else say("Според точката: " + d.adresa + ".", d.adresa);
          })
          .catch(function () { if (n === asked) say("Услугата за адреси не одговара: внесете ја адресата рачно."); });
      }, 400);
    };
    var nearest = function (ll) {
      var best = null, bestD = Infinity;
      Object.keys(centres).forEach(function (k) {
        var c = centres[k], dy = c[0] - ll.lat, dx = (c[1] - ll.lng) * 0.74;  // cos(42°)
        var d = dx * dx + dy * dy; if (d < bestD) { bestD = d; best = k; }
      });
      return best;
    };
    var autoPin = true;  // the pin follows the typed address until the person puts it on the map themselves
    var place = function (ll, fromInputs, fromAddress) {
      if (!marker) {
        marker = L.marker(ll, { icon: pin("aktiven"), draggable: true, autoPan: true }).addTo(map);
        marker.on("dragend", function () { autoPin = false; fromAddress = false; place(marker.getLatLng(), false); });
      } else marker.setLatLng(ll);
      marker.setOpacity(1);
      if (!fromInputs) { lat.value = ll.lat.toFixed(6); lng.value = ll.lng.toFixed(6); }
      if (suggested && !fromInputs) { var k = nearest(ll); if (k) opstina.value = k; }
      if (!fromInputs && !fromAddress) lookup(ll);
    };

    // Typed address -> pin, from the address list on this PC (no outside service).
    var findUrl = el.getAttribute("data-find"), hits = document.querySelector("[data-adresa-hits]"),
        findTimer = null, findAsked = 0;
    var label = function (r) { return r.label + (r.sub ? ", " + r.sub : ""); };
    var fromAddress = false;  // the pin is where the typed address put it (not placed by the person)
    var pinAt = function (r) {
      var ll = L.latLng(r.lat, r.lng);
      place(ll, false, true);
      fromAddress = true;
      map.setView(ll, r.street ? (r.exact ? 18 : 17) : 16);
      say(r.exact ? "Пинот е на „" + label(r) + "“: проверете го на картата."
                  : "Пинот е до „" + label(r) + "“ (тој број го нема на картата): поместете го ако треба.");
    };
    var showHits = function (list, chosen) {
      hits.innerHTML = "";
      list.forEach(function (r) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "addr-hit" + (r === chosen ? " is-chosen" : "");
        b.textContent = label(r);
        b.addEventListener("click", function () {
          autoPin = true; pinAt(r); showHits(list, r);
        });
        hits.appendChild(b);
      });
      hits.hidden = !list.length;
    };
    var searching = false;  // the pin does not match the typed address yet
    var dropPin = function () {  // only a pin the address put there, never the person's own
      if (!(autoPin && fromAddress && marker)) return;
      map.removeLayer(marker); marker = null; lat.value = ""; lng.value = ""; fromAddress = false;
    };
    var find = function (now) {
      window.clearTimeout(findTimer);
      var q = adresa.value.trim();
      ++findAsked;  // an answer still on its way is for an earlier text: dropped
      if (q.length < 3) { searching = false; dropPin(); showHits([]); say(""); return; }
      searching = true;
      if (autoPin && fromAddress && marker) { lat.value = ""; lng.value = ""; marker.setOpacity(0.4); }
      findTimer = window.setTimeout(function () {
        var n = ++findAsked;
        fetch(findUrl + "?q=" + encodeURIComponent(q), { credentials: "same-origin", headers: { Accept: "application/json" } })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (d) {
            if (n !== findAsked) return;
            if (!d) throw new Error("search");
            searching = false;
            var list = d.results.slice(0, 5);
            if (!list.length) {
              showHits([]);
              dropPin();  // it was for an earlier text
              say("Адресата ја нема на картата: кликнете на местото на картата.");
              return;
            }
            if (autoPin) { pinAt(list[0]); showHits(list.length > 1 ? list : [], list[0]); }
            else { say("Пинот го поставивте вие. За да го преместите на адресата, изберете:"); showHits(list, null); }
          })
          .catch(function () {
            if (n !== findAsked) return;
            searching = false; showHits([]); dropPin();
            say("Пребарувањето не успеа: кликнете на местото на картата.");
          });
      }, now ? 0 : 450);
    };
    // Saved right after typing: the pin is still on its way. Wait for it, so nobody saves (and sends) a place unseen.
    adresa.form.addEventListener("submit", function (e) {
      if (!searching || !autoPin) return;
      e.preventDefault();
      say("Се бара адресата: проверете го пинот, па притиснете пак на копчето.");
      note.scrollIntoView({ block: "center" });
    });
    adresa.addEventListener("input", function () { find(false); });
    adresa.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); find(true); }  // Enter finds the address, it does not save the form
    });
    var fromInputs = function () {
      var a = parseFloat(String(lat.value).replace(",", ".")), b = parseFloat(String(lng.value).replace(",", "."));
      if (isFinite(a) && isFinite(b)) { fromAddress = false; place(L.latLng(a, b), true); return true; }
      return false;
    };
    if (fromInputs()) { autoPin = false; map.setView(marker.getLatLng(), Math.max(map.getZoom(), 15)); }
    map.on("click", function (e) { autoPin = false; fromAddress = false; place(e.latlng, false); });

    // Squad on duty at the "Пријавен" time: shift and commander follow the time until the person changes them.
    var prijaven = document.querySelector("[name=prijaven]"), smena = document.querySelector("[name=smena]");
    var rakovodi = document.querySelector("[name=rakovodi]"), dutyNote = document.querySelector("[data-duty-note]");
    var dutyUrl = el.getAttribute("data-duty"), isNew = el.hasAttribute("data-new"),
        autoShift = isNew, autoLead = isNew || !rakovodi.value, lastTime = prijaven.value, dutyAsked = 0;
    smena.addEventListener("change", function () { autoShift = false; });
    rakovodi.addEventListener("input", function () { autoLead = !rakovodi.value; });
    var checkDuty = function () {
      var t = prijaven.value.trim();
      if (t === lastTime || !/^\d{2}\.\d{2}\.\d{4} \d{2}[:.]?\d{2}$/.test(t)) return;
      lastTime = t;
      var n = ++dutyAsked;
      fetch(dutyUrl + "?vreme=" + encodeURIComponent(t), { credentials: "same-origin", headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (!d || n !== dutyAsked) return;
          dutyNote.textContent = d.text;
          if (autoShift) smena.value = String(d.smena);
          if (autoLead) rakovodi.value = d.rakovodi;
        })
        .catch(function () {});
    };
    prijaven.addEventListener("change", checkDuty);
    prijaven.addEventListener("input", checkDuty);
    [lat, lng].forEach(function (i) { i.addEventListener("change", function () { 
      if (!fromInputs()) return;
      autoPin = false;
      var ll = marker.getLatLng();
      lat.value = ll.lat.toFixed(6); lng.value = ll.lng.toFixed(6);  // as the server takes them: a point, six decimals
      if (suggested) opstina.value = nearest(ll) || opstina.value;
      map.panTo(ll); lookup(ll);
    }); });
  }

  function escape(s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
})();
