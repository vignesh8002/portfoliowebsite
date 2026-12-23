# Deployment Guide

Provider-agnostic production deployment for this Django 5.2 portfolio.
No hosting provider is assumed; examples use a Linux host with Nginx (or
Caddy) in front of Gunicorn. Local Windows development is unchanged:
`runserver` + `.env` with `DJANGO_DEBUG=true`.

## 1. Environment variables

Set these in the host's environment (or a server-side `.env` that is never
committed). See `.env.example` for placeholders.

| Variable | Local dev | Production |
|---|---|---|
| `DJANGO_SECRET_KEY` | **required** (generated in local `.env`) | **required**, strong random, per-environment |
| `DJANGO_DEBUG` | `true` | `false` |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | `your-domain.com` (comma-separated, no wildcards) |
| `DJANGO_SITE_URL` | *(empty — canonical tags omitted)* | `https://your-domain.com` (drives canonical tags + sitemap) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | *(empty)* | `https://your-domain.com` |
| `DJANGO_SECURE_SSL_REDIRECT` | `false` | `true` **after TLS works** |
| `DJANGO_SESSION_COOKIE_SECURE` / `DJANGO_CSRF_COOKIE_SECURE` | `false` | `true` after TLS |
| `DJANGO_SECURE_HSTS_SECONDS` | `0` | `31536000` after TLS, once stable |
| `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` / `_PRELOAD` | `false` | enable deliberately, preload last |
| `DJANGO_BEHIND_PROXY` | `false` | `true` only if your proxy sets `X-Forwarded-Proto` |
| `DJANGO_X_FRAME_OPTIONS` | `DENY` | `DENY` (or `SAMEORIGIN`) |
| `DJANGO_LOG_LEVEL` | `INFO` | `INFO`/`WARNING` |

Startup fails loudly if the secret is missing, if booleans are malformed,
or if `DEBUG=false` without `ALLOWED_HOSTS`.

## 2. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Database

```bash
python manage.py migrate
```

SQLite is the default (`db.sqlite3` in the project root). It is sufficient
for this site's traffic. For a hosted Postgres later, switch `DATABASES`
via an environment-driven setting — the app uses only the ORM, so no code
changes are needed beyond settings.

**Backup (tested procedure):** run the bundled script, which writes a
timestamped zip to `backups/` (git-ignored) containing a consistent SQLite
snapshot (online backup API — safe while the server runs), the full
`media/` tree, and an env-var *manifest* listing variable **names only** —
secret values are never written into the archive; keep `.env` separately
in an encrypted password manager.

```bash
python scripts/backup.py                 # creates backups/portfolio-YYYYMMDD-HHMMSS.zip
unzip -l backups/portfolio-*.zip         # verify contents
```

**Restore:** stop the server, keep a copy of the current `db.sqlite3`,
unzip `db.sqlite3` + `media/` over the project, restore `.env` from your
secret store, then run `python manage.py migrate` and
`python manage.py check`. Limitations: SQLite backups are whole-database
(point-in-time = archive time); media and DB are restored together, so
files uploaded between the DB snapshot and the media copy could be
missing — stop writes or accept the small window. The procedure was
exercised end-to-end (archive + integrity-checked restore into a temp
directory) during Phase 4D; re-run `scripts/backup.py` before every
deployment and after bulk dashboard edits.

## 4. Static files

WhiteNoise serves collected static files in production with compressed,
content-hashed manifest storage. `collectstatic` is required before
starting the production server (and after every code/static change):

```bash
python manage.py collectstatic --noinput
```

In local development (`DJANGO_DEBUG=true`) plain storage is used instead,
so `runserver` keeps serving `static/` directly with no collecting step.
Never edit files inside `staticfiles/` by hand.

## 5. Run the production server (Gunicorn)

```bash
gunicorn portfolio_project.wsgi:application \
  --bind 127.0.0.1:8000 \
  --workers 3 \
  --timeout 120 \
  --access-logfile - --error-logfile -
```

Notes:

- Gunicorn is a Unix server; on Windows use `runserver` for local dev only.
- Put Nginx/Caddy (or your platform's proxy) in front on port 80/443,
  terminating TLS, then proxying HTTP to Gunicorn. Set
  `DJANGO_BEHIND_PROXY=true` only when the proxy itself sets
  `X-Forwarded-Proto: https`.
- Keep at least one worker spare; SQLite tolerates low concurrency.

## 6. Media files (uploads)

Uploaded media (`media/`: profile photo, project images, certificates,
resume, OG image, favicon) is **not** served by Django or WhiteNoise in
production. Choose one, set the server once, and point your proxy at the
same directory:

- **Same host (simplest):** serve the project's `media/` directory from
  the reverse proxy, e.g. Nginx:
  ```nginx
  location /media/ {
      alias /srv/portfolio/media/;
      expires 30d;
      add_header Cache-Control "public, immutable";
      try_files $uri =404;
  }
  ```
  (Caddy equivalent: `handle_path /media/* { root * /srv/portfolio/media; file_server }`.)
- **Object storage (S3-compatible):** install `django-storages`, set
  `STORAGES['default']` to the S3 backend with your bucket/credentials in
  env vars, migrate existing files with `django-storages`' tooling, and
  serve the bucket (public-read or signed URLs). The app's upload
  validation and shared-file-safe cleanup work unchanged.

Whatever you choose: media must never be served by a handler that executes
server-side code, and `DEBUG` media serving in `urls.py` stays off in
production automatically.

## 7. HTTPS checklist (in order)

1. DNS points at the host; TLS certificate installed at the proxy.
2. Confirm `https://your-domain.com/` loads over TLS (proxy → Gunicorn).
3. Set `DJANGO_SECURE_SSL_REDIRECT=true`, secure cookies `true`,
   `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.com`,
   `DJANGO_SITE_URL=https://your-domain.com`.
4. Only then consider HSTS (`31536000`, subdomains, preload last of all).

## 8. Secrets management

- Secrets live **only** in environment variables / the server's secret
  store — never in the repo. `.env` is git-ignored; `.env.example` holds
  placeholders only.
- Rotate `DJANGO_SECRET_KEY` by generating a new one and restarting; all
  sessions invalidate (acceptable for a single-owner site).
- The pre-hardening fallback key exists in the first git commit's history.
  If this repository is ever published, purge it (`git filter-repo`)
  before pushing.

## Uploaded-file serving safety

- `media/` must be served as **static files only** — never through a script
  handler (no PHP/CGI execution), and never by Django with `DEBUG=true` in
  production.
- The application validates uploads server-side (extension, size, and
  content signatures for images/documents) and SVG favicons are rejected
  by policy; keep it that way if you extend upload fields.
- Prefer serving uploads from a separate path/hostname if you later move
  to object storage, so user files never share the app origin's trust.

## 9. Pre-deploy verification

```bash
python manage.py check
python manage.py check --deploy   # with production env vars set
python manage.py test portfolio
python manage.py collectstatic --noinput
curl https://your-domain.com/robots.txt
curl https://your-domain.com/sitemap.xml
curl -I https://your-domain.com/   # canonical/OG tags in <head>
```

Local development remains:

```powershell
# PowerShell, project root (uses local .env: DEBUG=true)
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```
