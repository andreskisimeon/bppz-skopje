// Reference results computed with the commander's own demo code (extracted verbatim into demo_core.js).
// The per-employee loop below follows the demo's monthly report component (app-readable.js ~18200-18270).
const fs = require("fs");
const src = fs.readFileSync(__dirname + "/demo_core.js", "utf8") +
  "\nmodule.exports = { it, mt, ht, Ct, Ot, Tt, dt, ft, St };";
const m = new module.constructor(); m._compile(src, "demo_core.js");
const { it, mt, ht, Ct, Ot, Tt, dt } = m.exports;

const year = 2026, month = 10; // November (0-based)
const leaves = [
  { employeeId: "EMP-1013", type: "vacation", startDate: "2026-11-09", endDate: "2026-11-20" },
  { employeeId: "EMP-2025", type: "sick", startDate: "2026-11-02", endDate: "2026-11-06" },
  { employeeId: "EMP-3036", type: "paid_leave", startDate: "2026-11-26", endDate: "2026-11-27" },
  { employeeId: "EMP-4019", type: "sick", startDate: "2026-10-28", endDate: "2026-11-03" },
];
const emps = it();
const days = mt(year, month);
const out = { anchor: "2027-01-01", year: 2026, month: 11, leaves, employees: [], shiftStats: ht(year, month), days: [] };
days.forEach(d => out.days.push({ date: d.date, day: d.dayShift, night: d.nightShift, off1: d.off1Shift, off2: d.off2Shift }));
for (const l of emps) {
  let u = 0, f = 0, mm = 0, h = 0, g = 0, _ = 0, v = 0; const cells = [];
  for (const e of days) {
    const t = dt(e.date), n = t.getDay() === 0, r = Tt(t), a = e.shiftPhases[l.shift], o = Ct(t, l), s = Ot(l.id, e.date, leaves);
    let c = "·";
    if (s) {
      if (s.type === "vacation") { c = "ГО"; if (r) g += 8; }
      else if (s.type === "sick") { c = "Б"; if (r) _ += 8; }
      else if (s.type === "paid_leave") { c = "ПО"; if (r) v += 8; }
    } else if (a === "DAY") { c = "Д"; h += 12; if (n) f += 12; if (o.isHoliday) mm += 12; }
    else if (a === "NIGHT") { c = "Н"; u += 8; h += 12; if (n) f += 12; if (o.isHoliday) mm += 12; }
    cells.push(c);
  }
  out.employees.push({ id: l.id, badge: l.badgeNumber, first: l.firstName, last: l.lastName, shift: l.shift, role: l.role,
    station: l.department, nationality: l.nationality, religion: l.religion, cells,
    worked: h, night: u, sunday: f, holiday: mm, vacation: g, sick: _, paid: v, total: h + g + _ + v });
}
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
console.log("employees", out.employees.length, "shift stats", JSON.stringify(out.shiftStats[1]));
const e = out.employees.find(x => x.id === "EMP-1013"); console.log(e.badge, e.first, e.last, e.cells.join(""), e.total);
const al = out.employees.filter(x => x.holiday > 0).map(x => x.nationality + ":" + x.holiday); console.log("holiday hrs", [...new Set(al)].join(" "));
