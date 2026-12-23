// Dates are typed the Macedonian way: 14.01.2026 and 14.01.2026 21:05. While typing at the end of the field the dots,
// the space and the colon are added automatically (140120262105 -> 14.01.2026 21:05), and a separator typed after one
// digit adds the zero (1.2.2026 9:30 -> 01.02.2026 09:30). Corrections inside the text and deleting are left alone.
(function () {
  "use strict";
  var WIDTH = [2, 2, 4, 2, 2], BEFORE = ["", ".", ".", " ", ":"];
  function format(text, withTime) {
    var last = withTime ? 4 : 2, parts = [""], i = 0;
    for (var n = 0; n < text.length; n++) {
      var c = text[n];
      if (c >= "0" && c <= "9") {
        if (parts[i].length === WIDTH[i]) {
          if (i === last) break;
          parts[++i] = "";
        }
        parts[i] += c;
      } else if (parts[i] && i < last) {  // . : or a space ends the part, also when it is short
        if (parts[i].length === 1) parts[i] = "0" + parts[i];
        if (i === 2 && parts[i].length === 2) parts[i] = "20" + parts[i];
        parts[++i] = "";
      }
    }
    return parts.map(function (p, k) { return BEFORE[k] + p; }).join("");
  }
  document.addEventListener("input", function (event) {
    var el = event.target;
    if (!el.matches || !el.matches("input[data-date], input[data-datetime]")) return;
    if (event.inputType && event.inputType.indexOf("delete") === 0) return;
    if (el.selectionStart !== null && el.selectionStart !== el.value.length) return;  // a correction inside the text
    if (/^[\d.: ]*$/.test(el.value)) el.value = format(el.value, el.hasAttribute("data-datetime"));
  });
})();
