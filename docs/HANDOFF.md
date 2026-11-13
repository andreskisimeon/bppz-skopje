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

## For Phase 1 (P-1)

- Foreign keys from sheets to codebooks must use `on_delete=PROTECT` ("a code in use cannot be deleted").
- Offer only `aktiven=True` codes in new-sheet dropdowns, but keep showing inactive codes on old sheets.
- Add P-1 permissions to `accounts/roles.py`.
- Paper form photos are now in `reference/access-tppe/Obrasci/` (blank forms, 2 pages each). All 43 codebooks
  were checked against them and match. Units printed on paper: P-1 damage in denars; P-2 9.3 losses in
  **thousands** of denars ("x 1.000 ден"), areas in ha; P-2 times have month/day/hour/min but no year.
- P-2 fields that take a code but have no labels on paper or codebook in Access: 4.5 Намера / 4.6 Неутврдено
  (Да/Не in Access), 5.2 експозиција and наклон, 10.1 пасишта type, 10.2.1 намена на шумата (1–10),
  10.2.2 фитоценоза, 10.2.4 вид на шумата (1–5). Ask the brigade for the code lists before Phase 2.
- Still needed from the user: decisions at the end of PLAN.md.
- Environment: PostgreSQL is pre-installed but stopped (`pg_ctlcluster 16 main start`); create the role/DB per README.
  `mdbtools` is not installed in a fresh container (`apt-get install mdbtools` if the .accdb files must be read again).
