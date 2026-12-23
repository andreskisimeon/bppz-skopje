# Deployment

Two ways, same code. The **demo** runs on a free cloud plan with fake data. **Production** runs on a
server chosen by the brigade/city (PLAN.md decision 1) with docker compose.

## A. Test / demo site on Render (about 10 minutes, free)

1. Put this repository on GitHub as a **private** repository.
2. Create a free account at render.com and connect GitHub.
3. Render: **New → Blueprint**, choose the repository and the branch **`bppz-p1-p2`**. It reads `render.yaml`
   and creates the web service `bppz-demo` (Docker) and the database `bppz-demo-db`.
4. Wait for the first deploy (5–10 min). The site is at `https://bppz-demo-XXXX.onrender.com`.
5. In Render → bppz-demo → Environment, read `DEMO_PASSWORD`. Give testers that password,
   the address and `docs/DEMO.md`.

Free plan limits: the site sleeps after 15 min without visitors (first page then takes about a minute),
the free database is deleted after 30 days (create a new one, or pay ~7 USD/month), uploaded scans are lost
on each redeploy. Fine for testing, not for real data.

### Move the demo database to Neon (do this before testers enter data)

Render's free database expires 30 days after it was created and is deleted 14 days later. Neon's free database
does not expire. On the first start with Neon the site copies everything from the Render database into Neon by
itself (sheets, users, audit log; see `deploy/copy_db.sh`). It copies only while Neon is still empty, so later
restarts never overwrite Neon. Scanned documents are not in the database and are not copied.

1. Create a free account at neon.tech and a project (region: Europe, e.g. Frankfurt). Postgres 16 or newer.
2. In Neon → **Connect**, choose the **direct** connection (turn "Connection pooling" off) and copy the string
   `postgresql://...@ep-....neon.tech/neondb?sslmode=require`.
3. Render → bppz-demo → **Environment** → **Add environment variable**: key `EXTERNAL_DATABASE_URL`, value = that
   string → **Save, rebuild and deploy**.
4. In Render → bppz-demo → **Logs**, look for `copy_db: done.` Then log in and check that the sheets are there.
   Only after that delete the Render database `bppz-demo-db` (or let it expire). If the log says
   `copy FAILED`, the site runs on Neon with fresh demo data and the old data is still in Render.

### Scanned documents in the demo

Render's free disk is wiped on every restart, so in a demo installation each uploaded file is also stored in the
database (`DOCUMENTS_IN_DATABASE`, on by default only with `DEMO_MODE=1`). When a file is opened and the disk no
longer has it, it is restored from the database. Neon's free 0.5 GB holds a few hundred scans.

### Nightly backup of the demo database

`.github/workflows/backup.yml` (on the default branch `main`) dumps the Neon database every night and keeps each
dump for 30 days. Setup, once:

1. Neon → **Connect** → direct connection (pooling off) → copy the `postgresql://...` string.
2. GitHub → repository → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**:
   name `NEON_DATABASE_URL`, value = that string.
3. GitHub → **Actions** → **Database backup** → **Run workflow** for a first backup; it should end green.

Backups: Actions → Database backup → a run → **Artifacts** → download (a zip with `bppz-YYYY-MM-DD.dump`).
Restore into an **empty** database (for example a new Neon database), then point `EXTERNAL_DATABASE_URL` at it:

```bash
pg_restore --no-owner --no-acl --single-transaction --exit-on-error -d "postgresql://...new database..." bppz-YYYY-MM-DD.dump
```

Reset the demo: Render → bppz-demo → Shell: `python manage.py flush --noinput && python manage.py setup_demo`.

## B. Production with docker compose

Requirements: a Linux server (Ubuntu 24.04 LTS or similar) with Docker, a domain name, ports 80/443 open.

```bash
git clone <repo> /opt/bppz && cd /opt/bppz
```

```bash
cp .env.example .env
```

Edit `.env`: leave `DJANGO_DEBUG` and `DEMO_MODE` unset; set `DJANGO_SECRET_KEY` (50+ random characters),
`POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS=pozari.example.mk`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://pozari.example.mk`,
`ORG_NAME`.

```bash
docker compose up -d --build
```

```bash
docker compose exec web python manage.py create_admin admin --first-name Име --last-name Презиме
```

HTTPS in front, e.g. Caddy (gets the certificate automatically), `/etc/caddy/Caddyfile`:

```
pozari.example.mk {
    reverse_proxy 127.0.0.1:8000
    request_body max_size 500MB
}
```

If the proxy passes the public host in `X-Forwarded-Host` instead of `Host`, set `DJANGO_USE_X_FORWARDED_HOST=1`.

Optional extra gate before the login page: Cloudflare Access or a VPN (PLAN.md).

## C. Local network only, plain address (http://192.168.x.x, no HTTPS)

Backups on the brigade PC go to two 1 TB HDDs mirrored as RAID 1 (`sudo bppz-backup-disk`, which also checks
the mirror every morning and warns at login when a disk fails). Easiest: the USB install kit does all of this by itself (Ubuntu on the NVMe, Docker, the project, secrets, the
address); see `docs/USB_INSTALL.md` and `bash deploy/usb/build.sh`. The steps below are the same by hand.

Chosen 30.11.2026: the whole system runs on one PC in the brigade (no Render, no Neon, no outside service) and is
opened only inside the building, at a fixed local address. Internet is needed only once, to install. Tested PC: Intel i3-7100, 8 GB RAM, 1000 GB disk (uses about 0.6 GB RAM; a PDF takes about 3 s).
Brigade PC: i3-9100, 12 GB. Measured 24.12.2026 on a slower 4-core machine (2.1 GHz) with invented data (20,000 sheets, 240 people),
42 people at once: a page usually opens in about 0.1 s and the site with its database takes 0.5–2.2 GB. With three big PDFs and an Excel of
all 20,000 sheets at the same time: still about 0.1 s (the slowest page 3.6 s), 2.6 GB. That needs the 8 workers of `deploy/start.sh`;
with the earlier 3, four big PDFs made everyone wait 17 s. `WEB_WORKERS` in `.env` changes it (a small rented server: 2 or 3).

1. Ubuntu Server 24.04 LTS and Docker on the PC. Give it a fixed address on the network, e.g. `192.168.1.50`
   (in the router: a DHCP reservation, or a static address on the PC).
2. `git clone <repo> /opt/bppz && cd /opt/bppz`, then `cp .env.example .env` and set in `.env`:
   leave `DJANGO_DEBUG` and `DEMO_MODE` unset; `DJANGO_SECRET_KEY` (50+ random characters), `POSTGRES_PASSWORD`, and

   ```
   DJANGO_PLAIN_HTTP_LAN=1
   DJANGO_ALLOWED_HOSTS=192.168.1.50
   DJANGO_CSRF_TRUSTED_ORIGINS=http://192.168.1.50
   WEB_BIND=0.0.0.0
   WEB_PORT=80
   PROXY_COUNT=0
   ```
3. `docker compose up -d --build`, then create the first administrator (as in B).
4. On every computer and phone: open `http://192.168.1.50`.

What this means:
- Without HTTPS, passwords and data cross the brigade's network unencrypted. Keep the PC on the internal network
  only: no port forwarding on the router, no public address. Everything else (roles, lockout after wrong
  passwords, the activity log, backups) works the same.
- The settings refuse `DJANGO_PLAIN_HTTP_LAN` on Render, so the internet demo cannot be switched to plain HTTP.
- The map of Skopje (Активни пожари) is stored in the project (`aktivni/map/skopje.pmtiles`, OpenStreetMap data)
  and served by the PC itself: it works without internet. Refresh it now and then (e.g. once a year, with
  internet): `sudo docker compose run --rm --no-deps --user root -v /opt/bppz/aktivni/map:/app/aktivni/map web python deploy/fetch_map.py && sudo docker compose up -d --build` (writes the new map into `/opt/bppz`
  and rebuilds, so it stays after restarts; a later program update brings the map of its own version).
  The same command rebuilds the address list (`aktivni/map/adresi.json`, from the map itself).
- A typed address moves the pin: streets, the house numbers OpenStreetMap has (about 15 000 in the area; a missing
  number goes to the nearest one on the street, and the form says so), villages, neighbourhoods and named places,
  searched on the PC itself (`aktivni/adresi.py`).
- The address from the map pin used an outside service (OpenStreetMap Nominatim), so it is off: the address is
  typed, the municipality is still suggested from the pin. `MAP_ADDRESS_LOOKUP=1` turns it back on (needs internet).
- Telegram bot: a new fire goes to the Telegram group of the squad on duty, with a map pin (docs/TELEGRAM.md,
  `sudo bppz-telegram`). Off until a token is set. Assistant: docs/ASISTENT.md, `sudo bppz-assistant`, off until a key is set. Cockpit (`sudo bppz-cockpit`, https://<address>:9090) and
  Tailscale (`sudo bppz-tailscale`, keeps the extra addresses in `BPPZ_EXTRA_HOSTS`) are optional.
- Backups (below) are just as necessary: to a second disk or a USB drive, not only to the same disk. A small UPS
  protects the database from power cuts.
- `manage.py check --deploy` warns about the cookies not being HTTPS-only: expected in this mode.
- Moving to HTTPS later: remove `DJANGO_PLAIN_HTTP_LAN`, set the address with `https://` and put Caddy in front
  (section B; `tls internal` gives a certificate for a local address).

### Backups (required before real data)

`deploy/backup.sh` dumps the database and the scans, encrypts both with GPG and keeps 30 days.
`BACKUP_DIR` must be a mounted disk (it refuses to write onto the system disk by accident); on a server without a
separate backup disk add `BACKUP_ANY_DIR=1`. A failed backup leaves a warning at login until the next good one.
Run nightly from cron and copy `BACKUP_DIR` to a second location. Test `deploy/restore.sh` monthly on a
test server. Without a tested restore there is no backup. A backup from an older version can be restored too; the
replaced database is kept as `bppz_old` until the next restore.

```bash
sudo crontab -e   # 15 2 * * * BACKUP_DIR=/srv/backup BACKUP_PASSPHRASE_FILE=/root/.bppz-backup-pass /opt/bppz/deploy/backup.sh
```

### Updates

```bash
cd /opt/bppz && git pull && docker compose up -d --build
```

On the brigade PC (`/opt/bppz` is an unpacked archive, not a git checkout), from a checkout on any computer:

```bash
git archive --format=tar.gz -o bppz-update.tar.gz HEAD -- . ':(exclude)reference' ':(exclude)tests' ':(exclude)Dokumenti' ':(exclude)*.zip'
git archive --format=tar.gz -o bppz-tests.tar.gz HEAD tests reference
scp bppz-update.tar.gz bppz-tests.tar.gz deploy/update.sh bppz@<address>:~/
ssh -t bppz@<address> bash update.sh
```

`update.sh` runs every test against the new image in a separate test database and restarts only when they all pass.
If the new version does not start, the previous code, image and database are put back by themselves; the database
copy made just before the change stays in `/root/bppz-before-update.dump` until the next update.
`.gitattributes` keeps Linux line endings for the server's scripts, also in an archive made on Windows.

Migrations run automatically at start (`deploy/start.sh`).

### Importing the real Access data (go-live)

```bash
docker compose cp TPPE_Pozari_Data.accdb web:/tmp/
```

```bash
docker compose exec web python manage.py import_access_p1 /tmp/TPPE_Pozari_Data.accdb --dry-run
```

Without `--dry-run` it saves; repeat with `import_access_p2`. Add `--documents-dir` with a copy of the
Access `Dokumenti` folder to bring the scans.

### Checklist before real data

- [ ] HTTPS works, `http://` redirects to `https://`
- [ ] `docker compose exec web python manage.py check --deploy` shows only the two HSTS notes
- [ ] Administrator logged in with 2-step, demo accounts do not exist (`DEMO_MODE` unset)
- [ ] Nightly backup runs, restore tested once
- [ ] Data protection officer informed (staff and health data)
