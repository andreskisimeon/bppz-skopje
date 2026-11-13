# Fire brigade operations system: plan

Status: draft 1 (2026-11-13). Phases 0, 1 and 2 done 2026-11-13 (see README). To be reviewed by the commander and the IT administrator.

## Goal

One web system, reachable from the internet with logins, that replaces:

1. **Fire report sheets P-1 and P-2**, currently the split MS Access database `TPPE_Pozari`
   (55 tables, 43 codebooks, 19 queries, built but never yet run on a real Access install).
2. **Shift schedule and working hours**, currently the commander's AI Studio demo
   (4 shifts × 60, 12-hour day/night system, annual leave, sick leave and paid leave, hours calculation).

It is not a public website. Nothing is visible without logging in, and search engines are blocked.

## Technology

| Part | Choice | Why |
|---|---|---|
| Database | PostgreSQL 16 | Replaces the Access 2 GB limit and the 20-connection file share. Real constraints and transactions. |
| Application | Django 5 (Python) | Built-in logins, permissions, admin for codebooks, forms, change history. The Access build scripts are already Python. |
| Screens | Server-rendered pages + htmx, Tailwind | Fast on old PCs, works without heavy JavaScript, easy to print. |
| Files (scans) | Disk or S3-compatible storage outside the web root | Served only after a permission check. |
| Print | HTML print layout + PDF (WeasyPrint) | Same layout as the paper P-1 / P-2. |
| Export | Excel (.xlsx) from every statistics screen | Same as "Export > Excel" in Access today. |

## Security (required before any real data)

- No self-registration; accounts are created by an administrator.
- Two-step login (authenticator app code) for all users.
- Roles: **Administrator**, **Commander**, **Shift leader**, **Data entry**, **Read-only (statistics)**.
  Sick-leave reasons are visible only to roles that need them.
- Audit log: who created, viewed, changed or deleted which record and when (extends `KreiranoOd/KreiranoNa`).
- Account lock after repeated failed logins, idle logout, HTTPS only, security headers.
- Nightly encrypted backup of the database and the scans to a second location; restore tested monthly.
- Optional extra gate in front of the login (Cloudflare Access or VPN).

## Data model

The Access structure is kept almost one-to-one so existing codes, reports and paper forms still match:

- `lkp_*` (22) and `lkp_P2_*` (21) become codebook tables with the same codes (`Sifra`) and names (`Naziv`).
  A code that is in use cannot be deleted. Codebooks are edited in the admin panel.
- `tbl_Pozar` (P-1, ~59 fields), `tbl_PozarUcesnik`, `tbl_PozarTeskotija` become P-1 sheet, participants, difficulties.
- `tbl_Pozar2` + the six P-2 table tables become P-2 sheet + fixed-row tables (rows are created automatically, totals are never stored).
- `tbl_Dokument` becomes a document attached to exactly one P-1 **or** P-2 sheet.
- New: `Employee`, `Shift`, `ShiftAssignment`, `Absence`, `Holiday` for the schedule module.

All validation rules in the Access build are carried over as database constraints plus form checks:
unique year + number, times in order, no negative values, drops only for aircraft/helicopters,
each table row once per sheet, altitude "to" ≥ "from", percentages 0–100.

## Phases

| # | Delivers | Done when |
|---|---|---|
| 0 | Foundation: project, PostgreSQL, logins + 2-step, roles, audit log, all 43 codebooks imported, test server | Admin can log in with 2-step and see every codebook with the same codes as Access |
| 1 | P-1: list/search, new sheet (auto number), 7 tabs as on paper, participants (7 rows auto), difficulties, scans, print | Checklist items 3, 4, 10, 11 from `README_HANDOFF.md` pass on the web |
| 2 | P-2: 9 tabs, 6 fixed-row tables, its own numbering, checks, print | Checklist items 5–9 pass |
| 3 | Statistics: all 19 queries as screens + Excel export, "sheets without document" | Values match the expected table in checklist item 12 exactly |
| 4 | Shifts: employees, 4 shifts, 12h day/night cycle, absences, hours (day, night 22–06, Sunday, holidays), monthly matrix, print | Matches the commander's demo calculations for November 2026 |
| 5 | Go-live: hosting, domain, backups, import of any real sheets from Access, training, Macedonian user guide | Brigade enters new fires only in the web system |

## Decisions needed from the brigade or city

1. **Hosting**: city/brigade server, or a provider in Macedonia/EU. Who maintains it?
2. **Personal data**: inform the city's data protection officer before real staff or health data is entered.
3. **Domain**, for example a subdomain of the city's domain.
4. **Official name** on screens: the Access system says "ТППЕ Скопје", the demo says "БППЗ Скопје". The paper forms print both under "Град Скопје": "Територијална противпожарна единица на Град Скопје" and "Бригада за противпожарна заштита на Град Скопје". **Decided 2026-11-13: БППЗ Скопје.**
5. **Who gets which role**, and who may see sick leave.
6. Is the commander's demo already holding real data? Its database currently accepts reads and writes without login.

## What is in this repository

- `reference/access-tppe/`: the Access package as received (empty production DB + demo DB with 3+3 DEMO sheets).
  `Obrasci/` holds photos of the blank paper forms P-1 and P-2 (added 2026-11-13).
- `reference/commander-demo/`: copy of the published demo (compiled; original source still to be exported from AI Studio).
- `analysis/`: schema exported as PostgreSQL, all codebooks as CSV, form layout (`sys_Polinja`), UI texts (`sys_Tekst`),
  and the queries (note: the exporter drops the JOIN clauses; the full SQL is in `reference/access-tppe/Source/build_fe.py`).
