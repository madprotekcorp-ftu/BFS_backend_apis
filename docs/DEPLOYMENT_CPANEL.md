# Deployment on cPanel (ZIP upload, Setup Python App / Passenger)

How to deploy the BFS API on cPanel by uploading a ZIP through File Manager. cPanel runs Django
through Apache + Passenger, so there is no Nginx or Gunicorn here (`DEPLOYMENT.md` covers a plain
VPS with Nginx).

Items marked **⚠ verify** depend on how the hosting provider configured cPanel and could not be
checked from the project. Check them on the server.

## Values used in this guide

| Item | Value |
|---|---|
| cPanel username / home | `madprote` / `/home/madprote/` |
| API domain | `api.bfs.madprotekcorp.com` |
| Frontend domain | `frontend.bfs.madprotekcorp.com` |
| Application root (code) | `/home/madprote/bfs_api` |
| Private documents | `/home/madprote/bfs_private_media` |
| PostgreSQL database / user | `madprote_bfs_db` / `madprote_bfs_user` |
| Django settings | `config.settings.prod` |
| Python | 3.12 or newer (required: the API's date format uses `%:z`, available from Python 3.12) |

Both folders are in the home directory, **outside `public_html`**, so Apache never serves the code,
`.env` or uploaded documents as plain files.

## 1. Confirm with the hosting provider first

- [ ] PostgreSQL **server version 14 or newer** (minimum for Django 5.2). Step 9 checks it.
- [ ] **libmagic** is installed (`libmagic.so.1`, usually from the `file-libs` package). The API
      imports `python-magic` at startup: without libmagic the whole API fails to start. Step 7
      checks it.
- [ ] The server is **x86_64**, and pip on the server can download from PyPI.
- [ ] Uploads of **at least 12 MB** are allowed (10 MB documents + form overhead): Apache
      `LimitRequestBody`, ModSecurity, and the CageFS `/tmp` quota (large uploads are buffered in
      the temp folder).
- [ ] Django sees the **real client IP** (`REMOTE_ADDR`), not a proxy address. Login and enquiry
      rate limits are per IP: if every visitor shows the same IP, 5 enquiries an hour block the
      public form for everyone, and 5 failed logins lock out every admin.
- [ ] Passenger reports **HTTPS** to Django. If not, `SECURE_SSL_REDIRECT=True` causes a redirect
      loop (see Troubleshooting).

## 2. DNS (at the authoritative DNS provider)

Public DNS records must be created **where the domain's DNS is actually hosted**: the
authoritative name servers. On 2026-11-30, `madprotekcorp.com` was delegated to
`solar.dns-parking.com` and `lunar.dns-parking.com`, **not** to the cPanel server. Records added
only in cPanel → **Zone Editor** are then not seen by the internet. **⚠ verify** with the domain
registrar or DNS provider which control panel manages those name servers.

1. Find the server's IP: cPanel home → **General Information** / **Server Information**
   ("Shared IP Address"). **⚠ verify** the exact label in your cPanel.
2. At the authoritative DNS provider, create:
   - `A` record `api.bfs` → the server IP
   - `A` record `frontend.bfs` → the server IP (the frontend is hosted on the same server)
3. Wait until both resolve publicly (from your PC):
   ```powershell
   nslookup api.bfs.madprotekcorp.com 8.8.8.8
   nslookup frontend.bfs.madprotekcorp.com 8.8.8.8
   ```
   Both must return the server IP before continuing (AutoSSL needs it).

## 3. Subdomain and HTTPS

1. cPanel → **Domains** → **Create A New Domain**: `api.bfs.madprotekcorp.com`.
   Untick "Share document root". The suggested document-root folder is fine: the code does
   not go there.
2. cPanel → **SSL/TLS Status** → select `api.bfs.madprotekcorp.com` → **Run AutoSSL**.
   Wait until it shows a valid certificate.

## 4. PostgreSQL database

cPanel → **PostgreSQL Databases**:

1. Database `madprote_bfs_db` and user `madprote_bfs_user` exist (create them if not, with a
   strong password).
2. **Add user to database** (`madprote_bfs_user` → `madprote_bfs_db`) with all privileges.

Keep the password for step 8. Never put it in the ZIP, in git, or in chat messages.

## 5. Build the ZIP (on the development PC, Windows PowerShell)

Do **not** use `Compress-Archive` or Windows Explorer's "Send to → Compressed folder": Windows
PowerShell 5.1 (Archive module 1.0.1.0) writes `\` into ZIP paths, which Linux can extract as
files literally named `config\settings\base.py`. `git archive` writes `/` paths, LF line endings
(from `.gitattributes`), and only committed files. `.env`, `.venv`, `__pycache__`,
`.pytest_cache`, `private_media` and `.git` can therefore never end up in it.

```powershell
cd D:\BFS_Backend

# 1. Must print nothing: the ZIP contains only committed files
git status --short

# 2. Build the ZIP on the Desktop (deployment files only)
git archive --format=zip -o "$env:USERPROFILE\Desktop\bfs_api.zip" HEAD -- . ':(exclude)tests' ':(exclude)docs' ':(exclude)pytest.ini' ':(exclude)requirements-dev.txt' ':(exclude).gitignore' ':(exclude).gitattributes'

# 3. Check the contents
tar -tf "$env:USERPROFILE\Desktop\bfs_api.zip"
tar -tf "$env:USERPROFILE\Desktop\bfs_api.zip" | Select-String -Pattern '\.env$|\.venv|__pycache__|private_media|\\'
#    ^ must print nothing
```

The ZIP has no wrapper folder: `passenger_wsgi.py`, `manage.py`, `requirements.txt`,
`.env.example`, `README.md`, `config/`, `apps/` (including `migrations/`) and `common/` are at
its top level.

## 6. Create the Python app

cPanel → **Setup Python App** → **Create Application**:

| Field | Value |
|---|---|
| Python version | 3.12 (or 3.13) |
| Application root | `bfs_api` |
| Application URL | `api.bfs.madprotekcorp.com` |
| Application startup file | `passenger_wsgi.py` |
| Application Entry point | `application` |
| Passenger log file | `/home/madprote/logs/bfs_api.log` (**⚠ verify** the field exists in your cPanel; create `/home/madprote/logs` first if needed) |

Click **Create**. cPanel creates `/home/madprote/bfs_api` and a virtual environment.

At the top of the app's page cPanel shows the command to enter the virtual environment. It
normally looks like this (**⚠ verify**: copy yours exactly, the path is used throughout):

```bash
source /home/madprote/virtualenv/bfs_api/3.12/bin/activate && cd /home/madprote/bfs_api
```

## 7. Upload, extract, install

1. cPanel → **File Manager** → open `/home/madprote/bfs_api` → **Upload** `bfs_api.zip`.
2. Back in `/home/madprote/bfs_api`, select `bfs_api.zip` → **Extract** into
   `/home/madprote/bfs_api`. Allow it to overwrite the `passenger_wsgi.py` that cPanel created.
3. Delete `bfs_api.zip` from the server.
4. cPanel → **Terminal**:

   ```bash
   source /home/madprote/virtualenv/bfs_api/3.12/bin/activate && cd /home/madprote/bfs_api

   # Our passenger_wsgi.py must be in place (it mentions config.settings.prod)
   grep -n "config.settings.prod" passenger_wsgi.py

   # Folders outside the code: private documents, Passenger restart flag
   mkdir -p /home/madprote/bfs_private_media /home/madprote/bfs_api/tmp
   chmod 750 /home/madprote/bfs_private_media

   pip install --upgrade pip
   pip install -r requirements.txt

   # libmagic check: must print application/pdf
   python -c "import magic; print(magic.from_buffer(b'%PDF-1.4', mime=True))"
   ```

   If the last command fails with "failed to find libmagic", ask the hosting provider to install
   libmagic. Do not continue without it.

## 8. Production `.env`

Create `/home/madprote/bfs_api/.env` (File Manager → **+ File**, then **Edit**), then
`chmod 600 /home/madprote/bfs_api/.env` in the Terminal.

```ini
DJANGO_SECRET_KEY=<new random value, see below>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=api.bfs.madprotekcorp.com
DATABASE_URL=postgres://madprote_bfs_user:<DB_PASSWORD>@localhost:5432/madprote_bfs_db
CORS_ALLOWED_ORIGINS=https://frontend.bfs.madprotekcorp.com
CSRF_TRUSTED_ORIGINS=https://frontend.bfs.madprotekcorp.com
SESSION_COOKIE_DOMAIN=
PRIVATE_MEDIA_ROOT=/home/madprote/bfs_private_media
DOCUMENT_MAX_SIZE_MB=10
IMPORT_MAX_ROWS=5000
TIME_ZONE=Asia/Kolkata
# cPanel / Passenger
DOCUMENTS_USE_X_ACCEL=False
TRUST_X_FORWARDED_PROTO=False
NUM_PROXIES=0
# Start HSTS short until HTTPS is confirmed working, then remove this line (default 1 year)
SECURE_HSTS_SECONDS=3600
```

- **Secret key:** generate a new one in the Terminal (inside the virtual environment) and paste
  it in. Never reuse the development key.
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(60))"
  ```
- **Database password:** `DATABASE_URL` is a URL, so special characters in the password must be
  written in URL-encoded form, or the URL can be split in the wrong place:

  | Character | Write as |
  |---|---|
  | `@` | `%40` |
  | `:` | `%3A` |
  | `/` | `%2F` |
  | `?` | `%3F` |
  | `#` | `%23` |
  | `%` | `%25` |
  | space | `%20` |
  | `&` | `%26` |

  Letters, digits and `- _ . ~` stay as they are. Example with a made-up password:
  `Pa@ss#1` → `Pa%40ss%231`.

  To encode it without typing it into the command line (it is not saved in the shell history),
  run this in the Terminal inside the virtual environment, type the password at the prompt
  (nothing is shown while typing), then copy the printed value into `DATABASE_URL`:
  ```bash
  python -c "import getpass, urllib.parse; print(urllib.parse.quote(getpass.getpass('DB password: '), safe=''))"
  ```
  Clear the screen afterwards (`clear`). The app decodes the value back to the real password.
- **After changing the database password in cPanel** (PostgreSQL Databases → Current Users →
  Change Password): put the new, encoded password into `/home/madprote/bfs_api/.env`, then restart
  the app (step 10). The password lives only in that file — never in the ZIP, git, or this guide.
- **`SESSION_COOKIE_DOMAIN` stays empty.** The login and CSRF cookies then belong to
  `api.bfs.madprotekcorp.com` only. The frontend still signs in, because
  `frontend.bfs.madprotekcorp.com` and the API are the same site, and the API returns the CSRF
  token in the response body (`GET /api/auth/csrf/` and login), so the frontend never reads the
  cookie.
- **Do not add optional variables with empty values** (`SECURE_SSL_REDIRECT=`,
  `DB_CONN_MAX_AGE=` …): an empty value is not "unset" (see `.env.example`).
- Optional: `DB_CONN_MAX_AGE=0` closes the database connection after each request, if the host
  limits PostgreSQL connections.

## 9. Database setup and admin account

In the Terminal, inside the virtual environment, in `/home/madprote/bfs_api`:

```bash
export DJANGO_SETTINGS_MODULE=config.settings.prod

# PostgreSQL server version: must print 140000 or higher (14+)
python manage.py shell -c "from django.db import connection; connection.ensure_connection(); print(connection.pg_version)"

python manage.py migrate
python manage.py createcachetable      # table bfs_cache (login and enquiry rate limits)
python manage.py check --deploy        # expect: no issues (1 silenced)
python manage.py createsuperuser       # the real BFS admin, strong password
```

`manage.py` defaults to the development settings, so always `export DJANGO_SETTINGS_MODULE`
first (or add `--settings=config.settings.prod` to each command).
Never run `seed_demo` in production: it creates fake leads.

## 10. Restart the app

Passenger reloads the app when `tmp/restart.txt` changes (the `tmp` folder was created in step 7):

```bash
touch /home/madprote/bfs_api/tmp/restart.txt
```

Or: **Setup Python App** → the app → **Restart**.

## 11. Scheduled jobs

cPanel → **Cron Jobs** → Add New Cron Job. The commands call the virtual environment's Python
directly (no `source`), with the settings passed via `--settings`
(**⚠ verify** the Python path matches the one from step 6):

| Schedule | Command |
|---|---|
| Every hour (`0 * * * *`) | `/home/madprote/virtualenv/bfs_api/3.12/bin/python /home/madprote/bfs_api/manage.py cleanup_import_previews --settings=config.settings.prod` |
| Daily 03:30 (`30 3 * * *`) | `/home/madprote/virtualenv/bfs_api/3.12/bin/python /home/madprote/bfs_api/manage.py clearsessions --settings=config.settings.prod` |

`cleanup_import_previews` cancels import previews older than 24 hours. `clearsessions` deletes
expired login sessions.

## 12. Smoke test

From the Terminal or your PC (`curl` is built into Windows 10+):

```bash
curl -i https://api.bfs.madprotekcorp.com/api/services/        # 200, JSON with 15 services
curl -i http://api.bfs.madprotekcorp.com/api/services/         # 301 -> https://
curl -i https://api.bfs.madprotekcorp.com/api/admin/leads/     # 401 not_authenticated
curl -i https://api.bfs.madprotekcorp.com/api/docs/            # 404 (docs are off in production)
```

Then, from the frontend at `https://frontend.bfs.madprotekcorp.com`:

1. Sign in with the admin account.
2. Upload a ~9 MB PDF to a lead and download it again (checks upload limits and
   `DOCUMENTS_USE_X_ACCEL=False`).
3. Client-IP check: make 5 failed logins from one network (e.g. mobile data), then sign in from a
   different network (e.g. office Wi-Fi). It must work. If it is blocked, Django does not see the
   real client IPs: contact the hosting provider (step 1).

## 13. Updating with a new ZIP

1. **Back up first:** the database **and** `/home/madprote/bfs_private_media`. They belong
   together: document records point at files by `storage_key`. Use cPanel → **Backup**
   (database download) and File Manager → **Compress** on the media folder, or `pg_dump`
   (**⚠ verify** `pg_dump` is available in your Terminal).
2. Build the new ZIP as in step 5 (from the new commit).
3. Upload it to `/home/madprote/bfs_api` and **Extract** there, overwriting existing files.
   `.env`, `tmp/` and the virtual environment are not in the ZIP and stay untouched; documents
   live outside the app folder.
4. If the new release **deleted or renamed** files, delete those from the server too (Extract only
   adds and overwrites).
5. Delete the ZIP from the server, then in the Terminal:
   ```bash
   source /home/madprote/virtualenv/bfs_api/3.12/bin/activate && cd /home/madprote/bfs_api
   export DJANGO_SETTINGS_MODULE=config.settings.prod
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py check --deploy
   touch /home/madprote/bfs_api/tmp/restart.txt
   ```
6. Re-run the smoke test (step 12).

Never upload a `.env`, `.venv`, `private_media` or database file in a ZIP.

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| 400 Bad Request on every call | `DJANGO_ALLOWED_HOSTS` doesn't contain `api.bfs.madprotekcorp.com`, or the app wasn't restarted after editing `.env` |
| Endless redirect (`ERR_TOO_MANY_REDIRECTS`) | Passenger doesn't report HTTPS. Set `SECURE_SSL_REDIRECT=False` in `.env`, use cPanel → **Domains** → "Force HTTPS Redirect" instead, restart |
| App doesn't start, "failed to find libmagic" in the log | libmagic missing on the server (step 1) |
| Document download is an empty file | `DOCUMENTS_USE_X_ACCEL` is not `False` |
| Login returns 403 `csrf_failed` | The log line `CSRF Failed: …` gives the exact reason. Usually the frontend origin is missing from `CSRF_TRUSTED_ORIGINS` / `CORS_ALLOWED_ORIGINS`, or it isn't `https://` |
| Browser says "blocked by CORS policy" | `CORS_ALLOWED_ORIGINS` must be exactly `https://frontend.bfs.madprotekcorp.com` (scheme, no trailing slash) |
| 500 errors | Read the Passenger log (step 6) for the traceback |

## Release checklist

- [ ] Both DNS names resolve publicly; AutoSSL certificate valid for `api.bfs.madprotekcorp.com`
- [ ] PostgreSQL ≥ 14 (step 9) and libmagic present (step 7)
- [ ] `/api/services/` returns 200; HTTP redirects to HTTPS
- [ ] `check --deploy` shows no issues; `DJANGO_DEBUG=False`
- [ ] `/api/docs/`, `/api/schema/` and `/django-admin/` return 404
- [ ] `.env` is `chmod 600`, has a new secret key, and was never uploaded in a ZIP
- [ ] `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` = `https://frontend.bfs.madprotekcorp.com` only
- [ ] `SESSION_COOKIE_DOMAIN` empty; `DOCUMENTS_USE_X_ACCEL=False`; `TRUST_X_FORWARDED_PROTO=False`
- [ ] Code and `bfs_private_media` are outside `public_html`
- [ ] Admin account has a strong password; no demo data (`seed_demo` never run)
- [ ] Cron jobs added; upload/download of a ~9 MB document works; client-IP check passed
- [ ] After HTTPS is confirmed, remove `SECURE_HSTS_SECONDS=3600` (back to the 1-year default)
