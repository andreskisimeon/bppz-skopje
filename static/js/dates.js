// Dates are typed the Macedonian way: 14.01.2026 and 14.01.2026 21:05. While typing digits, the dots, the space
// and the colon are added automatically (140120262105 -> 14.01.2026 21:05). Deleting is left alone.
(function () {
  function format(digits, withTime) {
    var parts = [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4, 8)];
    var out = parts[0];
    if (digits.length > 2) out += "." + parts[1];
    if (digits.length > 4) out += "." + parts[2];
    if (withTime && digits.length > 8) out += " " + digits.slice(8, 10);
    if (withTime && digits.length > 10) out += ":" + digits.slice(10, 12);
    return out;
  }
  document.addEventListener("input", function (event) {
    var el = event.target;
    if (!el.matches || !el.matches("input[data-date], input[data-datetime]")) return;
    if (event.inputType && event.inputType.indexOf("delete") === 0) return;
    var withTime = el.hasAttribute("data-datetime");
    var digits = el.value.replace(/\D/g, "").slice(0, withTime ? 12 : 8);
    var typedSeparatorsOnly = /^[\d.: ]*$/.test(el.value);
    if (typedSeparatorsOnly) el.value = format(digits, withTime);
  });
})();
