# Handoff

Read `docs/PLAN.md` first, then `README.md` (how to run it).

## State (2026-11-13, end of session 2)

**Phase 0 is done** and checked:

- Django 5.2 LTS + PostgreSQL 16 project (`config/`, apps `accounts`, `audit`, `codebooks`, `core`).
- Login: password → TOTP code (enrolment with QR on first login) → forced change of temporary password.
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

## For Phase 2 (P-2)

- Paper form photos are now in `reference/access-tppe/Obrasci/` (blank forms, 2 pages each). All 43 codebooks
  were checked against them and match. Units printed on paper: P-1 damage in denars; P-2 9.3 losses in
  **thousands** of denars ("x 1.000 ден"), areas in ha; P-2 times have month/day/hour/min but no year.
- P-2 fields that take a code but have no labels on paper or codebook in Access: 4.5 Намера / 4.6 Неутврдено
  (Да/Не in Access), 5.2 експозиција and наклон, 10.1 пасишта type, 10.2.1 намена на шумата (1–10),
  10.2.2 фитоценоза, 10.2.4 вид на шумата (1–5). Ask the brigade for the code lists before Phase 2.
- Add `p2` app with `tbl_pozar2` + the six fixed-row tables; numbering separate from P-1.
- `dokumenti.Dokument`: add the P-2 foreign key and change the check constraint to "exactly one of P-1 / P-2";
  P-2 files go to `DOCUMENTS_ROOT/P2/<year>/<no>/`, default type 6 "Скениран лист П-2".
- Reuse `p1/forms.py` patterns (codebook fields, fixed-row formsets), `static/js/p1.js` (tabs), `static/css/print.css`
  and `p1.views.render_pdf`.
- Add P-2 permissions to `accounts/roles.py`.
- Still needed from the brigade: the code lists for the P-2 fields listed in this section, decisions at the end of PLAN.md.
- Environment: PostgreSQL is pre-installed but stopped (`pg_ctlcluster 16 main start`); create the role/DB per README.
  `mdbtools` is not installed in a fresh container (`apt-get install mdbtools`).
