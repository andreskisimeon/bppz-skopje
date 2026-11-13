# bppz-skopje

Internal operations system for the Skopje fire brigade: fire report sheets P-1 / P-2
(replacing the MS Access `TPPE_Pozari` database) and the shift schedule.

Start with [`docs/PLAN.md`](docs/PLAN.md). Current status: **Phase 0 done** (foundation).

This repository must stay **private**. Do not commit real fire reports, staff data or scans.

## What exists (Phase 0)

| App | Contents |
|---|---|
| `accounts` | Staff accounts (no self-registration), login: password → authenticator code (enrolment on first login) → forced change of the temporary password. Five roles as groups, defined in `accounts/roles.py`. |
| `audit` | Append-only activity log: logins, failed logins, wrong codes, lockouts, logouts, password changes, and every create/update/delete of codebooks and users with old → new values. The database itself refuses UPDATE/DELETE on the log. |
| `codebooks` | The 43 Access codebooks, same table names, codes and names. Read-only pages for every role at `/sifrarnici/`; editing in the admin panel. Codes can be deactivated but not renumbered. |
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

## Accounts and roles

- Administrators create accounts in **Администрација → Корисници** with a temporary password,
  and hand it over in person. The user sets up 2-step and a new password at first login.
  Whoever knows the temporary password before first login can enrol their own phone, so do not send it by email or chat.
- Tick **is_staff** for administrators and commanders (they use the admin panel; commanders only read the log).
- Lost phone: select the user and run the action **Ресетирај ја апликацијата за автентикација**.
- Accounts are deactivated, never deleted, so the log keeps its references.
- Role permissions live in `accounts/roles.py` and are re-applied on every `migrate`.

## Production notes

- Leave `DJANGO_DEBUG` unset; set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `POSTGRES_PASSWORD`.
- Run behind a reverse proxy with TLS (nginx/Caddy) and set `PROXY_COUNT=1`:
  `gunicorn config.wsgi -b 127.0.0.1:8000 -w 3`, after `manage.py collectstatic`.
- `manage.py check --deploy` should only warn about HSTS subdomains/preload (left off on purpose: the city domain may host other sites).

## CSS

Styles are Tailwind, compiled into `static/css/app.css` (committed, so the server needs no Node).
After changing templates: `npm install` once, then `npm run build:css`.
