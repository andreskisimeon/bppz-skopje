# Handoff

Read `docs/PLAN.md` first, then `README.md` (how to run it).

## State (2026-11-13, end of session 2)

**Phase 0 is done** and checked:

- Django 5.2 LTS + PostgreSQL 16 project (`config/`, apps `accounts`, `audit`, `codebooks`, `core`).
- Login: password → TOTP code (enrolment with QR on first login) → forced change of temporary password.
  Brigade PC: two-step login switched off by the user on 2026-12-04 (`REQUIRE_TWO_STEP=0` in /opt/bppz/.env);
  delete that line and restart to turn it back on.
  Every page, including `/admin/`, needs both steps (`accounts/middleware.py`).
- Five roles (`accounts/roles.py`), synced after each `migrate`.
- Append-only audit log (DB trigger in `audit/migrations/0002_append_only.py`). Track more models with
  `audit.log.track(Model)`; log reads/exports with `audit.log.log(AuditEntry.Action.VIEW, obj)`.
- 43 codebooks imported: 272 codes, `manage.py import_codebooks --check` passes.
- 41 tests pass (`DJANGO_DEBUG=1 manage.py test tests`). An end-to-end browser run in production mode
  (gunicorn, DEBUG off) went through the whole login flow, codebook pages and admin with no console errors.

Not done in Phase 0: no hosted test server (hosting is still an open decision); runs locally only.

## Phase 1 (P-1), done 2026-11-13

- Apps `p1` (sheet, participants, difficulties) and `dokumenti` (attached files). Table names as in Access
  (`tbl_pozar`, `tbl_pozarucesnik`, `tbl_pozarteskotija`, `tbl_dokument`); codebook FKs use the Access
  column names and `on_delete=PROTECT`.
- Database constraints: unique year + number, year 1990–2100, no negative values, section-7 times in order.
  Two checks were added that Access did not have: the fire cannot start after the report was received, and
  the 10.V / 10.VI area may only be filled when the answer is "Да". Both are easy to drop if the brigade disagrees.
- `reden_broj` is an integer (Access stored text and numbered with `Val()`).
- Checklist items on the web (browser run against the DEMO data): 3 open sheets 1–3/2026 with 7 tabs: PASS.
  4 new sheet gets number 4, 7 participant rows after save: PASS. 10 print preview + PDF of 3/2026: PASS
  (2 A4 pages, no errors). 11 upload `Obrasci/P1_foto1.jpg` to 3/2026: copied to `Dokumenti/2026/3/`, type
  "Скениран лист П-1", opens in the browser: PASS.
- Opening a sheet, printing, PDF export and opening a document are written to the audit log.
- Two people editing the same sheet: the second save is refused with a message (no silent overwrite).
- 76 tests pass.

## Phase 2 (P-2), done 2026-11-13

- App `p2`: `tbl_pozar2` and the six fixed-row tables with the Access names. `p2.models.GRIDS` describes each
  table (row keys from the codebooks, value columns, which columns get a total) and drives the form, the
  print layout and row creation, like Access `P2KreirajRedovi`.
- Database constraints: unique year + number (own numbering, separate from P-1), section-2 times in order,
  altitude "до" >= "од", drops only for aircraft/helicopters (codes 6, 7), percentages 0–100, hour 0–24,
  намена 1–10, вид 1–5, no negative values, each table row once per sheet.
  Added beyond Access, as on P-1: 2.1 настанување <= 2.2 откривање <= 2.3 пријавување.
- `dokumenti.Dokument` belongs to exactly one P-1 or P-2 sheet (DB check); P-2 files in `P2/<year>/<no>/`.
- Shared code: `core/sheetforms.py` (codebook fields, time-order check), `core/pdf.py`, `dokumenti/upload.py`,
  `templates/dokumenti/_blok.html`, `static/js/p1.js` (tabs, live totals).
- Checklist items on the web (browser run against the DEMO data): 5 sheet 1 has 9 tabs, rows 8/7/4/8/4/8, no
  add/delete: PASS. 6 new sheet gets number 4, all six tables filled after save, values kept: PASS.
  7 drops = 2 on tractors refused in Macedonian: PASS. 8 liquidation before localisation refused: PASS.
  9 print + PDF of sheet 1 (2 A4 pages) shows 15,50 ha, 850 and blocks 7.1, 7.2, 9.3, 10.2.3, 10.2.4: PASS.
  P-2 scan to `Dokumenti/P2/2026/1/` with type "Скениран лист П-2": PASS.
- The DEMO import already reproduces checklist item 12 for P-2 (overview values; 66 professional firefighters,
  12 special vehicles, 2 helicopters with 42 drops) in the tests; the statistics screens are Phase 3.
- 102 tests pass.

## Open: P-2 code lists

- Paper form photos are now in `reference/access-tppe/Obrasci/` (blank forms, 2 pages each). All 43 codebooks
  were checked against them and match. Units printed on paper: P-1 damage in denars; P-2 9.3 losses in
  **thousands** of denars ("x 1.000 ден"), areas in ha; P-2 times have month/day/hour/min but no year.
- P-2 fields that take a code but have no labels on paper or codebook in Access: 4.5 Намера / 4.6 Неутврдено
  (Да/Не in Access), 5.2 експозиција and наклон, 10.1 пасишта type, 10.2.1 намена на шумата (1–10),
  10.2.2 фитоценоза, 10.2.4 вид на шумата (1–5). Ask the brigade for the code lists.
  Left for later (user decision 2026-11-13); they stay plain numbers with the Access ranges.

## Phases 3–4 and go-live preparation, done 2026-11-13

- `statistika`: the 19 Access queries ported one to one (`statistika/reports.py`), year filter, Excel export.
  Checklist items 12 and 13 reproduced exactly in `tests/test_statistika.py`.
- `smeni`: shift schedule, absences, holidays, monthly hours matrix (print / PDF landscape / Excel).
  `tests/fixtures/commander_demo_core.js` is the demo's code extracted unchanged; the oracle script produced
  `commander_demo_2026_11.json`; all 240 employees match cell by cell (`tests/test_smeni.py`).
- Demo mode (`DEMO_MODE=1`, `setup_demo`), Dockerfile, docker-compose, render.yaml, backup/restore scripts.
  Docs: `docs/DEMO.md`, `docs/DEPLOY.md`, `docs/UPATSTVO.md`, `docs/QUESTIONS.md` (open decisions: read this first).
- The Docker image was built and run here with PostgreSQL in a second container (migrations, demo setup, login
  with 2-step, role checks). The apt step (WeasyPrint libraries, mdbtools) could not be tested in this sandbox
  because containers here cannot reach the Debian mirrors; it is a standard apt install.
- 123 tests pass.

## Next

- Answers to `docs/QUESTIONS.md`.
- Public demo: private GitHub repo + Render account, then Blueprint (docs/DEPLOY.md A).
- Go-live: server, domain, HTTPS, backups, real staff list, Access import (docs/DEPLOY.md B).
- Environment: PostgreSQL is pre-installed but stopped (`pg_ctlcluster 16 main start`); create the role/DB per README.
  `mdbtools` is not installed in a fresh container (`apt-get install mdbtools`).

## State 2026-12-04: the system runs on the brigade PC

Branch `bppz-p1-p2` has everything (merge to `main` not done yet).

- Modules: П-1, П-2 (printed like the paper forms), statistics, shifts (schedule, hours identical to the
  commander's app, day edits in green, swaps, employee card, day view, staff with nationality/religion for the
  Commandant only), active fires (map of Skopje stored locally, `aktivni/map/skopje.pmtiles`), dark theme,
  collapsible menu. 228 tests pass; browser walkthrough `75/75` on a fresh install.
- Brigade PC: i3-9100, 12 GB, 250 GB NVMe, two 1 TB HDDs to come (backup mirror, RAID 1). Installed from the USB
  kit (`deploy/usb/`, guide `docs/USB_INSTALL.md`, commands `deploy/usb/KOMANDI.txt`): Ubuntu Server 24.04.5,
  project in `/opt/bppz`, `docker compose`, plain HTTP on the local network (`DJANGO_PLAIN_HTTP_LAN=1`, port 80),
  secrets in `/opt/bppz/.env` (root only). Linux user `bppz`. First administrator created 2026-12-04.
- Not yet on the PC: the two backup disks (`sudo bppz-backup-disk` when fitted; no real data before that), the
  fixed address in the router, real staff list, old Access data.
- The Render demo (+ Neon) stays until the PC is in use; then delete both in their dashboards.

Done 2026-12-04: each employee's shift is remembered by date (`VoSmena`; staff form field "во новата смена од",
permanent swaps from their date), so past months keep their shift. A person is listed in a month under the shift
they had on its last day. Still open from QUESTIONS 22: "неактивен од" (a deactivated person still drops out of
past months).

Done 2026-12-04: staff import from Excel (`manage.py import_staff`, KOMANDI.txt section J, `smeni/staff_import.py`).
The HR list (208 people) has no badge numbers and 3 people without a shift, so `sluzben_broj` and `smena` are now
optional (decided with the user); people are matched by name. Religion: the вероисповед column, else a note in the
community column, else by community (decided with the user). The real file is never put in the repo.

Next, in this order (agreed with the user): 1. done; 2. done (real data waits for the backup disks);
3. one command on the PC that imports the real Access database and prints a check summary. Then: shift
commanders chosen in Смени, payroll export (+35 / +50 / +100 %), `bppz-backup-usb`, phone-code login,
monthly restore test, Cockpit (server page in the browser, port 9090), the Commandant's open questions.

Rules kept throughout: the repo is private and holds no real fire reports, staff data or scans; never read the
commander's Firestore data; no personal data in requests to outside services; passwords and database URLs are
never pasted in chat; do not change the demo login until the Commandant decides.

## State 2026-12-13: update ready for the brigade PC

- New: a typed address moves the fire-form pin (`aktivni/adresi.py`, list `aktivni/map/adresi.json` built from the
  map by `deploy/build_addresses.py`, rebuilt by `fetch_map.py`; no outside service). The day view (a date clicked
  in Распоред) is editable for the Commandant and administrators, same menu as the hours table.
- Checked before handing over the update package (bppz-update-887db2f.zip, made with the commands in DEPLOY.md
  "Updates"): 266 tests from the unpacked archives; the real Docker image built from the archive and the
  `update.sh` test run inside it (266 OK, 1 skipped); started with a `.env` like the USB kit's plus
  `REQUIRE_TWO_STEP=0`: first login, password change, 150 pages, address search, map tiles and PDF without errors;
  a failed update rolled back and the site stayed up. Browser crawl of 2018 pages as 5 roles, light/dark,
  desktop/phone: 0 problems (Django admin's own jQuery `unload` notice ignored).
- Not yet on the PC as of writing: this update (the user runs `update.sh`), the two backup disks.
- Later on 2026-12-13: Telegram bot for new fires (docs/TELEGRAM.md, `aktivni/telegram.py`, `bppz-telegram`),
  `bppz-cockpit`, `bppz-tailscale`; `update.sh` now installs the server commands. Package bppz-update-a0f1dfa.zip (superseded by 03366ab after an independent review: update with a token in .env, double sends, address numbers, .env rewrites, map refresh)
  checked the same way, upgrading from the previous version with data: migrations applied, the admin kept,
  274 tests in the image, the `bppz-telegram` script run against the image with a fake Telegram (token, groups,
  set, test, check). The cloud environment has a setup script (mdbtools, venv, npm, local database).

## State 2026-12-23: whole system checked, about 60 defects fixed

- Everything was reviewed (two independent reviews plus tests of the update and restore scripts) and what was found
  is fixed, with tests in `tests/test_{smeni,aktivni,sheets}_robust.py`. The worst ones: a decimal comma was dropped by
  the browser's number boxes (15,5 saved as 155), so all sheet numbers are now text fields (`core/sheetforms.py`
  `typed_number`); a fire without a municipality broke the fire map for everyone; double clicks made two fires and two
  Telegram messages; an old map pin could be saved with a new address; the "are you sure" questions did not appear;
  more than two difficulties (10.VII) were cut off on the printed П-1.
- Changed behaviour to know about: section 14 of П-1 is optional (QUESTIONS 31); one PDF of the list holds at most
  25 П-1 or 12 П-2 (`Kind.pdf_max`: the server stops a request after two minutes); years outside 1990–2100 are refused
  everywhere; typing keeps the login alive (`/ziv/`, `static/js/forms.js`); an Access import skips files that are not
  scans and lists them ("documents_refused") instead of stopping.
- `update.sh` now also saves the database before the restart and puts it back if the new version fails;
  `deploy/restore_db.sh` loads a backup next to the live database and swaps, so a damaged backup changes nothing.
- Left as is: a very long address or owner name pushes a printed sheet to a third page (nothing is lost).
- Telegram is set up with one command, `sudo bppz-telegram setup`.
- Parallel tests: `manage.py test --parallel 4` (about 45 s); `pip install tblib` locally to see failures in that mode.

## Vehicles (2026-12-23)

- App `vozila`: `Vozilo` (list) and `Izlez` (trip: left, came back, purpose, optional fire, driver, km, pump hours). The database
  refuses two overlapping trips of one vehicle; an open trip (no return) runs until it is closed.
- `vozila/pozari.py`: saving a fire opens a trip for each newly typed name that is in the list (from "пријавен"), follows
  corrections of the fire's time and shift, and removes a trip nobody completed when the name is taken off. `AktivenPozar.vozila`
  stays free text, as the user asked. The return time is never guessed.
- `vozila/izvestaj.py`: hours per vehicle, month and purpose. A trip counts whole on the day it started. Excel: 4 tabs.
- `core.excel.workbook_response` takes number formats per tab and a list of tabs with a totals row.
- The list starts empty on the brigade PC: the Commandant or an administrator enters the vehicles.

## Assistant (2026-12-23)

- User's decision: exports and similar wishes go through the assistant; **no other new sections or features**.
- `asistent/` (docs/ASISTENT.md): questions in Macedonian, answers from the system's own calculations, Excel files on
  request. Off until `sudo bppz-assistant setup`. Tests use a fake server.
- User's decision: Groq's free plan (very low budget); Claude stays possible with its own key (`asistent/usluga.py`). Test on
  invented data against the real Groq: results and limits in docs/ASISTENT.md. openai/gpt-oss-120b is still to be asked again: sick
  leave this month, kilometres of a vehicle, active fires. Backup when the day's limit is used up: openai/gpt-oss-20b with the same key (tested), then Claude if its key is set (`usluga.services()`).

## New look (2026-12-24)

- The user chose sample "A" (duty board). Home page = `core.views.home`: shift now and next, open fires with a map, vehicles, what is
  left to finish. Parts are templates `templates/core/_*.html`; `static/js/pocetna.js` asks `/sostojba/` every 30 s and replaces only what changed.
- That refresh does not count as activity (`core.middleware.SessionMiddleware`, `response.not_activity`), so the home page still logs out
  after 30 minutes. The fire map keeps the login alive, as before.
- How many people are at work shows only to those who may enter fires (they already saw it on the fire form).
- Menu in three groups with plain names; on a phone a bar at the bottom (`templates/_bottombar.html`). The assistant opens from the menu;
  the floating button is gone. Lists say in words what is missing (`missing_words`). Schedule is a month calendar.
- Larger text and 44 px buttons: sizes in `frontend/tailwind.config.js`. Printed sheets, data and rights are unchanged.
