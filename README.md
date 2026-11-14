# bppz-skopje

Internal operations system for the Skopje fire brigade: fire report sheets P-1 / P-2
(replacing the MS Access `TPPE_Pozari` database) and the shift schedule.

Start with [`docs/PLAN.md`](docs/PLAN.md). Current status: **Phases 0–4 done**; Phase 5 (go-live) prepared: see `docs/DEPLOY.md`, `docs/DEMO.md`, `docs/UPATSTVO.md` (user guide, Macedonian) and `docs/QUESTIONS.md`.

This repository must stay **private**. Do not commit real fire reports, staff data or scans.

## What exists

| App | Contents |
|---|---|
| `accounts` | Staff accounts (no self-registration), login: password → authenticator code (enrolment on first login) → forced change of the temporary password. Five roles as groups, defined in `accounts/roles.py`. |
| `audit` | Append-only activity log: logins, failed logins, wrong codes, lockouts, logouts, password changes, and every create/update/delete of codebooks and users with old → new values. The database itself refuses UPDATE/DELETE on the log. |
| `codebooks` | The 43 Access codebooks, same table names, codes and names. Read-only pages for every role at `/sifrarnici/`; editing in the admin panel. Codes can be deactivated but not renumbered. |
| `p1` | Fire report sheet П-1: list and search (year, number, municipality, dates, text, "without document"), new sheet with the next free number, the 7 tabs of the paper form, 7 fixed participant rows, difficulties, print layout like the paper and PDF, import from Access. |
| `p2` | Fire report sheet П-2 (open spaces): same features as P-1 with its own numbering, the 9 tabs of the paper form and the six fixed-row tables (7.1 = 8 rows, 7.2 = 7, 9.3 = 4, 10.1 = 8, 10.2.3 = 4, 10.2.4 = 8) created with the sheet; rows cannot be added or removed, totals are calculated, never stored. |
| `dokumenti` | Scans and photos attached to a sheet. Stored under `DOCUMENTS_ROOT` as `<year>/<number>/` for P-1 and `P2/<year>/<number>/` for P-2 (same layout as Access), outside the web root, and served only to logged-in users with permission. PDF, JPG, PNG and TIFF only, content checked. |
| `statistika` | The 19 Access queries as screens (year filter, totals) with Excel export. |
| `smeni` | Shift schedule: 4 shifts, 12 h day/night cycle, employees, absences (ГО, Б, ПО), holidays per religion/community, monthly hours matrix with print, PDF and Excel. Same calculation as the commander's demo (verified against its code). |
| `core` | Home page, security headers (CSP, no indexing, no caching), `robots.txt`, admin site that also needs 2-step. |

Security settings: account (username + IP) locked for 30 min after 5 wrong passwords,
wrong authenticator codes throttled, idle logout after 30 min and on browser close,
passwords ≥ 12 characters, HTTPS-only cookies and HSTS when `DJANGO_DEBUG` is off.

## Running it locally

Needs Python 3.12+ and PostgreSQL 16.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
sudo -u postgres psql -c "CREATE ROLE bppz LOGIN CREATEDB PASSWORD 'bppz-dev';" -c "CREATE DATABASE bppz OWNER bppz;"
```

```bash
cp .env.example .env && set -a && . ./.env && set +a
```

```bash
.venv/bin/python manage.py migrate
```

```bash
.venv/bin/python manage.py import_codebooks
```

```bash
.venv/bin/python manage.py create_admin admin --first-name Име --last-name Презиме
```

Optional, the 3 + 3 DEMO sheets from the Access package (needs `mdbtools`):

```bash
.venv/bin/python manage.py import_access_p1 reference/access-tppe/Demo/TPPE_Pozari_Data_DEMO.accdb
```

```bash
.venv/bin/python manage.py import_access_p2 reference/access-tppe/Demo/TPPE_Pozari_Data_DEMO.accdb
```

```bash
.venv/bin/python manage.py runserver
```

Open http://localhost:8000, log in with the temporary password, scan the QR code with an
authenticator app (Google/Microsoft Authenticator, FreeOTP), then choose a new password.

Checks:

```bash
.venv/bin/python manage.py import_codebooks --check
```

```bash
DJANGO_DEBUG=1 .venv/bin/python manage.py test tests
```

## Importing sheets from Access

`import_access_p1 <file.accdb>` reads `tbl_Pozar`, participants, difficulties and documents (`import_access_p2` the same for `tbl_Pozar2` and its six tables) with `mdb-export`
(`apt-get install mdbtools`). Each sheet goes through the same checks as the web form; one bad row stops the
import and nothing is saved. Sheets whose year + number already exist are skipped. `--dry-run` checks without
saving; `--documents-dir` points at a copy of the Access `Dokumenti` folder to bring the scans along.

## Accounts and roles

- Administrators create accounts in **Администрација → Корисници** with a temporary password,
  and hand it over in person. The user sets up 2-step and a new password at first login.
  Whoever knows the temporary password before first login can enrol their own phone, so do not send it by email or chat.
- Tick **is_staff** for administrators and the commandant (the commandant only reads the log there).
- A **Командир на смена** account needs its shift set (field "смена"); it then sees hours, staff, absences and sick-leave notes of that shift only.
- Lost phone: select the user and run the action **Ресетирај ја апликацијата за автентикација**.
- Accounts are deactivated, never deleted, so the log keeps its references.
- Role permissions live in `accounts/roles.py` and are re-applied on every `migrate`.

| Role | П-1 and П-2 sheets | Documents |
|---|---|---|
| Администратор | view, add, change, print, **delete** | view, add, **delete** |
| Командант, Командир на смена, Внесувач на податоци | view, add, change, print | view, add |
| Само читање (статистика) | view, print | view |

## Demo and deployment

- Demo with fake data: `DEMO_MODE=1` + `manage.py setup_demo`: demo accounts per role plus `admin`, `Komandant`,
  `Komandir` with simple passwords; login is password only unless `REQUIRE_TWO_STEP=1`. See `docs/DEMO.md`.
- Docker image (`Dockerfile`), `docker-compose.yml` for a server, `render.yaml` for a free test site, backup and
  restore scripts in `deploy/`. See `docs/DEPLOY.md`.

## Production notes

- Leave `DJANGO_DEBUG` unset; set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `POSTGRES_PASSWORD`.
- Run behind a reverse proxy with TLS (nginx/Caddy) and set `PROXY_COUNT=1`:
  `gunicorn config.wsgi -b 127.0.0.1:8000 -w 3`, after `manage.py collectstatic`.
- Set `DOCUMENTS_ROOT` to a folder outside the code and web root, and back it up together with the database.
- PDF printing uses WeasyPrint, which needs Pango (`apt-get install libpango-1.0-0 libpangoft2-1.0-0`) and the DejaVu fonts.
- `manage.py check --deploy` should only warn about HSTS subdomains/preload (left off on purpose: the city domain may host other sites).

## CSS

Styles are Tailwind, compiled into `static/css/app.css` (committed, so the server needs no Node).
After changing templates: `npm install` once, then `npm run build:css`.
