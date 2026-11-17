// Runs the commander's app hours code (app_hours.js, cut unchanged from its bundle) in an isolated VM context.
// Usage: node run_app_hours.js app_hours.js input.json output.json   (input: {employees, leaves, months: [[y, m0]]})
const fs = require('fs'), vm = require('vm');
const [code, inFile, outFile] = process.argv.slice(2);
const sandbox = { module: { exports: {} } };
vm.createContext(sandbox);
new vm.Script(fs.readFileSync(code, 'utf8')).runInContext(sandbox, { timeout: 20000 });
const { employees, leaves, months } = JSON.parse(fs.readFileSync(inFile, 'utf8'));
const out = months.map(([y, m]) => {
  const r = sandbox.module.exports.appMonth(employees, leaves, y, m, '2027-01-01');
  return { norm: r.norm, rows: r.rows.map(x => ({
    id: x.employee.id, worked: x.shiftsWorkedHours, day: x.dayHours, night: x.nightHours, sunday: x.weekendHours,
    holiday: x.holidayHours, vacation: x.vacationHours, sick: x.sickHours, paid: x.paidLeaveHours,
    total: x.totalHours, balance: x.overtimeBalance })) };
});
fs.writeFileSync(outFile, JSON.stringify(out));
