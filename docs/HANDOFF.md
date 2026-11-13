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
- Still needed from the user: `Obrasci/` photos of the paper forms, decisions at the end of PLAN.md.
- Environment: PostgreSQL is pre-installed but stopped (`pg_ctlcluster 16 main start`); create the role/DB per README.
  `mdbtools` is not installed in a fresh container (`apt-get install mdbtools` if the .accdb files must be read again).
